import time
import re
import logging
from typing import Dict, Any
from stealthops.io.base import TargetAdapter
from stealthops.llm.schemas import CommandResult

logger = logging.getLogger("stealthops.io.mock")


class LocalMockAdapter(TargetAdapter):
    """
    DEV/TEST ONLY: Local mock target adapter.
    Simulates external computer target execution in memory.
    Must NEVER be confused with physical hardware adapters.
    """

    def __init__(self):
        self._connected = False
        self.mock_responses: Dict[str, str] = {
            "uname -a": "Linux mock-target-pc 6.8.0-40-generic #40-Ubuntu SMP PREEMPT_DYNAMIC x86_64 GNU/Linux",
            "uname": "Linux",
            "whoami": "sysadmin",
            "id": "uid=1000(sysadmin) gid=1000(sysadmin) groups=1000(sysadmin),27(sudo),44(video)",
            "pwd": "/home/sysadmin",
            "hostname": "mock-target-pc",
            "df -h": "Filesystem      Size  Used Avail Use% Mounted on\n/dev/sda1        98G   84G   10G  90% /\ntmpfs           3.9G     0  3.9G   0% /dev/shm\n/dev/sda2        20G   15G  5.0G  75% /var",
            "df": "Filesystem     1K-blocks     Used Available Use% Mounted on\n/dev/sda1      102741872 87330592  10153896  90% /",
            "uptime": " 14:32:01 up 12 days,  4:12,  2 users,  load average: 0.15, 0.20, 0.18",
            "free": "               total        used        free      shared  buff/cache   available\nMem:         8123456     4123456     1000000      123456     3000000     3500000\nSwap:        2097148      1048576     1048571",
            "ls -la": "total 48\ndrwxr-xr-x 6 sysadmin sysadmin 4096 Aug 18 10:00 .\ndrwxr-xr-x 3 root     root     4096 Aug 18 09:00 ..\n-rw-r--r-- 1 sysadmin sysadmin  220 Aug 18 09:00 .bashrc\n-rw-r--r-- 1 sysadmin sysadmin  807 Aug 18 09:00 .profile\ndrwxr-xr-x 2 sysadmin sysadmin 4096 Aug 18 09:30 logs",
            "ps aux": "USER         PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND\nroot           1  0.0  0.1 168344 11200 ?        Ss   Aug06   0:04 /sbin/init\nsysadmin    1234  0.0  0.2  18234  4500 pts/0    Ss   10:00   0:00 -bash\nsysadmin    5678  0.0  0.1  21340  3200 pts/0    R+   10:05   0:00 ps aux",
            "ip addr": "1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN\n    link/loopback 00:00:00:00:00:00 brd 00:00:00:00:00:00\n    inet 127.0.0.1/8 scope host lo\n2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP\n    link/ether 52:54:00:12:34:56 brd ff:ff:ff:ff:ff:ff\n    inet 192.168.1.150/24 brd 192.168.1.255 scope global eth0",
            "systemctl status": "* mock-target-pc\n    State: running\n     Jobs: 0 queued\n Failed: 0 units\n  Since: Tue 2026-08-06 06:00:00 UTC; 12 days ago",
        }

    async def connect(self) -> bool:
        self._connected = True
        logger.info("LocalMockAdapter connected.")
        return True

    async def execute_command(
        self, command_id: str, command: str, shell: str = "bash", timeout_s: float = 30.0
    ) -> CommandResult:
        start_time = time.time()
        cmd_strip = command.strip()

        # Check for simulated exit code in command string
        exit_code = 0
        if "exit " in cmd_strip:
            m = re.search(r"\bexit\s+(\d+)", cmd_strip)
            if m:
                exit_code = int(m.group(1))

        # Match exact mock or return generic mock response
        stdout = self.mock_responses.get(
            cmd_strip, f"[MOCK TARGET OUTPUT for command '{cmd_strip}']"
        )
        duration_ms = int((time.time() - start_time) * 1000)

        status = "success" if exit_code == 0 else "failed"
        logger.info(f"LocalMockAdapter executed '{cmd_strip}' -> {status} (exit_code={exit_code})")
        return CommandResult(
            command_id=command_id,
            status=status,
            shell=shell,
            command=command,
            stdout=stdout,
            stderr="" if exit_code == 0 else f"Process exited with status {exit_code}",
            exit_code=exit_code,
            duration_ms=duration_ms,
        )

    async def disconnect(self) -> bool:
        self._connected = False
        logger.info("LocalMockAdapter disconnected.")
        return True
