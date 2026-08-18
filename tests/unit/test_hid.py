import pytest
from stealthops.io.hid import HIDKeyMapper, USBHIDCapabilityInspector


def test_hid_key_mapper_lowercase():
    report = HIDKeyMapper.char_to_report('a')
    assert len(report) == 8
    assert report[0] == 0x00  # no modifier
    assert report[2] == 0x04  # 'a' keycode


def test_hid_key_mapper_uppercase():
    report = HIDKeyMapper.char_to_report('A')
    assert len(report) == 8
    assert report[0] == 0x02  # Shift modifier
    assert report[2] == 0x04  # 'a' keycode


def test_hid_key_mapper_symbols():
    report_space = HIDKeyMapper.char_to_report(' ')
    assert report_space[2] == 0x2C  # Space

    report_enter = HIDKeyMapper.char_to_report('\n')
    assert report_enter[2] == 0x28  # Enter

    report_excl = HIDKeyMapper.char_to_report('!')
    assert report_excl[0] == 0x02  # Shift
    assert report_excl[2] == 0x1E  # '1' keycode


def test_hid_capability_inspector_structure():
    audit = USBHIDCapabilityInspector.inspect()
    assert "system" in audit
    assert "is_android" in audit
    assert "has_root" in audit
    assert "status" in audit
    assert "reason" in audit
