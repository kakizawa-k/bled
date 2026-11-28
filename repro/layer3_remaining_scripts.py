"""Exercise emitted script observations with independent boundary expectations."""

from bled.ingest import read
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from layer1 import cases
from layer2 import same
from layer2_reference import ReferenceError
from layer3_domains import execute, runtime


def _probe_cases():
    fees = [0, 8, 9, 10, 2**31 - 1]
    buffers = [-(2**31), -1, 0, 7, 2**31 - 1]
    decimals = ["9999999999999999.99", "-9999999999999999.99", "10000000000000000.00",
                "0.0100", "0.0101", "-000.000000"]
    for lang in ("dax", "powerquery"):
        yield lang, "9", fees, [6, 6, 0, 0, 0], True
    yield "cuda", "9", [dict(buffer=buffers, lanes=2, groups=1)], [[9, 9, 0, 7, 2**31 - 1]], True
    yield "metal", "9", [dict(buffer=buffers, lanes=2, groups=2)], [[9, 9, 9, 9, 2**31 - 1]], True
    for lang in ("rpg", "pli"):
        yield lang, "18", decimals, [True, True, False, True, False, True], True
    yield "cobol", "9", ["0", "0.004999", "0.005", "12.345", "999999999.994", "999999999.995"], [
        "0.00", "0.00", "0.01", "12.35", "999999999.99", "overflow"], False
    yield "openqasm", "9", [0, 8, 9, 256], [[0, 0], [0, 0], [0, "out-of-range"], [0, "out-of-range"]], False


def _mutate(target, kind, code, inputs, expected):
    changes = {
        "fee": (">= 9", "> 9"),
        "grid-store": ("lanes * groups", "lanes"),
        "rounded": ('>= "5"', '> "5"'),
        "quantum": ("x < 9", "x <= 9"),
        "decimal-fit": (("scaled = int(", "scaled = float(") if target == "python"
                        else ("scaled = BigInt(", "scaled = Number(")),
    }.get(kind)
    if changes is None:
        return
    changed = code.replace(*changes)
    if changed == code or same(execute(target, changed, kind, inputs), expected):
        raise ValueError(f"{target}: {kind} fault escaped detection")


def _refuse(target, kind, code, plan):
    probes = {
        "fee": [True, 1.5, -1, 2**31],
        "block-store": [dict(buffer=[0] * 4, lanes=2, groups=2)],
        "grid-store": [dict(buffer=[0] * 3, lanes=2, groups=2), dict(buffer=[0], lanes=1, groups=0)],
        "rounded": ["0.005\n", "-1", "1e2"],
        "quantum": [-1, 257, True],
        "decimal-fit": ["0.01\n", "1e2", 12],
    }
    for bad in probes[kind]:
        # The script fee ABI takes nonnegative int32 amounts. The other
        # cases are rejection paths of the corresponding Bled observations.
        if kind != "fee":
            try:
                plan.execute(bad)
            except ValueError:
                pass
            else:
                raise ValueError(f"{kind}: Bled accepted a rejection probe")
        try:
            execute(target, code, kind, [bad])
        except ReferenceError:
            continue
        raise ValueError(f"{target}: {kind} accepted an invalid input")


def controls(kinds=None):
    """Check third source variants, precision and simulation limits, and faults."""
    sources = {row["id"]: row["source"] for row in cases()}
    for lang, replacement, inputs, expected, both in _probe_cases():
        unit = read(lang, sources[lang].replace("~", replacement))
        plan = lower(unit)
        kind = plan.kind
        if kinds is not None and kind not in kinds:
            continue
        if not same([plan.execute(x) for x in inputs], expected):
            raise ValueError(f"{lang}: third input variant disagrees with the oracle")
        for target in (("python", "javascript") if both else ("javascript",)):
            code = export_unit(unit, target)
            if not same(execute(target, code, kind, inputs), expected):
                raise ValueError(f"{lang} -> {target}: third input variant disagrees")
            _mutate(target, kind, code, inputs, expected)
            _refuse(target, kind, code, plan)
