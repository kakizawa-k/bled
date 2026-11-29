"""Measure an authored two-terminal Modelica source with OpenModelica."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import modelica_inputs, read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_conductance_modelica import execute, runtime
from layer3_evidence import digest, input_digest


LANGUAGE, KIND = modelica_inputs.LANGUAGE, "current"


def sources(language=LANGUAGE):
    return [modelica_inputs.source(language, gain) for gain in (7, 8)]


def examples():
    inputs, expected = vectors(KIND)
    return [dict(language=LANGUAGE, kind=KIND, sources=sources(), inputs=inputs, expected=expected)]


def native(language, text, inputs):
    """Simulate the original component with independently applied terminal potentials."""
    return execute(language, text, KIND, inputs)


def controls():
    """Check the third gain, fractional voltages, polarity and both terminal currents."""
    text = modelica_inputs.source(LANGUAGE, 9)
    voltages = [-2, -0.125, 0, 0.5, 3]
    expected = [-18, -1.125, 0, 4.5, 27]
    plan = lower(read(LANGUAGE, text))
    if plan != Plan(KIND, {"n": 9}) or not same([plan.execute(value) for value in voltages], expected):
        raise ValueError("Bled changed the signed Modelica conductance")
    if not same(native(LANGUAGE, text, voltages), expected):
        raise ValueError("OpenModelica changed the sign or gain at a fractional voltage")

    reversed_polarity = text.replace("p.v - n.v", "n.v - p.v")
    if not same(native(LANGUAGE, reversed_polarity, voltages), [18, 1.125, 0, -4.5, -27]):
        raise ValueError("the native reversed-polarity control did not change the current")
    wrong_current = text.replace("p.i + n.i", "p.i - n.i")
    try:
        native(LANGUAGE, wrong_current, voltages)
    except ReferenceError as exc:
        if "current balance" not in str(exc):
            raise
    else:
        raise ValueError("the native observer accepted a violation of terminal current balance")

    for changed in (reversed_polarity, wrong_current, text.replace('"S"', '"V"'),
                    text.replace("p.i = conductance", "n.i = conductance"),
                    text.replace("= 9.0;", "= 9.5;"), text.replace("= 9.0;", "= 0.0;")):
        if changed == text:
            raise ValueError("could not plant a Modelica source refusal control")
        try:
            lower(read(LANGUAGE, changed))
        except ValueError:
            continue
        raise ValueError("Modelica intake accepted changed wiring, units or gain domain")


def measure():
    example, = examples()
    codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
    units = [read(LANGUAGE, text) for text in codes]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(KIND, {"n": 7}), Plan(KIND, {"n": 8})]:
        raise ValueError("Modelica lower did not preserve both authored gains")
    results = [native(LANGUAGE, text, inputs) for text in codes]
    bled = [[plan.execute(value) for value in inputs] for plan in plans]
    if not same(results, expected) or not same(bled, expected) or same(results[::-1], expected):
        raise ValueError("Modelica source, Bled, oracle or swapped-gain control disagreed")
    controls()
    return [dict(language=LANGUAGE, kind=KIND, source_runtime=runtime(LANGUAGE),
                 source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=results)]


def _main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure()
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native Modelica conductance input matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        _main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        outcome = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                             4, 240, cwd=str(Path.cwd()))
        print(outcome.stdout, end="")
        print(outcome.stderr, end="", file=sys.stderr)
        sys.exit(outcome.returncode)
