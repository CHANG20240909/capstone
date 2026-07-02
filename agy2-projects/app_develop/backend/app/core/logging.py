"""Structured JSON Logging Utility.

Configures application-wide JSON log formatting and writes logs directly to the logs/app.log file.
"""

import logging
import json
import os
from datetime import datetime
from typing import Any, Dict

# Ensure the logs directory exists
# Log path is resolved relative to this config file's location to point to ../../../../logs/app.log
LOG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../logs"))
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "app.log")


class JSONFormatter(logging.Formatter):
    """Custom formatter to format log records as JSON strings."""

    def format(self, record: logging.LogRecord) -> str:
        """Formats a log record as a structured JSON string.

        Args:
            record: The LogRecord instance to format.

        Returns:
            A JSON-formatted string representation of the log record.
        """
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "message": record.getMessage(),
            "module": getattr(record, "app_module", record.name),
        }

        # Transfer custom extra attributes to log_data
        for key, val in record.__dict__.items():
            if key not in [
                "args", "asctime", "created", "exc_info", "exc_text", "filename",
                "funcName", "levelname", "levelno", "lineno", "module",
                "msecs", "msg", "name", "pathname", "process", "processName",
                "relativeCreated", "stack_info", "thread", "threadName",
                "app_module"
            ]:
                log_data[key] = val

        return json.dumps(log_data, ensure_ascii=False)


def setup_logging() -> logging.Logger:
    """Configures structured JSON logging to both console and log file.

    Returns:
        The configured logger instance.
    """
    logger = logging.getLogger("patient_info_agent")
    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers if already initialized
    if logger.handlers:
        return logger

    formatter = JSONFormatter()

    # File handler writing to logs/app.log
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Console handler writing to stdout/stderr
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


logger = setup_logging()


def log_operation(
    module: str,
    input_summary: str,
    output_summary: str,
    duration_ms: int,
    message: str = "",
    level: int = logging.INFO
) -> None:
    """Utility function to enforce structured logging format for key operations.

    Args:
        module: The component/module name (e.g., drug_mapping).
        input_summary: Sanitized summary of input data.
        output_summary: Sanitized summary of output data or status.
        duration_ms: Total processing duration in milliseconds.
        message: Optional human-readable message.
        level: Logging level (default INFO).
    """
    logger.log(
        level,
        message,
        extra={
            "app_module": module,
            "input_summary": input_summary,
            "output_summary": output_summary,
            "duration_ms": duration_ms
        }
    )
