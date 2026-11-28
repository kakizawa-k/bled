"""Measure generated Bash and CMake integer and Boolean programs."""

from functools import lru_cache
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from bled.measure.memcap import guard_input
from layer2_reference import ReferenceError, call
from layer3_predicate_build import runtime
from layer3_scalar_compiled import INT_RANGES


TARGETS = ("bash", "cmake")
KINDS = tuple(INT_RANGES)
DECIMAL = re.compile(r"0|-?[1-9][0-9]*")


@lru_cache(maxsize=512)
def _observe(target, source, kind, amount):
    with TemporaryDirectory() as temp:
        path = Path(temp)
        if target == "bash":
            (path / "observe.sh").write_bytes(source.encode("utf-8"))
            command = ["bash", "--noprofile", "--norc", "-p", "observe.sh", amount]
            prefix = ""
        else:
            (path / "observe.cmake").write_bytes(source.encode("utf-8"))
            command = ["cmake", f"-Damount:STRING={amount}", "-P", "observe.cmake"]
            prefix = "-- "
        output, _ = call(command, path)

    boolean = kind == "bounded-predicate"
    marker = prefix + ("BLED_BOOLEAN=" if boolean else "BLED_INTEGER=")
    rows = output.splitlines()
    if len(rows) != 1 or not rows[0].startswith(marker):
        raise ReferenceError(f"{target}: expected one observation of type {kind}")
    value = rows[0][len(marker):]
    if boolean and value in ("true", "false"):
        return value == "true"
    if not boolean and len(value) <= 20 and DECIMAL.fullmatch(value):
        n = int(value)
        if -(2**63) <= n < 2**63:
            return n
    raise ReferenceError(f"{target}: invalid typed observation")


def execute(target, source, kind, inputs):
    """Run the standalone script with bounded integer arguments."""
    if target not in TARGETS or kind not in KINDS:
        raise ValueError(f"{target}: unsupported integral observation {kind}")
    guard_input(source, 4096, "integral script source")
    lo, hi = INT_RANGES[kind]
    if len(inputs) > 128 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError(f"expected at most 128 in-range {kind} inputs")
    return [_observe(target, source, kind, str(x)) for x in inputs]


def controls():
    """Check wide signed arithmetic, decimal validation and strict result tags."""
    from bled.ingest.observe import Plan
    from bled.ingest.scalar_build import emit
    from layer2 import same

    cap, maximum = 2**30, 2**31 - 1
    fee_args = {"op": ">", "n": 9, "yes": 2, "no": 600}
    probes = (
        ("subtract", {"n": maximum}, [-cap, 0, cap], [-cap - maximum, -maximum, cap - maximum]),
        ("counter", {"n": maximum}, [-cap, 0, cap], [maximum - cap, maximum, maximum + cap]),
        ("fee", fee_args, [0, 8, 9, 10, maximum], [600, 600, 600, 2, 2]),
        ("bounded-predicate", {"op": ">", "n": -16}, [-16, -15, 0, 15], [False, True, True, True]),
        ("invocations", {"n": 256}, [0, 1, 255, 256], [0, 256, 65280, 65536]),
    )
    for target in TARGETS:
        for kind, args, inputs, expected in probes:
            plan = Plan(kind, args)
            if not same([plan.execute(x) for x in inputs], expected):
                raise ValueError(f"{kind}: Bled disagreed with its signed probe")
            if not same(execute(target, emit(plan, target), kind, inputs), expected):
                raise ValueError(f"{target}: wrong {kind} boundary result")

        changed = emit(Plan("fee", {**fee_args, "op": ">="}), target)
        if execute(target, changed, "fee", [8, 9, 10]) != [600, 2, 2]:
            raise ValueError(f"{target}: missed the changed fee comparison")
        zero = emit(Plan("counter", {"n": 0}), target)
        for raw, expected in (("-000000009", -9), ("+000000010", 10), ("-000", 0)):
            if _observe(target, zero, "counter", raw) != expected:
                raise ValueError(f"{target}: signed digits were not parsed as decimal")
        for raw in ("1+2", "2.0", "0x08", "1;2", "$(printf 1)", str(cap + 1), "12345678901"):
            try:
                _observe(target, zero, "counter", raw)
            except ReferenceError:
                continue
            raise ValueError(f"{target}: malformed decimal argument was accepted")

        boolean = emit(Plan("bounded-predicate", {"op": ">=", "n": 0}), target)
        for source, kind in ((zero, "bounded-predicate"), (boolean, "counter"),
                             (boolean.replace("BLED_BOOLEAN=true", "BLED_BOOLEAN=1"), "bounded-predicate")):
            try:
                execute(target, source, kind, [0])
            except ReferenceError:
                continue
            raise ValueError(f"{target}: incorrect native {kind} type passed validation")
