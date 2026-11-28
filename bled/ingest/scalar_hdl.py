"""Emit clockless signed scalar computations as synthesizable HDL modules.

The amount and numeric result are 64-bit two's-complement words. A
predicate instead returns one logic bit. Input bounds match the scalar
profiles and keep the represented arithmetic exact.
"""

from .predicate_hdl import TARGETS


OPERATORS = {"subtract": "-", "counter": "+", "invocations": "*"}
KINDS = (*OPERATORS, "fee", "bounded-predicate")


def _expression(plan, vhdl):
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None

    def signed(value):
        return f"to_signed({value}, 64)" if vhdl else f"64'sd{value}"

    if kind in OPERATORS:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        value = f"amount {OPERATORS[kind]} {signed(n)}"
        return f"resize({value}, 64)" if vhdl and kind == "invocations" else value

    op = args.get("op")
    if op not in (">", ">="):
        return None
    comparison = f"amount {op} {signed(n)}"
    if kind == "bounded-predicate":
        if args.keys() != {"n", "op"} or n > 15:
            return None
        return f"'1' when {comparison} else '0'" if vhdl else comparison

    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(value) is not int or not 0 <= value < 2**31 for value in (yes, no)):
        return None
    if vhdl:
        return f"{signed(yes)} when {comparison} else {signed(no)}"
    return f"{comparison} ? {signed(yes)} : {signed(no)}"


def emit(plan, target):
    """Return a combinational module or None for an unsupported plan."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    vhdl, boolean = target == "vhdl", plan.kind == "bounded-predicate"
    expression = _expression(plan, vhdl)
    if expression is None:
        return None
    if vhdl:
        result = "std_logic" if boolean else "signed(63 downto 0)"
        return ("library ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\n\n"
                "entity bled_scalar is\n"
                f"  port (amount : in signed(63 downto 0); result : out {result});\n"
                "end entity;\n\narchitecture rtl of bled_scalar is\nbegin\n"
                f"  result <= {expression};\nend architecture;\n")
    signal = "logic" if target == "systemverilog" else "wire"
    result = signal if boolean else f"{signal} signed [63:0]"
    return (f"module bled_scalar(input {signal} signed [63:0] amount, output {result} result);\n"
            f"  assign result = {expression};\nendmodule\n")
