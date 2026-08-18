import os
import sys
import time
import re
import platform
import logging
from typing import Tuple, Dict, Any, Optional
from stealthops.io.base import OutputAdapter

logger = logging.getLogger("stealthops.io.output")

# Bounded Memory Cap: 10 MB maximum serial output buffer to prevent OOM
MAX_BUFFER_BYTES = 10 * 1024 * 1024


class SerialCapabilityInspector:
    """Inspects Android/Linux host for physical serial return channel nodes."""

    @staticmethod
    def inspect() -> Dict[str, Any]:
        system_info = {
            "os": platform.system(),
            "release": platform.release(),
        }

        is_linux = platform.system() == "Linux"

        candidate_nodes = [
            "/dev/ttyGS0",   # Android ConfigFS CDC-ACM gadget serial node
            "/dev/ttyACM0",  # Standard Linux USB CDC-ACM serial node
            "/dev/ttyUSB0",  # FTDI / Prolific USB-to-Serial adapter node
        ]

        available_nodes = [node for node in candidate_nodes if os.path.exists(node)]

        if available_nodes and os.access(available_nodes[0], os.R_OK):
            status = "READY FOR M4"
            reason = f"Physical return channel node {available_nodes[0]} exists and is readable."
        elif available_nodes:
            status = "NOT CONFIGURED (PERMISSION DENIED)"
            reason = f"Serial node {available_nodes[0]} exists but requires read access."
        elif is_linux:
            status = "NOT CONFIGURED (NO ACTIVE SERIAL GADGET)"
            reason = "No /dev/ttyGS0 or /dev/ttyACM0 serial return node found. Run ConfigFS script to enable acm.usb0."
        else:
            status = "UNSUPPORTED (NON-LINUX HOST)"
            reason = f"Host OS is '{platform.system()}'. Physical return channel requires Linux / Android serial device node."

        return {
            "system": system_info,
            "available_serial_nodes": available_nodes,
            "serial_ready": len(available_nodes) > 0,
            "status": status,
            "reason": reason,
        }


