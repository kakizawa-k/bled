"""An RS274 named result parameter computed from an external integer parameter."""
import re


TARGETS = ("gcode",)
SOURCE = "#<flag> = [{} LE #<amount>]\n"
GRAMMAR = r'''
flag_assignment: "#<" NAME ">" "=" "[" INT "LE" "#<" NAME ">" "]"
'''


def operands(language, tree):
    if language != "gcode":
        return None
    from .collection_profiles import _capture

    literal = _capture(language, "4711", SOURCE.format(4711), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    if int(literal) <= 2**31 - 1:
        return "predicate", {"op": ">=", "n": int(literal)}
    return None


def emit(plan, target):
    if target != "gcode" or plan.kind not in ("predicate", "bounded-predicate") or plan.args.keys() != {"n", "op"}:
        return None
    lo, hi = (-16, 15) if plan.kind == "bounded-predicate" else (0, 2**31 - 1)
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not lo <= n <= hi or op not in (">=", ">"):
        return None
    compare = "GE" if op == ">=" else "GT"
    return f"#<flag> = [#<amount> {compare} {n}]\n"
