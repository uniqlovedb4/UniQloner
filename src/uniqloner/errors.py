"""Exception surface for UniQloner.

Every failure the tool can recover from is one of these three. Anything else
escaping means a programming error and should crash loudly.
"""

from __future__ import annotations


class UniQlonerError(Exception):
    """Base class for every handled failure."""


class ValidationError(UniQlonerError):
    """Bad input: a malformed snowflake, the same guild twice, a bad token."""


class PermissionError(UniQlonerError):
    """The account is authenticated but the API refused the operation.

    Deliberately not the builtin ``PermissionError``: callers must be able to
    tell a Discord refusal apart from a local filesystem error.
    """
