import os
import sys
import time
import platform
import logging
from typing import Dict, Any, List, Optional, Tuple
from stealthops.io.base import InputAdapter

logger = logging.getLogger("stealthops.io.hid")

# Standard HID Keyboard Report Descriptor (63 bytes) for standard 101-key Keyboard
HID_KEYBOARD_REPORT_DESCRIPTOR = bytes([
    0x05, 0x01,  # USAGE_PAGE (Generic Desktop)
    0x09, 0x06,  # USAGE (Keyboard)
    0xA1, 0x01,  # COLLECTION (Application)
    0x05, 0x07,  #   USAGE_PAGE (Keyboard)
    0x19, 0xE0,  #   USAGE_MINIMUM (Keyboard LeftControl)
    0x29, 0xE7,  #   USAGE_MAXIMUM (Keyboard Right GUI)
    0x15, 0x00,  #   LOGICAL_MINIMUM (0)
    0x25, 0x01,  #   LOGICAL_MAXIMUM (1)
    0x75, 0x01,  #   REPORT_SIZE (1)
    0x95, 0x08,  #   REPORT_COUNT (8)
    0x81, 0x02,  #   INPUT (Data,Var,Abs)
    0x95, 0x01,  #   REPORT_COUNT (1)
    0x75, 0x08,  #   REPORT_SIZE (8)
    0x81, 0x03,  #   INPUT (Cnst,Var,Abs)
    0x95, 0x05,  #   REPORT_COUNT (5)
    0x75, 0x01,  #   REPORT_SIZE (1)
    0x05, 0x08,  #   USAGE_PAGE (LEDs)
    0x19, 0x01,  #   USAGE_MINIMUM (Num Lock)
    0x29, 0x05,  #   USAGE_MAXIMUM (Kana)
    0x91, 0x02,  #   OUTPUT (Data,Var,Abs)
    0x95, 0x01,  #   REPORT_COUNT (1)
    0x75, 0x03,  #   REPORT_SIZE (3)
    0x91, 0x03,  #   OUTPUT (Cnst,Var,Abs)
    0x95, 0x06,  #   REPORT_COUNT (6)
    0x75, 0x08,  #   REPORT_SIZE (8)
    0x15, 0x00,  #   LOGICAL_MINIMUM (0)
    0x25, 0x65,  #   LOGICAL_MAXIMUM (101)
    0x05, 0x07,  #   USAGE_PAGE (Keyboard)
    0x19, 0x00,  #   USAGE_MINIMUM (Reserved)
    0x29, 0x65,  #   USAGE_MAXIMUM (Keyboard Application)
    0x81, 0x00,  #   INPUT (Data,Ary,Abs)
    0xC0,        # END_COLLECTION
])


