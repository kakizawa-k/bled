"""Recognize complete native amount-eligibility queries."""

import re


PREDICATE_GRAMMAR = {
    "xpath": '\namount_eligible: "number" "(" "$" NAME ")" (">=" | ">") INT\n',
    "xquery": (
        '\namount_eligible: "declare" "variable" "$" NAME "as" "xs:integer" "external" ";" '
        '"(" "$" NAME (">=" | ">") INT ")"\n'
    ),
}

SOURCES = {
    "sql": "SELECT (@amount) >= ~ AS eligible;\n",
    "sparql": "ASK WHERE { FILTER ((?amount) >= ~) }\n",
    "xpath": "number($amount) >= ~\n",
    "xquery": "declare variable $amount as xs:integer external;\n($amount >= ~)\n",
}
TARGETS = tuple(SOURCES)
MAX_THRESHOLD = 2**31 - 1
MARKER = 4711


def source(language, threshold):
    """Return the original eligibility query for an external integer amount."""
    if language not in SOURCES or type(threshold) is not int or not 0 <= threshold <= MAX_THRESHOLD:
        raise ValueError("expected a bounded, nonnegative integer comparison")
    return SOURCES[language].replace("~", str(threshold))


def operands(language, tree):
    """Capture one numeric literal only after matching the complete query tree."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(language, MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    n = int(literal)
    return ("predicate", {"op": ">=", "n": n}) if n <= MAX_THRESHOLD else None
