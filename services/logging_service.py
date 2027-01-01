"""Logging setup for KnowledgeDrop."""
from __future__ import annotations

import logging
from pathlib import Path

_LOGGER_NAME = "knowledgedrop"


def get_logger() -> logging.Logger:
    return logging.getLogger(_LOGGER_NAME)


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)

    # Avoid duplicate handlers if setup_logging is called again (e.g. tests).
    if logger.handlers:
        # Update file handler if log_dir changed.
        if log_dir is not None:
            _ensure_file_handler(logger, log_dir, level)
        return logger

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(formatter)
    logger.addHandler(console)

    if log_dir is not None:
        _ensure_file_handler(logger, log_dir, level)

    logger.propagate = False
    return logger


def _ensure_file_handler(logger: logging.Logger, log_dir: Path, level: int) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = str((log_dir / "knowledgedrop.log").resolve())
    for h in logger.handlers:
        if isinstance(h, logging.FileHandler) and getattr(h, "baseFilename", None) == log_file:
            return
    # Remove any existing FileHandlers pointing elsewhere (data dir changed).
    for h in list(logger.handlers):
        if isinstance(h, logging.FileHandler):
            logger.removeHandler(h)
            try:
                h.close()
            except Exception:
                pass
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    logger.addHandler(fh)
