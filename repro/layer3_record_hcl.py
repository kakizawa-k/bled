"""Run the generated row expressions in a fresh Terraform console."""
from bled.ingest.observe import Plan
from bled.ingest.record_hcl import KINDS, emit
from layer2 import same
from layer2_reference import ReferenceError
from layer3_predicate_hcl import console, runtime
from layer3_record_dynamic import _decode, _valid_input


def execute(target, source, kind, inputs):
    if target != "hcl" or kind not in KINDS:
        raise ValueError((target, kind))
    if len(inputs) > 128 or not all(_valid_input(kind, x) for x in inputs):
        raise ValueError("invalid record inputs")
    return _decode(console(source, {"inputs": inputs}, "local.observations"), kind, len(inputs))


def controls():
    def observe(kind, args, batches):
        return execute("hcl", emit(Plan(kind, args), "hcl"), kind, batches)

    args = {"n": 7, "op": ">="}
    rows = [{"id": "B", "amount": 7}, {"id": "A", "amount": None}, {"id": "C"}, {"id": "B", "amount": 7}]
    if not same(observe("filter-rows", args, [rows, []]), [[rows[0], rows[3]], []]):
        raise ValueError("lost a duplicate, missing value or empty table")
    triple = ["z", "urn:amount", 7]
    triples = [triple, triple, ["z", "urn:amount", 8], ["a", "other", 11]]
    if not same(observe("bindings", args, [triples]), [["z", "z"]]):
        raise ValueError("lost RDF graph semantics")
    select = dict(args, table="prices", field="cents", projection="sku")
    if observe("select", select, [{"prices": [{"sku": "A", "cents": 7}], "orders": []}]) != [["A"]]:
        raise ValueError("lost the table or column identifier")
    if observe("outdated", {"prerequisite": "input"}, [{}, {"build": 0, "input": 0}]) != [True, False]:
        raise ValueError("incorrect missing or equal timestamp")
    for kind, bad in (("outdated", "1"), ("echo-if", "{}")):
        source = 'variable "inputs" {}\nlocals { observations = [for x in var.inputs : ' + bad + '] }'
        try:
            execute("hcl", source, kind, [{"input": 0}] if kind == "outdated" else [0])
        except ReferenceError:
            continue
        raise ValueError("accepted a wrong Terraform result type")
