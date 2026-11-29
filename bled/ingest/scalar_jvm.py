"""Emit typed scalar observations for Java, Kotlin, and Scala on the JVM.

The method takes a signed 64-bit integer or binary64 and returns a signed
64-bit integer, Boolean, or binary64. Bounds match the compiled profiles.
"""

from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = frozenset({"java", "kotlin", "scala"})


def _expression(plan, target):
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        constant = f"{n}.0" if kind in REAL else f"{n}L"
        return f"x {ARITHMETIC[kind]} {constant}"

    op = args.get("op")
    if op not in (">", ">="):
        return None
    condition = f"x {op} {n}L"
    if kind == "bounded-predicate":
        return condition if args.keys() == {"n", "op"} and n <= 15 else None
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(fee) is not int or not 0 <= fee < 2**31 for fee in (yes, no)):
        return None
    if target == "java":
        return f"{condition} ? {yes}L : {no}L"
    return f"if ({condition}) {yes}L else {no}L"


def emit(plan, target):
    """Return the target class or object for a supported scalar observation."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    expression = _expression(plan, target)
    if expression is None:
        return None
    real, boolean = plan.kind in REAL, plan.kind == "bounded-predicate"
    operand = "Double" if real else "Long"
    result = "Boolean" if boolean else operand
    if target == "java":
        return ("public final class Observation {\n"
                f"    public static {result.lower()} observe({operand.lower()} x) {{\n"
                f"        return {expression};\n    }}\n}}\n")
    if target == "kotlin":
        return ("object Observation {\n    @JvmStatic\n"
                f"    fun observe(x: {operand}): {result} = {expression}\n}}\n")
    return f"object Observation {{\n  def observe(x: {operand}): {result} = {expression}\n}}\n"
