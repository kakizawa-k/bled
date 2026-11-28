"""A narrow OpenQASM 3 classical comparison with one measured qubit."""

import re


TARGETS = ("openqasm",)
KIND = "predicate"
MAX_AMOUNT = 2**31 - 1
MARKER = 4711
PREDICATE_GRAMMAR = r'''
amount_eligibility: "input" "int" "[" INT "]" NAME ";" "qubit" NAME ";" "bit" NAME ";" "if" "(" NAME (">=" | ">") INT ")" "{" NAME NAME ";" "}" NAME "=" "measure" NAME ";"
'''

_HEADER = "OPENQASM 3.0;\ninput int[32] amount;\nqubit q;\nbit observed;\n"
_READOUT = "observed = measure q;\n"


def _valid_amount(value):
    return type(value) is int and 0 <= value <= MAX_AMOUNT


def source(language, threshold):
    """Build the original circuit with an externally supplied amount."""
    if language not in TARGETS or not _valid_amount(threshold):
        raise ValueError("expected a nonnegative int32 comparison")
    return _HEADER + f"if (amount >= {threshold}) {{\n    x q;\n}}\n" + _READOUT


def operands(language, tree):
    """Match the complete circuit, varying only the threshold literal."""
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(language, MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    threshold = int(literal)
    if not _valid_amount(threshold):
        return None
    return KIND, {"op": ">=", "n": threshold}


def emit(plan, target):
    """Encode the Bled comparison as conditional X and a scalar measurement."""
    if target not in TARGETS or plan.kind != KIND or plan.args.keys() != {"op", "n"}:
        return None
    op, threshold = plan.args["op"], plan.args["n"]
    if op not in (">=", ">") or not _valid_amount(threshold):
        return None
    return _HEADER + f"if (amount {op} {threshold}) {{ x q; }}\n" + _READOUT
