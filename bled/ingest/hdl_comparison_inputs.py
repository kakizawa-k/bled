"""Take in a complete, clockless HDL threshold circuit."""

import re


TARGETS = ("verilog", "systemverilog", "vhdl")
_MAXIMUM = 2**31 - 1
_MARKER = 4711

_SOURCES = {
    "verilog": (
        "module bled_predicate(input wire [30:0] amount, output wire result);\n"
        "  localparam [30:0] LIMIT = 31'd~;\n"
        "  wire eligible;\n"
        "  assign eligible = amount @ LIMIT;\n"
        "  assign result = eligible;\n"
        "endmodule\n"
    ),
    "systemverilog": (
        "module bled_predicate(input logic [30:0] amount, output logic result);\n"
        "  localparam logic [30:0] LIMIT = 31'd~;\n"
        "  always_comb begin\n"
        "    result = amount @ LIMIT;\n"
        "  end\n"
        "endmodule\n"
    ),
    "vhdl": (
        "library ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\n"
        "entity bled_predicate is\n"
        "  port (amount : in unsigned(30 downto 0); result : out std_logic);\n"
        "end bled_predicate;\n"
        "architecture threshold of bled_predicate is\n"
        "  constant cutoff : unsigned(30 downto 0) := to_unsigned(~, 31);\n"
        "begin\n"
        "  result <= '1' when amount @ cutoff else '0';\n"
        "end architecture;\n"
    ),
}


def source(language, n, op=">="):
    if language not in TARGETS or type(n) is not int or not 0 <= n <= _MAXIMUM or op not in (">=", ">"):
        raise ValueError("expected a bounded HDL threshold and comparison")
    return _SOURCES[language].replace("~", str(n)).replace("@", op)


def operands(language, tree):
    """Read the threshold after verifying the ports, data flow and comparator."""
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    prefix = "" if language == "vhdl" else "31'd"
    for op in (">=", ">"):
        constant = _capture(language, prefix + str(_MARKER), source(language, _MARKER, op), tree)
        if constant is None or not constant.startswith(prefix):
            continue
        digits = constant[len(prefix):]
        if re.fullmatch(r"0|[1-9][0-9]{0,9}", digits) and int(digits) <= _MAXIMUM:
            return "predicate", {"n": int(digits), "op": op}
    return None
