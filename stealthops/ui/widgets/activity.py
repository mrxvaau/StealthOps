import time
from typing import List
from textual.widget import Widget
from textual.widgets import RichLog
from textual.app import ComposeResult
from stealthops.events import AgentEvent, EventType
from stealthops.ui.state import UIState


class AgentActivity(Widget):
    """Scrollable live agent activity and event feed."""

    DEFAULT_CSS = """
    AgentActivity {
        height: 1fr;
        background: $surface;
        border: solid $primary-background;
        padding: 0 1;
    }
    RichLog {
        height: 1fr;
        scrollbar-size: 1 1;
    }
    """

    def __init__(self, state: UIState, **kwargs):
        super().__init__(**kwargs)
        self.ui_state = state

    def compose(self) -> ComposeResult:
        yield RichLog(id="activity_log", highlight=True, markup=True, wrap=True)

    def on_mount(self) -> None:
        log = self.query_one("#activity_log", RichLog)
        log.write("[bold cyan]● StealthOps TUI Initialized.[/bold cyan] Ready for operation.")
        log.write("[dim]Type your objective in the prompt below or use keyboard shortcuts (Ctrl+H for Help).[/dim]\n")

    def add_event(self, event: AgentEvent) -> None:
        log = self.query_one("#activity_log", RichLog)
        t_str = time.strftime("%H:%M:%S", time.localtime(event.timestamp))

        if event.event_type == EventType.USER_MESSAGE:
            log.write(f"[{t_str}] [bold magenta]▶ USER REQUEST:[/bold magenta] {event.message}")

        elif event.event_type == EventType.LLM_THINKING:
            log.write(f"[{t_str}] [dim yellow]🧠 AGENT THINKING:[/dim yellow] {event.message}")

        elif event.event_type == EventType.ACTION_PROPOSED:
            cmd = event.data.get("command", "")
            reason = event.data.get("reason", "")
            if cmd:
                log.write(f"[{t_str}] [bold cyan]⚡ ACTION PROPOSED:[/bold cyan] [yellow]{cmd}[/yellow]\n  [dim]Reason: {reason}[/dim]")
            else:
                log.write(f"[{t_str}] [bold cyan]⚡ ACTION PROPOSED:[/bold cyan] {event.message}")

        elif event.event_type == EventType.POLICY_EVALUATED:
            allowed = event.data.get("allowed", False)
            risk = event.data.get("risk", "UNKNOWN").upper()
            if allowed:
                log.write(f"[{t_str}] [bold green]🛡️ POLICY ALLOW:[/bold green] Risk level: [bold green]{risk}[/bold green]")
            else:
                reason = event.data.get("reason", "")
                log.write(f"[{t_str}] [bold red]🛡️ POLICY BLOCKED:[/bold red] {reason}\n  [bold yellow]ZERO BYTES SENT TO TARGET.[/bold yellow]")

        elif event.event_type == EventType.APPROVAL_REQUIRED:
            cmd = event.data.get("command", "")
            risk = event.data.get("risk", "UNKNOWN").upper()
            log.write(f"[{t_str}] [bold yellow]⚠️ APPROVAL REQUIRED:[/bold yellow] [{risk} RISK] Command: [bold]{cmd}[/bold]")

        elif event.event_type == EventType.APPROVAL_GRANTED:
            log.write(f"[{t_str}] [bold green]✓ APPROVAL GRANTED:[/bold green] Proceeding with execution.")

        elif event.event_type == EventType.APPROVAL_DENIED:
            log.write(f"[{t_str}] [bold red]✗ APPROVAL DENIED:[/bold red] Execution halted. Zero HID bytes sent.")

        elif event.event_type == EventType.COMMAND_TRANSMITTING:
            cmd = event.data.get("command", "")
            log.write(f"[{t_str}] [bold yellow]⌨️ TRANSMITTING HID KEYSTROKES:[/bold yellow] {cmd}")

        elif event.event_type == EventType.TARGET_OUTPUT:
            stdout = event.data.get("stdout", "")
            code = event.data.get("exit_code", 0)
            st_color = "green" if code == 0 else "red"
            out_preview = stdout.strip()
            if len(out_preview) > 300:
                out_preview = out_preview[:300] + "\n... [Output truncated, use Output Viewer for full log]"
            log.write(f"[{t_str}] [{st_color}]📟 TARGET ACM RETURN (exit {code}):[/{st_color}]\n[dim]{out_preview}[/dim]")

        elif event.event_type == EventType.SESSION_COMPLETED:
            log.write(f"[{t_str}] [bold green]🎉 TASK COMPLETED SUCCESS:[/bold green] {event.message}")

        elif event.event_type == EventType.SESSION_STOPPED:
            log.write(f"[{t_str}] [bold yellow]⏹️ SESSION STOPPED:[/bold yellow] {event.message}")

        elif event.event_type == EventType.LLM_ERROR:
            log.write(f"[{t_str}] [bold red]❌ LLM ERROR:[/bold red] {event.message}")

        elif event.event_type in (EventType.USB_CONNECTED, EventType.USB_DISCONNECTED):
            log.write(f"[{t_str}] [dim cyan]🔌 {event.message}[/dim cyan]")

        else:
            log.write(f"[{t_str}] [dim]{event.message}[/dim]")

    def clear_log(self) -> None:
        log = self.query_one("#activity_log", RichLog)
        log.clear()
        log.write("[bold cyan]● Activity Log Cleared.[/bold cyan]")
