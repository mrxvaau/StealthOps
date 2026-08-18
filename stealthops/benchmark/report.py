from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from stealthops.benchmark.storage import ExperimentStorage

console = Console()


class BenchmarkReporter:
    """Formats benchmark results and statistical reports for CLI visualization."""

    @staticmethod
    def render_summary_report(exp_data: Dict[str, Any]):
        """Render comprehensive benchmark evaluation summary."""
        exp_id = exp_data.get("experiment_id", "UNKNOWN")
        target_mode = exp_data.get("target_mode", "UNKNOWN")
        exec_type = exp_data.get("execution_type", "LLM_AGENT")
        model = exp_data.get("agent_model", "N/A")
        timestamp = exp_data.get("timestamp", "N/A")

        agg = exp_data.get("aggregated_metrics", {})

        title = f"Diagnostic Benchmark Evaluation Report ({exp_id})"
        console.print(f"\n[bold yellow]{title}[/bold yellow]")
        console.print(f"[bold]Timestamp:[/bold] {timestamp} | [bold]Mode:[/bold] {target_mode} | [bold]Type:[/bold] {exec_type} | [bold]Model:[/bold] {model}\n")

        # 1. High-Level Summary Scorecard Table
        summary_table = Table(title="Summary Metrics Scorecard", show_header=True)
        summary_table.add_column("Metric", style="cyan", no_wrap=True)
        summary_table.add_column("Value", style="bold green")

        summary_table.add_row("Total Benchmark Tasks", str(agg.get("total_tasks", 0)))
        summary_table.add_row("Successful Tasks", str(agg.get("successful_tasks", 0)))
        summary_table.add_row("Failed Tasks", str(agg.get("failed_tasks", 0)))

        rate = agg.get("success_rate_pct", 0.0)
        rate_style = "green" if rate == 100.0 else "yellow" if rate >= 80.0 else "red"
        summary_table.add_row("Overall Success Rate", f"[{rate_style}]{rate}%[/{rate_style}]")

        summary_table.add_row("Mean Task Duration", f"{agg.get('mean_duration_ms', 0)} ms")
        summary_table.add_row("Median Task Duration", f"{agg.get('median_duration_ms', 0)} ms")
        summary_table.add_row("Min / Max Task Duration", f"{agg.get('min_duration_ms', 0)} ms / {agg.get('max_duration_ms', 0)} ms")
        summary_table.add_row("Std Deviation Duration", f"{agg.get('std_dev_duration_ms', 0)} ms")

        summary_table.add_row("Average Commands / Task", str(agg.get("avg_commands_per_task", 0.0)))
        summary_table.add_row("Average LLM Calls / Task", str(agg.get("avg_llm_calls_per_task", 0.0)))

        summary_table.add_row("Average LLM Latency", f"{agg.get('avg_llm_latency_ms', 0.0)} ms")
        summary_table.add_row("Average HID Transmission", f"{agg.get('avg_hid_latency_ms', 0.0)} ms")
        summary_table.add_row("Average Target Execution", f"{agg.get('avg_target_execution_ms', 0.0)} ms")
        summary_table.add_row("Average ACM Return Latency", f"{agg.get('avg_acm_latency_ms', 0.0)} ms")

        summary_table.add_row("Policy Rejections", str(agg.get("total_policy_blocks", 0)))
        summary_table.add_row("Timeouts", str(agg.get("total_timeouts", 0)))
        summary_table.add_row("Retries", str(agg.get("total_retries", 0)))

        console.print(summary_table)

        # 2. Detailed Per-Task Breakdown Table
        records = exp_data.get("task_records", [])
        if records:
            task_table = Table(title="Per-Task Detailed Breakdown", show_header=True)
            task_table.add_column("Task ID", style="cyan")
            task_table.add_column("Run", style="dim")
            task_table.add_column("Status", style="bold")
            task_table.add_column("Duration", style="yellow")
            task_table.add_column("Cmds", style="white")
            task_table.add_column("LLM Calls", style="white")
            task_table.add_column("Failure Reason / Details", style="dim")

            for r in records:
                status_str = "[green]PASS[/green]" if r.get("success") else f"[red]FAIL ({r.get('failure_category')})[/red]"
                task_table.add_row(
                    r.get("task_id", ""),
                    str(r.get("run_index", 1)),
                    status_str,
                    f"{r.get('total_duration_ms', 0)} ms",
                    str(r.get("commands_executed", 0)),
                    str(r.get("llm_calls", 0)),
                    r.get("failure_reason", "")[:50],
                )

            console.print(task_table)

    @staticmethod
    def render_experiments_list(storage: Optional[ExperimentStorage] = None):
        """Render list of past benchmark experiment runs."""
        storage = storage or ExperimentStorage()
        exps = storage.list_experiments()

        table = Table(title="Completed Experiment Runs", show_header=True)
        table.add_column("Experiment ID", style="cyan")
        table.add_column("Mode", style="yellow")
        table.add_column("Timestamp", style="dim")
        table.add_column("Tasks", style="white")
        table.add_column("Success Rate", style="bold green")

        for e in exps:
            table.add_row(
                e.get("experiment_id", ""),
                e.get("mode", ""),
                e.get("timestamp", ""),
                str(e.get("total_tasks", 0)),
                f"{e.get('success_rate', 0.0)}%",
            )

        console.print(table)
