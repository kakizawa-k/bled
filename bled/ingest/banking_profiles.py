"""Signed integer minor-unit postings and single-currency ledger totals."""
import re

KINDS = {"posting-round", "currency-total"}
LIMIT = 10_000_000


def operands(kind, token):
    if kind == "posting-round" and re.fullmatch(r"[1-9][0-9]?|100", token):
        return {"rate": int(token)}
    if kind == "currency-total" and re.fullmatch(r"'[A-Z]{3}'", token):
        return {"currency": token[1:-1]}
    return None


def _amount(value):
    if type(value) is not int or abs(value) > LIMIT:
        raise ValueError("expected integer minor units in +/-10,000,000")
    return value


def execute(kind, args, value):
    if kind == "posting-round":
        amount = _amount(value)
        magnitude, remainder = divmod(abs(amount) * args["rate"], 100)
        rounded = magnitude + (remainder >= 50)
        return -rounded if amount < 0 else rounded
    if not isinstance(value, list) or len(value) > 128:
        raise ValueError("expected a ledger of at most 128 postings")
    total = 0
    for row in value:
        if (not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str)
                or not re.fullmatch(r"[A-Z]{3}", row[0])):
            raise ValueError("expected a currency and signed minor units")
        cents = _amount(row[1])
        if row[0] == args["currency"]:
            total += cents
    return total


def emit(kind, args, target):
    if kind == "posting-round":
        n = args["rate"]
        if target == "abap":
            return (f"IF amount_cents < 0.\n  posted_cents = ( ( 0 - amount_cents ) * {n} + 50 ) DIV 100.\n"
                    f"  posted_cents = 0 - posted_cents.\nELSE.\n  posted_cents = ( amount_cents * {n} + 50 ) DIV 100.\nENDIF.\n")
        if target == "sql":
            return (f"SELECT CASE WHEN :amount < 0 THEN - ((-:amount * {n} + 50) / 100)\n"
                    f"            ELSE (:amount * {n} + 50) / 100 END;\n")
    else:
        currency = args["currency"]
        if target == "cobol":
            return ("MOVE 0 TO total-cents\nPERFORM VARYING idx FROM 1 BY 1 UNTIL idx > entry-count\n"
                    f'  IF entry-currency(idx) = "{currency}"\n    ADD entry-cents(idx) TO total-cents\n'
                    "  END-IF\nEND-PERFORM.\n")
        if target == "sql":
            return ("SELECT coalesce(sum(json_extract(value, '$[1]')), 0) FROM json_each(:postings)\n"
                    f"WHERE json_extract(value, '$[0]') = '{currency}';\n")
    return None
