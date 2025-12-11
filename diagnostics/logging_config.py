# diagnostics/logging_config.py
from __future__ import annotations

import logging
from logging import Logger


def get_logger(name: str, role: str) -> Logger:
    logger = logging.getLogger(f"{name}.{role}")
    logger.setLevel(logging.DEBUG)

    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt=f"[%(asctime)s][ST125][{role}][%(levelname)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
