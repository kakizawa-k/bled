"""Emit bounded scalar observations in T-SQL and Power Query M.

Integer operands use bigint or Int64 and physical operands use binary64.
The result is an integer, binary64, or a Boolean according to the plan.
The caller is responsible for the scalar profile's bounded input domain.
"""

from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = ("tsql", "powerquery")


def _expression(plan, target, operand):
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        if kind in REAL:
            if target == "tsql":
                return f"{operand} * CONVERT(float(53), {n})"
            return f"Value.Multiply({operand}, {n}.0, Precision.Double)"
        return f"{operand} {ARITHMETIC[kind]} {n}"

    op = args.get("op")
    if op not in (">", ">="):
        return None
    comparison = f"{operand} {op} {n}"
    if kind == "bounded-predicate":
        if args.keys() != {"n", "op"} or n > 15:
            return None
        return f"CASE WHEN {comparison} THEN 1 ELSE 0 END" if target == "tsql" else comparison
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(value) is not int or not 0 <= value < 2**31 for value in (yes, no)):
        return None
    if target == "tsql":
        return f"CASE WHEN {comparison} THEN {yes} ELSE {no} END"
    return f"if {comparison} then {yes} else {no}"


def emit(plan, target):
    """Return a native query or function using one independently bound amount."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    expression = _expression(plan, target, "@amount" if target == "tsql" else "x")
    if expression is None:
        return None
    real, boolean = plan.kind in REAL, plan.kind == "bounded-predicate"
    if target == "tsql":
        dtype = "float(53)" if real else "bit" if boolean else "bigint"
        return f"SELECT CONVERT({dtype}, {expression}) AS observed;\n"

    dtype = "logical" if boolean else "number"
    conversion = "Double.From" if real else "Int64.From"
    result = expression if boolean else f"{conversion}({expression})"
    binding = f"{conversion}(amount)"
    if not real:
        binding = ("if Number.IsNaN(amount) or Number.RoundDown(amount) <> amount "
                   f'then error "expected an integral amount" else {binding}')
    return f"(amount as number) as {dtype} =>\n    let x = {binding}\n    in {result}\n"
