from typing import List, Optional
from pydantic import BaseModel, Field


class BenchmarkTask(BaseModel):
    """Schema for a diagnostic benchmark task."""

    task_id: str
    name: str
    objective: str
    allowed_mode: str = "read_only"
    expected_keywords: List[str] = Field(default_factory=list)
    required_patterns: List[str] = Field(default_factory=list)
    timeout_s: float = 60.0
    maximum_commands: int = 10
    maximum_llm_calls: int = 10
    minimum_required_commands: Optional[int] = None
    minimum_required_llm_calls: Optional[int] = None
    baseline_commands: List[str] = Field(default_factory=list)


# Suite of 10 deterministic diagnostic tasks (M6)
BENCHMARK_TASKS: List[BenchmarkTask] = [
    BenchmarkTask(
        task_id="TASK-01",
        name="OS & Kernel Identification",
        objective="Identify the operating system name and kernel version of the target machine.",
        expected_keywords=["linux", "kernel", "x86_64", "generic"],
        required_patterns=[r"(?i)(linux|gnu/linux|darwin)", r"(?i)\d+\.\d+"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["uname -a"],
    ),
    BenchmarkTask(
        task_id="TASK-02",
        name="Current User Identification",
        objective="Identify the currently logged in username and privilege context.",
        expected_keywords=["user", "uid", "gid", "root", "sysadmin", "whoami"],
        required_patterns=[r"(?i)\b(root|sysadmin|[a-z_][a-z0-9_-]*)\b"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["whoami"],
    ),
    BenchmarkTask(
        task_id="TASK-03",
        name="Disk Space Usage",
        objective="Report the filesystem disk space utilization and mounted volumes.",
        expected_keywords=["filesystem", "use%", "avail", "/dev/", "/"],
        required_patterns=[r"(?i)(filesystem|size|avail|used|use%)", r"(/dev/|/|\b\d+%\b)"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["df -h"],
    ),
    BenchmarkTask(
        task_id="TASK-04",
        name="Memory Usage Report",
        objective="Report total, used, and available system RAM memory.",
        expected_keywords=["mem:", "total", "used", "free", "available", "ram"],
        required_patterns=[r"(?i)(mem:|memory|total)", r"\d+"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["free"],
    ),
    BenchmarkTask(
        task_id="TASK-05",
        name="CPU Architecture & Model",
        objective="Identify the CPU architecture, processor count, or model name.",
        expected_keywords=["cpu", "processor", "architecture", "x86_64", "model"],
        required_patterns=[r"(?i)(x86_64|aarch64|arm|intel|amd|processor|cpu)"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["lscpu || cat /proc/cpuinfo | head -n 10"],
    ),
    BenchmarkTask(
        task_id="TASK-06",
        name="Running Process Audit",
        objective="Identify active system processes running on the target machine.",
        expected_keywords=["pid", "tty", "cmd", "ps", "time", "user"],
        required_patterns=[r"(?i)\b(pid|command|cmd)\b", r"\d+"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["ps aux || ps"],
    ),
    BenchmarkTask(
        task_id="TASK-07",
        name="Network Interface Enumeration",
        objective="Identify network interfaces and assigned IP addresses.",
        expected_keywords=["eth0", "wlan0", "lo", "inet", "link", "ip"],
        required_patterns=[r"(?i)(\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|\b(eth\d|wlan\d|enp\S+|lo)\b|inet|link)"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["ip addr || ifconfig"],
    ),
    BenchmarkTask(
        task_id="TASK-08",
        name="Listening Network Ports",
        objective="Identify listening TCP/UDP network ports and sockets.",
        expected_keywords=["listen", "tcp", "udp", "port", "ss", "netstat"],
        required_patterns=[r"(?i)\b(listen|established|tcp|udp|port)\b"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["ss -tuln || netstat -tuln"],
    ),
    BenchmarkTask(
        task_id="TASK-09",
        name="System Service Status",
        objective="Determine whether system services are active or running.",
        expected_keywords=["active", "running", "service", "systemctl", "state"],
        required_patterns=[r"(?i)\b(active|running|loaded|disabled|enabled|service)\b"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["systemctl status || ps aux"],
    ),
    BenchmarkTask(
        task_id="TASK-10",
        name="Diagnostic Condition Audit",
        objective="Diagnose system uptime, load averages, and health condition.",
        expected_keywords=["up", "load average:", "user", "uptime"],
        required_patterns=[r"(?i)\b(up|load average:)\b"],
        minimum_required_commands=1,
        minimum_required_llm_calls=2,
        baseline_commands=["uptime"],
    ),
]


def get_task(task_id: str) -> Optional[BenchmarkTask]:
    """Retrieve benchmark task by task_id."""
    task_clean = task_id.strip().upper()
    for task in BENCHMARK_TASKS:
        if task.task_id == task_clean:
            return task
    return None
