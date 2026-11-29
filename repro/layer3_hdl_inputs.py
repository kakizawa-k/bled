"""Measure independent Verilog, SystemVerilog, and VHDL subtraction sources."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import hdl_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest
from layer3_scalar_hdl import execute, runtime


def sources(language):
    return [hdl_inputs.source(language, n) for n in (7, 8)]


def examples():
    """Describe the authored examples and the shared subtraction inputs."""
    inputs, expected = vectors("subtract")
    return [dict(language=lang, kind="subtract", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in hdl_inputs.TARGETS]


def native(language, source, inputs):
    """Simulate the unmodified fixture and decode its full signed output word."""
    return execute(language, source, "subtract", inputs)


def _clocked(language, code):
    if language == "verilog":
        return (code.replace("wire signed [63:0] net", "reg signed [63:0] net")
                .replace("assign net =", "always @(posedge amount[0]) net <="))
    if language == "systemverilog":
        return code.replace("always_comb", "always @(posedge amount[0])")
    return code.replace("result <= amount - deduction;",
                        "process(amount) begin\n"
                        "    if rising_edge(amount(0)) then result <= amount - deduction; end if;\n"
                        "  end process;")


def controls(targets=hdl_inputs.TARGETS):
    """Check the third literal, signed limits, and valid but unsupported designs."""
    cap = 2**30
    maximum = hdl_inputs.MAX_DEDUCTION
    inputs = [-cap, -1, 0, 8, 9, 10, cap]
    for language in targets:
        for n, expected in ((0, inputs), (9, [-cap - 9, -10, -9, -1, 0, 1, cap - 9]),
                            (maximum, [-cap - maximum, -1 - maximum, -maximum, 8 - maximum,
                                       9 - maximum, 10 - maximum, cap - maximum])):
            code = hdl_inputs.source(language, n)
            plan = lower(read(language, code))
            if plan != Plan("subtract", {"n": n}) or not same([plan.execute(x) for x in inputs], expected):
                raise ValueError(f"{language}: changed deduction or signed bounds were lost in Bled")
            if not same(native(language, code, inputs), expected):
                raise ValueError(f"{language}: changed deduction or signed bounds disagree natively")

        baseline = hdl_inputs.source(language, 9)
        constant = "deduction" if language == "vhdl" else "DEDUCTION"
        addition = baseline.replace(f"amount - {constant}", f"amount + {constant}")
        if not same(native(language, addition, [-1, 0, 8]), [8, 9, 17]):
            raise ValueError(f"{language}: addition control did not actually change behavior")
        mutations = (
            addition,
            baseline.replace(f"amount - {constant}", f"{constant} - amount"),
            baseline.replace("63 downto 0", "62 downto 0") if language == "vhdl" else baseline.replace("[63:0]", "[62:0]"),
            _clocked(language, baseline),
            (baseline.replace("to_signed(9", "to_signed(-9") if language == "vhdl"
             else baseline.replace("64'sd9", "-64'sd9")),
            (baseline.replace("to_signed(9", "to_signed(2147483648") if language == "vhdl"
             else baseline.replace("64'sd9", "64'sd2147483648")),
        )
        for mutated in mutations:
            if mutated == baseline:
                raise ValueError(f"{language}: could not change the source for a refusal control")
            unit = read(language, mutated)
            try:
                lower(unit)
            except Unsupported:
                continue
            raise ValueError(f"{language}: the importer accepted a changed operation or ABI")


def measure(targets=hdl_inputs.TARGETS):
    """Collect native source receipts independently of all destination writers."""
    records = []
    for example in examples():
        language, kind = example["language"], example["kind"]
        if language not in targets:
            continue
        codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": 7}), Plan(kind, {"n": 8})]:
            raise ValueError(f"{language}: did not retain both source constants")
        bled_values = [[plan.execute(x) for x in inputs] for plan in plans]
        values = [native(language, code, inputs) for code in codes]
        if not same(values, expected) or not same(values, bled_values) or same(values[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source control disagrees")
        records.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                            source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=values))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=hdl_inputs.TARGETS, default=hdl_inputs.TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} native HDL inputs matched")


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
