"""Logging setup.

Colour is left out on purpose: the reference tool painted every line and the
codes ended up in redirected logs. Levels carry the meaning here instead.
"""

from __future__ import annotations

import logging as _logging

_FORMAT = "%(levelname)-8s %(message)s"
_DATEFMT = "%H:%M:%S"


def configure(verbose: bool = False) -> None:
    """Install one stderr handler on the package logger."""
    level = _logging.DEBUG if verbose else _logging.INFO
    logger = _logging.getLogger("uniqloner")
    logger.setLevel(level)
    logger.propagate = False
    # Re-running configure() in tests must not stack duplicate handlers.
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
    handler = _logging.StreamHandler()
    handler.setLevel(level)
    handler.setFormatter(_logging.Formatter(_FORMAT, datefmt=_DATEFMT))
    logger.addHandler(handler)


def get_logger(name: str) -> _logging.Logger:
    """Return a child logger under the package namespace."""
    return _logging.getLogger(f"uniqloner.{name}")
