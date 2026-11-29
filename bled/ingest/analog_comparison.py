"""Voltage comparator with an integer sample represented in units of 2^-30 V."""
import re


TARGETS = ("verilogams",)
SCALE = 1073741824
ORIGINAL = "analog V(flag,ref) <+ ((V(sample,ref) * 1073741824.0) > ({} - 0.5)) ? 1.0 : 0.0;"
GRAMMAR = r'''
flag_contribution: "V" "(" NAME "," NAME ")" "<+" "(" "(" "V" "(" NAME "," NAME ")" "*" SIGNED_NUMBER ")" ">" "(" INT "-" SIGNED_NUMBER ")" ")" "?" SIGNED_NUMBER ":" SIGNED_NUMBER ";"
'''


def operands(language, tree):
    if language != "verilogams":
        return None
    from .collection_profiles import _capture

    value = _capture(language, "4711", ORIGINAL.format(4711), tree)
    if value is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        return None
    if int(value) <= 2**31 - 1:
        return "predicate", {"op": ">=", "n": int(value)}
    return None


def emit(plan, target):
    if target != "verilogams" or plan.kind not in ("predicate", "bounded-predicate") or plan.args.keys() != {"op", "n"}:
        return None
    lo, hi = (-16, 15) if plan.kind == "bounded-predicate" else (0, 2**31 - 1)
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not lo <= n <= hi or op not in (">", ">="):
        return None
    # Put the switching point halfway between adjacent encoded integers.
    # SPICE rounding at a rail must not change the intended equality case.
    shift = "-" if op == ">=" else "+"
    return f"analog V(flag,ref) <+ (V(sample,ref) > (({n}.0 {shift} 0.5) / {SCALE}.0)) ? 1.0 : 0.0;\n"
