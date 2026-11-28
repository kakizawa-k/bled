"""Negative controls for profile selection, native generation and receipt validation."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from layer1 import cases
from layer2 import same
from layer3 import DOMAIN_SOURCES, domain_source_examples, COBOL_INPUT, COMPUTE_INPUTS, CUDA_INPUT, HDL_INPUTS, ISA_INPUTS, QUERY_INPUTS, RECEIPTS, matrix
import layer3_alternate_sources
from layer3_hdl_inputs import examples as hdl_examples
from layer3_query_inputs import examples as query_examples
from layer3_gpu_inputs import examples as gpu_examples
from layer3_compute_inputs import examples as compute_examples
from layer3_isa_inputs import examples as isa_examples
from layer3_cobol_inputs import examples as cobol_examples
import layer3_patterns
from layer3_evidence import run_output
from layer3_domains import DOMAIN_RECORD
from layer3_examples import EVIDENCE, SCIENCE_EVIDENCE, EMBEDDED_EVIDENCE, BANKING_EVIDENCE, DOCUMENT_EVIDENCE, CONTACT_EVIDENCE, apply_examples
from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import Unsupported
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def refusals():
    unit = ingest.read("rust", "pub fn free(amount: u32) -> bool { amount > 9 }")
    data = [8, 9, 10]
    output = export_unit(unit, "python")
    actual = run_output("python", output, "predicate", data)
    if not same(actual, [False, False, True]):
        raise ValueError("changed operator or third threshold was lost")
    if same(run_output("python", output.replace(" > ", " >= "), "predicate", data), actual):
        raise ValueError("strict-to-inclusive mutation escaped detection")
    for target, source in [
            ("vhdl", ingest.read("rust", "fn sample(bytes: [u8; 2]) -> u16 { u16::from_le_bytes(bytes) }")),
            ("sql", ingest.read("sql", "SELECT amount FROM orders WHERE amount >= 7;")),
            ("x86", ingest.read("arm", "add w0, w1, #7"))]:
        try:
            export_unit(source, target)
        except Unsupported:
            continue
        raise ValueError(f"{target}: exported an incompatible profile")


def evidence_faults():
    rows = cases()
    original = json.loads(RECEIPTS.read_text(encoding="utf8"))
    for field in ("source", "output", "inputs_sha256", "source_values", "output_values", "source_runtime", "output_runtime"):
        records = deepcopy(original)
        r = next(r for r in records if r["id"] == "javascript")
        if field == "inputs_sha256":
            r[field] = "0" * 64
        elif field.endswith("_runtime"):
            r[field] = ""
        else:
            r[field].reverse()
        try:
            matrix(rows, records)
        except ValueError:
            continue
        raise ValueError(f"mutated {field} escaped detection")
    new = json.loads(DOMAIN_RECORD.read_text(encoding="utf8"))
    for field in ("source_sha256", "output", "inputs_sha256", "values"):
        records = deepcopy(new)
        r = next(row for row in records if row["source"] == "ladder" and row["target"] == "st")
        if field == "inputs_sha256":
            r[field] = "0" * 64
        else:
            r[field].reverse()
        try:
            matrix(rows, original, records)
        except ValueError:
            continue
        raise ValueError(f"mutated domain receipt {field} escaped detection")
    base = matrix(rows, original)
    inputs = json.loads(EVIDENCE.read_text(encoding="utf8"))
    for field in ("unit_sha256", "source_values", "output", "values"):
        changed = deepcopy(inputs)
        receipt = changed[0] if field in ("unit_sha256", "source_values") else changed[0]["targets"]["sql"]
        receipt[field].reverse()
        try:
            apply_examples(base, changed)
        except ValueError:
            continue
        raise ValueError(f"exchanged additional input receipt {field} escaped detection")
    earlier = apply_examples(base, inputs)
    scientific = json.loads(SCIENCE_EVIDENCE.read_text(encoding="utf8"))
    for source, target in (("r", "awk"), ("julia", "sql")):
        changed = deepcopy(scientific)
        sample = next(r for r in changed if r["language"] == source)
        sample["targets"][target]["values"].reverse()
        try:
            apply_examples(earlier, changed, suite="science")
        except ValueError:
            continue
        raise ValueError(f"{source} -> {target}: swapped science variants escaped detection")
    earlier = apply_examples(earlier, scientific, suite="science")
    embedded = json.loads(EMBEDDED_EVIDENCE.read_text(encoding="utf8"))
    for sample_id, isa in (("c", "x86"), ("cpp", "riscv"), ("rust", "arm")):
        changed = deepcopy(embedded)
        receipt = next(r for r in changed if r["language"] == sample_id)
        receipt["targets"][isa]["values"].reverse()
        try:
            apply_examples(earlier, changed, suite="embedded")
        except ValueError:
            continue
        raise ValueError(f"{sample_id} -> {isa}: swapped results escaped detection")

    earlier = apply_examples(earlier, embedded, suite="embedded")
    banking = json.loads(BANKING_EVIDENCE.read_text(encoding="utf8"))
    for index, row in enumerate(banking):
        for destination in [None, *row["targets"]]:
            changed = deepcopy(banking)
            rec = changed[index]
            values = rec["source_values"] if destination is None else rec["targets"][destination]["values"]
            values.reverse()
            try:
                apply_examples(earlier, changed, suite="banking")
            except ValueError:
                continue
            raise ValueError(f"{row['language']} / {destination}: swapped banking observations escaped detection")

    earlier = apply_examples(earlier, banking, suite="banking")
    patterns = json.loads(layer3_patterns.EVIDENCE.read_text(encoding="utf8"))
    patterns += layer3_patterns.workstation_receipts([layer3_patterns.WORKSTATION_EVIDENCE])
    for field in ("values", "outputs", "inputs_sha256", "runtime"):
        changed = deepcopy(patterns)
        if field == "inputs_sha256":
            changed[0][field] = "0" * 64
        elif field == "runtime":
            changed[0][field] = {"name": "invalid metadata"}
        else:
            changed[0][field].reverse()
        try:
            layer3_patterns.apply(rows, original, earlier, changed)
        except ValueError:
            continue
        raise ValueError(f"mutated {field} in a shared target receipt escaped detection")

    current = layer3_patterns.apply(rows, original, earlier, patterns)
    for suite, path, target in (("documents", DOCUMENT_EVIDENCE, "html"), ("contacts", CONTACT_EVIDENCE, "ladder")):
        records = json.loads(path.read_text(encoding="utf8"))
        for destination in (None, target):
            changed = deepcopy(records)
            rec = changed[0]
            values = rec["source_values"] if destination is None else rec["targets"][destination]["values"]
            values.reverse()
            try:
                apply_examples(current, changed, suite=suite)
            except ValueError:
                continue
            raise ValueError(f"{suite}: swapped observations escaped detection")
        current = apply_examples(current, records, suite=suite)

    circuits = json.loads(HDL_INPUTS.read_text(encoding="utf8"))
    domain = json.loads(DOMAIN_RECORD.read_text(encoding="utf8"))
    fixtures = hdl_examples()
    for field in ("source_values", "source_sha256", "unit_sha256"):
        changed = deepcopy(circuits)
        changed[0][field].reverse()
        try:
            layer3_alternate_sources.apply(current, fixtures, changed, original, domain, patterns)
        except ValueError:
            continue
        raise ValueError(f"swapped circuit {field} escaped detection")
    for source_cases, path in ((query_examples(), QUERY_INPUTS), (compute_examples(), COMPUTE_INPUTS),
                               (isa_examples(), ISA_INPUTS), (cobol_examples(), COBOL_INPUT),
                               ([r for r in gpu_examples() if r["language"] == "cuda"], CUDA_INPUT)):
        changed = json.loads(path.read_text(encoding="utf8"))
        changed[0]["source_values"].reverse()
        try:
            layer3_alternate_sources.apply(current, source_cases, changed, original, domain, patterns)
        except ValueError:
            continue
        raise ValueError(f"swapped {path.name} results escaped detection")
    fresh = json.loads(DOMAIN_SOURCES.read_text(encoding="utf8"))
    required = {"current": "verilogams", "margin": "css", "move": "gcode", "bounded-predicate": "alloy",
                "quantum": "openqasm", "nodes": "xpath", "graph-nodes": "cypher", "predicate": "c",
                "subtract": "plsql", "counter": "latex"}
    for example in domain_source_examples():
        lang = example["language"]
        if example["kind"] not in required:
            continue
        receipt = next(r for r in fresh if (r["language"], r["kind"]) == (lang, example["kind"]))
        fewer_originals = [r for r in original if r["id"] != required[example["kind"]]]
        try:
            layer3_alternate_sources.apply(current, [example], [receipt], fewer_originals, domain, patterns)
        except ValueError:
            continue
        raise ValueError(f"{lang}: credited a domain target without its native result")
    predicate = next(r for r in domain_source_examples() if (r["language"], r["kind"]) == ("html", "predicate"))
    receipt = next(r for r in fresh if (r["language"], r["kind"]) == ("html", "predicate"))
    checked, [summary] = layer3_alternate_sources.apply(current, [predicate], [receipt], original, domain, patterns)
    if checked["html"]["apex"] != "T" or "apex" not in summary["unmeasured_targets"]:
        raise ValueError("emitted Apex was credited without a native runtime")
    changed = deepcopy(original)
    next(r for r in changed if r["id"] == "apex")["output"].reverse()
    try:
        layer3_alternate_sources.apply(current, [predicate], [receipt], changed, domain, patterns)
    except ValueError:
        pass
    else:
        raise ValueError("unavailable Apex receipt with different program hashes was accepted")
    fewer = [r for r in patterns if (r["kind"], r["target"]) != ("subtract", "java")]
    try:
        layer3_alternate_sources.apply(current, fixtures, circuits, original, domain, fewer)
    except ValueError:
        pass
    else:
        raise ValueError("circuit matched without the native Java target run")



if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        refusals()
        evidence_faults()
        print("Strict comparisons, profile refusals and native receipt faults checked")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        r = run_capped([sys.executable, "-B", __file__, "--worker"], 4, 120, cwd=str(Path.cwd()))
        print(r.stdout, end="")
        print(r.stderr, file=sys.stderr, end="")
        sys.exit(r.returncode)
