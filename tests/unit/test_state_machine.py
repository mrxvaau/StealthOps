from stealthops.agent.state import AgentState
from stealthops.agent.controller import AgentController


def test_agent_controller_initial_state():
    controller = AgentController()
    assert controller.state == AgentState.IDLE
    assert controller.is_active() is True


def test_state_transitions():
    controller = AgentController()
    controller.transition_to(AgentState.CONNECTING)
    assert controller.state == AgentState.CONNECTING

    controller.transition_to(AgentState.READY)
    assert controller.state == AgentState.READY


def test_stop_request():
    controller = AgentController()
    controller.request_stop()
    assert controller.stop_requested is True
    assert controller.state == AgentState.STOPPED
    assert controller.is_active() is False


def test_pause_resume():
    controller = AgentController()
    controller.request_pause()
    assert controller.pause_requested is True
    assert controller.state == AgentState.PAUSED
    assert controller.is_active() is False

    controller.resume()
    assert controller.pause_requested is False
    assert controller.state == AgentState.READY
    assert controller.is_active() is True
