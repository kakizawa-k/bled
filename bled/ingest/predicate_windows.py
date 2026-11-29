"""Emit typed comparisons for SQL Server and Power Query M."""


TARGETS = ("tsql", "powerquery")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Emit a comparison for a nonnegative Int32 amount, or return None."""
    if target not in TARGETS or plan.kind != "predicate" or plan.args.keys() != {"n", "op"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">", ">="):
        return None
    if target == "tsql":
        return ("SELECT CONVERT(bit, CASE\n"
                f"    WHEN @amount {op} {n} THEN 1\n"
                "    ELSE 0\nEND) AS matched;\n")
    return ("(amount as number) as logical =>\n"
            f"    if Number.IsNaN(amount) or amount < 0 or amount > {MAX_AMOUNT}\n"
            "        or Number.RoundDown(amount) <> amount then\n"
            "        error \"expected a nonnegative Int32 amount\"\n"
            f"    else Int32.From(amount) {op} {n}\n")
