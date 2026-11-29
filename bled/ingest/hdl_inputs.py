"""Recognize one complete signed subtraction design in each HDL dialect."""

import re


SOURCES = {
    "verilog": (
        "module bled_scalar(input wire signed [63:0] amount, output wire signed [63:0] result);\n"
        "  localparam signed [63:0] DEDUCTION = 64'sd~;\n"
        "  wire signed [63:0] net;\n"
        "  assign net = amount - DEDUCTION;\n"
        "  assign result = net;\nendmodule\n"
    ),
    "systemverilog": (
        "module bled_scalar(input logic signed [63:0] amount, output logic signed [63:0] result);\n"
        "  localparam logic signed [63:0] DEDUCTION = 64'sd~;\n"
        "  always_comb begin\n"
        "    result = amount - DEDUCTION;\n"
        "  end\nendmodule\n"
    ),
    "vhdl": (
        "library ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\n"
        "entity bled_scalar is\n"
        "  port (amount : in signed(63 downto 0); result : out signed(63 downto 0));\n"
        "end bled_scalar;\n\narchitecture subtract_only of bled_scalar is\n"
        "  constant deduction : signed(63 downto 0) := to_signed(~, 64);\n"
        "begin\n  result <= amount - deduction;\nend architecture;\n"
    ),
}
TARGETS = tuple(SOURCES)
MAX_DEDUCTION = 2**31 - 1
MARKER = 4711


def source(language, n):
    """Return the signed 64-bit source fixture with a nonnegative literal."""
    if language not in SOURCES or type(n) is not int or not 0 <= n <= MAX_DEDUCTION:
        raise ValueError("expected an HDL subtraction fixture and an in-range deduction")
    return SOURCES[language].replace("~", str(n))


def operands(language, tree):
    """Accept only this design's full syntax tree with one constant changed."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    prefix = "" if language == "vhdl" else "64'sd"
    literal = _capture(language, prefix + str(MARKER), source(language, MARKER), tree)
    if literal is None or not literal.startswith(prefix):
        return None
    digits = literal[len(prefix):]
    if not re.fullmatch(r"0|[1-9][0-9]{0,9}", digits):
        return None
    n = int(digits)
    return ("subtract", {"n": n}) if n <= MAX_DEDUCTION else None
