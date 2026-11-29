"""Simulate generated signed scalar HDL and reject unknown or malformed bits."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_hdl import KINDS, TARGETS, emit
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_reference import ReferenceError, call
from layer3_predicate_hdl import runtime
from layer3_scalar_compiled import INT_RANGES


MARKER = "BLED_SCALAR="


def _iverilog(target, source, inputs, boolean, path):
    unit = "scalar.sv" if target == "systemverilog" else "scalar.v"
    (path / unit).write_bytes(source.encode("utf-8"))
    result = "wire result;" if boolean else "wire signed [63:0] result;"
    steps = "".join(f"    amount = 64'h{x % 2**64:016x}; #1; $display(\"{MARKER}%b\", result);\n" for x in inputs)
    driver = ("module probe;\n  reg signed [63:0] amount;\n"
              f"  {result}\n  bled_scalar dut(.amount(amount), .result(result));\n"
              "  initial begin\n" + steps + "    $finish;\n  end\nendmodule\n")
    guard_input(driver, 65_536, "Icarus scalar testbench")
    (path / "probe.v").write_bytes(driver.encode("ascii"))
    standard = "-g2012" if target == "systemverilog" else "-g2005"
    _, warnings = call(["iverilog", standard, "-s", "probe", "-o", "probe.vvp", unit, "probe.v"], path)
    if warnings.strip():
        raise ReferenceError(f"{target}: Icarus rejected the scalar ABI: {warnings.strip()[:400]}")
    return call(["vvp", "probe.vvp"], path)[0]


def _ghdl(source, inputs, boolean, path):
    (path / "scalar.vhd").write_bytes(source.encode("utf-8"))
    dtype = "std_logic" if boolean else "signed(63 downto 0)"
    result = "std_logic'image(result)" if boolean else "to_string(std_logic_vector(result))"
    steps = "".join(f"    amount <= signed'(x\"{x % 2**64:016x}\"); wait for 1 ns;\n"
                    f"    report \"{MARKER}\" & {result};\n" for x in inputs)
    driver = ("library ieee;\nuse ieee.std_logic_1164.all;\nuse ieee.numeric_std.all;\n"
              "entity probe is end entity;\narchitecture test of probe is\n"
              "  signal amount : signed(63 downto 0) := (others => '0');\n"
              f"  signal result : {dtype};\nbegin\n"
              "  dut: entity work.bled_scalar port map (amount => amount, result => result);\n"
              "  process begin\n" + steps + "    std.env.finish;\n    wait;\n  end process;\nend architecture;\n")
    guard_input(driver, 65_536, "GHDL scalar testbench")
    (path / "probe.vhd").write_bytes(driver.encode("ascii"))
    call(["ghdl", "-a", "--std=08", "scalar.vhd", "probe.vhd"], path)
    call(["ghdl", "-e", "--std=08", "probe"], path)
    return call(["ghdl", "-r", "--std=08", "probe", "--assert-level=error"], path)[0]


def _decode(target, output, boolean, count):
    words = [line.split(MARKER, 1)[1].strip() for line in output.splitlines() if MARKER in line]
    if len(words) != count:
        raise ReferenceError(f"{target}: expected {count} defined scalar results")
    if boolean:
        zero, one = ("'0'", "'1'") if target == "vhdl" else ("0", "1")
        if any(word not in (zero, one) for word in words):
            raise ReferenceError(f"{target}: expected a defined single Boolean bit")
        return [word == one for word in words]
    if any(len(word) != 64 or set(word) - {"0", "1"} for word in words):
        raise ReferenceError(f"{target}: expected a defined 64-bit scalar word")
    return [int(word, 2) - (2**64 if word[0] == "1" else 0) for word in words]


def execute(target, source, kind, inputs):
    """Compile a standalone module and return only completely defined results."""
    if target not in TARGETS or kind not in KINDS:
        raise ValueError(f"unsupported scalar simulation {target}/{kind}")
    guard_input(source, 4096, "scalar HDL source")
    lo, hi = INT_RANGES[kind]
    if len(inputs) > 256 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError(f"expected at most 256 in-range {kind} inputs")
    boolean = kind == "bounded-predicate"
    with TemporaryDirectory() as temp:
        path = Path(temp)
        output = (_ghdl(source, inputs, boolean, path) if target == "vhdl"
                  else _iverilog(target, source, inputs, boolean, path))
    return _decode(target, output, boolean, len(inputs))


def _assignment(target, source, value):
    start = "  result <= " if target == "vhdl" else "  assign result = "
    return "".join(f"{start}{value};\n" if line.startswith(start) else line for line in source.splitlines(keepends=True))


def controls(targets=TARGETS):
    """Exercise exact signed arithmetic, comparison changes, and X/Z faults."""
    cap = 2**30
    maximum = 2**31 - 1
    cases = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [1 - 3 * cap, 1 - 2 * cap, 1 - cap]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [cap - 1, 2 * cap - 1, 3 * cap - 1]),
        ("fee", {"n": 9, "op": ">", "yes": 2, "no": 600}, [8, 9, 10, maximum], [600, 600, 2, 2]),
        ("fee", {"n": 9, "op": ">=", "yes": 2, "no": 600}, [8, 9, 10, maximum], [600, 2, 2, 2]),
        ("bounded-predicate", {"n": 0, "op": ">="}, [-16, -1, 0, 15], [False, False, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
    )
    for target in targets:
        for kind, args, inputs, expected in cases:
            code = emit(Plan(kind, args), target)
            if not same(execute(target, code, kind, inputs), expected):
                raise ValueError(f"{target}: incorrect {kind} boundary or mutation result")
        for boolean in (False, True):
            kind, args = (("bounded-predicate", {"n": 7, "op": ">="}) if boolean else ("counter", {"n": 7}))
            code = emit(Plan(kind, args), target)
            for bit in ("X", "Z"):
                if target == "vhdl":
                    value = f"'{bit}'" if boolean else f"(others => '{bit}')"
                else:
                    value = f"{1 if boolean else 64}'b{bit.lower()}"
                mutated = _assignment(target, code, value)
                if mutated == code:
                    raise ValueError(f"{target}: could not plant {bit} fault")
                try:
                    execute(target, mutated, kind, [0])
                except ReferenceError as exc:
                    if "expected a defined" in str(exc):
                        continue
                    raise
                raise ValueError(f"{target}: {bit} escaped the result check")


def main():
    from layer3_patterns import seed

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    targets = tuple(dict.fromkeys(args.targets))
    records = seed("scalar-hdl", KINDS, targets, emit, execute, runtime, lambda: controls(targets))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} distinct scalar HDL program pairs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
