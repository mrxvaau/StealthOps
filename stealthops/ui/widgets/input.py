from textual.widget import Widget
from textual.widgets import Input
from textual.app import ComposeResult
from textual.message import Message


class InputBar(Widget):
    """User input bar widget for sending operational objectives to StealthOps Agent."""

    DEFAULT_CSS = """
    InputBar {
        dock: bottom;
        height: 3;
        background: $surface-darken-1;
        padding: 0 1;
    }
    Input {
        width: 1fr;
        border: tall $primary-background;
    }
    Input:focus {
        border: tall $accent;
    }
    """

    class Submitted(Message):
        """Message emitted when user submits a query."""
        def __init__(self, text: str):
            super().__init__()
            self.text = text

    def compose(self) -> ComposeResult:
        yield Input(
            placeholder="> Ask StealthOps anything... (Press Enter to launch objective)",
            id="user_prompt_input",
        )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if text:
            input_widget = self.query_one("#user_prompt_input", Input)
            input_widget.value = ""
            self.post_message(self.Submitted(text))
