"""Measure the signed five-bit C source through its real struct field and Boolean ABI."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import bitfield_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import call, version
from layer3_evidence import digest, input_digest


def examples():
    inputs, expected = vectors("bounded-predicate")
    return [dict(language="c", kind="bounded-predicate", sources=[bitfield_inputs.source(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


def native(source, inputs):
    if any(type(v) is not int or not -16 <= v <= 15 for v in inputs):
        raise ValueError("expected signed five-bit input")
    harness = """
#include <stdio.h>
_Static_assert(_Generic(matches((struct Inventory){0}), _Bool: 1, default: 0), "expected a C Boolean");
int main(void) {
    int value;
    while (scanf("%d", &value) == 1) {
        struct Inventory item = { .delta = value };
        if (item.delta != value) return 2;
        puts(matches(item) ? "true" : "false");
    }
    return feof(stdin) ? 0 : 1;
}
"""
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "delta.c").write_bytes((source + harness).encode())
        path = work / "delta.exe"
        call(["cc", "-std=c17", "-Wall", "-Werror", "delta.c", "-o", path], work)
        output = call([path], work, "".join(f"{v}\n" for v in inputs))[0].splitlines()
    if len(output) != len(inputs) or any(v not in ("true", "false") for v in output):
        raise ValueError("malformed C Boolean results")
    return [v == "true" for v in output]


def measure():
    case, = examples()
    with TemporaryDirectory() as temp:
        engine = version("c", Path(temp))
    texts, data = case["sources"], case["inputs"]
    units = [read("c", text) for text in texts]
    actual = [native(text, data) for text in texts]
    if not same(actual, case["expected"]) or not same([[lower(u).execute(x) for x in data] for u in units], actual):
        raise ValueError("C and Bled disagree on five-bit balances")
    for n in (0, 9, 15):
        text = bitfield_inputs.source(n)
        values = list(range(-16, 16))
        plan = lower(read("c", text))
        if plan != Plan("bounded-predicate", {"op": ">=", "n": n}) or native(text, values) != [v >= n for v in values]:
            raise ValueError("lost the signed five-bit boundary")
    text = bitfield_inputs.source(9)
    strict = text.replace(" >= ", " > ")
    if native(strict, [8, 9, 10]) != [False, False, True]:
        raise ValueError("strict native comparison fault was not observable")
    for fault in (strict, text.replace("signed int", "unsigned int"), text.replace(": 5", ": 6"), bitfield_inputs.source(16)):
        try:
            lower(read("c", fault))
        except Unsupported:
            continue
        raise ValueError("accepted a changed C comparison or bit-field layout")
    return [dict(language="c", kind=case["kind"], source_runtime=engine, source_sha256=list(map(digest, texts)),
                 unit_sha256=list(map(input_digest, units)), inputs_sha256=input_digest(data), source_values=actual)]


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        p = argparse.ArgumentParser(description=__doc__)
        p.add_argument("--out", required=True, type=Path)
        args = p.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 90,
                            cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
