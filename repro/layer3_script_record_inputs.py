"""Observe the original native Lua, Ruby, and PHP record queries."""

import argparse
import json
from pathlib import Path
import sys

from bled.ingest import read, script_record_inputs
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest
from layer3_record_dynamic import execute as dynamic_execute, runtime as dynamic_runtime
from layer3_record_lua import execute as lua_execute, runtime as lua_runtime


TARGETS = script_record_inputs.TARGETS
KIND = "graph-nodes"


def examples():
    """Describe the exact authored variants and existing record observations."""
    inputs, expected = vectors(KIND)
    return [dict(language=lang, kind=KIND, inputs=inputs, expected=expected,
                 sources=[script_record_inputs.source(lang, n) for n in (7, 8)])
            for lang in TARGETS]


def native(language, source, inputs):
    """Execute the authored source with real runtime-native record objects."""
    execute = lua_execute if language == "lua" else dynamic_execute
    return execute(language, source, KIND, inputs)


def _runtime(language):
    return lua_runtime(language) if language == "lua" else dynamic_runtime(language)


def controls(targets=TARGETS):
    """Compare signed boundaries, UTF-8 order, duplicate rows, and altered programs."""
    maximum = script_record_inputs.MAX_THRESHOLD
    rows = [{"id": "2", "amount": 9}, {"id": "10", "amount": 8}, {"id": "2", "amount": 9},
            {"id": "absent"}, {"id": "null", "amount": None}, {"id": "zero", "amount": 0},
            {"id": "negative", "amount": -1}, {"id": "\ufffd", "amount": maximum},
            {"id": "\U0001f3c1", "amount": maximum + 1}, {"id": "low", "amount": maximum - 1}]
    inputs = [[], rows]
    probes = (
        (0, [[], ["10", "2", "2", "low", "zero", "\ufffd", "\U0001f3c1"]]),
        (9, [[], ["2", "2", "low", "\ufffd", "\U0001f3c1"]]),
        (maximum, [[], ["\ufffd", "\U0001f3c1"]]),
    )
    order_changes = {
        "lua": ("    table.sort(ids, string_before)\n", ""),
        "ruby": ("  ids.sort\n", "  ids\n"),
        "php": ("    sort($ids, SORT_STRING);\n", ""),
    }
    projections = {
        "lua": ("order.id)", "order.amount)"),
        "ruby": ('order.fetch("id")', 'order.fetch("amount")'),
        "php": ("$order->id;", "$order->amount;"),
    }
    for language in targets:
        for threshold, expected in probes:
            code = script_record_inputs.source(language, threshold)
            plan = lower(read(language, code))
            expected_plan = Plan(KIND, {"n": threshold, "op": ">="})
            # The primary Bled contract expresses an absent amount as null.
            # Native runtimes also test the case where that field is omitted.
            normalized = [[], [{"amount": None, **row} for row in rows]]
            if plan != expected_plan or not same([plan.execute(x) for x in normalized], expected):
                raise ValueError(f"{language}: lost the changed threshold or record contract")
            if not same(native(language, code, inputs), expected):
                raise ValueError(f"{language}: native boundary or record ordering differs")

        code = script_record_inputs.source(language, 9)
        comparison = code.replace(" >= 9", " > 9")
        ordered = code.replace(*order_changes[language])
        if native(language, comparison, inputs) != [[], ["low", "\ufffd", "\U0001f3c1"]]:
            raise ValueError(f"{language}: comparison fault did not actually change the observations")
        if native(language, ordered, inputs) == probes[1][1]:
            raise ValueError(f"{language}: order fault did not actually change the observations")
        projection = code.replace(*projections[language])
        try:
            native(language, projection, inputs)
        except ReferenceError:
            pass
        else:
            raise ValueError(f"{language}: non-string native projection passed validation")
        mutations = (comparison, ordered, projection, code.replace(" >= 9", f" >= {maximum + 1}"))
        for mutant in mutations:
            if mutant == code:
                raise ValueError(f"{language}: could not plant a changed record query")
            try:
                lower(read(language, mutant))
            except ValueError:
                continue
            raise ValueError(f"{language}: accepted a changed comparison, sorting, or projection")


def measure(targets=TARGETS):
    """Collect changed-source measurements without invoking a target writer."""
    records = []
    for example in examples():
        language = example["language"]
        if language not in targets:
            continue
        sources, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, code) for code in sources]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"op": ">=", "n": n}) for n in (7, 8)]:
            raise ValueError(f"{language}: source query lost its threshold")
        bled = [[plan.execute(value) for value in inputs] for plan in plans]
        observed = [native(language, code, inputs) for code in sources]
        if not same(observed, expected) or not same(bled, expected) or same(observed[0], observed[1]):
            raise ValueError(f"{language}: native source, Bled, or fixed observations disagree")
        records.append(dict(language=language, kind=KIND, source_runtime=_runtime(language),
                            source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(records)} native script record sources matched")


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
