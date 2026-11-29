"""Lift a verified, pure u32 selection into the existing flow Python writer."""
from bled.decompile import to_python
from . import _base as B
from . import core


def selection_flow(unit, entry):
    """Lift a straight-line u32 stack program, recognizing only the lowerer's select branches."""
    core.verify(unit)
    matches = [idx for name, idx in unit.exports if name == entry]
    if len(matches) != 1 or not to_python.is_name(entry):
        raise core.Reject("python.export", "expected one named export usable as a Python function")
    start, sig, locals_, _ = unit.procs[matches[0]]
    inputs, outputs = unit.types[sig]
    if inputs not in ((core.I32,), (core.I32, core.I32)) or outputs != (core.I32,) or locals_:
        raise core.Reject("python.signature", "expected one or two i32 arguments, one i32 result and no extra locals")
    end = min((p[0] for p in unit.procs if p[0] > start), default=len(unit.code))
    code = [(pc, B.OPS[op][0], arg) for pc, (op, arg, _) in B.predecode(unit.code).items() if start <= pc < end]
    ops = [(op, arg) for _, op, arg in code]
    prologue = [("PROC", (len(inputs), 1))] + [("LSET", i) for i in reversed(range(len(inputs)))]
    if ops[:len(prologue)] != prologue or ops[-1] != ("PRET", None):
        raise core.Reject("python.selection", "unexpected procedure prologue or return")

    params = [f"arg{i}" for i in range(len(inputs))]
    slots = [["l", name] for name in params]
    stack, steps = [], []

    def push_value(expression):
        # Materialize each computed value once. DUP and writes back to argument
        # slots can then reuse it without changing its meaning or duplicating work.
        name = f"value{len(steps)}"
        steps.append({"op": "set", "to": name, "v": expression})
        stack.append(["l", name])

    i = len(prologue)
    while i < len(ops) - 1:
        op, arg = ops[i]
        if op == "PUSH":
            stack.append(["c", arg])
        elif op == "LGET":
            stack.append(slots[arg])
        elif op == "LSET":
            slots[arg] = stack.pop()
        elif op == "DUP":
            stack.append(stack[-1])
        elif op == "SWAP":
            stack[-1], stack[-2] = stack[-2], stack[-1]
        elif op in ("LTU", "EQ", "SUB"):
            right, left = stack.pop(), stack.pop()
            if op == "SUB":
                # Wasm i32 subtraction wraps even when Rust subsequently clamps the result.
                push_value(["bin", "%", ["bin", "-", left, right], ["c", 2**32]])
            else:
                comparison = ["cmp", "<" if op == "LTU" else "==", left, right]
                push_value(["ife", comparison, ["c", 1], ["c", 0]])
        elif op == "JZ" and i + 5 < len(ops) and ops[i:i+5] == [
                ("JZ", code[i+3][0]), ("DROP", None), ("JMP", code[i+5][0]), ("SWAP", None), ("DROP", None)]:
            condition, no, yes = stack.pop(), stack.pop(), stack.pop()
            push_value(["ife", condition, yes, no])
            i += 4
        else:
            raise core.Reject("python.selection", f"unsupported instruction or branch at {code[i][0]}: {op}")
        i += 1
    if len(stack) != 1:
        raise core.Reject("python.selection", "expected one result at return")
    steps.append({"op": "return", "v": stack[0]})
    proc = {"name": entry, "params": params, "steps": steps}
    return {"main": {"steps": []}, "procs": [proc]}
