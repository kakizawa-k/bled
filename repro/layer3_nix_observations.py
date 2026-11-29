"""Execute generated structured and integer observations with nix-instantiate."""

from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call, version
from layer3_record_dynamic import KINDS as RECORDS, _decode, _valid_input
from layer3_scalar_compiled import INT_RANGES


SCALARS = tuple(INT_RANGES)


@lru_cache(maxsize=1)
def runtime(target):
    if target != "nix":
        raise ValueError(f"unknown Nix observation target: {target}")
    with TemporaryDirectory() as temp:
        return version(target, Path(temp))


def _eval(source, check, inputs):
    wire = json.dumps(inputs, allow_nan=False, separators=(",", ":"))
    guard_input(wire, 65536, "Nix observation arguments")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.nix").write_bytes(source.encode("utf-8"))
        (work / "probe.nix").write_text(
            "{ raw }:\n"
            "let observe = import ./unit.nix; in\n"
            "builtins.map (x:\n"
            f"  let value = observe x; in if {check} then value\n"
            '  else throw "wrong native observation type") (builtins.fromJSON raw)\n',
            encoding="ascii",
        )
        output, _ = call(["nix-instantiate", "--eval", "--strict", "--json", "probe.nix",
                          "--argstr", "raw", wire], work)
    return output


def execute(target, source, kind, inputs):
    """Bind validated data and require target-native list, set, Boolean or integer results."""
    if target != "nix" or kind not in (*RECORDS, *SCALARS):
        raise ValueError(f"{target}: unsupported Nix observation {kind}")
    guard_input(source, 4096, "Nix observation source")
    if len(inputs) > 128:
        raise ValueError("expected at most 128 Nix inputs")
    if kind in RECORDS:
        if any(not _valid_input(kind, value) for value in inputs):
            raise ValueError(f"invalid {kind} input")
        if kind == "outdated":
            check = "builtins.isBool value"
        else:
            member = "isAttrs" if kind == "filter-rows" else "isString"
            check = f"builtins.isList value && builtins.all builtins.{member} value"
        return _decode(_eval(source, check, inputs), kind, len(inputs))

    lo, hi = INT_RANGES[kind]
    if any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError(f"expected in-range {kind} integers")
    boolean = kind == "bounded-predicate"
    dtype, check = (bool, "builtins.isBool value") if boolean else (int, "builtins.isInt value")
    out = _eval(source, check, inputs)
    try:
        values = json.loads(out)
    except ValueError as exc:
        raise ReferenceError("expected a JSON observation array") from exc
    if type(values) is not list or len(values) != len(inputs) or any(type(v) is not dtype for v in values):
        raise ReferenceError("invalid typed Nix observation array")
    return values


