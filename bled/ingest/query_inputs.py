"""Recognize bounded integer subtraction in complete native query trees."""

import re


SOURCES = {
    "sql": "SELECT @amount - ~ AS net;\n",
    "cypher": "RETURN $amount - ~ AS net\n",
    "sparql": "SELECT (?amount - ~ AS ?net) WHERE { }\n",
}
TARGETS = tuple(SOURCES)
MAX_DEDUCTION = 2**31 - 1
MARKER = 4711


def source(language, deduction):
    if language not in SOURCES or type(deduction) is not int or not 0 <= deduction <= MAX_DEDUCTION:
        raise ValueError("expected a native query with an in-range subtraction literal")
    return SOURCES[language].replace("~", str(deduction))


def operands(language, tree):
    """Read the one varying literal after verifying the complete query shape."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    digits = _capture(language, str(MARKER), source(language, MARKER), tree)
    if digits is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", digits):
        return None
    n = int(digits)
    return ("subtract", {"n": n}) if n <= MAX_DEDUCTION else None
