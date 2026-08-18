#!/usr/bin/env bash
# AI Operations Agent (aiops) — Idempotent Termux/Linux Installer (M8.2)

set -e

echo "=================================================="
echo "  AI Operations Agent (aiops) Installer           "
echo "=================================================="

# 1. Environment Verification
if command -v termux-info >/dev/null 2>&1;  then
    IS_TERMUX=1
    echo "[OK] Environment: Termux on Android"
else
    IS_TERMUX=0
    echo "[OK] Environment: Standard Linux"
fi

# 2. Check Python Installation
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 is not installed." >&2
    if [ "$IS_TERMUX" -eq 1 ]; then
        echo "Run: pkg install python" >&2
    fi
    exit 1
fi

PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "[OK] Found Python version: $PYTHON_VERSION"

# 3. Create Data Directories
mkdir -p data/logs data/sessions data/experiments

# 4. Preserve existing user .env configuration
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        echo "[OK] Created .env configuration from template."
    fi
else
    echo "[OK] Existing .env file preserved (credentials safe)."
fi

# 5. Install Dependencies & aiops CLI
echo "[INFO] Installing project dependencies..."
python3 -m pip install --upgrade pip >/dev/null 2>&1 || true
python3 -m pip install -e .

# 6. Verify Installation
if command -v aiops >/dev/null 2>&1; then
    echo "[OK] aiops CLI installed successfully!"
else
    echo "NOTICE: 'aiops' executable not found in system PATH. Use 'python3 -m stealthops' or add ~/.local/bin to PATH."
fi

echo "=================================================="
echo "  INSTALLATION COMPLETE!                          "
echo "  Next steps:                                     "
echo "  1. Configure API key in .env                    "
echo "  2. Run: stealthops doctor                            "
echo "  3. Run: stealthops usb status                        "
echo "=================================================="
