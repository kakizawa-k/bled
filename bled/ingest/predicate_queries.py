"""Scalar integer predicates as parameterized SQL, XPath, or an AWK program."""


TARGETS = ("sql", "xpath", "awk")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Emit a comparison for one nonnegative int32 input."""
    if plan.kind != "predicate" or target not in TARGETS:
        return None
    if plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None

    if target == "sql":
        return f"SELECT :amount {operator} {threshold};\n"
    if target == "xpath":
        return f"$amount {operator} {threshold}\n"
    return f"{{ print (($1 + 0) {operator} {threshold} ? 1 : 0) }}\n"
