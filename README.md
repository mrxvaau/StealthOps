# StealthOps

> StealthOps — An Externalized AI Operations Agent for heterogeneous computer environments through physical I/O.

[![Automated Tests](https://img.shields.io/badge/pytest-79%20passed-brightgreen.svg)](tests/)
[![Milestone Baseline](https://img.shields.io/badge/Milestone-v0.1.0-blue.svg)](docs/DEPLOYMENT.md)
[![Security Pipeline](https://img.shields.io/badge/Security-2--Tier%20Approval%20Gate-orange.svg)](docs/APPROVAL.md)

An autonomous physical system management agent running on an external control device (rooted Android phone with Termux or Linux host) that controls an un-agentized target computer over physical USB HID (keyboard input) and USB CDC-ACM (serial return output) using structured LLM reasoning.

---

## 1. Overview & Problem Statement

Modern AI system administration agents typically require installing local runtime agents, SSH daemons, or background services directly on the target machine. This model fails when:
- The target machine is locked down, un-booted, air-gapped, or missing network interfaces.
- SSH or remote administration services are disabled or compromised.
- Operating system runtime dependencies cannot be modified on the target.

`StealthOps` addresses this by externalizing the AI agent onto a physical control device (e.g., an Android phone connected via USB OTG). The control device presents itself to the target as a standard USB Keyboard (HID) and Serial Device (CDC-ACM), enabling non-invasive, out-of-band diagnostic inspection and system administration.

---

## 2. Architecture & Execution Pipeline

```text
                           [ User Operational Objective ]
                                         │
                                         ▼
                             [ StealthOps Agent Controller ]
                                         │
                                         ▼
                            [ LLM Inference Provider ]
                                (Structured JSON Action)
                                         │
                                         ▼
            ┌─────────────────────────────────────────────────────────┐
            │ BOUNDARY 1: PolicyEngine (Hard Security Boundary)       │
            │ Shell-aware AST & subshell token inspection             │
            └────────────────────────────┬────────────────────────────┘
                                         │
                                 ┌───────┴───────┐
                                 ▼               ▼
                           BLOCKED (126)   ALLOWED (LOW/MED)
                                 │               │
                                 ▼               ▼
                        [ Zero HID Bytes ] ┌──────────────────────────────────────────────┐
                                           │ BOUNDARY 2: Human Approval Gate              │
                                           │ Interactive prompt (ALWAYS / RISKY / AUTO)   │
                                           └──────────────────────┬───────────────────────┘
                                                                  │
                                                      ┌───────────┴───────────┐
                                                      ▼                       ▼
                                                DENIED/TIMEOUT            APPROVED
                                                      │                       │
                                                      ▼                       ▼
                                             [ Zero HID Bytes ]     [ USB HID Adapter ]
                                                                             │
                                                                             ▼
                                                                     [ Target PC (HID) ]
                                                                             │
                                                                             ▼
                                                                     [ Target Execution ]
                                                                             │
                                                                             ▼
                                                                     [ Target PC (Serial) ]
                                                                             │
                                                                             ▼
                                                                     [ USB ACM Serial ]
                                                                             │
                                                                             ▼
                                                                    [ Stream Buffer / EOF ]
                                                                             │
                                                                             ▼
                                                                   [ Next Agent Iteration ]
```

### Core Architecture Components
- **LLM Provider**: Generates structured action proposals (`execute_command`, `request_user_input`, `complete`, `abort`).
- **Agent Loop**: Manages turn-by-turn state, history truncation, limit guardrails, and telemetry.
- **PolicyEngine**: Local hard security boundary enforcing read-only rules, subshell quote inspection, and command blacklists.
- **Human Approval Gate**: Interactive human control boundary prompting authorization per-turn (`ALWAYS`, `RISKY`, `AUTO`).
- **USB Transport Adapters**: Transmits physical USB HID keystrokes and reads binary serial output chunks up to 10 MB with EOF sentinel parsing (`__STEALTHOPS_EOF_<command_id>__:<exit_code>`).

---

## 3. Milestone Status Baseline

| Milestone | Capability Module | Verification Status | Notes |
| :--- | :--- | :---: | :--- |
| **M0** | CLI / Configuration | **COMPLETE** | Pydantic settings, Typer CLI, `.env` management |
| **M1** | Live LLM / API Integration | **COMPLETE** | Structured JSON schema parsing & latency tracking |
| **M2** | Agent + Mock Loop | **COMPLETE** | Closed-loop iteration against `LocalMockAdapter` |
| **M3** | Physical USB HID Input | **COMPLETE** | ConfigFS `/dev/hidg0` keyboard report descriptor |
| **M4** | Physical USB ACM Serial Return | **COMPLETE** | `/dev/ttyGS0` stream reader with EOF sentinel matching |
| **M5** | Real Physical AI Closed Loop | **COMPLETE** | Live LLM agent driving external Linux target over USB |
| **M6** | Benchmark & Evaluation | **COMPLETE** | 10 diagnostic tasks, regex evaluator, baseline comparison |
| **M7** | Robustness & Security | **PASS (PHYSICAL PENDING)** | Subshell quote inspection, 10MB streaming, 50-cmd endurance |
| **M8.1**| Human Approval Gate | **COMPLETE** | 2-tier security pipeline, ALWAYS/RISKY/AUTO modes |
| **M8.2**| Deployment Packaging | **COMPLETE** | `install.sh`, `stealthops doctor`, ConfigFS setup scripts |
| **SDK** | Multi-Provider LLM SDK | **COMPLETE** | OpenAI, Anthropic, Qwen, and OpenAI-Compatible endpoints |

*Automated Test Regression Suite*: **79 passed / 0 failed (3.06s)**  
*Physical Hardware Status*: Note that automated pytest runs use mocked hardware interfaces when physical Android/USB hardware is unavailable.

---

## 4. Installation & Deployment Workflow

### Target Environment
- **Control Device**: Rooted Android phone (e.g., Pixel 6a / Android 12 / Kernel 5.10.x) with Termux, or Linux host.
- **Target Node**: External physical PC (Linux). **NO INTERNET REQUIRED ON TARGET**.

### Quick Start Installation

```bash
# 1. Clone repository
git clone https://github.com/mrxvaau/StealthOps.git
cd StealthOps

# 2. Run Idempotent Installer
chmod +x install.sh
./install.sh

# 3. Configure credentials in .env
cp .env.example .env
nano .env  # Set your LLM_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY

# 4. Install optional TUI interface dependencies (Optional)
pip install -e ".[tui]"

# 5. Launch Interactive Agentic TUI (Default)
stealthops

# 6. Configure Composite USB Gadget (Requires Root on Android)
su -c "stealthops usb setup"

# 7. Verify System Readiness
stealthops doctor

# 8. Launch Operational CLI Agent Session (Scripting / Automation)
stealthops ask "Identify target OS, kernel version, and disk space usage" --approval always
```

*Backward Compatibility Note*: The legacy `aiops` command is maintained as a deprecated compatibility alias pointing to `stealthops`.

---

## 5. CLI Usage Examples

```bash
# Display system environment & masked credentials status
stealthops status

# View active environment configuration settings
stealthops config

# Run complete hardware and software diagnostics
stealthops doctor

# Inspect active USB ConfigFS gadget status
stealthops usb status

# Execute agent loop with local mock adapter (Development / Testing)
stealthops ask "Report memory and filesystem utilization" --mock

# Test direct LLM API connectivity across active provider
stealthops test-llm
```

---

## 6. Project Structure

```text
StealthOps/
├── stealthops/
│   ├── agent/          # Agent loop, state machine, and controller
│   ├── benchmark/      # 10-task diagnostic benchmark suite & evaluator
│   ├── io/             # USB HID, ACM Serial, & Target adapters
│   ├── llm/            # Multi-provider LLM SDK clients & schemas
│   ├── policy/         # Shell-aware PolicyEngine & Human Approval Gate
│   ├── safety/         # Execution guardrails & limit enforcement
│   ├── doctor.py       # SystemDoctor diagnostic engine
│   ├── config.py       # Pydantic environment configuration loader
│   └── cli.py          # Typer CLI subcommand interface
├── scripts/
│   ├── setup_usb_gadget.sh     # Linux ConfigFS HID + ACM setup
│   └── teardown_usb_gadget.sh  # ConfigFS unbind and teardown
├── tests/
│   ├── unit/           # Unit test suite (M0 - M8.2)
│   └── integration/    # Closed-loop integration tests
├── docs/
│   ├── DEPLOYMENT.md   # Complete deployment & Termux guide
│   ├── APPROVAL.md     # Human Approval Gate security model
│   ├── LLM_PROVIDERS.md # Multi-Provider LLM SDK layer documentation
│   ├── ROBUSTNESS.md   # Robustness, recovery, and security matrix
│   ├── BENCHMARK.md    # Benchmark task definitions & metrics
│   └── ANDROID.md      # Android kernel & USB ConfigFS reference
├── install.sh          # Idempotent installer script
├── uninstall.sh        # Uninstallation script
└── .env.example        # Configuration template file
```

---

## 7. Security & Secret Protection Guidelines

> [!IMPORTANT]
> **Credential Safety Rule**: NEVER commit `.env` files, API keys, passwords, or raw secrets to source control.
> - All user-facing commands (`stealthops status`, `stealthops config`, `stealthops doctor`, `stealthops test-llm`) display API Key status strictly as `CONFIGURED` or `NOT CONFIGURED` without printing key fragments.
> - Secrets embedded in command strings are automatically masked (`[REDACTED]`) before terminal rendering or logging.

---

## 8. Research Direction & Positioning

This repository explores externalized AI agents that operate heterogeneous computer environments through an independent physical I/O interface without requiring the target environment to host the AI agent or run local agent software.

---

## 9. Limitations & Known Constraints

- **Hardware Dependency**: Physical USB HID and ACM execution require a host device supporting Linux USB ConfigFS (`CONFIG_USB_CONFIGFS_F_HID` and `CONFIG_USB_CONFIGFS_ACM`).
- **LLM API Requirement**: The agent requires network access on the control phone to reach an external LLM API. The target computer remains completely air-gapped.
- **Physical Verification**: Physical hardware tests require an attached Pixel 6a and target PC; automated pytest runs mock these interfaces when hardware is detached.

---

## 10. License

License: To be determined before public release.
