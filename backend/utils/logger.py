# ============================================================
# backend/utils/logger.py
# Real-Time Collaboration Whiteboard — Structured Logging
# ============================================================

import logging
import sys
from typing import Optional


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Return a configured logger with structured output.

    Args:
        name: Logger name (usually __name__ of the calling module).

    Returns:
        A logging.Logger configured with a StreamHandler and formatter.
    """
    logger = logging.getLogger(name or "whiteboard")

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.DEBUG)

        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S%z",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False

    return logger
