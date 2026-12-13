"""Logging setup: one handler, right level, no duplicate stacking."""

from __future__ import annotations

import logging

import pytest

from uniqloner import logging as ulog


@pytest.fixture(autouse=True)
def _restore() -> None:
    """Leave the package logger as the suite found it."""
    logger = logging.getLogger("uniqloner")
    before = list(logger.handlers)
    level = logger.level
    propagate = logger.propagate
    yield
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
    for handler in before:
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = propagate


def test_configure_installs_single_stderr_handler() -> None:
    ulog.configure()

    logger = logging.getLogger("uniqloner")
    assert len(logger.handlers) == 1
    handler = logger.handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    assert handler.level == logging.INFO
    assert logger.level == logging.INFO
    assert logger.propagate is False


def test_configure_verbose_switches_to_debug() -> None:
    ulog.configure(verbose=True)

    logger = logging.getLogger("uniqloner")
    assert logger.level == logging.DEBUG
    assert logger.handlers[0].level == logging.DEBUG


def test_configure_does_not_stack_handlers() -> None:
    ulog.configure()
    ulog.configure()
    ulog.configure(verbose=True)

    logger = logging.getLogger("uniqloner")
    assert len(logger.handlers) == 1
    assert logger.handlers[0].level == logging.DEBUG


def test_configure_replaces_extra_handlers() -> None:
    logger = logging.getLogger("uniqloner")
    stray = logging.NullHandler()
    logger.addHandler(stray)

    ulog.configure()

    assert stray not in logger.handlers
    assert len(logger.handlers) == 1


def test_handler_formats_level_and_time() -> None:
    ulog.configure()
    handler = logging.getLogger("uniqloner").handlers[0]
    formatter = handler.formatter
    assert formatter is not None
    assert formatter._fmt == "%(levelname)-8s %(message)s"
    assert formatter.datefmt == "%H:%M:%S"


def test_get_logger_returns_child_under_namespace() -> None:
    logger = ulog.get_logger("clone.roles")

    assert logger.name == "uniqloner.clone.roles"
    assert logger.name.startswith("uniqloner.")
    assert logger.handlers == []


def test_get_logger_does_not_add_handlers() -> None:
    ulog.configure()
    logger = ulog.get_logger("probe")

    assert logger.handlers == []
    assert logger.parent is logging.getLogger("uniqloner")
