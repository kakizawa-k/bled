"""Emit Ruby, PHP, and Perl functions for bounded scalar observations.

The ABI takes signed integer operands, except for binary64 physical
inputs. Results are signed integers, native Booleans (JSON::PP Booleans
in Perl), or binary64. Bounds match the corresponding compiled profiles.
"""

from .scalar_compiled import ARITHMETIC, KINDS, REAL


TARGETS = frozenset({"ruby", "php", "perl"})


def _expression(plan, target):
    kind, args = plan.kind, plan.args
    n = args.get("n")
    if type(n) is not int or not 0 <= n < 2**31:
        return None
    operand = "x" if target == "ruby" else "$x"
    if kind in ARITHMETIC:
        if args.keys() != {"n"} or (kind == "invocations" and not 1 <= n <= 256):
            return None
        constant = f"{n}.0" if kind in REAL else str(n)
        value = f"{operand} {ARITHMETIC[kind]} {constant}"
        if kind in REAL and target == "perl":
            # Perl may represent an integral product as an integer scalar.
            return f"unpack('d', pack('d', {value}))"
        return value

    op = args.get("op")
    if op not in (">", ">="):
        return None
    compare = f"{operand} {op} {n}"
    if kind == "bounded-predicate":
        if args.keys() != {"n", "op"} or n > 15:
            return None
        if target == "perl":
            return f"{compare} ? JSON::PP::true : JSON::PP::false"
        return compare

    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(fee) is not int or not 0 <= fee < 2**31 for fee in (yes, no)):
        return None
    return f"{compare} ? {yes} : {no}"


def emit(plan, target):
    """Return one standalone target function, or None if unsupported."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    value = _expression(plan, target)
    if value is None:
        return None
    boolean = plan.kind == "bounded-predicate"
    if target == "ruby":
        return f"def observe(x)\n  {value}\nend\n"
    if target == "php":
        operand = "float" if plan.kind in REAL else "int"
        result = "bool" if boolean else operand
        return ("<?php\ndeclare(strict_types=1);\n\n"
                f"function observe({operand} $x): {result} {{\n    return {value};\n}}\n")
    imports = "use strict;\nuse warnings;\n"
    if boolean:
        imports += "use JSON::PP ();\n"
    return imports + f"\nsub observe {{\n    my ($x) = @_;\n    return {value};\n}}\n\n1;\n"
