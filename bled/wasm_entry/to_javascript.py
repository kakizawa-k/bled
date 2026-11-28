"""Write a standalone ES module from the pure u32 flow produced by selection_flow."""
import json

from .core import Reject


def _expression(node):
    match node:
        case ["c", int(value)] if type(value) is int and 0 <= value < 2**32:
            return str(value)
        case ["l", name]:
            return name
        case ["bin", "-", left, right]:
            return f"({_expression(left)} - {_expression(right)})"
        case ["bin", "%", value, ["c", 4294967296]]:
            # JS remainder can be negative. Unsigned right shift by zero is ToUint32.
            return f"({_expression(value)} >>> 0)"
        case ["cmp", op, left, right] if op in ("<", "=="):
            operator = "<" if op == "<" else "==="
            return f"({_expression(left)} {operator} {_expression(right)})"
        case ["ife", test, yes, no]:
            return f"({_expression(test)} ? {_expression(yes)} : {_expression(no)})"
    raise Reject("javascript.expression", "unsupported lifted expression")


def to_javascript(flow):
    """Local identifiers are assigned by the lifter. Preserve the Wasm export as a module name."""
    proc, = flow["procs"]
    lines = [f"function lifted({', '.join(proc['params'])}) {{"]
    for step in proc["steps"]:
        match step:
            case {"op": "set", "to": target, "v": value}:
                lines.append(f"  const {target} = {_expression(value)};")
            case {"op": "return", "v": value}:
                lines.append(f"  return {_expression(value)};")
            case _:
                raise Reject("javascript.step", "unsupported lifted statement")
    lines += ["}", "", f"export {{ lifted as {json.dumps(proc['name'])} }};"]
    return "\n".join(lines) + "\n"
