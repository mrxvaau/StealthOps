import logging
import sys
from pathlib import Path
from rich.logging import RichHandler
from stealthops.config import get_settings


def setup_logging(session_id: str = None) -> logging.Logger:
    """Configure system logger with Rich console handler and file handler."""
    settings = get_settings()
    data_dir = settings.ensure_data_dir()
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    root_logger = logging.getLogger("aiops")
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()

    # Rich Console Handler
    console_handler = RichHandler(
        rich_tracebacks=True,
        show_path=False,
        show_time=True,
        omit_repeated_times=False,
    )
    console_handler.setLevel(log_level)
    root_logger.addHandler(console_handler)

    # File Handler
    log_file_name = f"session_{session_id}.log" if session_id else "stealthops.log"
    file_handler = logging.FileHandler(
        data_dir / "logs" / log_file_name, encoding="utf-8"
    )
    file_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    file_handler.setFormatter(file_formatter)
    file_handler.setLevel(log_level)
    root_logger.addHandler(file_handler)

    return root_logger


logger = logging.getLogger("aiops")
