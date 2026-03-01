"""Centralized logging configuration for the application."""

import logging
import sys

from app.config import settings


def setup_logging() -> logging.Logger:
    """Configure and return the application logger.

    Uses structured format with timestamp, level, logger name, and message.
    Log level is DEBUG when settings.debug is True, otherwise INFO.
    """
    log_level = logging.DEBUG if settings.debug else logging.INFO

    # Configure the root logger for the app
    logger = logging.getLogger("taskmaster")
    logger.setLevel(log_level)

    # Avoid duplicate handlers if called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(log_level)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


# Application-wide logger instance
logger = setup_logging()
