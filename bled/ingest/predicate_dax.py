"""Emit a standalone typed predicate query for an Excel DAX Data Model."""


TARGET = "dax"
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    """Select one Boolean per row of a model's PredicateInputs table."""
    if target != TARGET or plan.kind != "predicate" or plan.args.keys() != {"n", "op"}:
        return None
    threshold, operator = plan.args["n"], plan.args["op"]
    if type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT or operator not in (">", ">="):
        return None
    return ("EVALUATE\n"
            "SELECTCOLUMNS(\n"
            "    'PredicateInputs',\n"
            '    "case_index", \'PredicateInputs\'[CaseIndex],\n'
            f'    "matched", \'PredicateInputs\'[Amount] {operator} {threshold}\n'
            ")\n"
            "ORDER BY [case_index] ASC\n")
