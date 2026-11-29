"""Bind integers into original Alloy predicates and observe closed formula results."""
import argparse
import json
from pathlib import Path
import sys

from bled.ingest import alloy_scalar_input as alloy, read
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest
from layer3_predicate_alloy import execute, runtime


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language="alloy", kind="predicate", inputs=inputs, expected=expected,
                 sources=[alloy.SOURCE.format(n) for n in (7, 8)])]


def measure():
    case, = examples()
    texts, inputs = case["sources"], case["inputs"]
    units = [read("alloy", text) for text in texts]
    observed = [execute("alloy", text, "predicate", inputs) for text in texts]
    bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
    if not same(observed, bled) or not same(observed, case["expected"]) or same(*observed):
        raise ValueError("original Alloy predicate disagreed")
    hi = 2**31 - 1
    high = alloy.SOURCE.format(hi)
    for source, want in ((high, [False, True]), (high.replace("<=", "<"), [False, False])):
        if not same(execute("alloy", source, "predicate", [hi-1, hi]), want):
            raise ValueError("strictness or 32-bit boundary was lost")
    return [dict(language="alloy", kind="predicate", source_runtime=runtime("alloy"), source_values=observed,
                 source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)), inputs_sha256=input_digest(inputs))]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
