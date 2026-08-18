import os
import pytest
from pathlib import Path
from stealthops.doctor import SystemDoctor
from stealthops.config import Settings


def test_m82_doctor_diagnostics(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_API_KEY="sk-test-key-12345",
    )
    diag = SystemDoctor.run_diagnostics(settings)

    assert "platform" in diag
    assert "usb_gadget" in diag
    assert "config" in diag
    assert "remediations" in diag

    # Verify config section contains key check
    config_names = [item[0] for item in diag["config"]]
    assert "LLM API Key" in config_names


def test_m82_configfs_scripts_exist():
    setup_script = Path("scripts/setup_usb_gadget.sh")
    teardown_script = Path("scripts/teardown_usb_gadget.sh")
    install_script = Path("install.sh")
    uninstall_script = Path("uninstall.sh")
    env_example = Path(".env.example")

    assert setup_script.exists()
    assert teardown_script.exists()
    assert install_script.exists()
    assert uninstall_script.exists()
    assert env_example.exists()

    assert "functions/hid.usb0" in setup_script.read_text(encoding="utf-8")
    assert "functions/acm.usb0" in setup_script.read_text(encoding="utf-8")


def test_m82_doctor_remediation_messages(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_API_KEY="",  # Empty key should trigger remediation
    )
    diag = SystemDoctor.run_diagnostics(settings)

    assert diag["overall_ready"] is False
    assert any("LLM_API_KEY is missing" in r for r in diag["remediations"])
