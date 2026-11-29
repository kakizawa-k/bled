"""Write bounded scalar observations as SQLite, XPath 1.0, and GNU AWK."""


ARITHMETIC = {"subtract": "-", "counter": "+", "current": "*", "derivative": "*"}
VALUES = {"fee", "bounded-predicate", "invocations"}


def emit(plan, target):
    """Bind input as :x, $x, or one number per input line, respectively."""
    kind, args = plan.kind, plan.args
    if not (target in ("xpath", "awk") and kind in ARITHMETIC
            or target in ("sql", "xpath", "awk") and kind in VALUES):
        return None

    n = args.get("n")
    lo, hi = {"bounded-predicate": (-16, 15), "invocations": (1, 256)}.get(kind, (0, 2**31 - 1))
    if type(n) is not int or not lo <= n <= hi:
        return None
    x = {"sql": ":x", "xpath": "$x", "awk": "($1 + 0)"}[target]
    if kind in ARITHMETIC or kind == "invocations":
        if args.keys() != {"n"}:
            return None
        operator = ARITHMETIC.get(kind, "*")
        constant = f"{n}.0" if kind in ("current", "derivative") else str(n)
        expression = f"{x} {operator} {constant}"
    else:
        fields = {"n", "op", "yes", "no"} if kind == "fee" else {"n", "op"}
        operator = args.get("op")
        if args.keys() != fields or operator not in (">", ">="):
            return None
        expression = f"{x} {operator} {n}"
        if kind == "fee":
            yes, no = args["yes"], args["no"]
            if any(type(value) is not int or not 0 <= value < 2**31 for value in (yes, no)):
                return None
            if target == "sql":
                expression = f"CASE WHEN {expression} THEN {yes} ELSE {no} END"
            elif target == "xpath":
                expression = f"{no} + number({expression}) * ({yes - no})"
            else:
                expression = f"({expression}) ? {yes} : {no}"

    if target == "sql":
        return f"SELECT {expression};\n"
    if target == "xpath":
        return f"{expression}\n"
    if kind == "bounded-predicate":
        return f'{{ print (({expression}) ? "true" : "false") }}\n'
    return f'{{ printf "%.17g\\n", ({expression}) }}\n'
