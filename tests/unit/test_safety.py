import time
from stealthops.config import Settings
from stealthops.safety.limits import SafetyLimits


def test_command_limit_check():
    settings = Settings(MAX_COMMANDS=3)
    limits = SafetyLimits(settings)

    limits.record_command(success=True)
    limits.record_command(success=True)
    assert limits.check().exceeded is False

    limits.record_command(success=True)
    assert limits.check().exceeded is True
    assert "Max command count" in limits.check().reason


def test_consecutive_failure_limit_check():
    settings = Settings(MAX_CONSECUTIVE_FAILURES=2)
    limits = SafetyLimits(settings)

    limits.record_command(success=False)
    assert limits.check().exceeded is False

    limits.record_command(success=False)
    assert limits.check().exceeded is True
    assert "Max consecutive failures" in limits.check().reason
