"""Select build settings using GNU Make's decimal key comparison."""

KINDS = ("predicate", "fee", "echo-if")
MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    if target != "make" or plan.kind not in KINDS:
        return None
    a = plan.args
    fields = {"n", "op", "yes", "no"} if plan.kind == "fee" else {"n", "op"}
    if a.keys() != fields or type(a["n"]) is not int or not 0 <= a["n"] <= MAX_AMOUNT or a["op"] not in (">", ">="):
        return None
    if plan.kind == "fee":
        if any(type(a[key]) is not int or not 0 <= a[key] <= MAX_AMOUNT for key in ("yes", "no")):
            return None
        yes, no = str(a["yes"]), str(a["no"])
    else:
        yes, no = ("true", "false") if plan.kind == "predicate" else ("free", "")
    # Numeric order equals lexical order for ten decimal digits. For a strict
    # comparison, append a suffix to the threshold key so equality sorts below it.
    digits = "$(amount)"
    for digit in range(10):
        digits = f"$(subst {digit},{digit} ,{digits})"
    padding = "\n".join(f"zeroes_{width} := {'0' * (10-width)}" for width in range(1, 11))
    threshold = f"k{a['n']:010d}" + ("z" if a["op"] == ">" else "")
    return (f"{padding}\n"
            f"digits := $(strip {digits})\n"
            "ifneq ($(words $(amount)),1)\n$(error expected a decimal amount)\nendif\n"
            "ifneq ($(filter-out 0 1 2 3 4 5 6 7 8 9,$(digits)),)\n$(error invalid digit)\nendif\n"
            "ifeq ($(origin zeroes_$(words $(digits))),undefined)\n$(error invalid amount width)\nendif\n"
            "key := k$(zeroes_$(words $(digits)))$(strip $(amount))\n"
            "ifneq ($(lastword $(sort k2147483647 $(key))),k2147483647)\n$(error amount exceeds int32)\nendif\n"
            f"limit := {threshold}\n"
            f"result := $(if $(filter $(key),$(lastword $(sort $(key) $(limit)))),{yes},{no})\n")
