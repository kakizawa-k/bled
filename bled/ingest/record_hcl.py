"""Terraform expressions for row projections, filtered records and build inputs."""
from .record_dynamic import KINDS, _valid


def emit(plan, target):
    kind, a = plan.kind, plan.args
    if target != "hcl" or kind not in KINDS or not _valid(kind, a):
        return None
    if kind == "outdated":
        expression = f'try(x.build, null) == null ? true : x.build < x["{a["prerequisite"]}"]'
    else:
        comparison = f"{a['op']} {a['n']}"
        if kind == "echo-if":
            expression = f'x {comparison} ? ["free"] : []'
        elif kind == "bindings":
            # A graph is a set of triples; two different triples may project to the same subject.
            expression = ('sort([for triple in distinct([for t in x : jsonencode(t)]) : jsondecode(triple)[0] '
                          f'if jsondecode(triple)[1] == "urn:amount" && jsondecode(triple)[2] {comparison}])')
        elif kind == "awk":
            fields = 'regexall("[^ \\t]+", line)'
            expression = (f'[for line in x : {fields}[{a["printno"] - 1}] '
                          f'if tonumber({fields}[{a["fieldno"] - 1}]) {comparison}]')
        else:
            rows = f'x["{a["table"]}"]' if kind == "select" else "x"
            field = a["field"] if kind == "select" else "amount"
            projection = a["projection"] if kind == "select" else "id"
            item = "row" if kind == "filter-rows" else f'row["{projection}"]'
            amount = f'row["{field}"]'
            expression = f'[for row in {rows} : {item} if try({amount}, null) == null ? false : {amount} {comparison}]'
            if kind != "filter-rows":
                expression = f"sort({expression})"
    return ('variable "inputs" {\n  type = any\n  nullable = false\n}\n\n'
            f'locals {{\n  observations = [for x in var.inputs : {expression}]\n}}\n')
