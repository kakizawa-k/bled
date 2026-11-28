"""Scalar integer predicates as runnable database queries or routines."""


TARGETS = ("plsql", "cypher", "plpgsql")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Emit a comparison for a nonnegative int32 amount."""
    if plan.kind != "predicate" or target not in TARGETS:
        return None
    if plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None

    if target == "plsql":
        return (
            "DECLARE\n"
            "  amount PLS_INTEGER := :amount;\n"
            "  decision BOOLEAN;\n"
            "BEGIN\n"
            f"  decision := amount {operator} {threshold};\n"
            "  IF decision THEN\n"
            "    :matched := 1;\n"
            "  ELSIF NOT decision THEN\n"
            "    :matched := 0;\n"
            "  ELSE\n"
            "    :matched := NULL;\n"
            "  END IF;\n"
            "END;\n"
            "/\n"
        )
    if target == "cypher":
        return f"RETURN $amount {operator} {threshold} AS matched\n"
    return (
        "CREATE FUNCTION pg_temp.bled_predicate(amount integer) RETURNS boolean\n"
        "LANGUAGE plpgsql AS $bled$\n"
        "BEGIN\n"
        f"  RETURN amount {operator} {threshold};\n"
        "END;\n"
        "$bled$;\n"
    )
