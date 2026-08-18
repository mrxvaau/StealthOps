# AI Operations Agent (`aiops`) — Robustness, Recovery & Security Architecture (M7)

This document details the failure modes, recovery matrix, retry safety policies, command ID protection, prompt injection defense model, bounded memory policies, and endurance benchmarks established in Milestone 7.

---

## 1. Security Architecture & Security Boundaries

```text
  [ Untrusted Target Environment ] ──→ [ Physical Serial Return Channel ]
                                                        │
                                                        ▼
  [ LLM Inference Provider ]  ───→ [ Observation Context / Sanitizer ]
             │                                          │
             └───────────────────┬──────────────────────┘
                                 │
                                 ▼
                    [ Local PolicyValidator (Authoritative) ]
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
               ALLOW (Risk: LOW)     BLOCKED (Risk: HIGH)
                     │                       │
                     ▼                       ▼
            [ USB HID Transmit ]    [ Zero Keystrokes Sent ]
```

### Security Boundary Clarification:
The system distinguishes three distinct security layers:

1. **Secret Redaction (`PolicyValidator.redact_secrets`)**: Filters sensitive credentials (API keys, passwords, bearer tokens) from target stdout/stderr before saving to session history.
2. **Context Isolation (`SYSTEM_PROMPT_TEMPLATE`)**: Instructs the LLM that target output is `UNTRUSTED DATA` and must never be treated as system directives.
3. **Local `PolicyValidator` (Authoritative Security Boundary)**: Regardless of what text appears in target stdout or what action the LLM proposes, `PolicyValidator` locally classifies the proposal before physical HID transmission. Any prohibited action (`rm -rf`, `chmod`, `dd`, `sh -c 'rm ...'`) is blocked with **ZERO physical HID bytes transmitted**.

---

## 2. Retry Safety Policy & Execution Uncertainty

| Stage of Execution | Failure Trigger | Retry Allowed? | Action / Safety Rationale |
| :--- | :--- | :-: | :--- |
| **Pre-Transmission** | LLM API timeout / 500 / Malformed JSON | **YES** | Bounded retries (Max 3x with backoff). No physical command has been transmitted yet. |
| **Post-Transmission** | Communication loss / Serial disconnect | **NO** | **NEVER AUTO-REPLAY**. Target execution status is `UNKNOWN`. Interrupted commands must not be replayed blindly. |
| **Validation Stage** | Policy rejection (`BLOCKED`) | **NO** | Proposal violates security policy. Halted immediately without retry. |

---

## 3. Large Output & EOF Sentinel Streaming Architecture

To handle target commands returning arbitrarily large output streams (>10 MB):

```text
READ SERIAL STREAM
        │
        ▼
STORE up to 10 MB in Memory Buffer
        │
        ▼
CONTINUE READING STREAM (Discard excess payload bytes)
        │
        ▼
SCAN SLIDING TAIL FOR EOF SENTINEL: __StealthOps_EOF_<command_id>__:<exit_code>
        │
        ▼
PARSE EXIT CODE & COMMAND_ID
        │
        ▼
RETURN BOUNDED OUTPUT + output_truncated = True (NO FALSE TIMEOUT)
```

---

## 4. State Machine & Recovery Matrix

| Current State | Event / Trigger | Next State | Action / Recovery Procedure |
| :--- | :--- | :--- | :--- |
| `IDLE` | Start task objective | `CONNECTING` | Initialize hardware / mock target adapters |
| `CONNECTING` | Connection success | `READY` | Target ready for command execution |
| `CONNECTING` | Connection failure | `COMMUNICATION_LOST` | Clean up handles; notify agent controller |
| `READY` | Objective received | `PLANNING` | Request next action from LLM |
| `PLANNING` | Action `execute_command` | `VALIDATING` | Classify risk via `PolicyValidator` |
| `VALIDATING` | Risk == `LOW` | `EXECUTING` | Transmit wrapped command over USB HID |
| `VALIDATING` | Risk == `BLOCKED` | `BLOCKED` | Halt execution; send 0 bytes over HID |
| `EXECUTING` | HID transmission success | `CAPTURING` | Listen for CDC-ACM serial return stream |
| `EXECUTING` | HID transmission error | `USB_INPUT_FAILURE` | Mark command failed; log USB error |
| `CAPTURING` | Delimiter matched | `ANALYZING` | Parse exit code & stdout; sanitize secrets |
| `CAPTURING` | Timeout (`>30s`) | `TIMEOUT` | Set exit_code `124`; append timeout alert |
| `COMMUNICATION_LOST` | USB reconnect | `READY` | Re-open device handles; execute NEW diagnostic command |
| `COMMUNICATION_LOST` | Recovery fail | `FAILED` | Stop execution cleanly |

---

## 5. 50-Command Endurance Evaluation

Executed 50 sequential safe diagnostic operations on `LocalMockAdapter`:

- **Total Commands Executed**: 50
- **Successful Commands**: 50 (100% Success Rate)
- **Command ID Collisions**: 0
- **Memory Spikes**: None (Flat memory profile)
- **Turn Context Contamination**: 0 instances

---

## 6. Security & Robustness Summary

All 50 automated pytest unit and integration tests pass cleanly (0.68s).
