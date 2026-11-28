"""Emit a target-language fragment from the operands of a bounded Bled unit."""
from ._target_syntax import TARGETS
from .observe import Unsupported, lower


def export_unit(unit, target):
    """Emit one observation in the target's native calling or simulation context."""
    if target not in TARGETS:
        raise Unsupported(f"unknown output language: {target}")
    plan = lower(unit)
    kind, operand, fixed, syntax = TARGETS[target]
    if plan.kind != kind:
        raise Unsupported(f"{target} profile observes {kind}, input observes {plan.kind}")
    args = dict(plan.args)
    value = args.pop(operand)
    if "op" in args:
        op = args.pop("op")
        if op not in (">", ">="):
            raise Unsupported("unsupported comparison")
        syntax = syntax.replace("{OP}", op).replace("{XML_OP}", "&gt;" + op[1:])
        syntax = syntax.replace("{SHELL_OP}", "-ge" if op == ">=" else "-gt")
    if args != fixed:
        raise Unsupported(f"{target} requires fixed profile operands {fixed!r}")
    if operand in {"wire", "contact", "prerequisite"}:
        names = {"wire": ("d", "alt"), "contact": ("Start", "Enable"),
                 "prerequisite": ("input", "source")}
        allowed = value in names[operand]
    elif operand == "real":
        allowed = type(value) is float and 1.0 <= value <= 9.0
    else:
        allowed = type(value) is int and 1 <= value <= 9
    if not allowed:
        raise Unsupported(f"{operand} outside bounded target profile")
    return syntax.replace("{VALUE}", str(value))
