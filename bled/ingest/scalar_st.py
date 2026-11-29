"""Emit bounded scalar observations as IEC Structured Text functions."""

from .scalar_compiled import ARITHMETIC, KINDS as SCALAR_KINDS, REAL


TARGET = "st"
KINDS = SCALAR_KINDS - REAL


def emit(plan, target):
    """Produce a LINT-to-LINT or LINT-to-BOOL function for the scalar ABI."""
    kind, args = plan.kind, plan.args
    if target != TARGET or kind not in KINDS:
        return None
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        operation = ARITHMETIC[kind]
    else:
        operation = args.get("op")
        if operation not in (">", ">="):
            return None
        if kind == "bounded-predicate" and (args.keys() != {"n", "op"} or n > 15):
            return None
        if kind == "fee":
            if args.keys() != {"n", "op", "yes", "no"}:
                return None
            if any(type(args[k]) is not int or not 0 <= args[k] < 2**31 for k in ("yes", "no")):
                return None

    expression = f"x {operation} LINT#{n}"
    dtype = "BOOL" if kind == "bounded-predicate" else "LINT"
    if kind == "fee":
        body = (f"  IF {expression} THEN\n    BledObserve := LINT#{args['yes']};\n"
                f"  ELSE\n    BledObserve := LINT#{args['no']};\n  END_IF;\n")
    else:
        body = f"  BledObserve := {expression};\n"
    return f"FUNCTION BledObserve : {dtype}\nVAR_INPUT\n  x : LINT;\nEND_VAR\n{body}END_FUNCTION\n"
