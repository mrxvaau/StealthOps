import asyncio
import time
from typing import Optional, Dict, Any
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Footer, Static

from stealthops.config import get_settings
from stealthops.events import AgentEvent, EventType, EventDispatcher
from stealthops.ui.state import UIState
from stealthops.ui.approval import TUIApprovalProvider
from stealthops.ui.widgets import (
    HeaderWidget,
    SessionSidebar,
    DeviceStatus,
    AgentActivity,
    InputBar,
    OutputViewer,
)
from stealthops.ui.modals import ApprovalModal, HelpModal
from stealthops.policy.approval import ApprovalRequest, ApprovalDecision
from stealthops.llm import get_llm_provider
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.io.target_adapter import RemoteTargetAdapter
from stealthops.io.hid import USBHIDInputAdapter, USBHIDCapabilityInspector
from stealthops.io.output import PhysicalSerialOutputAdapter, SerialCapabilityInspector
from stealthops.agent.loop import AgentLoop


class StealthOpsApp(App):
    """StealthOps Agentic Terminal User Interface (TUI)."""

    TITLE = "StealthOps Agentic TUI"
    CSS = """
    Screen {
        layout: vertical;
        background: $surface;
    }
    #main_body {
        height: 1fr;
        layout: horizontal;
    }
    #content_area {
        width: 1fr;
        height: 1fr;
        layout: vertical;
    }
    """

    BINDINGS = [
        ("ctrl+c", "stop_operation", "Stop"),
        ("ctrl+p", "toggle_pause", "Pause/Resume"),
        ("ctrl+l", "clear_log", "Clear Log"),
        ("ctrl+h", "show_help", "Help"),
        ("ctrl+q", "quit_app", "Quit"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.settings = get_settings()

        # Check hardware inspectors safely
        hid_insp = USBHIDCapabilityInspector.inspect()
        serial_insp = SerialCapabilityInspector.inspect()

        self.ui_state = UIState(
            session_id="STANDBY",
            status="ONLINE",
            mode=self.settings.agent_mode,
            approval_mode=self.settings.approval_mode,
            provider=self.settings.llm_provider,
            model=self.settings.llm_model,
            target_os="Linux / Mock",
            llm_status="CONFIGURED" if self.settings.llm_api_key else "MISSING",
            usb_hid_status=hid_insp["status"],
            usb_acm_status=serial_insp["status"],
            target_status="CONNECTED",
        )

        self.approval_provider = TUIApprovalProvider()
        self.approval_provider.set_handler(self._handle_approval_request)
        self._current_agent_task: Optional[asyncio.Task] = None
        self._active_loop: Optional[AgentLoop] = None
        self._is_paused = False

    def compose(self) -> ComposeResult:
        yield HeaderWidget(self.ui_state, id="header")
        yield Horizontal(
            SessionSidebar(self.ui_state, id="sidebar"),
            Vertical(
                AgentActivity(self.ui_state, id="activity"),
                OutputViewer(id="output_viewer"),
                id="content_area",
            ),
            id="main_body",
        )
        yield DeviceStatus(self.ui_state, id="device_status")
        yield InputBar(id="input_bar")
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(1.0, self._update_timer)

    def _update_timer(self) -> None:
        # Periodic UI updates for timer & sidebar
        try:
            sb = self.query_one("#sidebar", SessionSidebar)
            sb.update_sidebar()
            hd = self.query_one("#header", HeaderWidget)
            hd.update_header()
        except Exception:
            pass

    def on_input_bar_submitted(self, message: InputBar.Submitted) -> None:
        objective = message.text
        if self._current_agent_task and not self._current_agent_task.done():
            self.notify("Agent is currently executing a task. Press Ctrl+C to cancel first.", severity="warning")
            return

        self.ui_state.objective = objective
        self.ui_state.start_time = time.time()
        self.ui_state.status = "ONLINE"
        self.ui_state.command_count = 0
        self.ui_state.llm_call_count = 0

        # Launch agent loop in background asyncio task
        self._current_agent_task = asyncio.create_task(self._run_agent_loop(objective))

    async def _run_agent_loop(self, objective: str) -> None:
        llm = get_llm_provider(self.settings)

        # Default to LocalMockAdapter if physical USB nodes not ready
        if "READY" in self.ui_state.usb_hid_status and "READY" in self.ui_state.usb_acm_status:
            input_adapter = USBHIDInputAdapter()
            output_adapter = PhysicalSerialOutputAdapter()
            target = RemoteTargetAdapter(input_adapter=input_adapter, output_adapter=output_adapter)
            self.ui_state.target_os = "Physical USB Target"
        else:
            target = LocalMockAdapter()
            self.ui_state.target_os = "Local Mock Adapter"

        loop = AgentLoop(
            objective=objective,
            llm_provider=llm,
            target_adapter=target,
            settings=self.settings,
            mode=self.ui_state.mode,
            approval_mode=self.ui_state.approval_mode,
            approval_provider=self.approval_provider,
            event_callback=self._handle_agent_event,
        )
        self._active_loop = loop

        try:
            res = await loop.run()
            self.notify(f"Task completed: {res.get('status', 'DONE')}", severity="information")
        except asyncio.CancelledError:
            self.notify("Operation cancelled by user.", severity="warning")
        except Exception as ex:
            self.notify(f"Agent error: {ex}", severity="error")
        finally:
            await llm.close()
            self._active_loop = None

    def _handle_agent_event(self, event: AgentEvent) -> None:
        # Dispatch event updates to UI widgets on Textual main thread
        self.call_from_thread(self._process_event, event)

    def _process_event(self, event: AgentEvent) -> None:
        self.ui_state.events.append(event)

        # Update metrics
        if event.event_type == EventType.SESSION_STARTED:
            self.ui_state.session_id = event.data.get("session_id", "ACTIVE")

        elif event.event_type == EventType.LLM_THINKING:
            self.ui_state.llm_call_count += 1

        elif event.event_type == EventType.COMMAND_SENT:
            self.ui_state.command_count += 1

        elif event.event_type == EventType.TARGET_OUTPUT:
            cmd_id = event.data.get("command_id", "")
            stdout = event.data.get("stdout", "")
            stderr = event.data.get("stderr", "")
            exit_code = event.data.get("exit_code", 0)
            try:
                ov = self.query_one("#output_viewer", OutputViewer)
                ov.set_output(cmd_id, "Target Command", stdout, stderr, exit_code)
            except Exception:
                pass

        # Update activity log widget
        try:
            act = self.query_one("#activity", AgentActivity)
            act.add_event(event)
        except Exception:
            pass

        # Update sidebar & device widgets
        try:
            sb = self.query_one("#sidebar", SessionSidebar)
            sb.update_sidebar()
            ds = self.query_one("#device_status", DeviceStatus)
            ds.update_status()
        except Exception:
            pass

    def _handle_approval_request(self, request: ApprovalRequest, future: asyncio.Future) -> None:
        # Open ApprovalModal on main UI thread
        self.call_from_thread(self._show_approval_modal, request, future)

    def _show_approval_modal(self, request: ApprovalRequest, future: asyncio.Future) -> None:
        def _on_modal_dismiss(decision: Optional[ApprovalDecision]) -> None:
            if not future.done():
                future.set_result(decision or ApprovalDecision.DENY)

        modal = ApprovalModal(request)
        self.push_screen(modal, _on_modal_dismiss)

    # Keybinding actions
    def action_stop_operation(self) -> None:
        self.approval_provider.cancel_pending()
        if self._current_agent_task and not self._current_agent_task.done():
            self._current_agent_task.cancel()
            self.notify("Agent operation cancelled.", severity="warning")
        else:
            self.notify("No active agent operation to cancel.", severity="information")

    def action_toggle_pause(self) -> None:
        self._is_paused = not self._is_paused
        st = "PAUSED" if self._is_paused else "ONLINE"
        self.ui_state.status = st
        self.notify(f"Session status: {st}", severity="information")

    def action_clear_log(self) -> None:
        try:
            act = self.query_one("#activity", AgentActivity)
            act.clear_log()
        except Exception:
            pass

    def action_show_help(self) -> None:
        self.push_screen(HelpModal())

    def action_quit_app(self) -> None:
        self.approval_provider.cancel_pending()
        if self._current_agent_task and not self._current_agent_task.done():
            self._current_agent_task.cancel()
        self.exit()
