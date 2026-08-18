# USB HID Architecture & Setup Guide (Milestone 3)

This document provides complete instructions for configuring a rooted Android phone (via Termux) or Linux host as a physical **USB HID Keyboard Gadget** capable of transmitting keystrokes to an external target computer over a USB cable.

---

## 1. Physical Architecture

```text
┌──────────────────────────────┐
│        ANDROID PHONE         │
│           (TERMUX)           │
│                              │
│   aiops CLI / Agent          │
│   USBHIDInputAdapter         │
│           │                  │
│   writes 8-byte reports      │
│           │                  │
│           ▼                  │
│       /dev/hidg0             │
└───────────┬──────────────────┘
            │
            │ USB OTG Cable (Data/Control)
            ▼
┌──────────────────────────────┐
│     REAL TARGET COMPUTER     │
│       (Linux PC / POSIX)     │
│                              │
│   Detected as USB Keyboard   │
│   Terminal receives keys     │
└──────────────────────────────┘
```

---

## 2. Requirements

- **Control Device**: Rooted Android phone (Android 8.0+) with Termux OR Linux PC with USB OTG/Gadget hardware controller.
- **Kernel Support**: Linux kernel compiled with `CONFIG_USB_CONFIGFS`, `CONFIG_USB_CONFIGFS_F_HID`, and `CONFIG_USB_LIBCOMPOSITE`.
- **Target Device**: Linux PC (or Windows PC) with available USB host port.
- **Data Cable**: USB-C or Micro-USB OTG data cable (charging-only cables will not work).

---

## 3. ConfigFS HID Gadget Configuration Script

Run the following script as `root` on the Android phone / Linux host to create the `/dev/hidg0` keyboard interface and bind it to the USB Device Controller (UDC):

```bash
#!/bin/bash
# Setup script for USB HID Keyboard Gadget (/dev/hidg0)

set -e

GADGET_DIR="/sys/kernel/config/usb_gadget/g1"

# 1. Create gadget directory
if [ ! -d "$GADGET_DIR" ]; then
    mkdir -p "$GADGET_DIR"
fi

cd "$GADGET_DIR"

# 2. Set Vendor and Product IDs (Linux Foundation Composite Gadget)
echo 0x1d6b > idVendor
echo 0x0104 > idProduct
echo 0x0200 > bcdUSB

# 3. Create English strings
mkdir -p strings/0x409
echo "fedcba9876543210" > strings/0x409/serialnumber
echo "aiops" > strings/0x409/manufacturer
echo "StealthOps Physical Keyboard" > strings/0x409/product

# 4. Create HID Keyboard function
mkdir -p functions/hid.usb0
echo 1 > functions/hid.usb0/protocol
echo 1 > functions/hid.usb0/subclass
echo 8 > functions/hid.usb0/report_length

# 5. Write 63-byte HID Keyboard Report Descriptor
echo -ne '\x05\x01\x09\x06\xa1\x01\x05\x07\x19\xe0\x29\xe7\x15\x00\x25\x01\x75\x01\x95\x08\x81\x02\x95\x01\x75\x08\x81\x03\x95\x05\x75\x01\x05\x08\x19\x01\x29\x05\x91\x02\x95\x01\x75\x03\x91\x03\x95\x06\x75\x08\x15\x00\x25\x65\x05\x07\x19\x00\x29\x65\x81\x00\xc0' > functions/hid.usb0/report_desc

# 6. Create configuration
mkdir -p configs/c.1
mkdir -p configs/c.1/strings/0x409
echo "HID Keyboard Config" > configs/c.1/strings/0x409/configuration
echo 250 > configs/c.1/MaxPower

# 7. Symlink function to config
if [ ! -L "configs/c.1/hid.usb0" ]; then
    ln -s functions/hid.usb0 configs/c.1/
fi

# 8. Bind to UDC controller
UDC_NAME=$(ls /sys/class/udc | head -n 1)
if [ -n "$UDC_NAME" ]; then
    echo "$UDC_NAME" > UDC
    echo "[OK] HID Keyboard Gadget configured and bound to UDC: $UDC_NAME"
    chmod 666 /dev/hidg0
else
    echo "[ERROR] No UDC controller found in /sys/class/udc!"
    exit 1
fi
```

---

## 4. Verification Procedures

### Audit USB Gadget Capability
Run the built-in `aiops` capability inspector:

```bash
python -m stealthops test-usb
```

Expected Output when ConfigFS is ready:
```text
                             USB Capability Audit (M3)                             
+---------------------------------------------------------------------------------+
| Property                | Value                                                 |
|-------------------------+-------------------------------------------------------|
| Host OS                 | Linux                                                 |
| Kernel Release          | 5.10.43-android12-9                                   |
| Android Environment     | True                                                  |
| Root Privileges         | YES                                                   |
| ConfigFS Gadget Support | True                                                  |
| UDC Controllers         | musb-hdrc.0.auto                                      |
| HID Device Nodes        | /dev/hidg0                                            |
| Overall M3 Status       | READY FOR M3                                          |
| Status Reason           | HID node /dev/hidg0 exists and is writable.           |
+---------------------------------------------------------------------------------+
```

### Physical Keystroke Test Command
Connect the Android phone via USB cable to an open terminal on the Linux PC. Execute:

```bash
python -m stealthops usb-test "echo StealthOps_TEST"
```

The external Linux PC terminal will receive keystrokes and execute:
```bash
echo StealthOps_TEST
StealthOps_TEST
```

---

## 5. Troubleshooting & Fallback Procedures

- **Permission Denied on `/dev/hidg0`**: Run `su` in Termux and `chmod 666 /dev/hidg0`.
- **Target Not Recognizing Keyboard**: Ensure UDC was bound (`echo "" > UDC` then re-echo the UDC name). Check `dmesg | tail` on the target Linux PC for `input: aiops StealthOps Physical Keyboard as /devices/...`.
- **Non-Android/Windows Host**: Operating on a non-Linux machine will show `UNSUPPORTED (NON-LINUX HOST)` in `test-usb`. Software unit tests and mock modes (`--mock`) remain 100% functional.
