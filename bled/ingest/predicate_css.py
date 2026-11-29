"""Emit a CSS computed integer and opacity for an amount comparison."""

KINDS = ("predicate", "bounded-predicate")
TARGETS = ("css",)
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    if target not in TARGETS or plan.kind not in KINDS or plan.args.keys() != {"op", "n"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    low, high = (-16, 15) if plan.kind == "bounded-predicate" else (0, MAX_AMOUNT)
    if type(n) is not int or not low <= n <= high or op not in (">", ">="):
        return None
    # The input is integral. At equality the inclusive form adds one to the
    # difference. Saturating that difference yields exactly zero or one.
    offset = 1 if op == ">=" else 0
    return ("@property --matches {\n"
            "  syntax: '<integer>';\n"
            "  inherits: false;\n"
            "  initial-value: -1;\n"
            "}\n"
            ".amount {\n"
            f"  --matches: clamp(0, var(--amount) - {n} + {offset}, 1);\n"
            "  opacity: var(--matches);\n"
            "}\n")
