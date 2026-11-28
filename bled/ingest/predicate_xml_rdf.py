"""Scalar integer predicates as XQuery and SPARQL queries."""


TARGETS = ("xquery", "sparql")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Emit a boolean query whose caller supplies a nonnegative int32 amount."""
    if plan.kind != "predicate" or target not in TARGETS:
        return None
    if plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None

    if target == "xquery":
        return f"declare variable $amount as xs:integer external;\n$amount {operator} {threshold}\n"
    return f"ASK WHERE {{ FILTER(?amount {operator} {threshold}) }}\n"
