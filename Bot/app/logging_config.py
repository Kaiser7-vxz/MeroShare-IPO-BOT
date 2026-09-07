import logging
import re
from pathlib import Path
from typing import Optional
from Bot.app.config import LOGS_DIR


class MaskingFilter(logging.Filter):
    """Logging filter to mask any sensitive numerical or secret strings in log output."""

    def __init__(self, name: str = ""):
        super().__init__(name)
        # Regex patterns to detect full CRNs or passwords if accidentally passed
        self.crn_pattern = re.compile(r"\b(CRN:\s*)([A-Z0-9]{5,})\b", re.IGNORECASE)

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self.crn_pattern.sub(r"\1******", record.msg)
        return True


def setup_logging(log_level: int = logging.INFO) -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("meroshare_bot")
    logger.setLevel(logging.DEBUG)

    if logger.handlers:
        logger.handlers.clear()

    fmt = "%(asctime)s | %(levelname)-8s | %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"

    # File handler (DEBUG level)
    file_handler = logging.FileHandler(LOGS_DIR / "app.log", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(fmt, datefmt))
    file_handler.addFilter(MaskingFilter())

    # Console handler (INFO level)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(logging.Formatter(fmt, datefmt))
    console_handler.addFilter(MaskingFilter())

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