class HIDKeyMapper:
    """Maps ASCII characters to USB HID Keyboard 8-byte reports."""

    # Modifier bits
    MOD_LCTRL  = 0x01
    MOD_LSHIFT = 0x02
    MOD_LALT   = 0x04
    MOD_LMETA  = 0x08

    # Keycode lookup: char -> (modifier_mask, hid_keycode)
    KEY_MAP: Dict[str, Tuple[int, int]] = {
        # Lowercase letters
        'a': (0x00, 0x04), 'b': (0x00, 0x05), 'c': (0x00, 0x06), 'd': (0x00, 0x07),
        'e': (0x00, 0x08), 'f': (0x00, 0x09), 'g': (0x00, 0x0A), 'h': (0x00, 0x0B),
        'i': (0x00, 0x0C), 'j': (0x00, 0x0D), 'k': (0x00, 0x0E), 'l': (0x00, 0x0F),
        'm': (0x00, 0x10), 'n': (0x00, 0x11), 'o': (0x00, 0x12), 'p': (0x00, 0x13),
        'q': (0x00, 0x14), 'r': (0x00, 0x15), 's': (0x00, 0x16), 't': (0x00, 0x17),
        'u': (0x00, 0x18), 'v': (0x00, 0x19), 'w': (0x00, 0x1A), 'x': (0x00, 0x1B),
        'y': (0x00, 0x1C), 'z': (0x00, 0x1D),

        # Uppercase letters (with Shift modifier 0x02)
        'A': (MOD_LSHIFT, 0x04), 'B': (MOD_LSHIFT, 0x05), 'C': (MOD_LSHIFT, 0x06),
        'D': (MOD_LSHIFT, 0x07), 'E': (MOD_LSHIFT, 0x08), 'F': (MOD_LSHIFT, 0x09),
        'G': (MOD_LSHIFT, 0x0A), 'H': (MOD_LSHIFT, 0x0B), 'I': (MOD_LSHIFT, 0x0C),
        'J': (MOD_LSHIFT, 0x0D), 'K': (MOD_LSHIFT, 0x0E), 'L': (MOD_LSHIFT, 0x0F),
        'M': (MOD_LSHIFT, 0x10), 'N': (MOD_LSHIFT, 0x11), 'O': (MOD_LSHIFT, 0x12),
        'P': (MOD_LSHIFT, 0x13), 'Q': (MOD_LSHIFT, 0x14), 'R': (MOD_LSHIFT, 0x15),
        'S': (MOD_LSHIFT, 0x16), 'T': (MOD_LSHIFT, 0x17), 'U': (MOD_LSHIFT, 0x18),
        'V': (MOD_LSHIFT, 0x19), 'W': (MOD_LSHIFT, 0x1A), 'X': (MOD_LSHIFT, 0x1B),
        'Y': (MOD_LSHIFT, 0x1C), 'Z': (MOD_LSHIFT, 0x1D),

        # Numbers
        '1': (0x00, 0x1E), '2': (0x00, 0x1F), '3': (0x00, 0x20), '4': (0x00, 0x21),
        '5': (0x00, 0x22), '6': (0x00, 0x23), '7': (0x00, 0x24), '8': (0x00, 0x25),
        '9': (0x00, 0x26), '0': (0x00, 0x27),

        # Symbols (unshifted)
        ' ':  (0x00, 0x2C), '-':  (0x00, 0x2D), '=':  (0x00, 0x2E),
        '[':  (0x00, 0x2F), ']':  (0x00, 0x30), '\\': (0x00, 0x31),
        ';':  (0x00, 0x33), "'":  (0x00, 0x34), '`':  (0x00, 0x35),
        ',':  (0x00, 0x36), '.':  (0x00, 0x37), '/':  (0x00, 0x38),

        # Symbols (shifted)
        '!': (MOD_LSHIFT, 0x1E), '@': (MOD_LSHIFT, 0x1F), '#': (MOD_LSHIFT, 0x20),
        '$': (MOD_LSHIFT, 0x21), '%': (MOD_LSHIFT, 0x22), '^': (MOD_LSHIFT, 0x23),
        '&': (MOD_LSHIFT, 0x24), '*': (MOD_LSHIFT, 0x25), '(': (MOD_LSHIFT, 0x26),
        ')': (MOD_LSHIFT, 0x27), '_': (MOD_LSHIFT, 0x2D), '+': (MOD_LSHIFT, 0x2E),
        '{': (MOD_LSHIFT, 0x2F), '}': (MOD_LSHIFT, 0x30), '|': (MOD_LSHIFT, 0x31),
        ':': (MOD_LSHIFT, 0x33), '"': (MOD_LSHIFT, 0x34), '~': (MOD_LSHIFT, 0x35),
        '<': (MOD_LSHIFT, 0x36), '>': (MOD_LSHIFT, 0x37), '?': (MOD_LSHIFT, 0x38),

        # Controls
        '\n': (0x00, 0x28),  # Enter
        '\t': (0x00, 0x2B),  # Tab
        '\b': (0x00, 0x2A),  # Backspace
    }

    @classmethod
    def char_to_report(cls, char: str) -> bytes:
        """Convert single ASCII character into 8-byte HID keyboard report."""
        if char not in cls.KEY_MAP:
            logger.warning(f"Unmapped character '{char}' (ord {ord(char)}) -> skipping")
            return bytes(8)

        mod, keycode = cls.KEY_MAP[char]
        report = bytearray(8)
        report[0] = mod
        report[2] = keycode
        return bytes(report)

    @classmethod
    def release_report(cls) -> bytes:
        """Return zeroed 8-byte HID report representing all keys released."""
        return bytes(8)

    @classmethod
    def enter_report(cls) -> bytes:
        """Return HID report for Enter key (0x28)."""
        report = bytearray(8)
        report[2] = 0x28
        return bytes(report)


