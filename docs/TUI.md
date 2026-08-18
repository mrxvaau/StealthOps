# StealthOps Agentic TUI (Terminal UI)

The **StealthOps Agentic TUI** is the default interactive terminal interface for StealthOps, powered by Python + Textual. It provides a real-time operational dashboard for external AI agent session control, live keystroke/serial logging, hardware channel status monitoring, and human-in-the-loop approval management.

---

## Architectural Principles & Separation

StealthOps maintains a strict architectural boundary between Core logic and the TUI presentation layer:

```
StealthOps Core (No Textual Dependency)
  ├── AgentLoop / Controller / State Machine
  ├── PolicyEngine / Security Rules
  ├── LLM Provider Abstractions
  ├── TargetAdapters (HID / Serial)
  ├── Session Manager (SQLite)
  └── EventDispatcher (stealthops.events)
         │
         │ (Clean Events / Public Interfaces)
         ▼
┌───────────────────────────────┬────────────────────────────────┐
│ StealthOps TUI                │ Cognitree Integration          │
│ (stealthops.ui)               │ (Independent Framework)        │
│ Depends on Core + Textual     │ Depends on Core (No TUI)       │
└───────────────────────────────┴────────────────────────────────┘
```

- **Core Independence**: The core agent loop, policy engine, and target adapters do NOT import Textual or UI components. Core functionality continues to operate seamlessly if Textual is absent.
- **TUI Presentation Module**: All Textual screens, widgets, styling, and UI state management reside under `stealthops/ui/`.
- **Cognitree Ready**: Future Cognitree integration can import and embed `AgentLoop`, `PolicyEngine`, and `TargetAdapter` directly without bringing in terminal rendering dependencies.

---

## Terminal Layout & Widgets

The StealthOps TUI uses a dark, high-contrast, responsive layout:

```
┌─────────────────────────────────────────────────────────────────────────┐
│ StealthOps                  ● ONLINE           Target: Linux (USB PC)   │
├──────────────────┬──────────────────────────────────────────────────────┤
│ SESSION          │ LIVE AGENT ACTIVITY                                  │
│                  │ ▶ USER REQUEST: Diagnose target system              │
│ Session ID       │ 🧠 AGENT THINKING: Analyzing context...              │
│ SESS-8f3a1b      │ ⚡ ACTION PROPOSED: uname -a                          │
│                  │ 🛡️ POLICY ALLOW: Risk level LOW                       │
│ Provider/Model   │ ⌨️ TRANSMITTING HID KEYSTROKES: uname -a              │
│ openai / gpt-4o  │ 📟 TARGET ACM RETURN (exit 0):                        │
│                  │ Linux target-pc 5.15.0-88-generic #98-Ubuntu...      │
│ Mode             │                                                      │
│ READ_WRITE       │ RAW TARGET ACM OUTPUT VIEWER                         │
│                  │ === COMMAND: cmd-001001 [uname -a] (Exit Code: 0) === │
│ Approval         │ --- STDOUT ---                                       │
│ ALWAYS           │ Linux target-pc 5.15.0-88-generic #98-Ubuntu...      │
├──────────────────┴──────────────────────────────────────────────────────┤
│ HARDWARE STATUS                                                         │
│ LLM API: ✓ CONFIGURED │ USB HID: ✓ READY │ USB ACM: ✓ READY │ Target: ✓  │
├─────────────────────────────────────────────────────────────────────────┤
│ > Ask StealthOps anything... (Press Enter to launch objective)          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Components

1. **Header Widget (`HeaderWidget`)**: Shows application title, real-time connectivity state, active LLM provider/model, and target operating system.
2. **Session Sidebar (`SessionSidebar`)**: Displays active session ID, mode, approval mode, command counters, LLM API call metrics, and elapsed operational timer.
3. **Agent Activity (`AgentActivity`)**: Scrollable live event log stream with color-coded entries for user requests, LLM thinking, action proposals, policy evaluations, approval states, and command transmission steps.
4. **Output Viewer (`OutputViewer`)**: Dedicated scrollable view for inspecting full raw stdout/stderr output without truncating or clogging the main feed.
5. **Device Status (`DeviceStatus`)**: Real-time status indicators for LLM API connection, USB HID capability (`/dev/hidg0`), USB CDC-ACM serial return (`/dev/ttyGS0`), and Target connection.
6. **Input Bar (`InputBar`)**: Interactive text prompt for launching operational objectives.
7. **Approval Modal (`ApprovalModal`)**: Pop-up modal screen triggered whenever human approval is required.

---

## Human Approval Workflow & Security Boundary

The TUI integrates directly with StealthOps's existing `ApprovalGate` and `PolicyEngine`:

1. **Policy Evaluation**: The proposed command is validated by `PolicyValidator` *before* reaching the approval gate. If a command violates policy (e.g. prohibited destructive action or unauthorized subshell), it is **BLOCKED immediately**.
2. **No Policy Bypass**: A UI approval button can **NEVER** override a `BLOCKED` policy decision. Blocked commands never display an approval modal.
3. **Approval Modal Trigger**: When policy allows execution and the active approval mode (`ALWAYS` or `RISKY`) requires human consent, the TUI opens the `ApprovalModal`.
4. **Secret Redaction**: Command strings and reasons are automatically sanitized to mask sensitive keys before display.

### Approval Controls

| Control | Action | Keyboard Shortcut | Security Result |
| :--- | :--- | :--- | :--- |
| **Approve** | Grant execution permission | `Y` | Command transmitted over USB HID |
| **Deny** | Reject execution | `N` | Zero bytes transmitted. Return code `130` logged. |
| **Cancel** | Cancel approval request | `Esc` | Zero bytes transmitted. Session aborted. |

---

## Keyboard Shortcuts

| Shortcut | Description |
| :--- | :--- |
| `Ctrl+C` | Stop / cancel active agent operation |
| `Ctrl+P` | Toggle Pause / Resume session |
| `Ctrl+L` | Clear live activity feed |
| `Ctrl+H` | Display Help Modal |
| `Ctrl+Q` | Quit StealthOps TUI |

---

## Termux & Small Terminal Compatibility

The StealthOps TUI is optimized for mobile Termux and constrained terminals:

- **Minimum Size**: Responsive design handles standard 80×24 terminal displays.
- **Unicode Support**: Uses clean, standard Unicode symbols (`●`, `✓`, `✗`, `│`, `─`) compatible with Termux fonts.
- **No Heavy Native Graphics**: Standard terminal ANSI / Textual rendering only.
- **Non-blocking Execution**: Agent loop runs in an asynchronous background task, keeping UI scrolling and key inputs smooth and responsive.

---

## Installation Options (Core vs TUI)

StealthOps separates Core engine dependencies from TUI presentation dependencies:

```bash
# Core-only installation (No Textual dependency):
pip install stealthops

# Full installation with TUI support:
pip install "stealthops[tui]"
```

If `stealthops` is executed interactively without `textual` installed, it prints a clean recommendation message explaining how to install `stealthops[tui]` without throwing Python tracebacks.

---

## Launching the TUI

To launch the TUI interactively:

```bash
stealthops
```

To run standard CLI subcommands without launching the TUI:

```bash
stealthops ask "Diagnose system storage usage"
stealthops doctor
stealthops status
stealthops benchmark run-all
```
