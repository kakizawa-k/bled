"""Emit bounded integer predicates as Bash, CMake and LaTeX programs."""


TARGETS = ("bash", "cmake", "latex")
MAX_AMOUNT = 2**31 - 1


def _bash(operator, threshold):
    return ("#!/usr/bin/env bash\n"
            "if [[ $# -ne 1 || ! $1 =~ ^[0-9]{1,10}$ ]]; then exit 2; fi\n"
            "amount=$((10#$1))\n"
            f"if (( amount > {MAX_AMOUNT} )); then exit 2; fi\n"
            f"if (( amount {operator} {threshold} )); then\n"
            "  printf '%s\\n' true\n"
            "else\n"
            "  printf '%s\\n' false\n"
            "fi\n")


def _cmake(operator, threshold):
    comparison = "GREATER_EQUAL" if operator == ">=" else "GREATER"
    return ("cmake_minimum_required(VERSION 3.12)\n"
            'if(NOT DEFINED amount OR NOT "${amount}" MATCHES "^[0-9]+$")\n'
            '  message(FATAL_ERROR "Expected -Damount=<decimal int32>")\n'
            "endif()\n"
            'string(LENGTH "${amount}" amount_digits)\n'
            f"if(amount_digits GREATER 10 OR amount GREATER {MAX_AMOUNT})\n"
            '  message(FATAL_ERROR "Amount exceeds the nonnegative int32 domain")\n'
            "endif()\n"
            f"if(amount {comparison} {threshold})\n"
            '  message(STATUS "BLED_BOOLEAN=true")\n'
            "else()\n"
            '  message(STATUS "BLED_BOOLEAN=false")\n'
            "endif()\n")


def _latex(operator, threshold):
    # Flip a < test for >=. Incrementing the threshold would overflow TeX's
    # integer domain at its upper bound.
    comparison, yes, no = ("<", "false", "true") if operator == ">=" else (">", "true", "false")
    return ("\\documentclass{article}\n"
            "\\newcount\\BledValue\n"
            "\\input{amount.tex}\n"
            "\\BledValue=\\BledAmount\\relax\n"
            "\\begin{document}\n"
            "\\ifnum\\BledValue<0\\relax\n"
            "  \\PackageError{bled-observation}{Expected a nonnegative integer}{}\n"
            "\\fi\n"
            f"\\ifnum\\BledValue{comparison}{threshold}\\relax\n"
            f"  \\typeout{{BLED_BOOLEAN={yes}}}\n"
            "\\else\n"
            f"  \\typeout{{BLED_BOOLEAN={no}}}\n"
            "\\fi\n"
            "\\end{document}\n")


def emit(plan, target):
    """Emit the source comparison for a nonnegative int32 caller input."""
    if plan.kind != "predicate" or target not in TARGETS or plan.args.keys() != {"op", "n"}:
        return None
    op, n = plan.args["op"], plan.args["n"]
    if op not in (">", ">=") or type(n) is not int or not 0 <= n <= MAX_AMOUNT:
        return None
    return {"bash": _bash, "cmake": _cmake, "latex": _latex}[target](op, n)
