"""Read narrowly scoped, parameterized amount predicates in native dialects."""

import re


KIND = "predicate"
MAX_AMOUNT = (1 << 31) - 1
MARKER = 4711

SOURCES = {
    "plsql": (
        "DECLARE\n  subtotal PLS_INTEGER := :amount;\n  eligible BOOLEAN;\n"
        "BEGIN\n  eligible := (subtotal >= ~);\n"
        "  IF eligible THEN\n    :matched := 1;\n  ELSIF NOT eligible THEN\n    :matched := 0;\n"
        "  ELSE\n    :matched := NULL;\n  END IF;\nEND;\n"
    ),
    "plpgsql": "BEGIN\n    RETURN (amount >= ~);\nEND;\n",
    "tsql": "SELECT CAST(CASE WHEN (@amount >= ~) THEN 1 ELSE 0 END AS bit) AS matched;\n",
    "cypher": "RETURN ($amount >= ~) AS matched\n",
    "powerquery": "(amount as number) as logical => (amount >= ~)\n",
    "dax": (
        "EVALUATE\nSELECTCOLUMNS(\n    'PredicateInputs',\n"
        "    \"case_index\", 'PredicateInputs'[CaseIndex],\n"
        "    \"matched\", IF('PredicateInputs'[Amount] >= ~, TRUE(), FALSE())\n"
        ")\nORDER BY [case_index] ASC\n"
    ),
    "xslt": (
        '<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">\n'
        '  <xsl:output method="text"/>\n  <xsl:param name="amount"/>\n'
        '  <xsl:template match="/">\n    <xsl:value-of select="number($amount) &gt;= ~"/>\n'
        '  </xsl:template>\n</xsl:stylesheet>\n'
    ),
}
TARGETS = tuple(SOURCES)

FRAGMENTS = {
    "plsql": r'''
amount_eligible: "DECLARE" bound_subtotal "BEGIN" eligibility_assignment eligibility_result "END" ";"
bound_subtotal: NAME "PLS_INTEGER" ":=" ":" NAME ";" NAME "BOOLEAN" ";"
eligibility_assignment: NAME ":=" "(" NAME (">=" | ">") INT ")" ";"
eligibility_result: "IF" NAME "THEN" output_value "ELSIF" "NOT" NAME "THEN" output_value "ELSE" output_value "END" "IF" ";"
output_value: ":" NAME ":=" (INT | "NULL") ";"
''',
    "plpgsql": r'''
amount_eligible: "(" NAME (">=" | ">") INT ")"
''',
    "tsql": r'''
amount_eligible: "SELECT" "CAST" "(" "CASE" "WHEN" "(" variable (">=" | ">") INT ")" "THEN" INT "ELSE" INT "END" "AS" "bit" ")" "AS" NAME ";"
''',
    "cypher": r'''
amount_eligible: "RETURN" "(" "$" NAME (">=" | ">") INT ")" "AS" NAME
''',
    "powerquery": r'''
amount_eligible: "(" NAME "as" "number" ")" "as" "logical" "=>" "(" NAME (">=" | ">") INT ")"
''',
    "dax": r'''
amount_eligible: "EVALUATE" "SELECTCOLUMNS" "(" TABLE "," LABEL "," column "," LABEL "," "IF" "(" column (">=" | ">") INT "," "TRUE" "(" ")" "," "FALSE" "(" ")" ")" ")" "ORDER" "BY" "[" NAME "]" "ASC"
column: TABLE "[" NAME "]"
TABLE: /'[A-Za-z][A-Za-z0-9_]*'/
LABEL: /"[A-Za-z][A-Za-z0-9_]*"/
''',
}


def source(language, threshold):
    """Return the native source specialized to the rule, leaving input external."""
    if language not in SOURCES or type(threshold) is not int or not 0 <= threshold <= MAX_AMOUNT:
        raise ValueError("expected an eligible language and a nonnegative int32 threshold")
    return SOURCES[language].replace("~", str(threshold))


def operands(language, tree):
    """Check the full source tree and capture the one allowed varying literal."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    literal = _capture(language, str(MARKER), source(language, MARKER), tree)
    if literal is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", literal):
        return None
    threshold = int(literal)
    return (KIND, {"op": ">=", "n": threshold}) if threshold <= MAX_AMOUNT else None
