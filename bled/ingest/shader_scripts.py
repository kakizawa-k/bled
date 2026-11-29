"""Standalone CPU observations for bounded constant-output shader profiles."""
from struct import pack, unpack


KINDS = frozenset({"position", "pixel", "invocations"})


def emit(plan, target):
    """Render the observed vectors or invocation count, without a graphics pipeline."""
    if plan.kind not in KINDS or target not in ("python", "javascript"):
        return None
    if plan.kind == "invocations":
        value = f"x * {plan.args['n']}"
    else:
        scalar = plan.args["real"]
        # Agree exactly with the source GPU float32 and Bled float64 domains.
        if unpack("<f", pack("<f", scalar))[0] != scalar:
            return None
        vector = [scalar] * 4 if plan.kind == "position" else [scalar, 0.0, 0.0, 1.0]
        value = f"[{vector!r} for _ in range(x)]" if target == "python" else (
            f"Array.from({{length: x}}, () => {vector!r})")
    if target == "python":
        return ("def observe(x):\n"
                "    if type(x) is not int or not 0 <= x <= 256:\n"
                "        raise ValueError('expected a bounded observation count')\n"
                f"    return {value}\n")
    return ("export function observe(x) {\n"
            "  if (!Number.isInteger(x) || x < 0 || x > 256) {\n"
            "    throw new RangeError('expected a bounded observation count');\n"
            "  }\n"
            f"  return {value};\n}}\n")
