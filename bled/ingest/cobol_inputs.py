"""Recognize a signed COBOL deduction with explicit wide input and receiving fields."""

import re


LANGUAGE = "cobol"
TARGETS = (LANGUAGE,)
MAX_DEDUCTION = 2**31 - 1
_MARKER = 4711
_SOURCE = (
    "01 amount-cents USAGE BINARY-DOUBLE SIGNED.\n"
    "01 net-cents USAGE BINARY-DOUBLE SIGNED.\n"
    "COMPUTE net-cents = amount-cents - ~.\n"
)


def source(language, n):
    """Return the bounded signed integral statement and its two declarations."""
    if language != LANGUAGE or type(n) is not int or not 0 <= n <= MAX_DEDUCTION:
        raise ValueError("expected the COBOL deduction fixture and a nonnegative Int32 literal")
    return _SOURCE.replace("~", str(n))


def operands(language, tree):
    """Capture only the deduction literal in the complete, typed source fragment."""
    if language != LANGUAGE:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(_MARKER), source(language, _MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    amount = int(literal)
    return ("subtract", {"n": amount}) if amount <= MAX_DEDUCTION else None
