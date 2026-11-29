"""Run standalone configuration source predicates in Terraform, Nix and Make."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import config_predicate_inputs as config, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError
from layer3_evidence import digest, input_digest
from layer3_make_comparison import _observe as make_observe, runtime as make_runtime
from layer3_predicate_cobol_nix import _nix, runtime as nix_runtime
from layer3_predicate_hcl import console, runtime as terraform_runtime


def sources(language):
    return [config.source(language, n) for n in (7, 8)]


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language=lang, kind="predicate", sources=sources(lang), inputs=inputs, expected=expected)
            for lang in config.TARGETS]


def runtime(language):
    return {"hcl": terraform_runtime, "nix": nix_runtime, "make": make_runtime}[language](language)


def _hcl(source, inputs):
    results = []
    for value in inputs:
        try:
            result = json.loads(console(source, {"amount": value}, "local.eligible"))
        except (ValueError, TypeError) as exc:
            raise ReferenceError("Terraform: invalid JSON predicate result") from exc
        if type(result) is not bool:
            raise ReferenceError("Terraform: expected one native Boolean per amount")
        results.append(result)
    return results


def _raw(language, source, inputs):
    if language == "hcl":
        return _hcl(source, inputs)
    if language == "nix":
        with TemporaryDirectory() as tmp:
            return _nix(source, inputs, Path(tmp))
    if language == "make":
        return make_observe(source, "predicate", inputs)
    raise ValueError(f"unknown configuration source {language}")


def native(language, source, inputs):
    """Bind each typed integer independently and observe the native result."""
    guard_input(source, 4096, "configuration comparison source")
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= config.MAX_AMOUNT for x in inputs):
        raise ValueError("expected at most 128 nonnegative Int32 amounts")
    carried = [f"{value:010d}" for value in inputs] if language == "make" else inputs
    return _raw(language, source, carried)


def _refuse(language, source):
    try:
        unit = read(language, source)
    except ValueError:
        return
    try:
        plan = lower(unit)
    except Unsupported:
        return
    if plan.kind == "predicate":
        raise ValueError(f"{language}: importer accepted an unsupported comparison")


def controls(targets=config.TARGETS):
    """Check strictness, the signed-width limit, and invalid native inputs."""
    maximum = config.MAX_AMOUNT
    probes = [0, 8, 9, 10, maximum - 1, maximum]
    cases = ((9, ">", [False, False, False, True, True, True]),
             (9, ">=", [False, False, True, True, True, True]),
             (maximum, ">", [False, False, False, False, False, False]),
             (maximum, ">=", [False, False, False, False, False, True]))
    for language in targets:
        for n, op, expected in cases:
            source = config.source(language, n, op)
            plan = lower(read(language, source))
            if plan != Plan("predicate", {"op": op, "n": n}) or not same([plan.execute(x) for x in probes], expected):
                raise ValueError(f"{language}: Bled changed the comparison or its signed-width bound")
            if not same(native(language, source, probes), expected):
                raise ValueError(f"{language}: native comparison disagrees at a boundary")

        max_source = config.source(language, maximum)
        before = f"minimum_key := q{maximum:010d}" if language == "make" else f"amount >= {maximum}"
        beyond = max_source.replace(before, before.replace(str(maximum), str(maximum + 1)))
        if beyond == max_source or not same(native(language, beyond, [maximum - 1, maximum]), [False, False]):
            raise ValueError(f"{language}: threshold beyond Int32 behaved as if it had wrapped")
        _refuse(language, beyond)

        source = config.source(language, 9)
        expressions = {"hcl": ("eligible = var.amount >= 9", "eligible = 0 >= 9"),
                       "nix": ("  amount >= 9", "  0 >= 9"),
                       "make": ("$(filter $(amount_key),", "$(filter q0000000000,")}
        changed = source.replace(*expressions[language])
        if changed == source or not same(native(language, changed, [10, maximum]), [False, False]):
            raise ValueError(f"{language}: changed native operand was not observed")
        _refuse(language, changed)

        bad = ("00000000-1", "00000001.5", "2147483648", "00000000x9") if language == "make" else (-1, 1.5, maximum + 1)
        for value in bad:
            try:
                _raw(language, source, [value])
            except ReferenceError:
                continue
            raise ValueError(f"{language}: native runtime accepted invalid amount {value!r}")


def measure(targets=config.TARGETS):
    """Collect independent source observations for the shared predicate vectors."""
    receipts = []
    for fixture in examples():
        language, kind = fixture["language"], fixture["kind"]
        if language not in targets:
            continue
        codes, inputs, expected = fixture["sources"], fixture["inputs"], fixture["expected"]
        units = [read(language, code) for code in codes]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(kind, {"n": n, "op": ">="}) for n in (7, 8)]:
            raise ValueError(f"{language}: did not retain both canonical thresholds")
        bled = [[plan.execute(x) for x in inputs] for plan in plans]
        observed = [native(language, code, inputs) for code in codes]
        if not same(bled, expected) or not same(observed, expected) or same(observed[::-1], expected):
            raise ValueError(f"{language}: source, Bled, oracle or swapped-source check differs")
        receipts.append(dict(language=language, kind=kind, source_runtime=runtime(language),
                             source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=observed))
    controls(targets)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=config.TARGETS, default=config.TARGETS)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native configuration predicate sources matched")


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
