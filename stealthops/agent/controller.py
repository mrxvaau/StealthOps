import logging
from stealthops.agent.state import AgentState

logger = logging.getLogger("stealthops.agent.controller")


class AgentController:
    """Controls agent state transitions and local execution flags (stop, pause)."""

    def __init__(self):
        self.state: AgentState = AgentState.IDLE
        self.stop_requested: bool = False
        self.pause_requested: bool = False
        self.dry_run: bool = False
        self.mock_mode: bool = False

    def transition_to(self, new_state: AgentState):
        logger.info(f"Agent state transition: {self.state.value} -> {new_state.value}")
        self.state = new_state

    def request_stop(self):
        logger.warning("Local emergency STOP requested.")
        self.stop_requested = True
        self.transition_to(AgentState.STOPPED)

    def request_pause(self):
        logger.info("Agent PAUSE requested.")
        self.pause_requested = True
        self.transition_to(AgentState.PAUSED)

    def resume(self):
        if self.state == AgentState.PAUSED:
            logger.info("Agent RESUME requested.")
            self.pause_requested = False
            self.transition_to(AgentState.READY)

    def is_active(self) -> bool:
        return self.state not in (
            AgentState.COMPLETED,
            AgentState.STOPPED,
            AgentState.BLOCKED,
            AgentState.FAILED,
            AgentState.PAUSED,
        )

    def is_terminal(self) -> bool:
        return self.state in (
            AgentState.COMPLETED,
            AgentState.STOPPED,
            AgentState.BLOCKED,
            AgentState.FAILED,
        )
