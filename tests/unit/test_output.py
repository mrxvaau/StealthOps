import pytest
from stealthops.io.output import SerialCapabilityInspector, PhysicalSerialOutputAdapter
from stealthops.adapters.linux import LinuxAdapter


def test_serial_capability_inspector():
    audit = SerialCapabilityInspector.inspect()
    assert "system" in audit
    assert "available_serial_nodes" in audit
    assert "status" in audit
    assert "reason" in audit


def test_linux_adapter_wrap_target_command():
    wrapped = LinuxAdapter.wrap_target_command("cmd-000001", "echo StealthOps_STDOUT_TEST", serial_node="/dev/ttyACM0")
    assert "cmd-000001" in wrapped
    assert "echo StealthOps_STDOUT_TEST" in wrapped
    assert "/dev/ttyACM0" in wrapped
    assert "2>&1" in wrapped
    assert "__STEALTHOPS_EOF_cmd-000001__:$?" in wrapped


def test_serial_output_delimiter_parsing_stdout():
    adapter = PhysicalSerialOutputAdapter()
    command_id = "cmd-000042"

    raw_stream = (
        "StealthOps_STDOUT_TEST\n"
        "__STEALTHOPS_EOF_cmd-000042__:0\n"
    )

    stdout, stderr, exit_code, truncated = adapter._parse_output(raw_stream, command_id)

    assert stdout == "StealthOps_STDOUT_TEST"
    assert stderr == ""
    assert exit_code == 0
    assert truncated is False


def test_serial_output_exit_codes():
    adapter = PhysicalSerialOutputAdapter()

    # Test Exit Code 7 (e.g. sh -c 'echo StealthOps_STDERR_TEST >&2; exit 7')
    raw_7 = "StealthOps_STDERR_TEST\n__STEALTHOPS_EOF_cmd-000007__:7\n"
    out7, err7, code7, trunc7 = adapter._parse_output(raw_7, "cmd-000007")
    assert out7 == "StealthOps_STDERR_TEST"
    assert code7 == 7

    # Test Exit Code 42
    raw_42 = "__STEALTHOPS_EOF_cmd-000042__:42\n"
    out42, err42, code42, trunc42 = adapter._parse_output(raw_42, "cmd-000042")
    assert code42 == 42


def test_serial_output_command_id_correlation():
    adapter = PhysicalSerialOutputAdapter()

    stream = (
        "Output for 001\n__STEALTHOPS_EOF_cmd-000001__:0\n"
        "Output for 002\n__STEALTHOPS_EOF_cmd-000002__:0\n"
    )

    out1, _, code1, _ = adapter._parse_output(stream, "cmd-000001")
    assert out1 == "Output for 001"
    assert code1 == 0

    out2, _, code2, _ = adapter._parse_output(stream, "cmd-000002")
    assert "Output for 002" in out2
    assert code2 == 0


def test_serial_output_large_buffer():
    adapter = PhysicalSerialOutputAdapter()
    command_id = "cmd-large-01"

    # Generate 20KB of output text
    lines = [f"Line {i:04d}: StealthOps payload data block sample test content" for i in range(500)]
    payload = "\n".join(lines)

    raw_stream = f"{payload}\n__STEALTHOPS_EOF_{command_id}__:0\n"

    stdout, stderr, exit_code, truncated = adapter._parse_output(raw_stream, command_id)

    assert len(stdout) > 20000
    assert "Line 0000:" in stdout
    assert "Line 0499:" in stdout
    assert exit_code == 0


def test_serial_output_robust_delimiter_matching():
    adapter = PhysicalSerialOutputAdapter()
    command_id = "cmd-target-99"

    # Stream containing false-positive text resembling a delimiter
    raw_stream = (
        "Printing text mentioning __STEALTHOPS_EOF_cmd-other-00__:1 in stdout\n"
        "Actual payload output line\n"
        "__STEALTHOPS_EOF_cmd-target-99__:0\n"
    )

    stdout, stderr, exit_code, truncated = adapter._parse_output(raw_stream, command_id)

    assert "__STEALTHOPS_EOF_cmd-other-00__:1" in stdout
    assert "Actual payload output line" in stdout
    assert exit_code == 0
