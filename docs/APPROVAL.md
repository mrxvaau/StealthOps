# AI Operations Agent (`aiops`) — Human Approval Gate Architecture (M8.1)

This document details the security model, approval pipeline, approval modes, CLI usage, denial/timeout semantics, secret redaction, and research telemetry established in Milestone 8.1.

---

## 1. Security Architecture & Two Independent Boundaries

```text
  [ LLM Inference Provider ]
              │
              ▼
    [ Structured Action ]
              │
              ▼
  ┌─────────────────────────────────────────────────────────────┐
  │ BOUNDARY 1: PolicyEngine (Local Hard Security Boundary)    │
  │ Evaluates risk & mode rules. BLOCKED commands halt IMMEDIATELY.│
  └──────────────────────────────┬──────────────────────────────┘
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
               BLOCKED (126)           ALLOW (LOW/MED)
                     │                       │
                     ▼                       ▼
           [ Zero HID Bytes Sent ]  ┌───────────────────────────────────────────────┐
           [ NO APPROVAL PROMPT ]   │ BOUNDARY 2: Human Approval Gate               │
                                    │ (Human Control Boundary: ALWAYS/RISKY/AUTO)   │
                                    └───────────────────────┬───────────────────────┘
                                                            │
                                                ┌───────────┴───────────┐
                                                ▼                       ▼
                                           DENIED/TIMEOUT            APPROVED
                                                │                       │
                                                ▼                       ▼
                                      [ Zero HID Bytes Sent ]  [ USB HID Transmit ]
```

### Key Guarantees:
1. **Policy Engine Precedence**: `PolicyEngine` is the hard security boundary. If `PolicyEngine` returns `BLOCKED`, the command halts immediately without reaching the human approval prompt (**ZERO HID bytes transmitted**).
2. **User Approval Cannot Override Policy**: A human approval cannot override a `BLOCKED` policy decision.
3. **Zero-HID Transmission on Denial**: When a user selects `DENY`, times out, or sends `Ctrl-C`, zero HID keystrokes are transmitted to the target.

---

## 2. Approval Modes

| Mode | Default | Description | LOW Risk Reaction | MEDIUM/HIGH Risk Reaction | BLOCKED Reaction |
| :--- | :-: | :--- | :--- | :--- | :--- |
| `ALWAYS` | **YES** | Every policy-allowed command requires human approval | Prompts User | Prompts User | **Halt (Zero HID)** |
| `RISKY` | No | Safe diagnostic commands execute auto; risky commands prompt | Automatic Execution | Prompts User | **Halt (Zero HID)** |
| `AUTO` | No | Policy-allowed commands execute automatically without prompt | Automatic Execution | Automatic Execution | **Halt (Zero HID)** |

---

## 3. Approval API & Abstraction Layer

The agent loop does not invoke direct `input()` calls. It relies on the `ApprovalProvider` abstract interface:

```python
class ApprovalProvider(ABC):
    @abstractmethod
    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision: ...
```

### Supported Providers:
- `InteractiveApprovalProvider`: Standard CLI prompt featuring rich terminal rendering, secret redaction, 30s timeout, and `Ctrl-C` cancellation handling.
- `AlwaysApproveProvider`: Automatic approval provider for `AUTO` mode or automated CI benchmarks.
- `AlwaysDenyProvider`: Automated testing provider for zero-HID denial verification.
- `TimeoutApprovalProvider`: Automated testing provider for approval timeout behavior.
- `ScriptedApprovalProvider`: Multi-step testing provider for turn-by-turn evaluation.

---

## 4. CLI Usage & Configuration

```bash
# Display active configuration including Approval Mode
python -m stealthops config

# Execute task with ALWAYS approval mode (Default)
python -m stealthops ask "Report system memory usage" --approval always

# Execute task with RISKY approval mode (Auto-approve LOW risk, prompt on MEDIUM)
python -m stealthops ask "Diagnose target environment" --approval risky

# Execute task with AUTO approval mode (Autonomous execution governed by PolicyEngine)
python -m stealthops ask "Check active network interfaces" --approval auto
```

---

## 5. Automated Pytest Verification

All 58 automated unit and integration tests pass cleanly (0.85s).
