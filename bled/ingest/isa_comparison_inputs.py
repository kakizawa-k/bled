"""Recognize complete, straight-line signed int32 comparison sequences."""

import re


TARGETS = ("x86", "arm", "riscv")
MAX_AMOUNT = 2**31 - 1
# Terminal newlines still use the ordinary whitespace rule. Only a newline
# followed by a continuation opcode belongs to a comparison sequence.
_EOL = '\nASM_EOL.5: /[ \\t]*\\r?\\n(?=[ \\t]*(?:mov|setg|setge|movk|cmp|cset|addi|slt|xori)\\b)/\n'
COMPARISON_GRAMMAR = {
    "x86": ('\ncomparison: "cmp" dest "," immediate ASM_EOL "mov" dest "," immediate ASM_EOL set_condition LOW_REG\n'
            'set_condition: "setg" | "setge"\nLOW_REG: /[abcd]l/\n' + _EOL),
    "arm": ('\ncomparison: "movz" dest "," "#" immediate ASM_EOL mov_upper ASM_EOL compare_registers ASM_EOL set_result\n'
            'mov_upper: "movk" dest "," "#" immediate "," "lsl" "#" immediate\n'
            'compare_registers: "cmp" source "," source\n'
            'set_result: "cset" dest "," CONDITION_CODE\nCONDITION_CODE: "ge" | "gt"\n' + _EOL),
    "riscv": ('\ncomparison: "lui" COMPARE_REG "," immediate ASM_EOL load_low ASM_EOL less_than (ASM_EOL invert)?\n'
              'load_low: "addi" COMPARE_REG "," COMPARE_REG "," immediate\n'
              'less_than: "slt" COMPARE_REG "," COMPARE_REG "," COMPARE_REG\n'
              'invert: "xori" COMPARE_REG "," COMPARE_REG "," immediate\n'
              'COMPARE_REG: /[at][0-7]/\n' + _EOL),
}

_ANCHORS = {"x86": (4711, ("4711",)), "arm": ((1234 << 16) + 4711, ("4711", "1234")),
            "riscv": ((1234 << 12) + 971, ("1234", "971"))}


def source(language, n, op=">="):
    """Return a standalone sequence with the precise source register contract."""
    if language not in TARGETS or type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">", ">="):
        raise ValueError("expected a bounded signed ISA comparison")
    if language == "x86":
        return f"cmp eax, {n}\nmov eax, 0\n{'setge' if op == '>=' else 'setg'} al\n"
    if language == "arm":
        return (f"movz w2, #{n & 0xffff}\nmovk w2, #{n >> 16}, lsl #16\ncmp w1, w2\n"
                f"cset w0, {'ge' if op == '>=' else 'gt'}\n")
    high = (n + 0x800) >> 12
    low = n - (high << 12)
    body = "slt a0, a1, t0\nxori a0, a0, 1\n" if op == ">=" else "slt a0, t0, a1\n"
    return f"lui t0, {high}\naddi t0, t0, {low}\n" + body


def _leaf(node, path):
    for index in path:
        if type(node) is not list or index >= len(node):
            return None
        node = node[index]
    return node if type(node) is str else None


def _line_endings(node):
    if type(node) is not list:
        return node
    if len(node) == 3 and node[0] == "ASM_EOL" and type(node[2]) is str and re.fullmatch(r"[ \t]*\r?\n", node[2]):
        return ["ASM_EOL", None, "\n"]
    return [_line_endings(child) for child in node]


def operands(language, tree):
    """Capture the actual immediates and require the whole bound syntax tree."""
    if language not in TARGETS:
        return None
    from . import read
    from .collection_profiles import _shape

    anchor, markers = _ANCHORS[language]
    positive = source(language, anchor)
    values = [_leaf(tree, _shape(language, marker, positive)[1]) for marker in markers]
    if any(item is None or not re.fullmatch(r"0|-?[1-9][0-9]{0,9}", item) for item in values):
        return None
    words = [int(value) for value in values]
    if language == "x86":
        n, = words
    elif language == "arm":
        lo, hi = words
        n = (hi << 16) + lo
    else:
        hi, lo = words
        n = (hi << 12) + lo
    if not 0 <= n <= MAX_AMOUNT:
        return None
    normalized = _line_endings(tree)
    for op in (">=", ">"):
        if read(language, source(language, n, op))["tree"] == normalized:
            return "predicate", {"n": n, "op": op}
    return None
