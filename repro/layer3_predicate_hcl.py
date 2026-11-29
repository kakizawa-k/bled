"""Evaluate a generated Terraform module using Terraform's own expression engine."""
from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.predicate_hcl import MAX_AMOUNT, emit
from layer2_reference import ReferenceError, call


@lru_cache(maxsize=1)
def runtime(target):
    if target != "hcl":
        raise ValueError(target)
    with TemporaryDirectory() as tmp:
        version = json.loads(call(["terraform", "version", "-json"], Path(tmp))[0])
    return "Terraform " + version["terraform_version"]


def console(source, variables, expression):
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "main.tf").write_bytes(source.encode())
        (work / "input.tfvars.json").write_bytes(json.dumps(variables).encode())
        output = call(["terraform", "console", "-no-color", "-var-file=input.tfvars.json"],
                      work, f"jsonencode({expression})\n")[0]
    return json.loads(output)


def execute(target, source, kind, inputs):
    if target != "hcl" or kind != "predicate":
        raise ValueError((target, kind))
    if len(inputs) > 128 or any(type(x) is not int or not 0 <= x <= MAX_AMOUNT for x in inputs):
        raise ValueError("expected nonnegative int32 inputs")
    results = json.loads(console(source, {"amounts": inputs}, "local.matches"))
    if type(results) is not list or len(results) != len(inputs) or any(type(x) is not bool for x in results):
        raise ReferenceError("expected one Terraform Boolean per amount")
    return results


def controls():
    for op, expected in ((">", [False, False, True]), (">=", [False, True, True])):
        program = emit(Plan("predicate", {"op": op, "n": MAX_AMOUNT - 1}), "hcl")
        if execute("hcl", program, "predicate", [MAX_AMOUNT - 2, MAX_AMOUNT - 1, MAX_AMOUNT]) != expected:
            raise ValueError("incorrect Terraform boundary")
    if execute("hcl", program, "predicate", []) != []:
        raise ValueError("expected an empty sequence")
    for bad in ('"true"', '1'):
        changed = program.replace(f"amount >= {MAX_AMOUNT - 1}]", bad + "]")
        try:
            execute("hcl", changed, "predicate", [0])
        except ReferenceError:
            continue
        raise ValueError("accepted a non-Boolean Terraform value")
