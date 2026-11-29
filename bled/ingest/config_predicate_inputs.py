"""Recognize bounded integer comparisons in HCL, Nix and GNU Make."""

import re


TARGETS = ("hcl", "nix", "make")
MAX_AMOUNT = 2**31 - 1
MARKER = 4711
HCL = """variable "amount" {
  type = number
  nullable = false
  validation {
    condition     = 0 <= var.amount && var.amount <= 2147483647 && floor(var.amount) == var.amount
    error_message = "Amount must be a nonnegative Int32."
  }
}

locals {
  eligible = var.amount OPERATOR ~
}
"""
NIX = """amount:
  assert builtins.isInt amount;
  assert 0 <= amount && amount <= 2147483647;
  amount OPERATOR ~
"""


def _make_config(key):
    # The native interface carries a canonical ten-digit decimal value.
    # Separate digits to validate it before using lexical numeric order.
    digits = "$(amount)"
    for ch in "0123456789":
        digits = f"$(subst {ch},{ch} ,{digits})"
    return (f"amount_digits := $(strip {digits})\n"
            "ifneq ($(words $(amount)),1)\n$(error expected one amount)\nendif\n"
            "ifneq ($(words $(amount_digits)),10)\n$(error expected ten decimal digits)\nendif\n"
            "ifneq ($(filter-out 0 1 2 3 4 5 6 7 8 9,$(amount_digits)),)\n$(error invalid amount digit)\nendif\n"
            "amount_key := q$(strip $(amount))\n"
            "ifneq ($(lastword $(sort q2147483647 $(amount_key))),q2147483647)\n$(error amount exceeds Int32)\nendif\n"
            f"minimum_key := {key}\n"
            "result := $(if $(filter $(amount_key),$(lastword $(sort $(amount_key) $(minimum_key)))),true,false)\n")


def source(language, n, op=">="):
    """Return one complete template-backed configuration comparison."""
    if language not in TARGETS or type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">", ">="):
        raise ValueError("expected a supported configuration comparison and nonnegative Int32 threshold")
    if language == "make":
        return _make_config(f"q{n:010d}" + ("z" if op == ">" else ""))
    return (HCL if language == "hcl" else NIX).replace("OPERATOR", op).replace("~", str(n))


def operands(language, tree):
    """Match the full source shape, retaining only the comparison operands."""
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    if language == "make":
        marker = f"q{MARKER:010d}"
        literal = _capture(language, marker, source(language, MARKER), tree)
        match = re.fullmatch(r"q([0-9]{10})(z?)", literal) if literal is not None else None
        if match is None:
            return None
        n, suffix = match.groups()
        value = int(n)
        return ("predicate", {"n": value, "op": ">" if suffix else ">="}) if value <= MAX_AMOUNT else None

    for op in (">=", ">"):
        literal = _capture(language, str(MARKER), source(language, MARKER, op), tree)
        if literal is not None and re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
            n = int(literal)
            if n <= MAX_AMOUNT:
                return "predicate", {"n": n, "op": op}
    return None
