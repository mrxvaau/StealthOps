from textual.widget import Widget
from textual.widgets import Static
from textual.app import ComposeResult
from stealthops.ui.state import UIState


class DeviceStatus(Widget):
    """Widget displaying hardware and communication channel readiness."""

    DEFAULT_CSS = """
    DeviceStatus {
        height: 5;
        background: $surface-darken-2;
        border-top: solid $primary-background;
        padding: 0 1;
    }
    """

    def __init__(self, state: UIState, **kwargs):
        super().__init__(**kwargs)
        self.ui_state = state

    def compose(self) -> ComposeResult:
        yield Static(self._build_device_text(), id="device_content")

    def _build_device_text(self) -> str:
        s = self.ui_state

        llm_ic = "[green]✓ CONFIGURED[/green]" if s.llm_status == "CONFIGURED" else "[red]✗ MISSING[/red]"
        hid_ic = "[green]✓ READY[/green]" if "READY" in s.usb_hid_status else "[red]✗ OFFLINE[/red]"
        acm_ic = "[green]✓ READY[/green]" if "READY" in s.usb_acm_status else "[red]✗ OFFLINE[/red]"
        tgt_ic = "[green]✓ CONNECTED[/green]" if "CONNECTED" in s.target_status else "[red]✗ DISCONNECTED[/red]"

        return (
            f"[bold cyan]HARDWARE & CHANNEL STATUS[/bold cyan]\n"
            f"LLM API: {llm_ic}   │   USB HID: {hid_ic}   │   USB ACM: {acm_ic}   │   Target: {tgt_ic}"
        )

    def update_status(self) -> None:
        static = self.query_one("#device_content", Static)
        static.update(self._build_device_text())
