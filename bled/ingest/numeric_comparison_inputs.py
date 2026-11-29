"""Take in bounded threshold examples from COBOL, Modelica and LaTeX."""

import re


TARGETS = ("cobol", "modelica", "latex")
_MAXIMUM = 2**31 - 1
_MARKER = 4711

COBOL_GRAMMAR = r'''
amount_threshold: threshold_header unsigned_amount "procedure"i "division"i "." read_amount compare_amount "goback"i "."
threshold_header: "identification"i "division"i "." "program-id"i "." data_name "." "data"i "division"i "." "working-storage"i "section"i "."
unsigned_amount: level data_name "PIC"i "9" "(" INT ")" "."
read_amount: "accept"i data_name
compare_amount: "if"i data_name threshold_relation INT threshold_display "else"i threshold_display "end-if"i
threshold_relation: ">" | ">="
threshold_display: "display"i THRESHOLD_BIT
THRESHOLD_BIT: /"[01]"/
'''

MODELICA_GRAMMAR = r'''
limit_function: "function" NAME input_integer output_boolean limit_constant "algorithm" threshold_assignment "end" NAME ";"
input_integer: "input" "Integer" NAME ";"
output_boolean: "output" "Boolean" NAME ";"
limit_constant: "protected" "constant" "Integer" NAME "=" INT ";"
threshold_assignment: NAME ":=" NAME (">" | ">=") NAME ";"
'''

_COBOL = """\
identification division.
program-id. shipping-label.
data division.
working-storage section.
01 order-amount pic 9(10).
procedure division.
    accept order-amount
    if order-amount @ ~
        display "1"
    else
        display "0"
    end-if
    goback.
"""

_MODELICA = """\
function BledObserve
  input Integer amount;
  output Boolean includesShipping;
protected
  constant Integer orderLimit = ~;
algorithm
  includesShipping := amount @ orderLimit;
end BledObserve;
"""


def source(language, n, op=">="):
    if language not in TARGETS or type(n) is not int or not 0 <= n <= _MAXIMUM or op not in (">=", ">"):
        raise ValueError("expected a bounded threshold and comparison")
    if language != "latex":
        template = _COBOL if language == "cobol" else _MODELICA
        return template.replace("~", str(n)).replace("@", op)
    relation, yes, no = ("<", "false", "true") if op == ">=" else (">", "true", "false")
    return ("\\documentclass{article}\n"
            "\\input{amount.tex}\n"
            "\\begin{document}\n"
            "\\newcommand{\\ReportEligibility}{%\n"
            f"  \\ifnum\\BledAmount {relation} {n}\\relax\n"
            f"    \\typeout{{BLED_BOOLEAN={yes}}}\n"
            "  \\else\n"
            f"    \\typeout{{BLED_BOOLEAN={no}}}\n"
            "  \\fi\n"
            "}\n\\ReportEligibility\n\\end{document}\n")


def operands(language, tree):
    """Capture only the numeric literal of the complete checked program."""
    if language not in TARGETS:
        return None
    from .collection_profiles import _capture

    for op in (">=", ">"):
        digits = _capture(language, str(_MARKER), source(language, _MARKER, op), tree)
        if digits is not None and re.fullmatch(r"0|[1-9][0-9]{0,9}", digits) and int(digits) <= _MAXIMUM:
            return "predicate", {"n": int(digits), "op": op}
    return None
