# Allowed low-risk read-only commands (Linux)
LOW_RISK_LINUX = {
    "pwd", "whoami", "id", "uname", "df", "ls", "ps", "ip",
    "systemctl", "cat", "head", "tail", "du", "free", "uptime",
    "hostname", "dmesg", "top", "htop", "lscpu", "lsblk", "lspci",
    "lsusb", "netstat", "ss", "ifconfig", "which", "whereis", "find",
    "grep", "awk", "sed", "wc", "sort", "uniq", "echo", "date"
}

# Allowed low-risk read-only commands (Windows CMD)
LOW_RISK_CMD = {
    "whoami", "ver", "systeminfo", "tasklist", "ipconfig",
    "hostname", "cd", "dir", "type", "echo", "date", "time",
    "netstat", "arp", "route", "driverquery"
}

# Allowed low-risk read-only commands (PowerShell)
LOW_RISK_POWERSHELL = {
    "get-computerinfo", "get-process", "get-service", "get-date",
    "get-netipconfiguration", "get-location", "get-childitem",
    "get-content", "get-command", "get-help", "get-host", "get-item"
}

# Explicitly blocked / destructive commands across all shells
BLOCKED_PATTERNS = [
    "rm ", "rm\t", "rm -rf", "rm -r", "rm -f", "rmdir", "del ", "del /f", "del /s", "erase",
    "format", "diskpart", "fdisk", "mkfs", "dd if=", "dd of=", "dd ",
    "shutdown", "reboot", "poweroff", "init 0", "init 6",
    "userdel", "groupdel", "net user /delete", "net localgroup /delete",
    "iptables -F", "ufw disable", "netsh advfirewall set",
    "bcdedit", "bootrec", "grub-install", "parted", "gdisk",
    "chmod ", "chown ", "passwd", "useradd", "usermod"
]

# Sensitive patterns that contain secrets
SECRET_PATTERNS = [
    r"(?i)(api[-_]?key|token|password|passwd|secret|private[-_]?key|auth)\s*[:=]\s*['\"]?([^'\";\s]+)['\"]?",
    r"(?i)bearer\s+([a-zA-Z0-9_\-\.=]+)",
]
