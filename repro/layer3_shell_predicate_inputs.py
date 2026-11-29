"""Measure original signed-decimal predicates in Bash, GNU AWK, and CMake."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import read, shell_predicate_inputs
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


TARGETS = shell_predicate_inputs.TARGETS
KIND = "predicate"
LOW = -(2**31)
HIGH = 2**31 - 1


def examples():
    """Return two independent native sources per language with the fixed predicate vectors."""
    inputs, expected = vectors(KIND)
    return [dict(language=lang, kind=KIND, inputs=inputs, expected=expected,
                 sources=[shell_predicate_inputs.source(lang, n) for n in (7, 8)])
            for lang in TARGETS]


def _booleans(output, count, prefix=""):
    rows = output.splitlines()
    allowed = (prefix + "true", prefix + "false")
    if len(rows) != count or any(row not in allowed for row in rows):
        raise ReferenceError("expected exactly one native Boolean per input")
    return [row == allowed[0] for row in rows]


def _raw(language, source, inputs):
    guard_input(source, 4096, "native command predicate")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        names = {"bash": "source.sh", "awk": "source.awk", "cmake": "source.cmake"}
        name = names[language]
        (work / name).write_bytes(source.encode("utf-8"))
        if language == "awk":
            wire = "".join(f"{value}\n" for value in inputs)
            guard_input(wire, 4096, "native AWK predicate inputs")
            output, _ = call(["gawk", "-f", name], work, wire)
            return _booleans(output, len(inputs))
        results = []
        for amount in inputs:
            if language == "bash":
                output, _ = call(["bash", "--noprofile", "--norc", "-p", name, amount], work)
                results.extend(_booleans(output, 1))
            else:
                output, _ = call(["cmake", f"-Damount:STRING={amount}", "-P", name], work)
                results.extend(_booleans(output, 1, "-- BLED_BOOLEAN="))
        return results


def native(language, source, inputs):
    """Run a native predicate on a signed int32 decimal carrier."""
    if language not in TARGETS:
        raise ValueError(f"unknown native predicate language {language}")
    if len(inputs) > 128 or any(type(x) is not int or not LOW <= x <= HIGH for x in inputs):
        raise ValueError("expected at most 128 signed int32 inputs")
    return _raw(language, source, list(map(str, inputs)))


def _runtime(language):
    with TemporaryDirectory() as temp:
        work = Path(temp)
        if language == "cmake":
            output, _ = call(["cmake", "--version"], work)
            return output.splitlines()[0]
        return version(language, work)


def controls(targets=TARGETS):
    """Check an added literal, the native signed carrier, and malformed behavior."""
    inputs = [0, 8, 9, 10, HIGH]
    for language in targets:
        for threshold, expected in (
            (0, [True, True, True, True, True]),
            (9, [False, False, True, True, True]),
            (HIGH, [False, False, False, False, True]),
        ):
            source = shell_predicate_inputs.source(language, threshold)
            plan = lower(read(language, source))
            if plan != Plan(KIND, {"op": ">=", "n": threshold}) or not same(
                [plan.execute(x) for x in inputs], expected
            ):
                raise ValueError(f"{language}: Bled lost the changed threshold")
            if not same(native(language, source, inputs), expected):
                raise ValueError(f"{language}: native threshold differs from the fixed oracle")

        zero = shell_predicate_inputs.source(language, 0)
        if _raw(language, zero, [str(LOW), "-9", "-000", "+0009", str(HIGH)]) != [False, False, True, True, True]:
            raise ValueError(f"{language}: signed decimal carrier or zero handling differs")
        for invalid in ("8.0", "0x08", "1+7", "9;0", str(HIGH + 1), str(LOW - 1)):
            try:
                _raw(language, zero, [invalid])
            except ReferenceError:
                continue
            raise ValueError(f"{language}: did not reject malformed native input")

        source = shell_predicate_inputs.source(language, 9)
        before, after = ("GREATER_EQUAL 9", "GREATER 9") if language == "cmake" else (">= 9", "> 9")
        strict = source.replace(before, after)
        if strict == source or not same(native(language, strict, inputs), [False, False, False, True, True]):
            raise ValueError(f"{language}: stricter native condition did not change the observations")
        label = {"bash": "printf '%s\\n' true", "awk": 'print "true"', "cmake": "BLED_BOOLEAN=true"}[language]
        bad_result = source.replace(label, label.replace("true", "1"))
        try:
            native(language, bad_result, [9])
        except ReferenceError:
            pass
        else:
            raise ValueError(f"{language}: an integer result passed as a Boolean")
        for mutant in (strict, bad_result, source.replace(before, before.replace("9", str(HIGH + 1)))):
            try:
                lower(read(language, mutant))
            except ValueError:
                continue
            raise ValueError(f"{language}: importer accepted a different comparison or result")


def measure(targets=TARGETS):
    """Collect source-only measurements for the pre-existing predicate observation kind."""
    receipts = []
    for example in examples():
        language = example["language"]
        if language not in targets:
            continue
        sources, inputs, expected = example["sources"], example["inputs"], example["expected"]
        units = [read(language, source) for source in sources]
        plans = [lower(unit) for unit in units]
        if plans != [Plan(KIND, {"op": ">=", "n": n}) for n in (7, 8)]:
            raise ValueError(f"{language}: did not retain both native thresholds")
        bled = [[plan.execute(value) for value in inputs] for plan in plans]
        outputs = [native(language, source, inputs) for source in sources]
        if not same(bled, expected) or not same(outputs, expected) or same(outputs[0], outputs[1]):
            raise ValueError(f"{language}: original predicates, Bled, or fixed vectors differ")
        receipts.append(dict(language=language, kind=KIND, source_runtime=_runtime(language),
                             source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=outputs))
    controls(targets)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", nargs="+", choices=TARGETS, default=TARGETS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipts = measure(tuple(dict.fromkeys(args.targets)))
    args.out.write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(receipts)} native command predicates matched")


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
