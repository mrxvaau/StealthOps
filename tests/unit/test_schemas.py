import pytest
from pydantic import ValidationError
from stealthops.llm.schemas import ActionType, StructuredAction, CommandResult, LLMContext


def test_structured_action_execute_command():
    data = {
        "action": "execute_command",
        "shell": "bash",
        "command": "df -h",
        "reason": "Check disk space",
        "risk": "low",
        "expected_observation": "Filesystem utilization list",
        "completion_condition": "Output received",
    }
    action = StructuredAction.model_validate(data)
    assert action.action == ActionType.EXECUTE_COMMAND
    assert action.command == "df -h"
    assert action.reason == "Check disk space"


def test_structured_action_complete():
    data = {
        "action": "complete",
        "reason": "Task objective satisfied.",
        "user_message": "Disk usage is 90% on /dev/sda1.",
    }
    action = StructuredAction.model_validate(data)
    assert action.action == ActionType.COMPLETE
    assert action.user_message == "Disk usage is 90% on /dev/sda1."


def test_invalid_action_type():
    data = {
        "action": "invalid_action_name",
        "reason": "Test",
    }
    with pytest.raises(ValidationError):
        StructuredAction.model_validate(data)


def test_command_result_schema():
    res = CommandResult(
        command_id="cmd-000001",
        status="success",
        shell="bash",
        command="whoami",
        stdout="sysadmin",
        stderr="",
        exit_code=0,
        duration_ms=12,
    )
    assert res.command_id == "cmd-000001"
    assert res.stdout == "sysadmin"
