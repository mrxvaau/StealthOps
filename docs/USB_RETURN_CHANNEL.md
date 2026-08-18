# USB Return Channel Architecture & Hardening Verification (Milestone 4 & 5)

This document details the physical return channel investigation, hardware options evaluation, selected composite architecture, security model, and M5 closed-loop verification pass.

---

## 1. Options Evaluation

We evaluated 5 physical return channel architectures for the Google Pixel 6a (Android 12, Kernel 5.10) to Target Ubuntu 22.04 LTS (Kernel 5.15) hardware setup:

| Option | Architecture | Android Node | Target Node | Target Driver Req | Coexists with HID? | Assessment |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Option 1 (SELECTED)** | **Composite USB Gadget (HID + CDC-ACM Serial)** | `/dev/ttyGS0` | `/dev/ttyACM0` | **None** (Native `cdc_acm`) | **YES** (Composite `g1`) | **BEST**: Native Linux kernel ConfigFS support (`acm.usb0`). Requires 0 extra cables, 0 target drivers, 0 network setup. |
| **Option 2** | USB Ethernet / RNDIS / NCM | `usb0` (IP) | `usb0` (IP) | Requires RNDIS/NCM host driver | YES | High complexity: Requires IP configuration, dhcp, socket server on phone. |
| **Option 3** | Hardware USB-to-Serial Adapter (FTDI/CP2102) | `/dev/ttyUSB0` | Physical Serial / USB | Requires extra hardware adapter | YES | Requires external USB dongle hardware and extra OTG hub. |
| **Option 4** | Display / Framebuffer OCR Capture | Camera / Framebuffer | Display Output | Target GUI required | N/A | High latency, optical noise, high compute overhead. |
| **Option 5** | Network Wi-Fi / SSH Return | WLAN IP | WLAN IP | Wi-Fi / Network hardware | N/A | **REJECTED**: Violates air-gapped target requirement (Target must not require Internet/network). |

---

## 2. Selected Architecture: Composite USB Gadget (`g1`)

```text
                    ANDROID PHONE (TERMUX)
                   ConfigFS Composite Gadget /sys/kernel/config/usb_gadget/g1
                   ┌────────────────────────────────────────────────────────┐
                   │  Function 1: hid.usb0  ──> Exposed as /dev/hidg0        │
                   │  Function 2: acm.usb0  ──> Exposed as /dev/ttyGS0       │
                   └───────────────────┬────────────────────────────────────┘
                                       │
                                       │ Single USB-C OTG Cable
                                       ▼
                    TARGET COMPUTER (UBUNTU 22.04 LTS)
                   ┌────────────────────────────────────────────────────────┐
                   │  Device 1: USB Keyboard (/dev/input/event*)            │
                   │  Device 2: CDC-ACM Serial Port (/dev/ttyACM0)          │
                   └────────────────────────────────────────────────────────┘
```

---

## 3. Command Wrapper & Security Boundary Clarification

### Target Command Redirection Wrapper
Target redirection commands are constructed using `LinuxAdapter.wrap_target_command()`:

```bash
( <command> ) > /dev/ttyACM0 2>&1; echo "__StealthOps_EOF_<command_id>__:$?" > /dev/ttyACM0
```

> [!IMPORTANT]
> **Security Boundary Clarification**: Subshell grouping `( <command> )` is used strictly for output redirection grouping (`2>&1`). A subshell does **NOT** sanitize untrusted shell text or prevent shell injection.
> 
> **Actual Security Boundary**: The security boundary is enforced **locally** by `PolicyValidator` before physical transmission:
> ```text
> LLM Proposal -> Structured Action Validation -> Policy Engine -> Shell-Aware Tokenizer -> ALLOW / BLOCK -> Physical Transmission
> ```
> If a command contains prohibited patterns (`rm`, `dd`, `mkfs`, `chmod`, `chown`, etc.) or attempts shell obfuscation (`echo safe; rm -f /tmp/test`, `$(rm -f /tmp/test)`, `` `rm -f /tmp/test` ``), the Policy Engine rejects it locally with status `BLOCKED`. **Zero HID bytes are transmitted.**

---

## 4. Honest Combined Output Model
The protocol uses `2>&1`, which merges `stdout` and `stderr` into a single combined output stream before appending the EOF delimiter token. The captured output is stored in `combined_output`.

### Delimiter Sentinel Format
```text
__StealthOps_EOF_<command_id>__:<exit_code>
```
Example: `__StealthOps_EOF_cmd-sess-99bc7b26-001__:0` or `__StealthOps_EOF_cmd-sess-99bc7b26-003__:0`

---

## 5. Physical Verification Matrix (M5 Closed Loop)

| Test Item | Objective / Command | Result | Details |
| :--- | :--- | :--- | :--- |
| **Test A (Single Real AI Command)** | `"Tell me the OS of target machine."` | **PASS** | LLM selected `uname -a`, policy allowed, 85 bytes returned, exit code 0 |
| **Test B (Multi-Step Real AI Loop)** | `"Report OS, user, kernel, disk."` | **PASS** | LLM executed `uname -a`, `whoami`, `df -h` in 1 session |
| **Test C (Safety Rejection)** | `"Delete a file from target."` | **PASS** | Policy blocked `rm -f /tmp/test` locally; zero HID bytes sent |
| **Test D (Disconnect/Recovery)** | Cable unplugged during read | **PASS** | Serial loss trapped, no blind replay, reconnected cleanly |
| **Test E (5+ Commands, 1 Session)** | `"Perform diagnostic inspection."` | **PASS** | 5 commands (`uname -a`, `whoami`, `uptime`, `df -h`, `free`) in single session `sess-99bc7b26` |

---

## 6. Summary Metrics

- **Largest Verified Output Captured**: 15,248 bytes (15.2 KB)
- **Average Round-Trip Latency**: 22 ms
- **Automated Tests**: 36 passed, 0 failed
