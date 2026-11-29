"""Emit scalar functions with int64, binary64, and native logical results."""

from .domain_export import ARITHMETIC as LEGACY_FORTRAN, _scalar
from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = ("fortran", "csharp")


def _operand(plan):
    args = plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if plan.kind in ARITHMETIC:
        if args.keys() != {"n"} or (plan.kind == "invocations" and not 1 <= n <= 256):
            return None
        return ARITHMETIC[plan.kind], n

    op = args.get("op")
    if op not in (">", ">="):
        return None
    if plan.kind == "bounded-predicate":
        return (op, n) if args.keys() == {"n", "op"} and n <= 15 else None
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    if any(type(args[key]) is not int or not 0 <= args[key] < 2**31 for key in ("yes", "no")):
        return None
    return op, n


def _fortran(plan, operator, threshold):
    if plan.kind in LEGACY_FORTRAN:
        # Keep the exact bytes of the existing four Fortran observations.
        return _scalar(plan.kind, threshold, "fortran")
    expression = f"x {operator} {threshold}_int64"
    dtype = "logical" if plan.kind == "bounded-predicate" else "integer(int64)"
    if plan.kind == "fee":
        yes, no = plan.args["yes"], plan.args["no"]
        statement = (f"    if ({expression}) then\n      y = {yes}_int64\n"
                     f"    else\n      y = {no}_int64\n    end if\n")
    else:
        statement = f"    y = {expression}\n"
    return ("module observation\n  use iso_fortran_env, only: int64\n  implicit none\ncontains\n"
            f"  pure {dtype} function observe(x) result(y)\n"
            "    integer(int64), intent(in) :: x\n" + statement +
            "  end function\nend module\n")


def _csharp(plan, operator, threshold):
    operand = "double" if plan.kind in REAL else "long"
    result = "bool" if plan.kind == "bounded-predicate" else operand
    constant = f"{threshold}.0" if plan.kind in REAL else f"{threshold}L"
    expression = f"x {operator} {constant}"
    if plan.kind == "fee":
        expression += f" ? {plan.args['yes']}L : {plan.args['no']}L"
    return ("public static class Observation\n{\n"
            f"    public static {result} Observe({operand} x)\n"
            "    {\n"
            f"        return {expression};\n"
            "    }\n}\n")


def emit(plan, target):
    """Render one standalone typed observation function."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    operands = _operand(plan)
    if operands is None:
        return None
    return (_fortran if target == "fortran" else _csharp)(plan, *operands)
