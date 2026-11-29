"""Join native net-deduction runs to exact program pairs already checked by the matrix."""

import re

from bled.ingest import read, sas_net_input, vendor_net_inputs
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from layer2 import same
from layer2_inputs import vectors
from layer3_alternate_sources import NET_TARGET_HASHES
from layer3_evidence import digest, input_digest


RUNTIME_LABELS = {
    "sas": re.compile(r"SAS [0-9]+(?:\.[0-9]+)+(?:[A-Za-z0-9 ._-]*)"),
    "rpg": re.compile(r"IBM i ILE RPG (?:V?[0-9]+)[A-Za-z0-9 ._-]*"),
    "pli": re.compile(r"IBM Enterprise PL/I (?:for z/OS )?V?[0-9]+[A-Za-z0-9 ._-]*"),
}


def _check_programs(language, fee, inputs, expected):
    authored = (sas_net_input.source(fee) if language == "sas"
                else vendor_net_inputs.source(language, fee))
    plsql = read("plsql", f"BEGIN net := amount - {fee}; END;")
    generated = export_unit(plsql, language)
    for program in (authored, generated):
        plan = lower(read(language, program))
        if (plan.kind != "subtract" or not same(plan.args, {"n": fee})
                or not same([plan.execute(x) for x in inputs], expected)):
            raise ValueError(f"{language}: incorrect net deduction in source or generated program")
    return digest(authored), digest(generated)


def validate(receipt):
    """Bind both native runs and the third-fee control to the current programs and oracle."""
    if type(receipt) is not dict or receipt.get("id") not in tuple(NET_TARGET_HASHES):
        raise ValueError("expected a native net-deduction receipt for RPG, PL/I or SAS")
    language = receipt["id"]
    if receipt.get("kind") != "subtract" or receipt.get("method") != "separate-run":
        raise ValueError(f"{language}: expected separate native source and output runs for subtract")
    for role in ("source_runtime", "output_runtime"):
        if type(receipt.get(role)) is not str or not RUNTIME_LABELS[language].fullmatch(receipt[role]):
            raise ValueError(f"{language}: missing native dialect or release in {role}")

    inputs, expected = vectors("subtract")
    source, output = [], []
    for fee, wanted in zip((7, 8), expected, strict=True):
        src, dest = _check_programs(language, fee, inputs, wanted)
        source.append(src)
        output.append(dest)
    if (tuple(output) != NET_TARGET_HASHES[language] or tuple(source) != NET_TARGET_HASHES[language]
            or receipt.get("source") != source or receipt.get("output") != output
            or receipt.get("inputs_sha256") != input_digest(inputs)
            or not same(receipt.get("source_values"), expected)
            or not same(receipt.get("output_values"), expected)):
        raise ValueError(f"{language}: native programs, inputs or observations differ from the canonical pair")

    control_inputs = [-2**30, -1, 0, 8, 9, 10, 2**30]
    wanted = [x - 9 for x in control_inputs]
    src, dest = _check_programs(language, 9, control_inputs, wanted)
    control = receipt.get("control")
    if (type(control) is not dict or not same(control.get("deduction"), 9)
            or not same(control.get("inputs"), control_inputs)
            or control.get("source_sha256") != src or control.get("output_sha256") != dest
            or not same(control.get("source_values"), wanted) or not same(control.get("output_values"), wanted)):
        raise ValueError(f"{language}: third-fee native control is missing or differs")
    return language


def apply(cells, receipts, primary_roundtrips, alternate_stats, pending_stats):
    """Only prevalidated subtract routes can use the supplemental native source or output."""
    if not receipts:
        return cells, set()
    native = {validate(receipt) for receipt in receipts}
    if len(native) != len(receipts):
        raise ValueError("duplicate native net-deduction receipt")
    updated = {src: row.copy() for src, row in cells.items()}
    proven = set()

    def record(src, dest, source_ran, target_ran):
        if source_ran and target_ran:
            proven.add((src, dest))
            updated[src][dest] = "✓"
        elif updated[src][dest] in ("–", "B"):
            if source_ran:
                updated[src][dest] = "T"
            elif target_ran:
                updated[src][dest] = "S"

    for (src, dest), status in primary_roundtrips.items():
        if dest in native:
            record(src, dest, status == "T", True)
    for row in alternate_stats:
        if row["kind"] == "subtract":
            for dest in native.intersection(row["unmeasured_targets"]):
                record(row["language"], dest, True, True)

    input_hash = input_digest(vectors("subtract")[0])
    bound_sources = set()
    for row in pending_stats:
        src = row["language"]
        if (row["kind"] != "subtract" or src not in NET_TARGET_HASHES
                or row["source_sha256"] != list(NET_TARGET_HASHES[src]) or row["inputs_sha256"] != input_hash):
            continue
        bound_sources.add(src)
        if src in native:
            for dest in row["observed_targets"]:
                record(src, dest, True, True)
        for dest in row["unmeasured_targets"]:
            record(src, dest, src in native, dest in native)
    if not native <= bound_sources:
        raise ValueError("native net-deduction receipt has no matching assessed source fixture")
    return updated, proven
