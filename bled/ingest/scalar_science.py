"""Emit standalone scalar functions in R, Julia and MATLAB-compatible syntax.

R and MATLAB-compatible numeric inputs and outputs use binary64. Whole-number
profiles stay within the exact integer range of that representation. Julia
uses Int64 for those profiles. Predicates return native Boolean values.
"""

from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = ("r", "julia", "matlab")


def _expression(plan):
    args = plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if plan.kind in ARITHMETIC:
        if args.keys() != {"n"} or (plan.kind == "invocations" and not 1 <= n <= 256):
            return None
        constant = f"{n}.0" if plan.kind in REAL else str(n)
        return f"x {ARITHMETIC[plan.kind]} {constant}"
    op = args.get("op")
    if op not in (">", ">="):
        return None
    if plan.kind == "bounded-predicate":
        return f"x {op} {n}" if args.keys() == {"n", "op"} and n <= 15 else None
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    if any(type(args[key]) is not int or not 0 <= args[key] < 2**31 for key in ("yes", "no")):
        return None
    return f"x {op} {n}"


def emit(plan, target):
    """Render one native function, preserving the bounded operation and result type."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    expression = _expression(plan)
    if expression is None:
        return None
    fee = plan.kind == "fee"
    if fee:
        yes, no = plan.args["yes"], plan.args["no"]
    if target == "r":
        value = f"if ({expression}) {yes} else {no}" if fee else expression
        return f"observe <- function(x) {{\n  {value}\n}}\n"
    if target == "julia":
        operand = "Float64" if plan.kind in REAL else "Int64"
        value = f"{expression} ? Int64({yes}) : Int64({no})" if fee else expression
        return f"observe(x::{operand}) = {value}\n"
    if fee:
        body = f"  if {expression}\n    value = {yes};\n  else\n    value = {no};\n  end\n"
    else:
        body = f"  value = {expression};\n"
    return "function value = observe(x)\n" + body + "end\n"
