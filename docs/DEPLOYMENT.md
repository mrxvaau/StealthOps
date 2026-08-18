# AI Operations Agent (`aiops`) — Deployment Packaging & Termux Setup Guide (M8.2)

This document details the repeatable installation, configuration, USB ConfigFS gadget setup, diagnostics (`stealthops doctor`), and operational workflows for deploying `aiops` on rooted Android/Termux devices.

---

## 1. Architecture & Deployment Workflow

```text
Fresh Rooted Android Phone (Pixel 6a / Kernel 5.10.x)
        │
        ▼
Install Termux & Python 3.10+
        │
        ▼
Run Installer: ./install.sh
        │
        ▼
Configure .env File (LLM API Key & Approval Mode)
        │
        ▼
Run Diagnostics: stealthops doctor
        │
        ▼
Configure USB Gadget: stealthops usb setup (Requires root)
        │
        ▼
Verify Status: stealthops status
        │
        ▼
Ready for Operations: stealthops ask "Report system memory"
```

---

## 2. Target & Network Requirements

| Node | Operating System | Network Requirement | Role / Purpose |
| :--- | :--- | :--- | :--- |
| **Control Node** | Android / Termux | Internet Connection (HTTPS to LLM API) | Runs `aiops` agent loop, PolicyEngine, & USB host driver |
| **Target Node** | External Linux / PC | **NO NETWORK / AIR-GAPPED** | Receives USB HID keystrokes, executes commands, returns CDC-ACM serial output |

---

## 3. Quick Start Deployment Commands

```bash
# 1. Run Idempotent Installer
./install.sh

# 2. Configure credentials in .env
cp .env.example .env
nano .env  # Add your LLM_API_KEY

# 3. Run complete system diagnostics
stealthops doctor

# 4. Configure USB ConfigFS Composite Gadget (Requires Root)
su -c "stealthops usb setup"

# 5. Check active USB hardware status
stealthops usb status

# 6. Perform safe operational readiness check
stealthops start

# 7. Execute operational task with ALWAYS human approval (Default)
stealthops ask "Identify target OS and kernel version" --approval always
```

---

## 4. Environment & Hardware Diagnostics (`stealthops doctor`)

`stealthops doctor` performs a full diagnostic audit across platform, USB gadget, configuration, and Python dependencies:

- **Platform Checks**: Android OS, Termux environment, Python 3.10+, Root privileges.
- **USB Gadget Checks**: ConfigFS mount, UDC controller availability, `/dev/hidg0` (HID), `/dev/ttyGS0` (CDC-ACM), node permissions.
- **Configuration Checks**: LLM provider, LLM model, API key presence, Approval mode (`ALWAYS`).
- **Remediation Hints**: Provides actionable error resolution steps when any check fails.

---

## 5. Composite USB Gadget Setup & Teardown

```bash
# Set up composite HID (keyboard) + CDC-ACM (serial return channel)
su -c "./scripts/setup_usb_gadget.sh"

# Teardown gadget interfaces safely
su -c "./scripts/teardown_usb_gadget.sh"
```

---

## 6. Uninstallation & Cleanup

```bash
./uninstall.sh
```
*Note: `uninstall.sh` removes the `aiops` package while preserving user configuration (`.env`) and experiment logs (`data/`).*
