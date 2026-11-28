"""Write bounded integer predicates as a COBOL program or a Nix function."""


TARGETS = ("cobol", "nix")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Emit one stdin-driven COBOL program or typed Nix predicate."""
    if target not in TARGETS or plan.kind != "predicate" or plan.args.keys() != {"op", "n"}:
        return None
    operator, threshold = plan.args["op"], plan.args["n"]
    if operator not in (">", ">=") or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        return None
    if target == "nix":
        return (
            "amount:\n"
            f"  if builtins.isInt amount && amount >= 0 && amount <= {MAX_AMOUNT} then\n"
            f"    amount {operator} {threshold}\n"
            '  else throw "expected a nonnegative int32"\n'
        )
    return (
        "identification division.\n"
        "program-id. bled-predicate.\n"
        "data division.\n"
        "working-storage section.\n"
        "01 raw-value pic x(64).\n"
        "01 input-length binary-long.\n"
        "01 candidate pic 9(10) comp-5.\n"
        "01 amount binary-long signed.\n"
        "procedure division.\n"
        "    accept raw-value\n"
        "    compute input-length = function length(function trim(raw-value trailing))\n"
        "    if input-length < 1 or input-length > 10\n"
        "        move 2 to return-code\n"
        "        goback\n"
        "    end-if\n"
        "    if raw-value(1:input-length) is not numeric\n"
        "        move 2 to return-code\n"
        "        goback\n"
        "    end-if\n"
        "    compute candidate = function numval(raw-value(1:input-length))\n"
        f"    if candidate > {MAX_AMOUNT}\n"
        "        move 2 to return-code\n"
        "        goback\n"
        "    end-if\n"
        "    move candidate to amount\n"
        f"    if amount {operator} {threshold}\n"
        '        display "1"\n'
        "    else\n"
        '        display "0"\n'
        "    end-if\n"
        "    goback.\n"
    )
