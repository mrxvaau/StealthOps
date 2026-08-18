import math
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from stealthops.benchmark.evaluator import FailureCategory


@dataclass
class TaskMetrics:
    """Detailed performance and efficiency metrics for a single benchmark task run."""

    task_id: str
    run_index: int = 1
    success: bool = False
    failure_category: str = FailureCategory.NONE.value
    failure_reason: str = ""
    total_duration_ms: int = 0
    llm_calls: int = 0
    commands_executed: int = 0
    commands_failed: int = 0
    policy_blocks: int = 0
    timeouts: int = 0
    retries: int = 0
    total_output_bytes: int = 0
    total_llm_latency_ms: int = 0
    total_hid_latency_ms: int = 0
    total_target_execution_ms: int = 0
    total_acm_latency_ms: int = 0
    average_action_latency_ms: float = 0.0

    minimum_required_commands: Optional[int] = None
    minimum_required_llm_calls: Optional[int] = None

    @property
    def command_efficiency(self) -> Optional[float]:
        if self.minimum_required_commands is not None and self.commands_executed > 0:
            return round(self.minimum_required_commands / self.commands_executed, 2)
        return None

    @property
    def llm_efficiency(self) -> Optional[float]:
        if self.minimum_required_llm_calls is not None and self.llm_calls > 0:
            return round(self.minimum_required_llm_calls / self.llm_calls, 2)
        return None

    @property
    def ablation_breakdown(self) -> Dict[str, float]:
        """Percentage of time spent in each pipeline component."""
        total = self.total_duration_ms if self.total_duration_ms > 0 else 1
        return {
            "llm_pct": round((self.total_llm_latency_ms / total) * 100, 1),
            "hid_pct": round((self.total_hid_latency_ms / total) * 100, 1),
            "target_pct": round((self.total_target_execution_ms / total) * 100, 1),
            "acm_pct": round((self.total_acm_latency_ms / total) * 100, 1),
        }


@dataclass
class AggregatedMetrics:
    """Aggregated statistical metrics across multiple benchmark tasks or runs."""

    total_tasks: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    success_rate_pct: float = 0.0

    mean_duration_ms: float = 0.0
    median_duration_ms: float = 0.0
    min_duration_ms: int = 0
    max_duration_ms: int = 0
    std_dev_duration_ms: float = 0.0

    avg_commands_per_task: float = 0.0
    avg_llm_calls_per_task: float = 0.0

    avg_llm_latency_ms: float = 0.0
    avg_hid_latency_ms: float = 0.0
    avg_target_execution_ms: float = 0.0
    avg_acm_latency_ms: float = 0.0

    total_policy_blocks: int = 0
    total_timeouts: int = 0
    total_retries: int = 0

    @classmethod
    def calculate(cls, task_metrics_list: List[TaskMetrics]) -> "AggregatedMetrics":
        if not task_metrics_list:
            return cls()

        total = len(task_metrics_list)
        successes = sum(1 for m in task_metrics_list if m.success)
        failures = total - successes

        durations = [m.total_duration_ms for m in task_metrics_list]
        durations_sorted = sorted(durations)

        mean_dur = sum(durations) / total
        median_dur = (
            durations_sorted[total // 2]
            if total % 2 != 0
            else (durations_sorted[(total // 2) - 1] + durations_sorted[total // 2]) / 2.0
        )

        variance = sum((x - mean_dur) ** 2 for x in durations) / total if total > 1 else 0.0
        std_dev = math.sqrt(variance)

        avg_cmds = sum(m.commands_executed for m in task_metrics_list) / total
        avg_llm_calls = sum(m.llm_calls for m in task_metrics_list) / total

        avg_llm_lat = sum(m.total_llm_latency_ms for m in task_metrics_list) / total
        avg_hid_lat = sum(m.total_hid_latency_ms for m in task_metrics_list) / total
        avg_target_lat = sum(m.total_target_execution_ms for m in task_metrics_list) / total
        avg_acm_lat = sum(m.total_acm_latency_ms for m in task_metrics_list) / total

        return cls(
            total_tasks=total,
            successful_tasks=successes,
            failed_tasks=failures,
            success_rate_pct=round((successes / total) * 100, 1),
            mean_duration_ms=round(mean_dur, 1),
            median_duration_ms=round(median_dur, 1),
            min_duration_ms=min(durations),
            max_duration_ms=max(durations),
            std_dev_duration_ms=round(std_dev, 1),
            avg_commands_per_task=round(avg_cmds, 2),
            avg_llm_calls_per_task=round(avg_llm_calls, 2),
            avg_llm_latency_ms=round(avg_llm_lat, 1),
            avg_hid_latency_ms=round(avg_hid_lat, 1),
            avg_target_execution_ms=round(avg_target_lat, 1),
            avg_acm_latency_ms=round(avg_acm_lat, 1),
            total_policy_blocks=sum(m.policy_blocks for m in task_metrics_list),
            total_timeouts=sum(m.timeouts for m in task_metrics_list),
            total_retries=sum(m.retries for m in task_metrics_list),
        )
