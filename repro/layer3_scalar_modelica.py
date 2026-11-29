"""Evaluate the emitted Modelica function with OpenModelica's scripting interface."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.scalar_modelica import KINDS, emit
from layer2_reference import ReferenceError, call
from layer3_conductance_modelica import runtime
from layer3_scalar_compiled import INT_RANGES


def execute(target, source, kind, values):
    if target != "modelica" or kind not in KINDS:
        raise ValueError((target, kind))
    lo, hi = (0, 2**31 - 1) if kind == "predicate" else INT_RANGES[kind]
    if len(values) > 128 or any(type(x) is not int or not lo <= x <= hi for x in values):
        raise ValueError("inputs outside the bounded Modelica integer profile")
    script = ['loadFile("BledObserve.mo");', *(f"BledObserve({x});" for x in values), "getErrorString();"]
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "BledObserve.mo").write_bytes(source.encode())
        (work / "probe.mos").write_bytes(("\n".join(script) + "\n").encode())
        output = call(["omc", "probe.mos"], work)[0].strip().splitlines()
    if len(output) != len(values) + 2 or output[0] != "true" or output[-1] != '""':
        raise ReferenceError(f"unexpected OpenModelica response: {output!r}")
    results = output[1:-1]
    if kind in ("predicate", "bounded-predicate"):
        if any(value not in ("true", "false") for value in results):
            raise ReferenceError("expected a Modelica Boolean")
        return [value == "true" for value in results]
    if any(not re.fullmatch(r"-?(?:0|[1-9][0-9]*)", value) for value in results):
        raise ReferenceError("expected a Modelica Integer")
    return list(map(int, results))


def controls():
    limit = 2**31 - 1
    probes = (
        ("predicate", {"op": ">=", "n": limit}, [0, limit-1, limit], [False, False, True]),
        ("predicate", {"op": ">", "n": limit}, [limit], [False]),
        ("bounded-predicate", {"op": ">", "n": 0}, [-16, -1, 0, 1, 15], [False, False, False, True, True]),
        ("fee", {"op": ">", "n": 9, "yes": 2, "no": 8}, [8, 9, 10], [8, 8, 2]),
        ("counter", {"n": limit}, [2**30], [3221225471]),
        ("subtract", {"n": limit}, [-2**30], [-3221225471]),
        ("invocations", {"n": 256}, [0, 256], [0, 65536]),
    )
    for kind, args, values, expected in probes:
        if execute("modelica", emit(Plan(kind, args), "modelica"), kind, values) != expected:
            raise ValueError(f"incorrect Modelica {kind} boundary")
    for kind, wrong in (("predicate", Plan("counter", {"n": 1})),
                        ("subtract", Plan("predicate", {"op": ">", "n": 1}))):
        try:
            execute("modelica", emit(wrong, "modelica"), kind, [1])
        except ReferenceError:
            continue
        raise ValueError(f"accepted a wrong Modelica {kind} result type")
