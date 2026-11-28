"""Emit an Alloy predicate over a single nonnegative Int input."""

KINDS = ("predicate",)
TARGETS = ("alloy",)
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    if target not in TARGETS or plan.kind not in KINDS or plan.args.keys() != {"op", "n"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">", ">="):
        return None
    return f"pred matches[amount: Int] {{ amount {op} {n} }}\n"
