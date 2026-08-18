import uuid

class CommandIDGenerator:
    """Generates unique sequential command IDs for tracking across sessions."""

    def __init__(self, session_id: str = ""):
        self.session_prefix = f"{session_id}-" if session_id else f"{uuid.uuid4().hex[:6]}-"
        self._counter = 0

    def next_id(self) -> str:
        self._counter += 1
        return f"cmd-{self.session_prefix}{self._counter:03d}"

    def reset(self):
        self._counter = 0
