"""One SAS DATA step computing a net amount from a numeric ORDERS observation."""

import re


TARGETS = ("sas",)
NET_STEP_GRAMMAR = '''
net_amount_step: "data"i NAME "." NAME "(" "keep"i "=" NAME ")" ";" "set"i NAME "." NAME ";" NAME "=" NAME "-" INT ";" "run"i ";"
'''
MAX_DEDUCTION = 2**30


def source(n):
    if type(n) is not int or not 0 <= n <= MAX_DEDUCTION:
        raise ValueError("expected a deduction between 0 and 2**30")
    return f"data work.net_orders(keep=net);\n  set work.orders;\n  net = amount - {n};\nrun;\n"


def operands(language, tree):
    """Require the complete step, input table, output projection and assignment."""
    if language != "sas":
        return None
    match tree:
        case ["start", None, [["net_amount_step", None, tokens]]]:
            words = [text.lower() for _, _, text in tokens]
        case _:
            return None
    match words:
        case ["data", "work", ".", "net_orders", "(", "keep", "=", "net", ")", ";",
              "set", "work", ".", "orders", ";", "net", "=", "amount", "-", literal, ";", "run", ";"]:
            if re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
                n = int(literal)
                if n <= MAX_DEDUCTION:
                    return "subtract", {"n": n}
    return None
