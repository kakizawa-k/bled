"""Lift a verified, pure u32 selection into the existing flow Python writer."""
from bled.decompile import to_python
from . import _base as B
from . import core


def selection_flow(unit, entry):
    """Accept a unary i32 export that returns one of two u32 values on a comparison."""
    core.verify(unit)
    matches = [idx for name, idx in unit.exports if name == entry]
    if len(matches) != 1 or not to_python.is_name(entry):
        raise core.Reject("python.export", "expected one named export usable as a Python function")
    start, sig, locals_, _ = unit.procs[matches[0]]
    if unit.types[sig] != ((core.I32,), (core.I32,)) or locals_:
        raise core.Reject("python.signature", "expected (i32) -> i32 without extra locals")
    end = min((p[0] for p in unit.procs if p[0] > start), default=len(unit.code))
    instructions = [(pc, B.OPS[op][0], arg) for pc, (op, arg, _) in B.predecode(unit.code).items()
                    if start <= pc < end]
    ops = [(op, arg) for _, op, arg in instructions]
    # Consume exactly the select diamond produced by the Wasm lowerer, checking
    # both destinations. An arbitrary conditional jump does not mean select.
    if (len(ops) < 13 or ops[:2] != [("PROC", (1, 1)), ("LSET", 0)] or
            ops[-6:] != [("JZ", instructions[-3][0]), ("DROP", None),
                         ("JMP", instructions[-1][0]), ("SWAP", None), ("DROP", None), ("PRET", None)]):
        raise core.Reject("python.selection", "expected a comparison followed by select and return")
    values = []
    for op, arg in ops[2:6]:
        if op == "PUSH":
            values.append(["c", arg])
        elif (op, arg) == ("LGET", 0):
            values.append(["l", "arg0"])
        else:
            raise core.Reject("python.operand", "expected a u32 constant or argument")
    yes, no, left, right = values
    condition = ops[6:-6]
    if condition[:1] == [("SWAP", None)]:
        left, right = right, left
        condition = condition[1:]
    if condition not in ([("LTU", None)], [("EQ", None)]):
        raise core.Reject("python.comparison", "expected unsigned less-than or equality")
    cmp = ["cmp", "<" if condition[0][0] == "LTU" else "==", left, right]
    proc = {"name": entry, "params": ["arg0"], "steps": [{"op": "return", "v": ["ife", cmp, yes, no]}]}
    return {"main": {"steps": []}, "procs": [proc]}
