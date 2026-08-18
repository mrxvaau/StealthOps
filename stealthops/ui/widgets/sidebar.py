from textual.widget import Widget
from textual.widgets import Static
from textual.app import ComposeResult
from stealthops.ui.state import UIState


class SessionSidebar(Widget):
    """Sidebar widget displaying active session state and metrics."""

    DEFAULT_CSS = """
    SessionSidebar {
        width: 32;
        dock: left;
        background: $surface-darken-1;
        border-right: solid $primary-background;
        padding: 1 1;
    }
    .section-title {
        text-style: bold;
        color: $accent;
        border-bottom: solid $primary;
        margin-bottom: 1;
    }
    """

    def __init__(self, state: UIState, **kwargs):
        super().__init__(**kwargs)
        self.ui_state = state

    def compose(self) -> ComposeResult:
        yield Static(self._build_sidebar_text(), id="sidebar_content")

    def _build_sidebar_text(self) -> str:
        s = self.ui_state
        app_mode_color = "green" if s.approval_mode == "auto" else "yellow" if s.approval_mode == "risky" else "magenta"

        lines = [
            "[bold cyan]SESSION PARAMETERS[/bold cyan]",
            "─" * 28,
            f"[dim]Session ID:[/dim] [bold]{s.session_id[:12] if len(s.session_id) > 12 else s.session_id}[/bold]",
            f"[dim]Status:[/dim]     [{'green' if s.status == 'ONLINE' else 'yellow'}]{s.status}[/]",
            f"[dim]Provider:[/dim]   [yellow]{s.provider}[/yellow]",
            f"[dim]Model:[/dim]      [yellow]{s.model}[/yellow]",
            f"[dim]Agent Mode:[/dim] [cyan]{s.mode}[/cyan]",
            f"[dim]Approval:[/dim]   [{app_mode_color}]{s.approval_mode.upper()}[/]",
            f"[dim]Target:[/dim]     [blue]{s.target_os}[/blue]",
            "",
            "[bold cyan]METRICS & COUNTERS[/bold cyan]",
            "─" * 28,
            f"[dim]Commands Executed:[/dim] [bold green]{s.command_count}[/bold green]",
            f"[dim]LLM API Calls:[/dim]     [bold green]{s.llm_call_count}[/bold green]",
            f"[dim]Elapsed Time:[/dim]      [bold white]{s.format_elapsed()}[/bold white]",
        ]
        return "\n".join(lines)

    def update_sidebar(self) -> None:
        static = self.query_one("#sidebar_content", Static)
        static.update(self._build_sidebar_text())
