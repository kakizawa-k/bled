"""Emit typed standalone scalar functions in Swift and TypeScript.

Swift uses Int64, Double and Bool. TypeScript numbers represent every
integer exactly in the bounded scalar profiles, and predicates return
Boolean. Physical measurements use binary64 in both languages.
"""

from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = ("swift", "typescript")


def _expression(plan):
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        value = f"{n}.0" if kind in REAL else str(n)
        return f"x {ARITHMETIC[kind]} {value}"

    op = args.get("op")
    if op not in (">", ">="):
        return None
    comparison = f"x {op} {n}"
    if kind == "bounded-predicate":
        return comparison if args.keys() == {"n", "op"} and n <= 15 else None
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(amount) is not int or not 0 <= amount < 2**31 for amount in (yes, no)):
        return None
    return f"{comparison} ? {yes} : {no}"


def emit(plan, target):
    """Return the target function for the seven bounded scalar profiles."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    expression = _expression(plan)
    if expression is None:
        return None
    boolean = plan.kind == "bounded-predicate"
    if target == "swift":
        dtype = "Double" if plan.kind in REAL else "Int64"
        result = "Bool" if boolean else dtype
        return f"public func observe(_ x: {dtype}) -> {result} {{\n    return {expression}\n}}\n"
    result = "boolean" if boolean else "number"
    return f"export function observe(x: number): {result} {{\n    return {expression};\n}}\n"
