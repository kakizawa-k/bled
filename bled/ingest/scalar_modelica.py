"""Export a bounded scalar calculation as a pure Modelica function."""

from .scalar_compiled import ARITHMETIC

KINDS = ("predicate", "bounded-predicate", "fee", "subtract", "counter", "invocations")


def emit(plan, target):
    kind, args = plan.kind, plan.args
    if target != "modelica" or kind not in KINDS:
        return None
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        expression = f"x {ARITHMETIC[kind]} {n}"
    else:
        fields = {"n", "op", "yes", "no"} if kind == "fee" else {"n", "op"}
        if args.keys() != fields or args["op"] not in (">", ">=") or (kind == "bounded-predicate" and n > 15):
            return None
        expression = f"x {args['op']} {n}"
        if kind == "fee":
            yes, no = args["yes"], args["no"]
            if any(type(v) is not int or not 0 <= v < 2**31 for v in (yes, no)):
                return None
            expression = f"if {expression} then {yes} else {no}"
    result = "Boolean" if kind in ("predicate", "bounded-predicate") else "Integer"
    return ("pure function BledObserve\n"
            "  input Integer x;\n"
            f"  output {result} y;\n"
            "algorithm\n"
            f"  y := {expression};\n"
            "end BledObserve;\n")
