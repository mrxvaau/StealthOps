from rich.prompt import Confirm
from rich.console import Console

console = Console()


class ApprovalHandler:
    """Handles user approval prompts in CLI for medium/high risk commands."""

    @staticmethod
    def request_approval(command: str, risk: str, reason: str) -> bool:
        console.print(f"\n[bold yellow]APPROVAL REQUIRED[/bold yellow]")
        console.print(f"[bold]Command:[/bold] [cyan]{command}[/cyan]")
        console.print(f"[bold]Risk Level:[/bold] [magenta]{risk.upper()}[/magenta]")
        console.print(f"[bold]Reason:[/bold] {reason}")
        return Confirm.ask("Do you authorize executing this action on the target?", default=False)
