"""Emit a Terraform expression over a bounded list of nonnegative integers."""

MAX_AMOUNT = 2**31 - 1


def emit(plan, target):
    if target != "hcl" or plan.kind != "predicate" or plan.args.keys() != {"op", "n"}:
        return None
    n, op = plan.args["n"], plan.args["op"]
    if type(n) is not int or not 0 <= n <= MAX_AMOUNT or op not in (">=", ">"):
        return None
    return ('variable "amounts" {\n'
            '  type = list(number)\n'
            '  nullable = false\n'
            '  validation {\n'
            f'    condition = alltrue([for x in var.amounts : x >= 0 && x <= {MAX_AMOUNT} && floor(x) == x])\n'
            '    error_message = "Amounts must be nonnegative 32-bit integers."\n'
            '  }\n'
            '}\n\n'
            'locals {\n'
            f'  matches = [for amount in var.amounts : amount {op} {n}]\n'
            '}\n')