class USBHIDCapabilityInspector:
    """Inspects Android/Linux host system for USB HID gadget capabilities."""

    @staticmethod
    def inspect() -> Dict[str, Any]:
        system_info = {
            "os": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
        }

        is_linux = platform.system() == "Linux"
        is_android = is_linux and (
            "android" in platform.release().lower() or os.path.exists("/system/bin/app_process")
        )

        has_root = False
        if is_linux:
            has_root = (os.geteuid() == 0) if hasattr(os, "geteuid") else False
        elif platform.system() == "Windows":
            has_root = False

        configfs_exists = os.path.exists("/sys/kernel/config/usb_gadget")
        android_usb_exists = os.path.exists("/sys/class/android_usb")

        # Check for UDC (USB Device Controller)
        udc_controllers = []
        if os.path.exists("/sys/class/udc"):
            try:
                udc_controllers = os.listdir("/sys/class/udc")
            except Exception:
                pass

        # Check for /dev/hidg* device nodes
        available_hid_nodes = []
        for i in range(10):
            node = f"/dev/hidg{i}"
            if os.path.exists(node):
                available_hid_nodes.append(node)

        # Determine overall M3 readiness status
        if available_hid_nodes and os.access(available_hid_nodes[0], os.W_OK):
            status = "READY FOR M3"
            reason = f"HID node {available_hid_nodes[0]} exists and is writable."
        elif available_hid_nodes:
            status = "NOT CONFIGURED (PERMISSION DENIED)"
            reason = f"HID node {available_hid_nodes[0]} exists but requires root/write access."
        elif configfs_exists and udc_controllers:
            status = "SUPPORTED (CONFIGFS AVAILABLE)"
            reason = f"ConfigFS gadget support found with UDC controller(s): {', '.join(udc_controllers)}. Run setup script to bind /dev/hidg0."
        elif is_linux:
            status = "UNSUPPORTED (NO USB GADGET KERNEL MODULE)"
            reason = "Kernel does not expose ConfigFS usb_gadget or /sys/class/udc."
        else:
            status = "UNSUPPORTED (NON-LINUX HOST)"
            reason = f"Current host OS is '{platform.system()}'. USB HID gadget mode requires rooted Android or Linux kernel with USB Device Controller."

        return {
            "system": system_info,
            "is_android": is_android,
            "has_root": has_root,
            "configfs_support": configfs_exists,
            "android_usb_support": android_usb_exists,
            "udc_controllers": udc_controllers,
            "available_hid_nodes": available_hid_nodes,
            "hid_ready": len(available_hid_nodes) > 0,
            "status": status,
            "reason": reason,
        }


class USBHIDInputAdapter(InputAdapter):
    """
    Physical USB HID Keyboard Input Adapter.
    Transmits keyboard reports directly to target computer via /dev/hidg0.
    """

    def __init__(self, device_node: str = "/dev/hidg0", key_delay_s: float = 0.015):
        self.device_node = device_node
        self.key_delay_s = key_delay_s
        self.handle: Optional[Any] = None
        self.connected = False

    async def connect(self) -> bool:
        if not os.path.exists(self.device_node):
            logger.error(f"USB HID device node '{self.device_node}' does not exist.")
            self.connected = False
            return False

        try:
            # Open device node in binary write unbuffered mode
            self.handle = open(self.device_node, "wb", buffering=0)
            self.connected = True
            logger.info(f"Connected to physical USB HID node: {self.device_node}")
            return True
        except Exception as e:
            logger.error(f"Failed to open USB HID node {self.device_node}: {e}")
            self.connected = False
            return False

    async def send_text(self, text: str) -> bool:
        if not self.connected or not self.handle:
            raise RuntimeError(f"USB HID adapter is not connected to {self.device_node}.")

        logger.info(f"Sending physical HID keystrokes ({len(text)} chars)...")

        for char in text:
            press_report = HIDKeyMapper.char_to_report(char)
            release_report = HIDKeyMapper.release_report()

            # Write key press report
            self.handle.write(press_report)
            time.sleep(self.key_delay_s)

            # Write key release report
            self.handle.write(release_report)
            time.sleep(self.key_delay_s)

        return True

    async def press_enter(self) -> bool:
        if not self.connected or not self.handle:
            raise RuntimeError(f"USB HID adapter is not connected to {self.device_node}.")

        press_report = HIDKeyMapper.enter_report()
        release_report = HIDKeyMapper.release_report()

        self.handle.write(press_report)
        time.sleep(self.key_delay_s)
        self.handle.write(release_report)
        time.sleep(self.key_delay_s)

        return True

    async def disconnect(self) -> bool:
        if self.handle:
            try:
                self.handle.write(HIDKeyMapper.release_report())
                self.handle.close()
            except Exception as e:
                logger.warning(f"Error closing USB HID handle: {e}")
            self.handle = None

        self.connected = False
        logger.info(f"Disconnected from physical USB HID node: {self.device_node}")
        return True
