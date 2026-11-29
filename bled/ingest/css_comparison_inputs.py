"""Recognize two complete CSS rendering rules with one integer operand each."""
import re


TARGETS = ("css",)
MAX_AMOUNT = 2**31 - 1
MAX_OFFSET = 2**30
SOURCES = {
    "predicate": "aside { opacity: round(down, calc(var(--amount) / ~), 1); }\n",
    "subtract": (
        "@keyframes lower { to { z-index: -~; } }\n"
        "article {\n"
        "  position: relative;\n"
        "  z-index: var(--level);\n"
        "  animation-name: lower;\n"
        "  animation-fill-mode: forwards;\n"
        "  animation-composition: add;\n"
        "}\n"
    ),
}


def source(kind, n):
    maximum = MAX_AMOUNT if kind == "predicate" else MAX_OFFSET
    if kind not in SOURCES or type(n) is not int or not 1 <= n <= maximum:
        raise ValueError("expected a positive CSS threshold or stacking offset in range")
    return SOURCES[kind].replace("~", str(n))


def operands(language, tree):
    if language != "css":
        return None
    from .collection_profiles import _capture

    divisor = _capture(language, "4711", source("predicate", 4711), tree)
    if divisor is not None and re.fullmatch(r"[1-9][0-9]{0,9}", divisor) and int(divisor) <= MAX_AMOUNT:
        return "predicate", {"op": ">=", "n": int(divisor)}
    offset = _capture(language, "-4711", source("subtract", 4711), tree)
    if offset is not None and re.fullmatch(r"-[1-9][0-9]{0,9}", offset) and -int(offset) <= MAX_OFFSET:
        return "subtract", {"n": -int(offset)}
    return None
