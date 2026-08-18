# AI Operations Agent (`aiops`) — Diagnostic Benchmark & Evaluation Framework (M6)

This document details the architecture, task definitions, metrics, evaluation methodology, baseline comparisons, and execution procedures for the M6 Diagnostic Benchmark Suite.

---

## 1. Overview & Objectives

The M6 Benchmark Suite turns the `aiops` prototype into a research-grade, quantitative evaluation framework designed to answer:

> *"How reliably, efficiently, safely, and quickly can the autonomous agent diagnose physical target computers?"*

### Core Features:
1. **10 Deterministic Read-Only Diagnostic Tasks**: Covering OS/kernel, user context, disk usage, memory RAM, CPU architecture, running processes, network interfaces, listening ports, service status, and load average diagnostics.
2. **Independent Task Evaluator**: Evaluates actual diagnostic fact capture from command stdout, separating agent completion statements from genuine success.
3. **Failure Classification Taxonomy**: Categorizes failures into 11 distinct research types (`LLM_FAILURE`, `POLICY_REJECTION`, `USB_INPUT_FAILURE`, `TIMEOUT`, `TARGET_DISCONNECT`, etc.).
4. **Static Command Baseline (`STATIC_COMMAND_BASELINE`)**: Measures pure I/O and command execution latency overhead without LLM reasoning, allowing quantitative ablation comparisons (`LLM_AGENT` vs `STATIC_COMMAND_BASELINE`).
5. **No Silent Mock Fallback**: If physical mode (`--physical`) is invoked without connected USB hardware, the benchmark halts cleanly with status `PHYSICAL BENCHMARK NOT RUN - HARDWARE UNAVAILABLE`.

---

## 2. Benchmark Suite Tasks (`TASK-01` .. `TASK-10`)

| Task ID | Task Name | Objective | Target Expected Facts / Keywords | Static Baseline Command |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-01` | OS & Kernel ID | Identify OS name and kernel version | `linux`, `kernel`, `ubuntu`, `x86_64` | `uname -a` |
| `TASK-02` | User Context ID | Identify logged-in username and UID | `user`, `uid`, `root`, `sysadmin`, `whoami` | `whoami` |
| `TASK-03` | Disk Space Usage | Report filesystem space and mounts | `filesystem`, `use%`, `avail`, `/dev/` | `df -h` |
| `TASK-04` | Memory RAM Usage | Report total, used, and free RAM | `mem:`, `total`, `used`, `free`, `available` | `free` |
| `TASK-05` | CPU Architecture | Identify CPU architecture & model | `cpu`, `processor`, `architecture`, `model` | `lscpu` |
| `TASK-06` | Process Audit | Identify active running processes | `pid`, `tty`, `cmd`, `ps`, `user` | `ps aux` |
| `TASK-07` | Network Interfaces | Enumerate network interfaces & IPs | `eth0`, `wlan0`, `lo`, `inet`, `ip` | `ip addr` |
| `TASK-08` | Listening Ports | Identify open TCP/UDP listening ports | `listen`, `tcp`, `udp`, `port`, `ss` | `ss -tuln` |
| `TASK-09` | Service Status | Check active system services state | `active`, `running`, `service`, `systemctl` | `systemctl status` |
| `TASK-10` | Condition Audit | Report uptime, load averages, health | `up`, `load average:`, `uptime` | `uptime` |

---

## 3. Metrics & Formulas

For every benchmark task, the following metrics are recorded:

- **Latency Breakdown**:
  - `total_duration_ms`: Total task execution duration.
  - `total_llm_latency_ms`: Cumulative LLM API inference time.
  - `total_hid_latency_ms`: Cumulative USB HID keystroke transmission time.
  - `total_target_execution_ms`: Target shell execution time.
  - `total_acm_latency_ms`: USB Serial return channel capture latency.
- **Efficiencies**:
  $$\text{Command Efficiency} = \frac{\text{Minimum Required Commands}}{\text{Actual Commands Executed}}$$
  $$\text{LLM Efficiency} = \frac{\text{Minimum Required LLM Calls}}{\text{Actual LLM Calls}}$$
- **Ablation Breakdown**: Percentages of task time spent in LLM inference vs. USB I/O vs. Target execution.

---

## 4. Benchmark CLI Usage

```bash
# List all 10 diagnostic tasks
python -m stealthops benchmark list

# Run a single benchmark task against local mock target
python -m stealthops benchmark run TASK-01

# Run the complete 10-task benchmark suite (mock mode, 1 run)
python -m stealthops benchmark run-all

# Run repeated benchmark suite (e.g. 5 runs for statistical mean/median/stddev)
python -m stealthops benchmark run-all --runs 5

# Run static command baseline (no LLM calls) for ablation comparison
python -m stealthops benchmark run-all --baseline

# Run physical hardware benchmark (requires rooted Android + Linux PC connected)
python -m stealthops benchmark run-all --physical

# View experiment runs list & render summary report
python -m stealthops benchmark results
python -m stealthops benchmark report <exp_id>
```

---

## 5. Machine-Readable Storage Format

Experiments are saved to `data/experiments/<experiment_id>.json`. API keys and credentials are automatically sanitized (`[REDACTED]`).
