"""Bounded incremental X-axis travel in a millimetre coordinate simulation."""
import re


TARGETS = ("gcode",)
MAX_DISTANCE = 2**31 - 1
# These authored modal lines and the emitted single block have the same net travel.
SOURCE = "G91\nG1 X{} F120\n"
BLOCK = "G91 G1 X{} F120\n"


def operands(language, tree):
    if language != "gcode":
        return None
    from .collection_profiles import _capture

    value = _capture(language, "-4711", SOURCE.format(-4711), tree)
    if value is None:
        value = _capture(language, "-4711", BLOCK.format(-4711), tree)
    if value is None or not re.fullmatch(r"-?[1-9][0-9]{0,9}", value):
        return None
    distance = int(value)
    if abs(distance) <= MAX_DISTANCE:
        return ("subtract" if distance < 0 else "counter"), {"n": abs(distance)}
    return None


def emit(plan, target):
    if target != "gcode" or plan.kind not in ("subtract", "counter") or plan.args.keys() != {"n"}:
        return None
    n = plan.args["n"]
    if type(n) is not int or not 0 <= n <= MAX_DISTANCE:
        return None
    distance = -n if plan.kind == "subtract" else n
    return BLOCK.format(distance)
