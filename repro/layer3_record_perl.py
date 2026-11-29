"""Execute generated native Perl record observations and check Perl result types."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version
from layer3_record_dynamic import KINDS, _decode, _valid_input


@lru_cache(maxsize=1)
def runtime(target):
    if target != "perl":
        raise ValueError(f"unknown Perl observation target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _driver(kind):
    if kind == "outdated":
        check = '    die "expected a native Perl Boolean" unless JSON::PP::is_bool($value);\n'
    else:
        invalid = 'ref($_) ne "HASH"' if kind == "filter-rows" else "!is_text($_)"
        check = ('    die "expected a native Perl array reference" unless ref($value) eq "ARRAY";\n'
                 f'    die "wrong native Perl array member" if grep {{ {invalid} }} @$value;\n')
    return ('use strict;\nuse warnings FATAL => "all";\nuse B ();\nuse Config;\nuse JSON::PP ();\n'
            'require "./unit.pl";\n'
            'die "expected native int64" unless $Config{ivsize} == 8;\n'
            'binmode STDIN, ":raw";\nbinmode STDOUT, ":raw";\n'
            'sub is_text {\n'
            '    return 0 unless defined($_[0]) && !ref($_[0]);\n'
            '    my $flags = B::svref_2object(\\$_[0])->FLAGS;\n'
            '    return ($flags & B::SVf_POK()) && !($flags & (B::SVf_IOK() | B::SVf_NOK()));\n'
            '}\n'
            'my $wire = do { local $/; <STDIN> };\n'
            'my @result;\nfor my $input (@{JSON::PP::decode_json($wire)}) {\n'
            '    my $value = observe($input);\n' + check +
            '    push @result, $value;\n}\n'
            'print JSON::PP::encode_json(\\@result), "\\n";\n')


def execute(target, source, kind, inputs):
    """Pass JSON data through core JSON::PP and run the generated function."""
    if target != "perl" or kind not in KINDS:
        raise ValueError(f"{target}: unsupported Perl observation {kind}")
    guard_input(source, 4096, "Perl record source")
    if len(inputs) > 128 or any(not _valid_input(kind, value) for value in inputs):
        raise ValueError(f"expected at most 128 valid {kind} inputs")
    wire = json.dumps(inputs, allow_nan=False, separators=(",", ":"))
    guard_input(wire, 131072, "Perl record inputs")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.pl").write_bytes(source.encode("utf-8"))
        (work / "driver.pl").write_bytes(_driver(kind).encode("ascii"))
        output, _ = call(["perl", "driver.pl"], work, wire)
    return _decode(output, kind, len(inputs))


def controls():
    """Detect comparator, identity, order, and Perl type faults."""
    from bled.ingest import read
    from bled.ingest.observe import Plan, lower
    from bled.ingest.record_perl import emit
    from layer1 import cases
    from layer2 import same
    from layer3_host_scripts import _observations as host_cases
    from layer3_query_scripts import _observations as query_cases

    fixtures = {row["id"]: row["source"] for row in cases()}
    probes = []
    for language in ("sql", "cypher", "sparql", "sas"):
        inputs, expected = query_cases(language)
        probes.extend((language, op, inputs, want) for op, want in zip(("7", "8", "9"), expected, strict=True))
    probes.extend(case for case in host_cases() if case[0] in ("bash", "awk", "make"))
    for language, operand, inputs, expected in probes:
        plan = lower(read(language, fixtures[language].replace("~", operand)))
        source = emit(plan, "perl")
        if not same([plan.execute(item) for item in inputs], expected):
            raise ValueError(f"{language}: Bled disagreed with Perl fixture {operand}")
        if not same(execute("perl", source, plan.kind, inputs), expected):
            raise ValueError(f"{language}: wrong Perl result for {operand}")
        before, after = (" < ", " <= ") if language == "make" else (f">= {operand}", f"> {operand}")
        faulty = source.replace(before, after)
        if faulty == source or same(execute("perl", faulty, plan.kind, inputs), expected):
            raise ValueError(f"{language}: Perl comparison fault escaped detection")

    labels = {"empty-array": [], "empty-map": {}, "text": "a\u2028b"}
    rows = [{"id": "2", "amount": 9, "labels": labels}, {"id": "2", "amount": 9, "labels": labels},
            {"id": "10", "amount": 8}, {"id": "missing"}, {"id": "null", "amount": None}]
    triples = [["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 8]]
    extra = (
        ("filter-rows", [[], rows], [[], rows[:3]], ("return \\@selected", "return [reverse @selected]")),
        ("bindings", [triples], [["urn:a", "urn:a"]], ("next if $seen{JSON::PP::encode_json($triple)}++;", "")),
        ("graph-nodes", [rows], [["10", "2", "2"]], ("[sort @selected]", "\\@selected")),
    )
    for kind, inputs, expected, mutation in extra:
        source = emit(Plan(kind, {"op": ">=", "n": 7}), "perl")
        if not same(execute("perl", source, kind, inputs), expected):
            raise ValueError(f"{kind}: Perl lost record shape, order or duplicates")
        faulty = source.replace(*mutation)
        if faulty == source or same(execute("perl", faulty, kind, inputs), expected):
            raise ValueError(f"{kind}: Perl record fault escaped detection")

    build = emit(Plan("outdated", {"prerequisite": "input"}), "perl")
    if execute("perl", build, "outdated", [{}, {"build": None}, {"build": 0, "input": 0}]) != [True, True, False]:
        raise ValueError("Perl lost nullable build behavior")
    for code, kind, data in (
        ("sub observe { return {}; }\n1;\n", "echo-if", [0]),
        ("sub observe { return [0]; }\n1;\n", "echo-if", [0]),
        ("sub observe { return 1; }\n1;\n", "outdated", [{}]),
    ):
        try:
            execute("perl", code, kind, data)
        except ReferenceError:
            continue
        raise ValueError(f"{kind}: incorrect Perl result type passed validation")
