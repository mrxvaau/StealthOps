from textual.widget import Widget
from textual.widgets import Static
from textual.app import ComposeResult
from stealthops.ui.state import UIState


class HeaderWidget(Widget):
    """Header widget displaying top-level status bar."""

    DEFAULT_CSS = """
    HeaderWidget {
        dock: top;
        height: 3;
        background: $surface;
        color: $text;
        border-bottom: heavy $accent;
        content-align: center middle;
        padding: 0 1;
    }
    .title {
        text-style: bold;
        color: $accent;
    }
    .status-online {
        color: $success;
        text-style: bold;
    }
    .status-offline {
        color: $error;
        text-style: bold;
    }
    .info-label {
        color: $text-muted;
    }
    """

    def __init__(self, state: UIState, **kwargs):
        super().__init__(**kwargs)
        self.ui_state = state

    def compose(self) -> ComposeResult:
        yield Static(self._build_header_text(), id="header_content")

    def _build_header_text(self) -> str:
        st_class = "status-online" if self.ui_state.status == "ONLINE" else "status-offline"
        st_icon = "● ONLINE" if self.ui_state.status == "ONLINE" else "○ OFFLINE"
        
        return (
            f"[bold cyan]StealthOps[/bold cyan]  │  "
            f"[{'green' if self.ui_state.status == 'ONLINE' else 'red'}]{st_icon}[/]  │  "
            f"[dim]LLM:[/dim] [bold yellow]{self.ui_state.provider}/{self.ui_state.model}[/bold yellow]  │  "
            f"[dim]Target:[/dim] [bold blue]{self.ui_state.target_os}[/bold blue]"
        )

    def update_header(self) -> None:
        static = self.query_one("#header_content", Static)
        static.update(self._build_header_text())
