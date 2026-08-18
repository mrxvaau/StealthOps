#!/usr/bin/env bash
# AI Operations Agent (aiops) — Composite USB Gadget Teardown Script (M8.2)

set -e

GADGET_DIR="/sys/kernel/config/usb_gadget/g1"

echo "=================================================="
echo "  StealthOps Composite USB Gadget Teardown            "
echo "=================================================="

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: Teardown requires root privileges. Run with 'su' or 'sudo'." >&2
    exit 1
fi

if [ ! -d "$GADGET_DIR" ]; then
    echo "NOTICE: USB Gadget '$GADGET_DIR' is not configured. Nothing to teardown."
    exit 0
fi

cd "$GADGET_DIR"

# 1. Unbind UDC
echo "" > UDC 2>/dev/null || true
echo "Unbound gadget from UDC."

# 2. Remove function symlinks from config
rm -f configs/c.1/hid.usb0 2>/dev/null || true
rm -f configs/c.1/acm.usb0 2>/dev/null || true

# 3. Remove string directories & config directories
rmdir configs/c.1/strings/0x409 2>/dev/null || true
rmdir configs/c.1 2>/dev/null || true

# 4. Remove function directories
rmdir functions/hid.usb0 2>/dev/null || true
rmdir functions/acm.usb0 2>/dev/null || true

# 5. Remove gadget strings & gadget directory
rmdir strings/0x409 2>/dev/null || true
cd /sys/kernel/config/usb_gadget
rmdir g1 2>/dev/null || true

echo "=================================================="
echo "  SUCCESS: USB Gadget successfully torn down.     "
echo "=================================================="
