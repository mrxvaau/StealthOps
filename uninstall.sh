#!/usr/bin/env bash
# AI Operations Agent (aiops) — Uninstallation Script (M8.2)

set -e

echo "=================================================="
echo "  AI Operations Agent (aiops) Uninstaller         "
echo "=================================================="

# 1. Teardown USB Gadget if active
if [ -f scripts/teardown_usb_gadget.sh ] && [ "$(id -u)" -eq 0 ]; then
    bash scripts/teardown_usb_gadget.sh || true
fi

# 2. Uninstall pip package
python3 -m pip uninstall -y aiops 2>/dev/null || true
echo "[OK] Uninstalled aiops package."

# 3. Inform user about data directory
echo "[NOTICE] User configuration (.env) and data directories (data/) were preserved."
echo "To completely erase configuration and database logs, manually run: rm -rf .env data/"

echo "=================================================="
echo "  UNINSTALL COMPLETE                             "
echo "=================================================="