class PhysicalSerialOutputAdapter(OutputAdapter):
    """
    Physical Serial Return Channel Output Adapter (M4/M7).
    Reads real target stdout/stderr (combined output via 2>&1) and exit codes over serial node (/dev/ttyGS0 or /dev/ttyACM0).
    Enforces a 10 MB maximum buffer limit to prevent unbounded memory consumption.
    Continues reading stream past 10MB to find the EOF sentinel without false timeouts.
    """

    def __init__(
        self,
        device_node: str = "/dev/ttyGS0",
        baudrate: int = 115200,
        max_buffer_bytes: int = MAX_BUFFER_BYTES,
    ):
        self.device_node = device_node
        self.baudrate = baudrate
        self.max_buffer_bytes = max_buffer_bytes
        self.handle: Optional[Any] = None
        self.connected = False

    async def connect(self) -> bool:
        if not os.path.exists(self.device_node):
            logger.error(f"Serial output node '{self.device_node}' does not exist.")
            self.connected = False
            return False

        try:
            # Open serial node in unbuffered binary read mode
            self.handle = open(self.device_node, "rb", buffering=0)
            self.connected = True
            logger.info(f"Connected to physical serial output node: {self.device_node}")
            return True
        except Exception as e:
            logger.error(f"Failed to open serial output node {self.device_node}: {e}")
            self.connected = False
            return False

    async def capture(self, command_id: str, timeout_s: float = 30.0) -> Tuple[str, str, int, bool]:
        """
        Reads byte stream until EOF delimiter pattern is matched:
        Pattern: __STEALTHOPS_EOF_<command_id>__:<exit_code>
        Stores up to max_buffer_bytes, then continues consuming stream to detect EOF sentinel without timeout.
        Returns: (stdout, stderr, exit_code, output_truncated)
        """
        if not self.connected or not self.handle:
            raise RuntimeError(f"Serial output adapter is not connected to {self.device_node}.")

        logger.info(f"[{command_id}] Listening for target output stream on {self.device_node} (timeout={timeout_s}s)...")

        eof_regex = re.compile(rf"__STEALTHOPS_EOF_{re.escape(command_id)}__:(\d+)")
        stored_bytes = bytearray()
        tail_bytes = bytearray()
        start_time = time.time()
        truncated = False

        while (time.time() - start_time) < timeout_s:
            try:
                chunk = self.handle.read(4096)
                if chunk:
                    # Store up to max_buffer_bytes limit
                    if len(stored_bytes) < self.max_buffer_bytes:
                        needed = self.max_buffer_bytes - len(stored_bytes)
                        stored_bytes.extend(chunk[:needed])
                        if len(chunk) > needed:
                            truncated = True

                    # Tail buffer for EOF pattern matching (keep last 2048 bytes)
                    tail_bytes.extend(chunk)
                    if len(tail_bytes) > 2048:
                        tail_bytes = tail_bytes[-2048:]

                    tail_text = tail_bytes.decode("utf-8", errors="replace")

                    match = eof_regex.search(tail_text)
                    if match:
                        exit_code = int(match.group(1))
                        full_stored_text = stored_bytes.decode("utf-8", errors="replace")

                        # Parse stdout before EOF token if EOF token happened within stored_bytes
                        eof_token = f"__STEALTHOPS_EOF_{command_id}__"
                        if eof_token in full_stored_text:
                            combined_output = full_stored_text.split(eof_token)[0].strip()
                        else:
                            combined_output = full_stored_text.strip()
                            truncated = True

                        if truncated:
                            combined_output += "\n[TRUNCATED OVERSIZED OUTPUT EXCEEDING 10MB LIMIT]"

                        return (combined_output, "", exit_code, truncated)

            except Exception as e:
                logger.warning(f"Error reading from serial node {self.device_node}: {e}")

            time.sleep(0.05)

        # Timeout handling
        raw_text = stored_bytes.decode("utf-8", errors="replace")
        if truncated:
            raw_text += "\n[TRUNCATED OVERSIZED OUTPUT EXCEEDING 10MB LIMIT]"
        logger.warning(f"[{command_id}] Output acquisition timed out after {timeout_s}s.")
        return (raw_text, f"Timeout after {timeout_s}s waiting for __STEALTHOPS_EOF_{command_id}__", 124, truncated)

    def _parse_output(self, text: str, command_id: str, match: Optional[re.Match] = None) -> Tuple[str, str, int, bool]:
        """
        Helper method to parse string stream for command_id EOF delimiter.
        Returns: (stdout, stderr, exit_code, output_truncated)
        """
        eof_token = f"__STEALTHOPS_EOF_{command_id}__"
        truncated = False

        if match:
            start_idx = match.start()
            combined_output = text[:start_idx].strip()
            exit_code = int(match.group(1))
            return (combined_output, "", exit_code, truncated)

        parts = text.split(eof_token)
        combined_output = parts[0].strip()

        exit_code = 0
        if len(parts) > 1:
            remainder = parts[1].strip()
            m = re.search(r"^:(\d+)", remainder)
            if m:
                exit_code = int(m.group(1))

        return (combined_output, "", exit_code, truncated)

    async def read_ping_response(self, timeout_s: float = 5.0) -> str:
        """Reads raw stream for bidirectional STEALTHOPS_PING -> STEALTHOPS_PONG test."""
        if not self.connected or not self.handle:
            raise RuntimeError(f"Serial output adapter not connected to {self.device_node}.")

        start_t = time.time()
        accumulated = bytearray()
        while (time.time() - start_t) < timeout_s:
            chunk = self.handle.read(1024)
            if chunk:
                accumulated.extend(chunk)
                if b"STEALTHOPS_PONG" in accumulated or b"StealthOps_PONG" in accumulated:
                    return accumulated.decode("utf-8", errors="replace").strip()
            time.sleep(0.05)

        return accumulated.decode("utf-8", errors="replace").strip()

    async def disconnect(self) -> bool:
        if self.handle:
            try:
                self.handle.close()
            except Exception as e:
                logger.warning(f"Error closing serial output handle: {e}")
            self.handle = None

        self.connected = False
        logger.info(f"Disconnected from physical serial output node: {self.device_node}")
        return True