def record_controls():
    """Check record thresholds, identity, order, nulls, and native result types."""
    from bled.ingest import read
    from bled.ingest.nix_observations import emit
    from bled.ingest.observe import Plan, lower
    from layer1 import cases
    from layer2 import same
    from layer3_host_scripts import _observations as host_cases
    from layer3_query_scripts import _observations as query_cases

    fixtures = {row["id"]: row["source"] for row in cases()}
    probes = []
    for language in ("sql", "cypher", "sparql", "sas"):
        data, values = query_cases(language)
        probes.extend((language, n, data, want) for n, want in zip(("7", "8", "9"), values, strict=True))
    probes.extend(probe for probe in host_cases() if probe[0] in ("awk", "bash", "make"))
    for language, operand, data, expected in probes:
        plan = lower(read(language, fixtures[language].replace("~", operand)))
        if not same([plan.execute(x) for x in data], expected):
            raise ValueError(f"{language}: Bled disagreed with the Nix fixture")
        code = emit(plan, "nix")
        if not same(execute("nix", code, plan.kind, data), expected):
            raise ValueError(f"{language}: wrong Nix result")
        before, after = (" < ", " <= ") if language == "make" else (f">= {operand}", f"> {operand}")
        mutant = code.replace(before, after)
        if mutant == code or same(execute("nix", mutant, plan.kind, data), expected):
            raise ValueError(f"{language}: comparator fault escaped detection")

    metadata = {"empty-object": {}, "empty-array": [], "text": "a\u2028b"}
    rows = [{"id": "2", "amount": 9, "metadata": metadata}, {"id": "2", "amount": 9, "metadata": metadata},
            {"id": "10", "amount": 8}, {"id": "missing"}, {"id": "null", "amount": None}]
    triples = [["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 9], ["urn:a", "urn:amount", 8]]
    extras = (
        ("filter-rows", [[], rows], [[], rows[:3]], ("in selected", "in builtins.sort (a: b: a.id < b.id) selected")),
        ("graph-nodes", [rows], [["10", "2", "2"]], ("builtins.sort builtins.lessThan ", "")),
        ("bindings", [triples], [["urn:a", "urn:a"]], (") triples;", ") x;")),
    )
    for kind, data, expected, mutation in extras:
        code = emit(Plan(kind, {"op": ">=", "n": 7}), "nix")
        if not same(execute("nix", code, kind, data), expected):
            raise ValueError(f"{kind}: Nix lost row order, shape or duplicates")
        mutant = code.replace(*mutation)
        if mutant == code or same(execute("nix", mutant, kind, data), expected):
            raise ValueError(f"{kind}: Nix missed a record mutation")

    awk = emit(Plan("awk", {"op": ">=", "n": 0, "fieldno": 2, "printno": 1}), "nix")
    text = [["zero -000", "positive +009", "big 99999999999999999999999", "negative -99999999999999999999999"]]
    if execute("nix", awk, "awk", text) != [["zero", "positive", "big"]]:
        raise ValueError("Nix lost signed textual field comparisons")
    build = emit(Plan("outdated", {"prerequisite": "input"}), "nix")
    if execute("nix", build, "outdated", [{}, {"build": None}, {"build": 0, "input": 0}]) != [True, True, False]:
        raise ValueError("Nix lost missing or nullable build behavior")
    _reject_types((("x: {}", "echo-if", [0]), ("x: [ 1 ]", "echo-if", [0]), ("x: 1", "outdated", [{}])))


def scalar_controls():
    """Check signed arithmetic boundaries, fees, invocation limits and native Boolean typing."""
    from bled.ingest.nix_observations import emit
    from bled.ingest.observe import Plan
    from layer2 import same

    cap, maximum = 2**30, 2**31 - 1
    probes = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", {"op": ">", "n": 9, "yes": 2, "no": 600}, [0, 8, 9, 10, maximum], [600, 600, 600, 2, 2]),
        ("bounded-predicate", {"op": ">", "n": -16}, [-16, -15, 0, 15], [False, True, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
    )
    for kind, args, inputs, expected in probes:
        plan = Plan(kind, args)
        if not same([plan.execute(x) for x in inputs], expected):
            raise ValueError(f"{kind}: Bled disagreed with the Nix scalar fixture")
        code = emit(plan, "nix")
        if not same(execute("nix", code, kind, inputs), expected):
            raise ValueError(f"{kind}: wrong Nix scalar boundary")

    changed = emit(Plan("fee", {"op": ">=", "n": 9, "yes": 2, "no": 600}), "nix")
    if execute("nix", changed, "fee", [8, 9, 10]) != [600, 2, 2]:
        raise ValueError("Nix missed the changed fee comparator")
    changed = emit(Plan("counter", {"n": maximum - 1}), "nix")
    if execute("nix", changed, "counter", [cap]) != [cap + maximum - 1]:
        raise ValueError("Nix missed the changed increment operand")
    _reject_types((("x: 1", "bounded-predicate", [1]), ("x: 1.0", "counter", [0]), ("x: true", "fee", [0])))


def _reject_types(fixtures):
    for code, kind, data in fixtures:
        try:
            execute("nix", code, kind, data)
        except ReferenceError:
            continue
        raise ValueError(f"{kind}: incorrect Nix result type passed validation")
