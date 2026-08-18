from textual.widget import Widget
from textual.widgets import RichLog, Static
from textual.app import ComposeResult


class OutputViewer(Widget):
    """Dedicated scrollable target output log viewer."""

    DEFAULT_CSS = """
    OutputViewer {
        height: 1fr;
        background: $surface-darken-3;
        border: solid $accent;
        padding: 0 1;
    }
    RichLog {
        height: 1fr;
        scrollbar-size: 1 1;
    }
    """

    def compose(self) -> ComposeResult:
        yield Static("[bold cyan]📟 RAW TARGET ACM OUTPUT VIEWER[/bold cyan] (Scrollable)", id="output_header")
        yield RichLog(id="output_raw_log", highlight=True, markup=False, wrap=True)

    def set_output(self, command_id: str, command: str, stdout: str, stderr: str, exit_code: int) -> None:
        log = self.query_one("#output_raw_log", RichLog)
        log.clear()
        header = f"=== COMMAND: {command_id} [{command}] (Exit Code: {exit_code}) ===\n"
        log.write(header)
        max_ui_chars = 100_000

        if stdout:
            out_disp = stdout if len(stdout) <= max_ui_chars else stdout[:max_ui_chars] + f"\n... [STDOUT truncated at {max_ui_chars} chars for UI rendering]"
            log.write("--- STDOUT ---\n" + out_disp + "\n")
        if stderr:
            err_disp = stderr if len(stderr) <= max_ui_chars else stderr[:max_ui_chars] + f"\n... [STDERR truncated at {max_ui_chars} chars for UI rendering]"
            log.write("--- STDERR ---\n" + err_disp + "\n")
        if not stdout and not stderr:
            log.write("[No output returned]\n")

    def append_output(self, text: str) -> None:
        log = self.query_one("#output_raw_log", RichLog)
        log.write(text)
