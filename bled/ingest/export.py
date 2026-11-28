"""Emit a target-language fragment from the operands of a bounded Bled unit."""
from . import collection_profiles
from ._target_syntax import TARGETS
from .observe import Unsupported, lower
from .domain_export import emit_observation


def export_unit(unit, target):
    """Emit one observation in the target's native calling or simulation context."""
    if target not in TARGETS:
        raise Unsupported(f"unknown output language: {target}")
    plan = lower(unit)
    if plan.kind in collection_profiles.KINDS:
        output = collection_profiles.emit(plan.kind, plan.args, target)
        if output is None:
            raise Unsupported(f"{target} has no output for {plan.kind}")
        return output
    if plan.kind == "predicate":
        from . import predicate_machine, predicate_queries, predicate_xml_rdf
        for writer in (predicate_queries.emit, predicate_machine.emit, predicate_xml_rdf.emit):
            output = writer(plan, target)
            if output is not None:
                return output
    if target in ("x86", "arm", "riscv") and plan.kind in ("subtract", "counter", "fee", "bounded-predicate", "invocations"):
        from .scalar_machine import emit
        output = emit(plan, target)
        if output is not None:
            return output
    native_kind = TARGETS[target][0]
    profile = target if native_kind == plan.kind else unit["language"]
    _, operand, fixed, syntax = TARGETS[profile]
    args = dict(plan.args)
    value = args.pop(operand)
    if "op" in args:
        op = args.pop("op")
        if op not in (">", ">="):
            raise Unsupported("unsupported comparison")
        syntax = syntax.replace("{OP}", op).replace("{XML_OP}", "&gt;" + op[1:])
        syntax = syntax.replace("{SHELL_OP}", "-ge" if op == ">=" else "-gt")
    if args != fixed:
        raise Unsupported(f"{profile} requires fixed profile operands {fixed!r}")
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
    if native_kind == plan.kind:
        return syntax.replace("{VALUE}", str(value))
    emitted = emit_observation(plan, target)
    if emitted is None:
        raise Unsupported(f"{target} has no output for {plan.kind}")
    return emitted
