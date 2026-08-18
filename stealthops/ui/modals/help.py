from textual.screen import ModalScreen
from textual.widgets import Static, Button
from textual.containers import Vertical
from textual.app import ComposeResult


class HelpModal(ModalScreen):
    """Modal screen displaying keyboard shortcuts and operating guide."""

    BINDINGS = [
        ("escape", "close", "Close Help"),
    ]

    DEFAULT_CSS = """
    HelpModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.7);
    }
    #help_dialog {
        width: 65;
        height: auto;
        background: $surface;
        border: thick $accent;
        padding: 1 2;
    }
    .help-title {
        text-style: bold;
        color: $accent;
        text-align: center;
        border-bottom: solid $primary;
        margin-bottom: 1;
    }
    """

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("📖 STEALTHOPS TUI KEYBINDINGS & GUIDE", classes="help-title"),
            Static(
                "[bold cyan]Global Keybindings:[/bold cyan]\n"
                "  • [bold yellow]Ctrl+C[/bold yellow] : Cancel active agent operation\n"
                "  • [bold yellow]Ctrl+P[/bold yellow] : Toggle Pause / Resume session\n"
                "  • [bold yellow]Ctrl+L[/bold yellow] : Clear live activity log\n"
                "  • [bold yellow]Ctrl+H[/bold yellow] : Toggle Help Screen\n"
                "  • [bold yellow]Ctrl+Q[/bold yellow] : Quit StealthOps TUI\n\n"
                "[bold cyan]Approval Modal Shortcuts:[/bold cyan]\n"
                "  • [bold green]Y[/bold green]      : Approve proposed command execution\n"
                "  • [bold red]N[/bold red]      : Deny command (Zero HID bytes transmitted)\n"
                "  • [bold white]Esc[/bold white]    : Cancel approval request\n\n"
                "[bold cyan]CLI Commands Available:[/bold cyan]\n"
                "  • stealthops ask \"<objective>\"\n"
                "  • stealthops doctor\n"
                "  • stealthops status\n"
                "  • stealthops benchmark run-all\n"
            ),
            Button("Close (Esc)", id="btn_close_help", variant="primary"),
            id="help_dialog",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.action_close()

    def action_close(self) -> None:
        self.dismiss()
