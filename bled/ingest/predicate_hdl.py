"""Emit bounded integer predicates as synthesizable combinational comparators."""


TARGETS = ("verilog", "systemverilog", "vhdl")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Use a 31-bit unsigned input and a one-bit comparison result."""
    if plan.kind != "predicate" or target not in TARGETS or plan.args.keys() != {"op", "n"}:
        return None
    op, n = plan.args["op"], plan.args["n"]
    if op not in (">", ">=") or type(n) is not int or not 0 <= n <= MAX_AMOUNT:
        return None
    if target == "vhdl":
        return ("library ieee;\n"
                "use ieee.std_logic_1164.all;\n"
                "use ieee.numeric_std.all;\n\n"
                "entity bled_predicate is\n"
                "  port (amount : in unsigned(30 downto 0); result : out std_logic);\n"
                "end entity;\n\n"
                "architecture comparator of bled_predicate is\n"
                "begin\n"
                f"  result <= '1' when amount {op} to_unsigned({n}, 31) else '0';\n"
                "end architecture;\n")
    dtype = "logic" if target == "systemverilog" else "wire"
    return (f"module bled_predicate(input {dtype} [30:0] amount, output {dtype} result);\n"
            f"  assign result = amount {op} 31'd{n};\n"
            "endmodule\n")
