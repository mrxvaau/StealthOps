import pytest
import asyncio
import time
from unittest.mock import MagicMock
from stealthops.events import EventType, AgentEvent, EventDispatcher
from stealthops.ui.state import UIState
from stealthops.ui.approval import TUIApprovalProvider
from stealthops.ui.app import StealthOpsApp
from stealthops.ui.widgets import AgentActivity, HeaderWidget, SessionSidebar, DeviceStatus
from stealthops.ui.modals import ApprovalModal, HelpModal
from stealthops.policy.approval import ApprovalRequest, ApprovalDecision


def test_tui_state_initialization():
    """Verify default UIState fields and elapsed timer calculations."""
    state = UIState(session_id="SESS-1234", objective="Diagnose target")
    assert state.session_id == "SESS-1234"
    assert state.objective == "Diagnose target"
    assert state.command_count == 0
    assert state.llm_call_count == 0

    state.start_time = time.time() - 65
    assert state.elapsed_seconds >= 65
    assert state.format_elapsed() == "01:05"


def test_core_independence_without_tui():
    """Verify StealthOps Core agent loop and events operate independently without UI imports."""
    import sys
    # Verify core modules can be imported
    from stealthops.agent.loop import AgentLoop
    from stealthops.events import EventType, AgentEvent, EventDispatcher

    dispatcher = EventDispatcher()
    received_events = []
    dispatcher.subscribe(lambda ev: received_events.append(ev))

    ev = AgentEvent(event_type=EventType.SESSION_STARTED, message="Core Test")
    dispatcher.dispatch(ev)

    assert len(received_events) == 1
    assert received_events[0].message == "Core Test"


@pytest.mark.asyncio
async def test_tui_approval_provider_approval():
    """Verify TUIApprovalProvider bridges approval requests to future resolution."""
    provider = TUIApprovalProvider()

    def mock_handler(req: ApprovalRequest, fut: asyncio.Future):
        fut.set_result(ApprovalDecision.APPROVE)

    provider.set_handler(mock_handler)

    req = ApprovalRequest(
        command_id="cmd-001",
        command="uname -a",
        risk="low",
        reason="System audit",
    )

    decision = await provider.request_approval(req, timeout_s=5.0)
    assert decision == ApprovalDecision.APPROVE


@pytest.mark.asyncio
async def test_tui_approval_provider_deny():
    """Verify TUIApprovalProvider handles denial decision."""
    provider = TUIApprovalProvider()

    def mock_handler(req: ApprovalRequest, fut: asyncio.Future):
        fut.set_result(ApprovalDecision.DENY)

    provider.set_handler(mock_handler)

    req = ApprovalRequest(
        command_id="cmd-002",
        command="rm -rf /",
        risk="high",
        reason="Destructive attempt",
    )

    decision = await provider.request_approval(req, timeout_s=5.0)
    assert decision == ApprovalDecision.DENY


def test_event_dispatcher_resilience():
    """Verify EventDispatcher handles listener errors gracefully without failing."""
    dispatcher = EventDispatcher()

    def broken_listener(ev):
        raise RuntimeError("Listener failure")

    valid_events = []
    def working_listener(ev):
        valid_events.append(ev)

    dispatcher.subscribe(broken_listener)
    dispatcher.subscribe(working_listener)

    ev = AgentEvent(event_type=EventType.USER_MESSAGE, message="Hello")
    dispatcher.dispatch(ev)

    assert len(valid_events) == 1
    assert valid_events[0].message == "Hello"


def test_tui_app_instantiation():
    """Verify StealthOpsApp instantiates cleanly."""
    app = StealthOpsApp()
    assert app.TITLE == "StealthOps Agentic TUI"
    assert app.ui_state is not None
    assert app.approval_provider is not None


@pytest.mark.asyncio
async def test_tui_app_run_test_mount():
    """Verify StealthOpsApp composes, parses CSS, and mounts cleanly in Textual test pilot."""
    app = StealthOpsApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause(0.1)
        assert app.is_mounted


def test_core_without_textual_subprocess():
    """Mandatory requirement 14: Prove Core modules import cleanly in an environment where Textual is unavailable."""
    import subprocess
    import sys

    code = (
        "import sys; "
        "sys.modules['textual'] = None; "
        "import stealthops.agent.loop; "
        "import stealthops.policy; "
        "import stealthops.llm; "
        "import stealthops.io; "
        "from stealthops.events import EventType, AgentEvent, EventDispatcher; "
        "print('CORE_IMPORT_SUCCESS')"
    )
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert res.returncode == 0
    assert "CORE_IMPORT_SUCCESS" in res.stdout


def test_cli_without_textual_subprocess():
    """Mandatory requirement 14: Prove CLI entrypoint loads cleanly when Textual is unimportable."""
    import subprocess
    import sys

    code = (
        "import sys; "
        "sys.modules['textual'] = None; "
        "from stealthops.cli import app; "
        "print('CLI_IMPORT_SUCCESS')"
    )
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert res.returncode == 0
    assert "CLI_IMPORT_SUCCESS" in res.stdout


@pytest.mark.asyncio
async def test_tui_approval_provider_cancellation():
    """Verify cancel_pending safely resolves pending approval request with CANCEL."""
    provider = TUIApprovalProvider()

    def mock_handler(req: ApprovalRequest, fut: asyncio.Future):
        # Do not complete immediately, simulate active modal
        pass

    provider.set_handler(mock_handler)

    req = ApprovalRequest(
        command_id="cmd-003",
        command="cat /etc/shadow",
        risk="high",
        reason="Sensitive read",
    )

    async def _request_task():
        return await provider.request_approval(req, timeout_s=5.0)

    task = asyncio.create_task(_request_task())
    await asyncio.sleep(0.01)

    provider.cancel_pending()
    decision = await task
    assert decision == ApprovalDecision.CANCEL


def test_structured_event_payloads():
    """Verify AgentEvent structure contains rich data payload for UI/Cognitree consumption."""
    ev = AgentEvent(
        event_type=EventType.ACTION_PROPOSED,
        message="Proposed command",
        data={
            "command_id": "cmd-101",
            "command": "df -h",
            "risk": "low",
            "reason": "Check disk space",
        },
    )
    d = ev.to_dict()
    assert d["event_type"] == "ACTION_PROPOSED"
    assert d["data"]["command_id"] == "cmd-101"
    assert d["data"]["command"] == "df -h"

