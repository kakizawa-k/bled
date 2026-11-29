"""Recognize a bounded deduction from the single gross value of an XML invoice."""

import re


SUBTRACTION_GRAMMAR = {
    "xpath": '\ngross_subtract: "number" "(" "/" NAME "/" NAME ")" "-" INT\n',
    "xquery": '\ngross_subtract: "xs:integer" "(" "/" NAME "/" NAME ")" "-" INT\n',
}
SOURCES = {
    "xpath": "number(/invoice/gross) - ~\n",
    "xquery": "xs:integer(/invoice/gross) - ~\n",
    "xslt": ('<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">\n'
             '  <xsl:output method="text"/>\n'
             '  <xsl:template match="/">\n'
             '    <xsl:value-of select="number(/invoice/gross) - ~"/>\n'
             '  </xsl:template>\n'
             '</xsl:stylesheet>\n'),
}
TARGETS = tuple(SOURCES)
MAX_DEDUCTION = 2**31 - 1
MARKER = 4711


def source(language, n):
    """Return the original invoice computation with one in-range deduction."""
    if language not in SOURCES or type(n) is not int or not 0 <= n <= MAX_DEDUCTION:
        raise ValueError("expected an XML invoice source and bounded deduction")
    return SOURCES[language].replace("~", str(n))


def operands(language, tree):
    """Accept only the complete numeric projection and subtraction shape."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(language, MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    n = int(literal)
    return ("subtract", {"n": n}) if n <= MAX_DEDUCTION else None
