class LinuxAdapter:
    """Specialized Linux prompt, shell, command wrapper, and output helper."""

    SHELL_PROMPTS = ["$", "#", "@", ">"]

    @staticmethod
    def wrap_target_command(command_id: str, command: str, serial_node: str = "/dev/ttyACM0") -> str:
        """
        Safely constructs target redirection command wrapper.
        Format: ( <command> ) > /dev/ttyACM0 2>&1; echo "__STEALTHOPS_EOF_<command_id>__:$?" > /dev/ttyACM0
        """
        cmd_clean = command.strip()
        return f"( {cmd_clean} ) > {serial_node} 2>&1; echo \"__STEALTHOPS_EOF_{command_id}__:$?\" > {serial_node}"

    @staticmethod
    def format_command(command: str) -> str:
        return command.strip()

    @staticmethod
    def is_prompt(line: str) -> bool:
        line_s = line.strip()
        return any(line_s.endswith(p) for p in LinuxAdapter.SHELL_PROMPTS)
