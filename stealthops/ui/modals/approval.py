from textual.screen import ModalScreen
from textual.widgets import Static, Button
from textual.containers import Grid, Vertical, Horizontal
from textual.app import ComposeResult
from stealthops.policy.approval import ApprovalRequest, ApprovalDecision
from stealthops.policy.validator import PolicyValidator


class ApprovalModal(ModalScreen[ApprovalDecision]):
    """Modal screen for human-in-the-loop command approval requests."""

    BINDINGS = [
        ("y", "approve", "Approve Command"),
        ("n", "deny", "Deny Command"),
        ("escape", "cancel", "Cancel Approval"),
    ]

    DEFAULT_CSS = """
    ApprovalModal {
        align: center middle;
        background: rgba(0, 0, 0, 0.7);
    }
    #modal_dialog {
        width: 70;
        height: auto;
        background: $surface;
        border: thick $accent;
        padding: 1 2;
    }
    .modal-title {
        text-style: bold;
        color: $accent;
        text-align: center;
        border-bottom: solid $primary;
        margin-bottom: 1;
    }
    .cmd-box {
        background: $surface-darken-2;
        border: solid $accent;
        padding: 1;
        margin: 1 0;
    }
    .risk-high {
        color: $error;
        text-style: bold;
    }
    .risk-medium {
        color: $warning;
        text-style: bold;
    }
    .risk-low {
        color: $success;
        text-style: bold;
    }
    #buttons_container {
        height: 3;
        margin-top: 1;
        align: center middle;
    }
    Button {
        margin: 0 1;
    }
    """

    def __init__(self, request: ApprovalRequest, **kwargs):
        super().__init__(**kwargs)
        self.request = request

    def compose(self) -> ComposeResult:
        clean_cmd = PolicyValidator.redact_secrets(self.request.command)
        clean_reason = PolicyValidator.redact_secrets(self.request.reason)
        risk_upper = self.request.risk.upper()
        risk_class = f"risk-{self.request.risk.lower()}"

        yield Vertical(
            Static("⚠️ HUMAN APPROVAL REQUIRED", classes="modal-title"),
            Static(f"[dim]Command ID:[/dim] [bold]{self.request.command_id}[/bold]"),
            Static(f"[dim]Risk Level:[/dim] <span class='{risk_class}'>[{risk_upper} RISK]</span>"),
            Static(f"[dim]Reasoning:[/dim]  {clean_reason}"),
            Static(f"[dim]Target:[/dim]     {self.request.target}"),
            Static(f"[dim]Policy:[/dim]     [bold green]{self.request.policy_decision}[/bold green]"),
            Static(f"[bold yellow]{clean_cmd}[/bold yellow]", classes="cmd-box"),
            Horizontal(
                Button("Approve (Y)", id="btn_approve", variant="success"),
                Button("Deny (N)", id="btn_deny", variant="error"),
                Button("Cancel (Esc)", id="btn_cancel", variant="default"),
                id="buttons_container",
            ),
            id="modal_dialog",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_approve":
            self.action_approve()
        elif event.button.id == "btn_deny":
            self.action_deny()
        elif event.button.id == "btn_cancel":
            self.action_cancel()

    def action_approve(self) -> None:
        self.dismiss(ApprovalDecision.APPROVE)

    def action_deny(self) -> None:
        self.dismiss(ApprovalDecision.DENY)

    def action_cancel(self) -> None:
        self.dismiss(ApprovalDecision.CANCEL)
