"""Map bounded integer comparisons to the validity of a native HTML number control."""
import re


TARGETS = ("html",)
MAX_AMOUNT = 2**31 - 1
FORM = '<!doctype html>\n<label>Amount <input type="number" min="{}" step="1" required></label>\n'


def operands(language, tree):
    if language != "html":
        return None
    from .collection_profiles import _capture

    minimum = _capture(language, "4711", FORM.format(4711), tree)
    if minimum is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", minimum):
        return None
    if int(minimum) <= MAX_AMOUNT:
        return "predicate", {"op": ">=", "n": int(minimum)}
    return None


def emit(plan, target):
    if target != "html" or plan.kind not in ("predicate", "bounded-predicate"):
        return None
    if plan.args.keys() != {"op", "n"} or plan.args["op"] not in (">=", ">"):
        return None
    threshold = plan.args["n"]
    lo, hi = (-16, 15) if plan.kind == "bounded-predicate" else (0, MAX_AMOUNT)
    if type(threshold) is not int or not lo <= threshold <= hi:
        return None
    # HTML min is inclusive. All inputs in these two profiles are integers.
    return FORM.format(threshold + (plan.args["op"] == ">"))
