import time
import logging
from typing import List, Dict, Any, Optional, Tuple
from stealthops.config import Settings, get_settings
from stealthops.benchmark.tasks import BenchmarkTask, BENCHMARK_TASKS, get_task
from stealthops.benchmark.evaluator import TaskEvaluator, FailureCategory
from stealthops.benchmark.metrics import TaskMetrics, AggregatedMetrics
from stealthops.benchmark.storage import ExperimentStorage
from stealthops.llm import get_llm_provider
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.io.target_adapter import RemoteTargetAdapter
from stealthops.io.hid import USBHIDCapabilityInspector, USBHIDInputAdapter
from stealthops.io.output import SerialCapabilityInspector, PhysicalSerialOutputAdapter
from stealthops.agent.loop import AgentLoop
from stealthops.llm.schemas import CommandResult

logger = logging.getLogger("stealthops.benchmark.runner")


class BenchmarkRunner:
    """Orchestrates diagnostic task execution and baseline comparisons."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.storage = ExperimentStorage(self.settings)

    def verify_physical_hardware(self) -> Tuple[bool, str]:
        """Check if physical USB HID and Serial return channel hardware are ready."""
        hid_audit = USBHIDCapabilityInspector.inspect()
        serial_audit = SerialCapabilityInspector.inspect()

        if hid_audit["available_hid_nodes"] and serial_audit["available_serial_nodes"]:
            return True, "Physical hardware channels available."
        else:
            reason = f"HID Status: {hid_audit['status']} | Serial Status: {serial_audit['status']}"
            return False, reason

    async def run_task(
        self,
        task: BenchmarkTask,
        physical: bool = False,
        is_baseline: bool = False,
        run_index: int = 1,
        hid_device: str = "/dev/hidg0",
        serial_device: str = "/dev/ttyGS0",
        target_serial: str = "/dev/ttyACM0",
    ) -> Dict[str, Any]:
        """Execute a single benchmark task run."""
        task_start = time.time()
        logger.info(f"[{task.task_id}] Starting run {run_index} (physical={physical}, baseline={is_baseline})...")

        # 1. Target Adapter Setup
        if physical:
            ready, reason = self.verify_physical_hardware()
            if not ready:
                logger.error(f"[{task.task_id}] Physical benchmark aborted: {reason}")
                return {
                    "task_metrics": TaskMetrics(
                        task_id=task.task_id,
                        run_index=run_index,
                        success=False,
                        failure_category=FailureCategory.UNKNOWN.value,
                        failure_reason=f"PHYSICAL BENCHMARK NOT RUN — HARDWARE UNAVAILABLE ({reason})",
                    ),
                    "command_results": [],
                }
            input_ad = USBHIDInputAdapter(device_node=hid_device)
            output_ad = PhysicalSerialOutputAdapter(device_node=serial_device)
            target = RemoteTargetAdapter(input_ad, output_ad, target_serial_node=target_serial)
        else:
            target = LocalMockAdapter()

        command_results: List[CommandResult] = []

        # 2. Execution Logic: Static Baseline vs LLM Agent
        if is_baseline:
            # STATIC COMMAND BASELINE: Direct command execution without LLM reasoning
            connected = await target.connect()
            if not connected:
                return {
                    "task_metrics": TaskMetrics(
                        task_id=task.task_id,
                        run_index=run_index,
                        success=False,
                        failure_category=FailureCategory.TARGET_DISCONNECT.value,
                        failure_reason="Target adapter failed to connect.",
                    ),
                    "command_results": [],
                }

            try:
                for idx, cmd in enumerate(task.baseline_commands, 1):
                    cmd_id = f"base-{task.task_id.lower()}-{idx:02d}"
                    res = await target.execute_command(
                        command_id=cmd_id,
                        command=cmd,
                        shell="bash",
                        timeout_s=task.timeout_s,
                    )
                    command_results.append(res)
            finally:
                await target.disconnect()

            agent_status = "COMPLETED"
            agent_message = "Static command baseline executed."
            llm_calls = 0

        else:
            # LLM AGENT EXECUTION
            llm_provider = get_llm_provider(self.settings)
            loop = AgentLoop(
                objective=task.objective,
                llm_provider=llm_provider,
                target_adapter=target,
                settings=self.settings,
                mode="read_only",
                approval_mode="auto",
            )

            try:
                result = await loop.run()
                agent_status = result.get("status", "UNKNOWN")
                agent_message = result.get("message", "")
                llm_calls = result.get("llm_call_count", 0)

                # Extract captured command logs from loop context
                command_results = [
                    CommandResult(
                        command_id=h.command_id,
                        status="success" if h.exit_code == 0 else "failed",
                        shell="bash",
                        command=h.command,
                        stdout=h.stdout,
                        stderr=h.stderr,
                        exit_code=h.exit_code,
                        duration_ms=h.duration_ms,
                    )
                    for h in loop.context_mgr.history
                ]
            finally:
                await llm_provider.close()

        total_duration_ms = int((time.time() - task_start) * 1000)

        # 3. Independent Task Evaluation
        success, failure_cat, eval_reason = TaskEvaluator.evaluate(
            task=task,
            results=command_results,
            agent_message=agent_message,
            agent_status=agent_status,
        )

        # 4. Metric Compilation
        cmds_executed = len(command_results)
        cmds_failed = sum(1 for r in command_results if r.exit_code != 0)
        policy_blocks = sum(1 for r in command_results if r.status == "blocked")
        timeouts = sum(1 for r in command_results if r.exit_code == 124)
        output_bytes = sum(len(r.stdout.encode("utf-8")) for r in command_results)

        # Honest latency measurement breakdown
        if physical and hasattr(target, "metrics") and isinstance(target.metrics, dict):
            hid_lat = sum(target.metrics.get("hid_latencies", []))
            acm_lat = sum(target.metrics.get("acm_latencies", []))
            total_lat = sum(target.metrics.get("total_latencies", []))
            target_exec_lat = max(0, total_lat - (hid_lat + acm_lat))
            llm_lat = max(0, total_duration_ms - total_lat)
        else:
            # Mock mode: Physical I/O latencies are 0 (SIMULATED/MOCK)
            hid_lat = 0
            acm_lat = 0
            target_exec_lat = 0
            llm_lat = total_duration_ms

        avg_action_lat = (total_duration_ms / cmds_executed) if cmds_executed > 0 else 0.0

        metrics = TaskMetrics(
            task_id=task.task_id,
            run_index=run_index,
            success=success,
            failure_category=failure_cat.value,
            failure_reason=eval_reason,
            total_duration_ms=total_duration_ms,
            llm_calls=llm_calls,
            commands_executed=cmds_executed,
            commands_failed=cmds_failed,
            policy_blocks=policy_blocks,
            timeouts=timeouts,
            retries=0,
            total_output_bytes=output_bytes,
            total_llm_latency_ms=llm_lat,
            total_hid_latency_ms=hid_lat,
            total_target_execution_ms=target_exec_lat,
            total_acm_latency_ms=acm_lat,
            average_action_latency_ms=round(avg_action_lat, 1),
            minimum_required_commands=task.minimum_required_commands,
            minimum_required_llm_calls=task.minimum_required_llm_calls,
        )

        return {
            "task_metrics": metrics,
            "command_results": command_results,
            "agent_message": agent_message,
        }

    async def run_suite(
        self,
        tasks: List[BenchmarkTask],
        runs: int = 1,
        physical: bool = False,
        is_baseline: bool = False,
    ) -> Dict[str, Any]:
        """Run multiple benchmark tasks for N iterations."""
        exp_id = self.storage.generate_experiment_id()
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")

        all_task_metrics: List[TaskMetrics] = []
        all_task_records: List[Dict[str, Any]] = []

        for task in tasks:
            for r in range(1, runs + 1):
                run_res = await self.run_task(
                    task=task,
                    physical=physical,
                    is_baseline=is_baseline,
                    run_index=r,
                )
                m: TaskMetrics = run_res["task_metrics"]
                all_task_metrics.append(m)
                all_task_records.append({
                    "task_id": m.task_id,
                    "run_index": m.run_index,
                    "success": m.success,
                    "failure_category": m.failure_category,
                    "failure_reason": m.failure_reason,
                    "total_duration_ms": m.total_duration_ms,
                    "llm_calls": m.llm_calls,
                    "commands_executed": m.commands_executed,
                    "command_efficiency": m.command_efficiency,
                    "llm_efficiency": m.llm_efficiency,
                    "ablation_breakdown": m.ablation_breakdown,
                })

        agg = AggregatedMetrics.calculate(all_task_metrics)

        exp_data = {
            "experiment_id": exp_id,
            "timestamp": timestamp,
            "target_mode": "PHYSICAL" if physical else "MOCK",
            "execution_type": "STATIC_BASELINE" if is_baseline else "LLM_AGENT",
            "agent_model": self.settings.llm_model,
            "total_runs": runs,
            "aggregated_metrics": agg.__dict__,
            "task_records": all_task_records,
        }

        self.storage.save_experiment(exp_data)
        return exp_data
