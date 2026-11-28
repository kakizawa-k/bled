"""Measure an authored signed deduction independently with GnuCOBOL."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from bled.ingest import cobol_inputs, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


LANGUAGE, KIND = cobol_inputs.LANGUAGE, "subtract"
CAP = 2**30


def sources(language=LANGUAGE):
    return [cobol_inputs.source(language, deduction) for deduction in (7, 8)]


def examples():
    inputs, expected = vectors(KIND)
    return [dict(language=LANGUAGE, kind=KIND, sources=sources(), inputs=inputs, expected=expected)]


def _program(fragment, inputs):
    statement = re.search(r"(?im)^[ \t]*COMPUTE\b", fragment)
    if statement is None:
        raise ValueError("expected source declarations followed by COMPUTE")
    declarations, computation = fragment[:statement.start()], fragment[statement.start():]
    calls = "".join(f"    MOVE {x} TO amount-cents\n    PERFORM calculate-net\n"
                    "    MOVE net-cents TO observed-text\n    DISPLAY observed-text\n" for x in inputs)
    return ("IDENTIFICATION DIVISION.\nPROGRAM-ID. signed-deduction.\n"
            "DATA DIVISION.\nWORKING-STORAGE SECTION.\n" + declarations +
            "01 observed-text PIC +9(19).\nPROCEDURE DIVISION.\n" + calls +
            "    STOP RUN.\ncalculate-net.\n" + computation + "\n")


def native(language, source, inputs):
    """Compile unmodified declarations and computation in a native calling fixture."""
    if language != LANGUAGE:
        raise ValueError(f"unknown deduction source: {language}")
    guard_input(source, 4096, "COBOL source")
    if len(inputs) > 128 or any(type(x) is not int or not -CAP <= x <= CAP for x in inputs):
        raise ValueError("expected at most 128 bounded signed integer inputs")
    program = _program(source, inputs)
    guard_input(program, 32768, "GnuCOBOL calling fixture")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "observe.cob").write_bytes(program.encode("utf-8"))
        executable = work / ("observe.exe" if os.name == "nt" else "observe")
        call(["cobc", "-free", "-x", "-o", executable, "observe.cob"], work)
        output, _ = call([executable], work)
    lines = output.splitlines()
    if len(lines) != len(inputs) or any(not re.fullmatch(r"[+-][0-9]{19}", line) for line in lines):
        raise ReferenceError("GnuCOBOL expected one signed integral result per input")
    return [int(line) for line in lines]


def runtime(language=LANGUAGE):
    with TemporaryDirectory() as temp:
        return version(language, Path(temp))


def controls():
    """Exercise signed and wide storage, and detect a changed computation or ABI."""
    maximum = cobol_inputs.MAX_DEDUCTION
    inputs = [-CAP, -1, 0, 8, 9, 10, CAP]
    for deduction, expected in ((0, inputs), (9, [-CAP - 9, -10, -9, -1, 0, 1, CAP - 9]),
                                (maximum, [-CAP - maximum, -1 - maximum, -maximum, 8 - maximum,
                                           9 - maximum, 10 - maximum, CAP - maximum])):
        source = cobol_inputs.source(LANGUAGE, deduction)
        plan = lower(read(LANGUAGE, source))
        if plan != Plan(KIND, {"n": deduction}) or not same([plan.execute(x) for x in inputs], expected):
            raise ValueError("Bled changed the deduction literal or signed bounds")
        if not same(native(LANGUAGE, source, inputs), expected):
            raise ValueError("GnuCOBOL lost the deduction literal or signed wide amount")

    baseline = cobol_inputs.source(LANGUAGE, 9)
    addition = baseline.replace(" - 9", " + 9")
    receiver = baseline.replace("COMPUTE net-cents", "COMPUTE amount-cents")
    if (not same(native(LANGUAGE, addition, [-1, 0, 8]), [8, 9, 17])
            or not same(native(LANGUAGE, receiver, [-1, 0, 8]), [0, 0, 0])):
        raise ValueError("the native wrong-operation or wrong-receiver control did not change the value")
    malformed = (
        addition, receiver,
        baseline.replace("= amount-cents", "= net-cents"),
        baseline.replace("net-cents =", "net-cents ROUNDED ="),
        baseline.replace("net-cents USAGE BINARY-DOUBLE SIGNED", "net-cents USAGE BINARY-LONG SIGNED"),
        baseline.replace("net-cents USAGE BINARY-DOUBLE SIGNED", "net-cents USAGE BINARY-DOUBLE UNSIGNED"),
        baseline.replace(" - 9", " - -9"),
        baseline.replace(" - 9", f" - {maximum + 1}"),
    )
    for changed in malformed:
        if changed == baseline:
            raise ValueError("could not create a COBOL refusal control")
        try:
            lower(read(LANGUAGE, changed))
        except ValueError:
            continue
        raise ValueError("COBOL lowering accepted a changed operation, operand or ABI")


def measure():
    example, = examples()
    codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
    units = [read(LANGUAGE, source) for source in codes]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(KIND, {"n": 7}), Plan(KIND, {"n": 8})]:
        raise ValueError("COBOL lowering lost a source deduction")
    actual = [native(LANGUAGE, source, inputs) for source in codes]
    bled = [[plan.execute(x) for x in inputs] for plan in plans]
    if not same(actual, expected) or not same(bled, expected) or same(actual[::-1], expected):
        raise ValueError("COBOL source, Bled, oracle or swapped-variant control disagrees")
    controls()
    return [dict(language=LANGUAGE, kind=KIND, source_runtime=runtime(), source_sha256=list(map(digest, codes)),
                 unit_sha256=list(map(input_digest, units)), inputs_sha256=input_digest(inputs), source_values=actual)]


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure()
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native COBOL alternate input matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        _main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        outcome = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                             4, 180, cwd=str(Path.cwd()))
        print(outcome.stdout, end="")
        print(outcome.stderr, end="", file=sys.stderr)
        sys.exit(outcome.returncode)
