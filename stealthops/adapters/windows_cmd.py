class WindowsCMDAdapter:
    """Windows CMD shell prompt and command formatting helper (M8)."""
    @staticmethod
    def format_command(command: str) -> str:
        return command.strip()


class PowerShellAdapter:
    """Windows PowerShell prompt and command formatting helper (M8)."""
    @staticmethod
    def format_command(command: str) -> str:
        return command.strip()


class UEFIAdapter:
    """Experimental UEFI shell command formatting helper."""
    @staticmethod
    def format_command(command: str) -> str:
        return command.strip()
