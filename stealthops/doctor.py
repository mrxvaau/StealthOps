import os
import sys
import platform
import shutil
import logging
from typing import Dict, Any, List
from stealthops.config import Settings, get_settings
from stealthops.io.hid import USBHIDCapabilityInspector
from stealthops.io.output import SerialCapabilityInspector

logger = logging.getLogger("stealthops.doctor")


class SystemDoctor:
    """Performs environment, root, hardware gadget, and configuration diagnostics for M8.2."""

    @classmethod
    def run_diagnostics(cls, settings: Optional[Settings] = None) -> Dict[str, Any]:
        settings = settings or get_settings()
        is_linux = platform.system() == "Linux"
        is_android = is_linux and (os.path.exists("/system/build.prop") or shutil.which("getprop") is not None)
        is_termux = is_android and ("com.termux" in os.environ.get("PREFIX", "") or os.path.exists("/data/data/com.termux"))

        # Check Root
        has_root = False
        if hasattr(os, "geteuid"):
            has_root = os.geteuid() == 0
        elif is_linux:
            has_root = shutil.which("su") is not None

        # Check Python Packages
        required_pkgs = ["httpx", "typer", "pydantic", "rich"]
        missing_pkgs = []
        for pkg in required_pkgs:
            try:
                __import__(pkg)
            except ImportError:
                missing_pkgs.append(pkg)

        # Inspect Gadgets
        hid_audit = USBHIDCapabilityInspector.inspect()
        serial_audit = SerialCapabilityInspector.inspect()

        configfs_exists = os.path.exists("/sys/kernel/config")
        udc_controllers = os.listdir("/sys/class/udc") if os.path.exists("/sys/class/udc") else []

        hid_node_ok = os.path.exists("/dev/hidg0")
        acm_node_ok = os.path.exists("/dev/ttyGS0") or os.path.exists("/dev/ttyACM0")

        key_configured = bool(settings.llm_api_key and len(settings.llm_api_key) > 5)

        # Build Status Sections
        platform_section = [
            ("Android Environment", "PASS" if is_android else "WARN (Non-Android Host)", "Device is running Android OS"),
            ("Termux Environment", "PASS" if is_termux else "WARN (Non-Termux Host)", "Terminal environment"),
            ("Python Version", "PASS", f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
            ("Root Privileges", "PASS" if has_root else "FAIL", "Root access for USB ConfigFS setup"),
        ]

        usb_section = [
            ("ConfigFS Support", "PASS" if configfs_exists else "FAIL", "/sys/kernel/config filesystem"),
            ("UDC Controller", "PASS" if udc_controllers else "FAIL", f"Controllers: {', '.join(udc_controllers) if udc_controllers else 'None'}"),
            ("HID Gadget (/dev/hidg0)", "PASS" if hid_node_ok else "FAIL", "Keystroke input node"),
            ("ACM Serial (/dev/ttyGS0)", "PASS" if acm_node_ok else "FAIL", "Serial return channel node"),
        ]

        config_section = [
            ("LLM Provider", "PASS", settings.llm_provider),
            ("LLM Model", "PASS", settings.llm_model),
            ("LLM API Key", "PASS" if key_configured else "FAIL", "CONFIGURED" if key_configured else "NOT CONFIGURED"),
            ("Approval Mode", "PASS", settings.approval_mode.upper()),
        ]

        remediations: List[str] = []

        if not has_root and is_android:
            remediations.append("FAIL: Root privileges missing. Run 'su' before executing gadget setup commands.")
        if not key_configured:
            remediations.append("FAIL: LLM_API_KEY is missing or empty. Copy .env.example to .env and set your API key.")
        if not hid_node_ok or not acm_node_ok:
            remediations.append("FAIL: USB Gadget nodes not found. Run 'stealthops usb setup' (requires root).")

        overall_ready = has_root and key_configured and hid_node_ok and acm_node_ok

        return {
            "platform": platform_section,
            "usb_gadget": usb_section,
            "config": config_section,
            "remediations": remediations,
            "overall_ready": overall_ready,
        }
