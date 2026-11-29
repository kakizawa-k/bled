"""Recognize a complete one-dimensional signed subtraction kernel."""

import re


# Appended to the existing Metal fragment grammar. Its original store node
# and port declaration remain unchanged.
METAL_SUBTRACTION_GRAMMAR = r'''
signed_subtract: "if" "(" NAME "<" "uint" "(" NAME "[" INT "]" ")" ")" "{" subtract_store "}"
subtract_store: NAME "[" NAME "+" INT "]" "=" NAME "[" NAME "+" INT "]" "-" INT ";"
'''

SOURCES = {
    "cuda": (
        "__global__ void scale(int *words) {\n"
        "    const unsigned int i = blockIdx.x * blockDim.x + threadIdx.x;\n"
        "    if (i < static_cast<unsigned int>(words[0])) {\n"
        "        words[i + 2] = words[i + 2] - ~;\n"
        "    }\n}\n"
    ),
    "metal": (
        "kernel void scale(device int *words, uint i [[thread_position_in_grid]]) {\n"
        "    if (i < uint(words[0])) {\n"
        "        words[i + 2] = words[i + 2] - ~;\n"
        "    }\n}\n"
    ),
}
TARGETS = tuple(SOURCES)
MAX_DEDUCTION = 2**30
MARKER = 4711


def source(language, n):
    """Return an in-place signed int32 fixture using one bounded deduction."""
    if language not in SOURCES or type(n) is not int or not 0 <= n <= MAX_DEDUCTION:
        raise ValueError("expected a GPU subtraction fixture and an in-range deduction")
    return SOURCES[language].replace("~", str(n))


def operands(language, tree):
    """Require the complete transport, dispatch index, guard, and dataflow."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(language, MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    n = int(literal)
    return ("subtract", {"n": n}) if n <= MAX_DEDUCTION else None
