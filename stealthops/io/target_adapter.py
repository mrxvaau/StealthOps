import time
import logging
from typing import Optional, Dict, Any
from stealthops.io.base import TargetAdapter, InputAdapter, OutputAdapter
from stealthops.adapters.linux import LinuxAdapter
from stealthops.llm.schemas import CommandResult

logger = logging.getLogger("stealthops.io.target")


class RemoteTargetAdapter(TargetAdapter):
    """
    PHYSICAL TARGET ADAPTER (M5):
    Composes USBHIDInputAdapter + PhysicalSerialOutputAdapter + LinuxAdapter.
    Executes real commands on target computer over physical USB HID keystrokes and receives CDC-ACM serial output.
    """

    def __init__(
        self,
        input_adapter: InputAdapter,
        output_adapter: OutputAdapter,
        target_serial_node: str = "/dev/ttyACM0",
    ):
        self.input = input_adapter
        self.output = output_adapter
        self.target_serial_node = target_serial_node
        self._connected = False
        self.metrics: Dict[str, Any] = {
            "hid_latencies": [],
            "acm_latencies": [],
            "total_latencies": [],
        }

    async def connect(self) -> bool:
        input_ok = await self.input.connect()
        output_ok = await self.output.connect()
        self._connected = input_ok and output_ok
        if self._connected:
            logger.info("RemoteTargetAdapter successfully connected to physical USB HID and Serial channels.")
        else:
            logger.error(f"RemoteTargetAdapter connection failed (HID: {input_ok}, Serial: {output_ok}).")
        return self._connected

    async def execute_command(
        self, command_id: str, command: str, shell: str = "bash", timeout_s: float = 30.0
    ) -> CommandResult:
        if not self._connected:
            raise RuntimeError("RemoteTargetAdapter is not connected to physical target hardware.")

        total_start = time.time()

        # 1. Wrap target command into redirection expression
        wrapped_cmd = LinuxAdapter.wrap_target_command(
            command_id=command_id,
            command=command,
            serial_node=self.target_serial_node,
        )

        logger.info(f"[{command_id}] Wrapped HID Command: '{wrapped_cmd}'")

        # 2. Transmit keystrokes via USB HID
        hid_start = time.time()
        try:
            await self.input.send_text(wrapped_cmd)
            await self.input.press_enter()
        except Exception as e:
            logger.error(f"[{command_id}] USB HID transmission error: {e}")
            return CommandResult(
                command_id=command_id,
                status="failed",
                shell=shell,
                command=command,
                stdout="",
                stderr=f"USB HID transmission failed: {e}",
                exit_code=1,
                duration_ms=int((time.time() - total_start) * 1000),
            )

        hid_duration_ms = int((time.time() - hid_start) * 1000)
        self.metrics["hid_latencies"].append(hid_duration_ms)

        # 3. Capture output stream via Physical Serial ACM channel
        acm_start = time.time()
        stdout, stderr, exit_code, truncated = await self.output.capture(command_id, timeout_s=timeout_s)
        acm_duration_ms = int((time.time() - acm_start) * 1000)
        total_duration_ms = int((time.time() - total_start) * 1000)

        self.metrics["acm_latencies"].append(acm_duration_ms)
        self.metrics["total_latencies"].append(total_duration_ms)

        status = "success" if exit_code == 0 else "failed"
        logger.info(
            f"[{command_id}] Target command finished (status={status}, exit_code={exit_code}, "
            f"HID={hid_duration_ms}ms, ACM={acm_duration_ms}ms, total={total_duration_ms}ms, truncated={truncated})"
        )

        return CommandResult(
            command_id=command_id,
            status=status,
            shell=shell,
            command=command,
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            duration_ms=total_duration_ms,
            output_truncated=truncated,
        )

    async def disconnect(self) -> bool:
        await self.input.disconnect()
        await self.output.disconnect()
        self._connected = False
        logger.info("RemoteTargetAdapter disconnected.")
        return True
