#!/usr/bin/env bash
# AI Operations Agent (aiops) — Composite USB Gadget Setup Script (M8.2)
# Configures USB HID (Keyboard) + USB CDC-ACM (Serial Return Channel) via Linux ConfigFS.

set -e

GADGET_DIR="/sys/kernel/config/usb_gadget/g1"
CONFIGFS_DIR="/sys/kernel/config"

echo "=================================================="
echo "  StealthOps Composite USB Gadget Setup (ConfigFS)     "
echo "=================================================="

# 1. Check Root Privileges
if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: USB ConfigFS setup requires root privileges. Run with 'su' or 'sudo'." >&2
    exit 1
fi

# 2. Check ConfigFS Mount
if [ ! -d "$CONFIGFS_DIR" ]; then
    echo "Mounting ConfigFS..."
    mkdir -p "$CONFIGFS_DIR"
    mount -t configfs none "$CONFIGFS_DIR" || {
        echo "ERROR: Failed to mount ConfigFS. Ensure kernel supports CONFIG_USB_CONFIGFS." >&2
        exit 1
    }
fi

# 3. Check Idempotency (Already Created)
if [ -d "$GADGET_DIR" ]; then
    echo "NOTICE: USB Gadget directory '$GADGET_DIR' already exists."
    UDC_BOUND=$(cat "$GADGET_DIR/UDC" 2>/dev/null || true)
    if [ -n "$UDC_BOUND" ]; then
        echo "SUCCESS: USB Gadget is already bound to UDC '$UDC_BOUND'."
        exit 0
    fi
else
    mkdir -p "$GADGET_DIR"
fi

cd "$GADGET_DIR"

# 4. USB Vendor / Product IDs (Google / Android Gadget)
echo 0x18d1 > idVendor
echo 0x4e11 > idProduct
echo 0x0200 > bcdDevice
echo 0x0200 > bcdUSB

mkdir -p strings/0x409
echo "StealthOps Security Team" > strings/0x409/manufacturer
echo "StealthOps Composite Control Gadget" > strings/0x409/product
echo "StealthOps-HID-ACM-001" > strings/0x409/serialnumber

# 5. Create Configuration Block
mkdir -p configs/c.1/strings/0x409
echo "HID + ACM Composite Config" > configs/c.1/strings/0x409/configuration
echo 250 > configs/c.1/MaxPower

# 6. Create USB HID Function (Keyboard)
mkdir -p functions/hid.usb0
echo 1 > functions/hid.usb0/protocol
echo 1 > functions/hid.usb0/subclass
echo 8 > functions/hid.usb0/report_length

# Standard 8-byte USB HID Keyboard Report Descriptor
echo -ne '\x05\x01\x09\x06\xa1\x01\x05\x07\x19\xe0\x29\xe7\x15\x00\x25\x01\x75\x01\x95\x08\x81\x02\x95\x01\x75\x08\x81\x01\x95\x05\x75\x01\x05\x08\x19\x01\x29\x05\x91\x02\x95\x01\x75\x03\x91\x01\x95\x06\x75\x08\x15\x00\x25\x65\x05\x07\x19\x00\x29\x65\x81\x00\xc0' > functions/hid.usb0/report_desc

# 7. Create USB CDC-ACM Function (Serial Return Channel)
mkdir -p functions/acm.usb0

# 8. Link Functions to Configuration
ln -sf functions/hid.usb0 configs/c.1/ 2>/dev/null || true
ln -sf functions/acm.usb0 configs/c.1/ 2>/dev/null || true

# 9. Bind Gadget to UDC Controller
UDC_CONTROLLER=$(ls /sys/class/udc 2>/dev/null | head -n 1 || true)
if [ -z "$UDC_CONTROLLER" ]; then
    echo "ERROR: No available UDC controller found in /sys/class/udc." >&2
    exit 1
fi

echo "$UDC_CONTROLLER" > UDC
echo "Bound USB Gadget to UDC: $UDC_CONTROLLER"

# 10. Set Permissions for Device Nodes
sleep 1
if [ -c /dev/hidg0 ]; then
    chmod 666 /dev/hidg0
    echo "Permissions updated for /dev/hidg0"
fi

if [ -c /dev/ttyGS0 ]; then
    chmod 666 /dev/ttyGS0
    echo "Permissions updated for /dev/ttyGS0"
fi

echo "=================================================="
echo "  SUCCESS: Composite USB Gadget is READY!         "
echo "  HID Node:    /dev/hidg0                         "
echo "  Serial Node: /dev/ttyGS0                        "
echo "=================================================="
