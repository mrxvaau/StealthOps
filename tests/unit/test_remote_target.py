import pytest
from stealthops.io.target_adapter import RemoteTargetAdapter
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.io.hid import USBHIDInputAdapter
from stealthops.io.output import PhysicalSerialOutputAdapter
from stealthops.adapters.linux import LinuxAdapter


def test_remote_target_adapter_init():
    input_ad = USBHIDInputAdapter(device_node="/dev/hidg0")
    output_ad = PhysicalSerialOutputAdapter(device_node="/dev/ttyGS0")
    remote = RemoteTargetAdapter(input_ad, output_ad, target_serial_node="/dev/ttyACM0")

    assert remote.input == input_ad
    assert remote.output == output_ad
    assert remote.target_serial_node == "/dev/ttyACM0"
    assert remote._connected is False


def test_linux_adapter_wrapping():
    cmd_id = "cmd-123456"
    cmd = "uname -a"
    wrapped = LinuxAdapter.wrap_target_command(cmd_id, cmd, serial_node="/dev/ttyACM0")

    assert "( uname -a ) > /dev/ttyACM0 2>&1" in wrapped
    assert "__STEALTHOPS_EOF_cmd-123456__:$?" in wrapped
