"""Recognize complete native signed-decimal predicate programs."""

import re


AWK_PREDICATE_GRAMMAR = r'''
signed_predicate: "{" decimal_guard assignment bounds_guard observe_branch "}"
decimal_guard: "if" "(" "$" INT "!~" DECIMAL_PATTERN ")" "exit" INT ";"
assignment: NAME "=" "$" INT "+" INT ";"
bounds_guard: "if" "(" NAME "<" SIGNED_INT "||" NAME ">" INT ")" "exit" INT ";"
observe_branch: "if" "(" NAME (">=" | ">") INT ")" "{" "print" BOOLEAN_TEXT ";" "}" "else" "{" "print" BOOLEAN_TEXT ";" "}"
DECIMAL_PATTERN: "/^[+-]?[0-9]+$/"
BOOLEAN_TEXT: /"(true|false|1|0)"/
'''

SOURCES = {
    "bash": (
        "#!/usr/bin/env bash\n"
        "if [[ $# -ne 1 || ! $1 =~ ^([+-]?)([0-9]{1,10})$ ]]; then exit 2; fi\n"
        "amount=$((10#${BASH_REMATCH[2]}))\n"
        'if [[ ${BASH_REMATCH[1]} == "-" ]]; then amount=$((-amount)); fi\n'
        "if ((amount < -2147483648 || amount > 2147483647)); then exit 2; fi\n"
        "if ((amount >= @THRESHOLD@)); then\n"
        "    printf '%s\\n' true\n"
        "else\n"
        "    printf '%s\\n' false\n"
        "fi\n"
    ),
    "awk": (
        "{\n"
        "    if ($0 !~ /^[+-]?[0-9]+$/) exit 2;\n"
        "    amount = $0 + 0;\n"
        "    if (amount < -2147483648 || amount > 2147483647) exit 2;\n"
        '    if (amount >= @THRESHOLD@) { print "true"; } else { print "false"; }\n'
        "}\n"
    ),
    "cmake": (
        "cmake_minimum_required(VERSION 3.12)\n"
        'if(NOT DEFINED amount OR NOT "${amount}" MATCHES "^[+-]?[0-9]+$")\n'
        '  message(FATAL_ERROR "Expected a signed decimal amount")\n'
        "endif()\n"
        "if(amount LESS -2147483648 OR amount GREATER 2147483647)\n"
        '  message(FATAL_ERROR "Amount outside signed int32")\n'
        "endif()\n"
        "if(amount GREATER_EQUAL @THRESHOLD@)\n"
        '  message(STATUS "BLED_BOOLEAN=true")\n'
        "else()\n"
        '  message(STATUS "BLED_BOOLEAN=false")\n'
        "endif()\n"
    ),
}
TARGETS = tuple(SOURCES)
MAX_THRESHOLD = 2**31 - 1
MARKER = 4711


def source(language, threshold):
    """Return one native predicate over a signed decimal carrier."""
    if language not in SOURCES or type(threshold) is not int or not 0 <= threshold <= MAX_THRESHOLD:
        raise ValueError("expected a native predicate and nonnegative int32 threshold")
    return SOURCES[language].replace("@THRESHOLD@", str(threshold))


def operands(language, tree):
    """Require input validation, the native condition, and its Boolean output."""
    if language not in SOURCES:
        return None
    from .collection_profiles import _capture

    digits = _capture(language, str(MARKER), source(language, MARKER), tree)
    if digits is None or not re.fullmatch(r"0|[1-9][0-9]{0,9}", digits):
        return None
    threshold = int(digits)
    return ("predicate", {"op": ">=", "n": threshold}) if threshold <= MAX_THRESHOLD else None
