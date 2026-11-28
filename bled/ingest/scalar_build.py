"""Emit signed integral observations as standalone Bash and CMake scripts."""


TARGETS = ("bash", "cmake")
RANGES = {
    "subtract": (-2**30, 2**30), "counter": (-2**30, 2**30), "fee": (0, 2**31 - 1),
    "bounded-predicate": (-16, 15), "invocations": (0, 256),
}
KINDS = tuple(RANGES)
OPERATORS = {"subtract": "-", "counter": "+", "invocations": "*"}


def _operands(kind, args):
    n = args.get("n")
    lo, hi = {"bounded-predicate": (-16, 15), "invocations": (1, 256)}.get(kind, (0, 2**31 - 1))
    if type(n) is not int or not lo <= n <= hi:
        return None
    if kind in OPERATORS:
        return (OPERATORS[kind], n) if args.keys() == {"n"} else None
    operator = args.get("op")
    if operator not in (">", ">="):
        return None
    if kind == "bounded-predicate":
        return (operator, n) if args.keys() == {"n", "op"} else None
    if args.keys() != {"n", "op", "yes", "no"}:
        return None
    yes, no = args["yes"], args["no"]
    if any(type(amount) is not int or not 0 <= amount < 2**31 for amount in (yes, no)):
        return None
    return operator, n, yes, no


def _bash(kind, operands):
    lo, hi = RANGES[kind]
    operator, n, *fees = operands
    validate = (
        "#!/usr/bin/env bash\n"
        "if [[ $# -ne 1 || ! $1 =~ ^([+-]?)([0-9]{1,10})$ ]]; then exit 2; fi\n"
        "amount=$(( 10#${BASH_REMATCH[2]} ))\n"
        'if [[ ${BASH_REMATCH[1]} == "-" ]]; then amount=$(( -amount )); fi\n'
        f"if (( amount < {lo} || amount > {hi} )); then exit 2; fi\n"
    )
    if kind == "bounded-predicate":
        return (validate + f"if (( amount {operator} {n} )); then\n"
                "  printf '%s\\n' BLED_BOOLEAN=true\nelse\n  printf '%s\\n' BLED_BOOLEAN=false\nfi\n")
    if kind == "fee":
        yes, no = fees
        calculate = f"if (( amount {operator} {n} )); then\n  result={yes}\nelse\n  result={no}\nfi\n"
    else:
        calculate = f"result=$(( amount {operator} {n} ))\n"
    return validate + calculate + 'printf "BLED_INTEGER=%d\\n" "$result"\n'


def _cmake(kind, operands):
    lo, hi = RANGES[kind]
    operator, n, *fees = operands
    validate = (
        "cmake_minimum_required(VERSION 3.12)\n"
        'if(NOT DEFINED amount OR NOT "${amount}" MATCHES "^[+-]?[0-9]+$" OR "${amount}" MATCHES "[^+0-9-]")\n'
        '  message(FATAL_ERROR "Expected -Damount=<signed decimal>")\nendif()\n'
        'string(REGEX REPLACE "^[+-]" "" digits "${amount}")\n'
        'string(LENGTH "${digits}" input_length)\n'
        'if(input_length GREATER 10)\n'
        '  message(FATAL_ERROR "Expected at most ten decimal digits")\nendif()\n'
        'string(REGEX REPLACE "^0+" "" magnitude "${digits}")\n'
        'if(magnitude STREQUAL "")\n  set(magnitude 0)\nendif()\n'
        'if("${amount}" MATCHES "^-" AND NOT magnitude STREQUAL "0")\n'
        '  set(value "-${magnitude}")\nelse()\n  set(value "${magnitude}")\nendif()\n'
        f"if(value LESS {lo} OR value GREATER {hi})\n"
        '  message(FATAL_ERROR "Amount is outside the observation domain")\nendif()\n'
    )
    comparison = "GREATER_EQUAL" if operator == ">=" else "GREATER"
    if kind == "bounded-predicate":
        return (validate + f"if(value {comparison} {n})\n"
                '  message(STATUS "BLED_BOOLEAN=true")\nelse()\n'
                '  message(STATUS "BLED_BOOLEAN=false")\nendif()\n')
    if kind == "fee":
        yes, no = fees
        calculate = f"if(value {comparison} {n})\n  set(result {yes})\nelse()\n  set(result {no})\nendif()\n"
    else:
        calculate = f'math(EXPR result "${{value}} {operator} {n}")\n'
    return validate + calculate + 'message(STATUS "BLED_INTEGER=${result}")\n'


def emit(plan, target):
    """Emit a decimal-input script with distinct integer and Boolean output records."""
    if target not in TARGETS or plan.kind not in KINDS:
        return None
    operands = _operands(plan.kind, plan.args)
    if operands is None:
        return None
    return (_bash if target == "bash" else _cmake)(plan.kind, operands)
