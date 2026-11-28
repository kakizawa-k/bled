"""Emit bounded scalar functions for C17, C++17, Rust, and Go.

The integer ABI uses signed 64-bit operands and results, with a Boolean
result for Alloy. Addition and subtraction take |x| <= 2**30, Alloy takes
-16 <= x <= 15, fees take 0 <= x < 2**31, and workgroup counts take
0 <= x <= 256. Physical observations use binary64 with |x| <= 2**31.
These are caller preconditions for the emitted functions.
"""


ARITHMETIC = {"subtract": "-", "counter": "+", "invocations": "*", "current": "*", "derivative": "*"}
TARGETS = frozenset({"c", "cpp", "rust", "go"})
KINDS = frozenset({*ARITHMETIC, "fee", "bounded-predicate"})
REAL = {"current", "derivative"}
TYPES = {
    "c": ("int64_t", "double"),
    "cpp": ("std::int64_t", "double"),
    "rust": ("i64", "f64"),
    "go": ("int64", "float64"),
}


def _body(kind, args, target):
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        constant = f"{n}.0" if kind in REAL else str(n)
        expression = f"x {ARITHMETIC[kind]} {constant}"
    else:
        fields = {"n", "op"} if kind == "bounded-predicate" else {"n", "op", "yes", "no"}
        op = args.get("op")
        if args.keys() != fields or op not in (">", ">="):
            return None
        expression = f"x {op} {n}"
        if kind == "bounded-predicate" and n > 15:
            return None
        if kind == "fee":
            yes, no = args["yes"], args["no"]
            if any(type(fee) is not int or not 0 <= fee < 2**31 for fee in (yes, no)):
                return None
            if target == "go":
                return f"if {expression} {{\n\t\treturn {yes}\n\t}}\n\treturn {no}"
            if target == "rust":
                return f"if {expression} {{ {yes} }} else {{ {no} }}"
            expression = f"{expression} ? {yes} : {no}"

    if target == "rust":
        return expression
    return f"return {expression}" + (";" if target in ("c", "cpp") else "")


def emit(plan, target):
    """Return one standalone function definition, or None for an unsupported profile."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    body = _body(plan.kind, plan.args, target)
    if body is None:
        return None
    integer_type, real_type = TYPES[target]
    operand = real_type if plan.kind in REAL else integer_type
    boolean = plan.kind == "bounded-predicate"
    result = "bool" if boolean else operand
    if target == "rust":
        return f"pub fn observe(x: {operand}) -> {result} {{\n    {body}\n}}\n"
    if target == "go":
        return f"package observation\n\nfunc Observe(x {operand}) {result} {{\n\t{body}\n}}\n"
    includes = "#include <cstdint>\n" if target == "cpp" else "#include <stdint.h>\n"
    if target == "c" and boolean:
        includes += "#include <stdbool.h>\n"
    return f"{includes}\n{result} observe({operand} x) {{\n    {body}\n}}\n"
