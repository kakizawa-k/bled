"""Closed Alloy scalar comparisons interpreted at 32-bit two's-complement width."""
import re


TARGETS = ("alloy",)
SOURCE = "pred matches[amount: Int] {{ {} <= amount }}\n"


def operands(language, tree):
    if language != "alloy":
        return None
    from .collection_profiles import _capture

    value = _capture(language, "4711", SOURCE.format(4711), tree)
    if value is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        return None
    if int(value) <= 2**31 - 1:
        return "predicate", {"op": ">=", "n": int(value)}
    return None
