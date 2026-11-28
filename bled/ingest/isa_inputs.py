"""Recognize bounded signed subtraction on x86-32, AArch64, and RV32I.

The x86 result uses EAX and leaves arithmetic flags clobbered. AArch64
uses W1 and W0 with NZCV preserved. RV32I uses A1 and A0.
"""

import re


# Extend the existing fragment starts without changing their add parse trees.
SUBTRACTION_GRAMMAR = {
    "x86": '\nsub_immediate: "sub" dest "," immediate\n',
    "arm": '\nsub_immediate: "sub" dest "," source "," "#" immediate\n',
}
SOURCES = {"x86": "sub eax, ~\n", "arm": "sub w0, w1, #~\n", "riscv": "addi a0, a1, -~\n"}
TARGETS = tuple(SOURCES)
BOUNDS = {"x86": (0, 2**30), "arm": (0, 4095), "riscv": (1, 2048)}
MARKER = 911


def source(language, n):
    """Return one real instruction with the canonical argument/result registers."""
    if language not in SOURCES or type(n) is not int or not BOUNDS[language][0] <= n <= BOUNDS[language][1]:
        raise ValueError("expected an ISA subtraction fixture and an encodable deduction")
    return SOURCES[language].replace("~", str(n))


def operands(language, tree):
    """Accept only the complete opcode and register shape with an immediate."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    prefix = "-" if language == "riscv" else ""
    literal = _capture(language, prefix + str(MARKER), source(language, MARKER), tree)
    if literal is None or not literal.startswith(prefix):
        return None
    digits = literal[len(prefix):]
    if not re.fullmatch(r"0|[1-9][0-9]{0,9}", digits):
        return None
    n = int(digits)
    lo, hi = BOUNDS[language]
    return ("subtract", {"n": n}) if lo <= n <= hi else None
