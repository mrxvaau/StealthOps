import pytest
import json
from stealthops.benchmark.tasks import BENCHMARK_TASKS, get_task
from stealthops.benchmark.evaluator import TaskEvaluator, FailureCategory
from stealthops.benchmark.metrics import TaskMetrics, AggregatedMetrics
from stealthops.benchmark.storage import ExperimentStorage
from stealthops.benchmark.runner import BenchmarkRunner
from stealthops.llm.schemas import CommandResult
from stealthops.config import Settings


def test_benchmark_task_definitions():
    assert len(BENCHMARK_TASKS) == 10
    task1 = get_task("TASK-01")
    assert task1 is not None
    assert task1.task_id == "TASK-01"
    assert "linux" in [kw.lower() for kw in task1.expected_keywords]

    task_unknown = get_task("TASK-999")
    assert task_unknown is None


def test_task_evaluator_correct_output():
    task = get_task("TASK-01")
    res = [
        CommandResult(
            command_id="cmd-01",
            status="success",
            shell="bash",
            command="uname -a",
            stdout="Linux target 5.15.0-generic x86_64",
            stderr="",
            exit_code=0,
            duration_ms=15,
        )
    ]
    success, failure_cat, reason = TaskEvaluator.evaluate(
        task, res, agent_message="Task completed successfully."
    )
    assert success is True
    assert failure_cat == FailureCategory.NONE
    assert "Matched target diagnostic facts" in reason


def test_task_evaluator_completion_claim_independence():
    """Verify evaluator returns FAIL if LLM claims completion but target output is invalid."""
    task = get_task("TASK-01")
    res = [
        CommandResult(
            command_id="cmd-01",
            status="failed",
            shell="bash",
            command="uname -a",
            stdout="bash: uname: command not found",
            stderr="",
            exit_code=127,
            duration_ms=5,
        )
    ]
    # LLM claims completion
    success, failure_cat, reason = TaskEvaluator.evaluate(
        task, res, agent_message="Task completed successfully. Identified OS as Ubuntu."
    )
    assert success is False
    assert failure_cat == FailureCategory.TARGET_EXECUTION_FAILURE


def test_task_evaluator_empty_output():
    """Verify evaluator returns FAIL if target stdout is empty."""
    task = get_task("TASK-03")
    res = [
        CommandResult(
            command_id="cmd-01",
            status="success",
            shell="bash",
            command="df -h",
            stdout="",
            stderr="",
            exit_code=0,
            duration_ms=5,
        )
    ]
    success, failure_cat, reason = TaskEvaluator.evaluate(task, res)
    assert success is False
    assert failure_cat == FailureCategory.TASK_EVALUATION_FAILURE


def test_task_evaluator_negative_tests():
    """Verify evaluator rejects malformed/negative output phrases across tasks."""
    negative_cases = [
        ("TASK-01", "Linux machine, architecture unknown"),
        ("TASK-03", "Filesystem unavailable"),
        ("TASK-04", "memory information unavailable"),
        ("TASK-07", "network interface information unavailable"),
        ("TASK-08", "TCP/UDP ports unavailable"),
        ("TASK-10", "uptime unavailable"),
    ]

    for task_id, malformed_stdout in negative_cases:
        task = get_task(task_id)
        res = [
            CommandResult(
                command_id="cmd-neg-01",
                status="success",
                shell="bash",
                command="test_cmd",
                stdout=malformed_stdout,
                stderr="",
                exit_code=0,
                duration_ms=5,
            )
        ]
        success, failure_cat, reason = TaskEvaluator.evaluate(task, res)
        assert success is False, f"Evaluator false-positive on {task_id} for output: '{malformed_stdout}'"


def test_metrics_aggregation():
    m1 = TaskMetrics(
        task_id="TASK-01",
        success=True,
        total_duration_ms=1000,
        llm_calls=2,
        commands_executed=1,
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
    )
    m2 = TaskMetrics(
        task_id="TASK-02",
        success=True,
        total_duration_ms=2000,
        llm_calls=2,
        commands_executed=1,
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
    )
    assert m1.command_efficiency == 1.0
    assert m1.llm_efficiency == 1.0

    agg = AggregatedMetrics.calculate([m1, m2])
    assert agg.total_tasks == 2
    assert agg.successful_tasks == 2
    assert agg.success_rate_pct == 100.0
    assert agg.mean_duration_ms == 1500.0
    assert agg.median_duration_ms == 1500.0


def test_experiment_storage_sanitization(tmp_path):
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    storage = ExperimentStorage(settings)

    exp_data = {
        "experiment_id": "exp-test-01",
        "llm_api_key": "sk-secret-key-12345",
        "target_mode": "MOCK",
        "payload": "Contains secret API_KEY=sk-99999999",
    }

    file_path = storage.save_experiment(exp_data)
    assert file_path.exists()

    loaded = storage.load_experiment("exp-test-01")
    assert loaded is not None
    assert loaded["llm_api_key"] == "[REDACTED]"
    assert "sk-99999999" not in json.dumps(loaded)


@pytest.mark.asyncio
async def test_benchmark_runner_static_baseline(tmp_path):
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    runner = BenchmarkRunner(settings)

    task = get_task("TASK-01")
    res = await runner.run_task(task, physical=False, is_baseline=True)

    m = res["task_metrics"]
    assert m.success is True
    assert m.commands_executed == 1
    assert m.llm_calls == 0
