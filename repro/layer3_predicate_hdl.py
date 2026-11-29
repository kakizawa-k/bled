"""Drive each generated comparator with a native Icarus or GHDL testbench."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import Plan, lower
from bled.ingest.predicate_hdl import MAX_AMOUNT, TARGETS, emit
from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version


@lru_cache(maxsize=len(TARGETS))
def runtime(target):
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _iverilog(target, source, inputs, path):
    unit = "predicate.sv" if target == "systemverilog" else "predicate.v"
    (path / unit).write_bytes(source.encode("utf-8"))
    steps = "".join(f"    amount = 31'd{x}; #1; $display(\"BLED_BOOLEAN=%b\", result);\n" for x in inputs)
    probe = ("module probe;\n  reg [30:0] amount;\n  wire result;\n"
             "  bled_predicate dut(.amount(amount), .result(result));\n"
             "  initial begin\n" + steps + "    $finish;\n  end\nendmodule\n")
    guard_input(probe, 65_536, "Icarus testbench")
    (path / "probe.v").write_bytes(probe.encode("ascii"))
    standard = "-g2012" if target == "systemverilog" else "-g2005"
    call(["iverilog", standard, "-s", "probe", "-o", "probe.vvp", unit, "probe.v"], path)
    return call(["vvp", "probe.vvp"], path)[0]


def _ghdl(source, inputs, path):
    (path / "predicate.vhd").write_bytes(source.encode("utf-8"))
    steps = "".join(f"    amount <= to_unsigned({x}, 31); wait for 1 ns;\n"
                    "    report \"BLED_BOOLEAN=\" & std_logic'image(result);\n" for x in inputs)
    probe = ("library ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\n"
             "entity probe is end entity;\narchitecture test of probe is\n"
             "  signal amount : unsigned(30 downto 0) := (others => '0');\n"
             "  signal result : std_logic;\nbegin\n"
             "  dut: entity work.bled_predicate port map (amount => amount, result => result);\n"
             "  process begin\n" + steps + "    std.env.finish;\n    wait;\n  end process;\nend architecture;\n")
    guard_input(probe, 65_536, "GHDL testbench")
    (path / "probe.vhd").write_bytes(probe.encode("ascii"))
    call(["ghdl", "-a", "--std=08", "predicate.vhd", "probe.vhd"], path)
    call(["ghdl", "-e", "--std=08", "probe"], path)
    return call(["ghdl", "-r", "--std=08", "probe", "--assert-level=error"], path)[0]


def run(target, source, inputs):
    """Compile the actual module, simulate each input, and require known output bits."""
    if target not in TARGETS:
        raise ValueError(f"unknown predicate target: {target}")
    guard_input(source, 4096, "predicate source")
    if len(inputs) > 512 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 512 nonnegative int32 amounts")
    with TemporaryDirectory() as temp:
        path = Path(temp)
        output = _ghdl(source, inputs, path) if target == "vhdl" else _iverilog(target, source, inputs, path)
    bits = [line.split("BLED_BOOLEAN=", 1)[1].strip() for line in output.splitlines() if "BLED_BOOLEAN=" in line]
    zero, one = ("'0'", "'1'") if target == "vhdl" else ("0", "1")
    if len(bits) != len(inputs) or any(bit not in (zero, one) for bit in bits):
        raise ReferenceError(f"{target}: expected only defined Boolean bits, got {bits!r}")
    return [bit == one for bit in bits]


def controls():
    """Exercise strictness, unsigned width and rejection of both X and Z bits."""
    probes = [0, 8, 9, 10, 2**30, MAX_AMOUNT]
    strict = ingest.read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }")
    inclusive = ingest.read("rust", "pub fn free(amount: u32) -> bool { amount >= 9 }")
    strict_values = [False, False, False, True, True, True]
    inclusive_values = [False, False, True, True, True, True]
    for unit, expected in ((strict, strict_values), (inclusive, inclusive_values)):
        if [lower(unit).execute(x) for x in probes] != expected:
            raise ValueError("Bled comparison control changed")
    for target in TARGETS:
        for unit, expected in ((strict, strict_values), (inclusive, inclusive_values)):
            if run(target, export_unit(unit, target), probes) != expected:
                raise ValueError(f"{target}: comparison disagrees with Bled")
        for op, expected in ((">", [False, False]), (">=", [False, True])):
            source = emit(Plan("predicate", {"op": op, "n": MAX_AMOUNT}), target)
            if run(target, source, [MAX_AMOUNT - 1, MAX_AMOUNT]) != expected:
                raise ValueError(f"{target}: changed bits at the maximum amount")
        source = export_unit(inclusive, target)
        for bit in ("X", "Z"):
            if target == "vhdl":
                mutated = source.replace("'1' when amount >= to_unsigned(9, 31) else '0'", f"'{bit}'")
            else:
                mutated = source.replace("amount >= 31'd9", f"1'b{bit.lower()}")
            if mutated == source:
                raise ValueError(f"{target}: {bit} fault could not be planted")
            try:
                run(target, mutated, [9])
            except ReferenceError as exc:
                if "only defined Boolean bits" not in str(exc):
                    raise
            else:
                raise ValueError(f"{target}: {bit} escaped the Boolean result check")
