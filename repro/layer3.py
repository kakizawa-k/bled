"""Exercise all ordered pairs of the 82 bounded source and output profiles."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from layer1 import cases, ROOT
from layer2 import same, suite_for, SUITES
from layer2_inputs import vectors
from layer3_domains import ADDITIONS, DOMAIN_RECORD, execute as execute_target
from layer3_examples import EVIDENCE as INPUT_EVIDENCE, SCIENCE_EVIDENCE, EMBEDDED_EVIDENCE, BANKING_EVIDENCE, DOCUMENT_EVIDENCE, CONTACT_EVIDENCE, apply_examples
import layer3_patterns
import layer3_alternate_sources
import layer3_net_runtime
import layer3_vendor_net_inputs
import layer3_sas_net_input
from layer3_hdl_inputs import examples as hdl_examples
from layer3_query_inputs import examples as query_examples
from layer3_gpu_inputs import examples as gpu_examples
from layer3_compute_inputs import examples as compute_examples
from layer3_isa_inputs import examples as isa_examples
from layer3_cobol_inputs import examples as cobol_examples
from layer3_modelica_inputs import examples as modelica_examples
from layer3_openqasm_comparison import examples as openqasm_comparison_examples
from layer3_alloy_scalar_input import examples as alloy_scalar_examples
from layer3_circuit_numeric_inputs import examples as circuit_numeric_examples
from layer3_native_comparison_inputs import examples as native_comparison_examples
from layer3_kernel_flag_inputs import examples as kernel_flag_examples
from layer3_gcode_flag import examples as gcode_flag_examples
from layer3_ladder_comparison import examples as ladder_comparison_examples
from layer3_analog_comparison import examples as analog_comparison_examples
from layer3_isa_comparison_inputs import examples as isa_comparison_examples
from layer3_gcode_increment import examples as travel_examples
from layer3_query_comparison_inputs import examples as query_comparison_examples
from layer3_css_comparison_inputs import examples as css_comparison_examples
from layer3_config_predicate_inputs import examples as config_comparison_examples
from layer3_shader_comparison_inputs import examples as shader_comparison_examples
from layer3_shell_predicate_inputs import examples as shell_comparison_examples
from layer3_script_record_inputs import examples as script_record_examples
from layer3_xml_amount_inputs import examples as xml_amount_examples
from layer3_html_query_inputs import examples as html_query_examples
from layer3_style_inputs import examples as style_examples
from layer3_cnc_inputs import examples as cnc_examples
from layer3_bitfield_inputs import examples as bitfield_examples
from layer3_quantum_inputs import examples as quantum_examples
from layer3_evidence import digest, input_digest, variants
from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower, Unsupported
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure

HERE = Path(__file__).resolve().parent
RECEIPTS = HERE / "layer3-evidence.json"
HDL_INPUTS = HERE / "layer3-hdl-input-evidence.json"
QUERY_INPUTS = HERE / "layer3-query-input-evidence.json"
CUDA_INPUT = HERE / "layer3-cuda-input-evidence.json"
COMPUTE_INPUTS = HERE / "layer3-compute-input-evidence.json"
ISA_INPUTS = HERE / "layer3-isa-input-evidence.json"
COBOL_INPUT = HERE / "layer3-cobol-input-evidence.json"
DOMAIN_SOURCES = HERE / "layer3-domain-source-evidence.json"
WORKSTATION_SOURCES = HERE / "layer3-workstation-source-evidence.json"


def read_net_runtime_receipts(directory):
    receipts = []
    for path in sorted(directory.glob("*.json")):
        if path.stat().st_size > 65536:
            raise ValueError(f"{path.name}: net runtime record exceeds 64 KiB")
        receipt = json.loads(path.read_text(encoding="utf8"))
        if not isinstance(receipt, dict) or receipt.get("id") != path.stem:
            raise ValueError(f"{path.name}: expected a net runtime record named after its source format")
        receipts.append(receipt)
    return receipts


def workstation_source_examples():
    return ([r for r in kernel_flag_examples() if r["language"] == "cuda"]
            + [r for r in native_comparison_examples() if r["language"] == "dax"])



def domain_source_examples():
    return (modelica_examples() + style_examples() + cnc_examples() + bitfield_examples() + quantum_examples()
            + openqasm_comparison_examples() + analog_comparison_examples() + isa_comparison_examples() + travel_examples() + query_comparison_examples()
            + css_comparison_examples() + config_comparison_examples() + shader_comparison_examples() + shell_comparison_examples()
            + script_record_examples() + html_query_examples() + xml_amount_examples() + [r for r in gpu_examples() if r["language"] == "metal"]
            + alloy_scalar_examples() + circuit_numeric_examples() + gcode_flag_examples() + ladder_comparison_examples()
            + [r for r in native_comparison_examples() if r["language"] != "dax"]
            + [r for r in kernel_flag_examples() if r["language"] != "cuda"])


def collect(directory, supplements):
    """Require one complete runtime suite per file and retain source provenance."""
    by_id = {}
    fixtures = cases()
    for suite, filename in SUITES.items():
        paths = list(directory.rglob("layer3-" + filename))
        if len(paths) != 1:
            raise ValueError(f"expected one output evidence file for {suite}")
        items = json.loads(paths[0].read_text(encoding="utf8"))
        if [r["id"] for r in items] != [r["id"] for r in fixtures if suite_for(r["id"]) == suite]:
            raise ValueError(f"incomplete or unexpected evidence in {suite}")
        by_id.update((r["id"], r) for r in items)
    if supplements:
        for r in supplements:
            key = r["id"]
            if (key not in ("cuda", "dax") or by_id[key]["source_status"] == "PASS"
                    or r["source_status"] != "PASS" or r["source"] != by_id[key]["source"]):
                raise ValueError(f"inconsistent vendor supplement: {key}")
            by_id[key] = r
    return [by_id[r["id"]] for r in fixtures]


def matrix(rows, receipts, domain_records=None, *, deferred_cells=None):
    """Replay the historical base. Collect later target round trips for use after the pinned tables."""
    roundtrip_targets = layer3_alternate_sources.unavailable_net_target_keys(receipts)
    roundtrip_profiles = {(kind, dest) for dest, kind, _, _ in roundtrip_targets}
    if domain_records is None:
        domain_records = json.loads(DOMAIN_RECORD.read_text(encoding="utf8"))
    selected = {(r["id"], dest) for r in receipts for dest in ADDITIONS.get(r["kind"], ())}
    domain = {(r["source"], r["target"]): r for r in domain_records}
    if len(domain) != len(domain_records) or domain.keys() != selected:
        raise ValueError("new output receipts are incomplete, duplicated or unexpected")
    if [r["id"] for r in rows] != [r["id"] for r in receipts]:
        raise ValueError("runtime receipts must cover every profile once in inventory order")
    units, observed = {}, {}
    for row, rec in zip(rows, receipts, strict=True):
        key = row["id"]
        src = variants(row)
        if list(map(digest, src)) != rec["source"]:
            raise ValueError(f"{key}: source changed since reference execution")
        units[key] = [ingest.read(key, text) for text in src]
        plans = [lower(u) for u in units[key]]
        kind = rec["kind"]
        if any(p.kind != kind for p in plans):
            raise ValueError(f"{key}: changed observation")
        data, expected = vectors(kind)
        if rec["inputs_sha256"] != input_digest(data):
            raise ValueError(f"{key}: runtime inputs changed")
        actual = [[p.execute(v) for v in data] for p in plans]
        if not same(actual, expected) or same(actual[0], actual[1]):
            raise ValueError(f"{key}: Bled or swapped-variant control failed")
        observed[key] = actual
        if rec["source_status"] == "PASS":
            if (not same(rec["source_values"], actual) or not same(rec["output_values"], actual)
                    or not rec.get("source_runtime") or not rec.get("output_runtime")
                    or rec["method"] != "separate-run"):
                raise ValueError(f"{key}: independent source or target observation mismatch")
        elif rec["source_status"] not in ("ENV", "NO_REFERENCE", "REFUSED") or not rec["reason"]:
            raise ValueError(f"{key}: missing reference diagnostic")
    # Replay the historical matrix first. Later source examples are pinned to its
    # digest. Shared target programs are verified separately after those examples.
    later = layer3_patterns.scheduled_pairs()
    cells = {}
    for source in receipts:
        key = source["id"]
        cells[key] = {}
        for target in receipts:
            dest = target["id"]
            emitted = []
            for unit in units[key]:
                try:
                    emitted.append(export_unit(unit, dest))
                except Unsupported:
                    emitted.append(None)
            if (source["kind"], dest) in roundtrip_profiles:
                if (None in emitted or (dest, source["kind"], source["inputs_sha256"],
                                       tuple(map(digest, emitted))) not in roundtrip_targets):
                    raise ValueError(f"{key} -> {dest}: generated variants differ from the round-trip evidence")
                if deferred_cells is not None:
                    deferred_cells[key, dest] = "T" if source["source_status"] == "PASS" else "B"
                cells[key][dest] = "–"
                continue
            if (source["kind"], dest) in later and (key, dest) not in selected and source["kind"] != target["kind"]:
                if None in emitted or emitted[0] == emitted[1]:
                    raise ValueError(f"{key} -> {dest}: missing distinct pattern outputs")
                cells[key][dest] = "–"
                continue
            if (key, dest) in selected:
                extra = domain[key, dest]
                if (source["kind"] == target["kind"] or None in emitted or not extra.get("runtime")
                        or extra["kind"] != source["kind"] or extra["source_sha256"] != source["source"]
                        or extra["inputs_sha256"] != source["inputs_sha256"]
                        or extra["output"] != list(map(digest, emitted))
                        or not same(extra["values"], observed[key])):
                    raise ValueError(f"{key} -> {dest}: domain output evidence mismatch")
                status = "✓" if source["source_status"] == "PASS" else "S"
            elif emitted == [None, None]:
                if key == dest:
                    raise ValueError(f"{key}: identity output missing")
                status = "–"
            elif None in emitted or list(map(digest, emitted)) != target["output"]:
                raise ValueError(f"{key} -> {dest}: missing execution evidence for emitted bytes")
            elif source["kind"] != target["kind"]:
                raise ValueError(f"{key} -> {dest}: incompatible observation or inputs")
            elif source["source_status"] != "PASS":
                status = "B" if target["source_status"] != "PASS" else "S"
            elif target["source_status"] != "PASS":
                status = "T"
            elif not same(observed[key], target["output_values"]):
                raise ValueError(f"{key} -> {dest}: generated program disagrees with Bled")
            else:
                status = "✓"
            cells[key][dest] = status
    # Pin every previous pair, including the 5,062 outside the original profiles.
    baseline = {key: {dest: "–" if (key, dest) in selected else code
                      for dest, code in targets.items()} for key, targets in cells.items()}
    if input_digest(baseline) != "7251940c3bdf0fb5ef1990d75d494499d8e03470432034ae1cc9aca652b30bc8":
        raise ValueError("directions outside the selected expansion differ from baseline 316a61f")
    return cells


def other_behavior_directions(records, base_cells, suite_evidence, alternate_stats):
    """Collect distinct directions with a validated witness beyond the common predicate."""
    by_kind = {}
    for kind, target in layer3_patterns.scheduled_pairs():
        by_kind.setdefault(kind, set()).add(target)
    directions = set()
    for record in records:
        source, kind = record["id"], record["kind"]
        if kind == "predicate" or record["source_status"] != "PASS":
            continue
        directions.update((source, dest) for dest, status in base_cells[source].items() if status == "✓")
        # The pattern validator has already checked every scheduled route for this source.
        directions.update((source, dest) for dest in by_kind.get(kind, ()))
    directions.update((r["language"], dest) for suite in suite_evidence for r in suite
                      if r["kind"] != "predicate" for dest in r["targets"])
    directions.update((r["language"], dest) for r in alternate_stats
                      if r["kind"] != "predicate" for dest in r["matched_targets"])
    return directions


def check_net_targets(fixtures):
    """Execute Python and SQLite directly from each source, in addition to the shared receipts."""
    inputs, expected = vectors("subtract")
    for fixture in fixtures:
        language = fixture["language"]
        for source, wanted in zip(fixture["sources"], expected, strict=True):
            unit = ingest.read(language, source)
            for dest in ("python", "sql"):
                output = export_unit(unit, dest)
                if not same(execute_target(dest, output, "subtract", inputs), wanted):
                    raise ValueError(f"{language} -> {dest}: generated net amounts differ from the oracle")


def main():
    from layer3_docs import render
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect", type=Path, help="directory containing six CI output receipts")
    p.add_argument("--vendor", type=Path, help="optional supplemental DAX/CUDA receipts")
    p.add_argument("--write", action="store_true", help="publish evidence and both tables")
    p.add_argument("--domain-evidence", type=Path, nargs="+", default=[DOMAIN_RECORD], help="fresh or published additional target runs")
    p.add_argument("--input-evidence", type=Path, default=INPUT_EVIDENCE, help="additional native source and target receipts")
    p.add_argument("--science-evidence", type=Path, default=SCIENCE_EVIDENCE, help="R and Julia source and target receipts")
    p.add_argument("--pattern-evidence", nargs="+", type=Path, default=[layer3_patterns.EVIDENCE],
                   help="execution receipts for shared target programs")
    p.add_argument("--compute-input-evidence", nargs="+", type=Path, default=[COMPUTE_INPUTS])
    p.add_argument("--isa-input-evidence", type=Path, default=ISA_INPUTS)
    p.add_argument("--cobol-input-evidence", type=Path, default=COBOL_INPUT)
    p.add_argument("--workstation-source-evidence", type=Path, nargs="+", default=[WORKSTATION_SOURCES])
    p.add_argument("--domain-source-evidence", type=Path, nargs="+", default=[DOMAIN_SOURCES])
    p.add_argument("--query-input-evidence", nargs="+", type=Path, default=[QUERY_INPUTS], help="native SQL, Cypher and SPARQL net amounts")
    p.add_argument("--cuda-input-evidence", type=Path, default=CUDA_INPUT, help="CUDA kernel native source execution on an NVIDIA workstation")
    p.add_argument("--hdl-input-evidence", type=Path, default=HDL_INPUTS, help="native signed subtraction circuits")
    p.add_argument("--contact-evidence", type=Path, default=CONTACT_EVIDENCE, help="native C contact and scan observations")
    p.add_argument("--workstation-evidence", nargs="+", type=Path, default=[layer3_patterns.WORKSTATION_EVIDENCE],
                   help="measured CUDA and Excel target results from a workstation with those runtimes")
    p.add_argument("--document-evidence", type=Path, default=DOCUMENT_EVIDENCE, help="native literal table observations")
    p.add_argument("--banking-evidence", type=Path, default=BANKING_EVIDENCE, help="COBOL and ABAP source and target receipts")
    p.add_argument("--embedded-evidence", type=Path, default=EMBEDDED_EVIDENCE, help="compiled C, C++ and Rust and target ISA receipts")
    p.add_argument("--json", type=Path, help="also write a machine-readable ordered-pair matrix")
    args = p.parse_args()
    if args.vendor and not args.collect:
        p.error("--vendor requires --collect")
    rows = cases()
    published = json.loads(RECEIPTS.read_text(encoding="utf8")) if RECEIPTS.exists() else []
    supplements = (json.loads(args.vendor.read_text(encoding="utf8")) if args.vendor else
                   [r for r in published if r["id"] in ("cuda", "dax")])
    records = collect(args.collect, supplements) if args.collect else published
    domain_records = [r for path in args.domain_evidence for r in json.loads(path.read_text(encoding="utf8"))]
    roundtrips = layer3_alternate_sources.unavailable_net_target_keys(records)
    primary_roundtrips = {}
    base_cells = matrix(rows, records, domain_records, deferred_cells=primary_roundtrips)
    batches = [("inputs", args.input_evidence, INPUT_EVIDENCE),
               ("science", args.science_evidence, SCIENCE_EVIDENCE),
               ("embedded", args.embedded_evidence, EMBEDDED_EVIDENCE),
               ("banking", args.banking_evidence, BANKING_EVIDENCE)]
    suite_evidence = []
    cells = base_cells
    for suite, fresh, _ in batches:
        evidence = json.loads(fresh.read_text(encoding="utf8"))
        cells = apply_examples(cells, evidence, suite=suite)
        suite_evidence.append(evidence)
    historical = cells
    pattern_records = [r for path in args.pattern_evidence for r in json.loads(path.read_text(encoding="utf8"))]
    workstation = layer3_patterns.workstation_receipts(args.workstation_evidence)
    pattern_cells = layer3_patterns.apply(rows, records, historical, pattern_records + workstation)
    overlays = [("documents", args.document_evidence, DOCUMENT_EVIDENCE),
                ("contacts", args.contact_evidence, CONTACT_EVIDENCE)]
    cells = pattern_cells
    for suite, fresh, _ in overlays:
        evidence = json.loads(fresh.read_text(encoding="utf8"))
        cells = apply_examples(cells, evidence, suite=suite)
        suite_evidence.append(evidence)
    alternate_inputs = [(hdl_examples(), [args.hdl_input_evidence], HDL_INPUTS),
                        (query_examples(), args.query_input_evidence, QUERY_INPUTS),
                        (domain_source_examples(), args.domain_source_evidence, DOMAIN_SOURCES),
                        (workstation_source_examples(), args.workstation_source_evidence, WORKSTATION_SOURCES),
                        (compute_examples(), args.compute_input_evidence, COMPUTE_INPUTS),
                        (isa_examples(), [args.isa_input_evidence], ISA_INPUTS),
                        (cobol_examples(), [args.cobol_input_evidence], COBOL_INPUT),
                        ([r for r in gpu_examples() if r["language"] == "cuda"], [args.cuda_input_evidence], CUDA_INPUT)]
    fixtures = [fixture for examples, _, _ in alternate_inputs for fixture in examples]
    native_batches = [[rec for path in paths for rec in json.loads(path.read_text(encoding="utf8"))]
                      for _, paths, _ in alternate_inputs]
    observations = [rec for batch in native_batches for rec in batch]
    for (src, dest), status in primary_roundtrips.items():
        if cells[src][dest] == "–":
            cells[src][dest] = status
    cells, alternate_stats = layer3_alternate_sources.apply(
        cells, fixtures, observations, records, domain_records, pattern_records + workstation,
        roundtrip_targets=roundtrips)
    layer3_vendor_net_inputs.controls()
    layer3_sas_net_input.controls()
    pending_fixtures = layer3_vendor_net_inputs.examples() + layer3_sas_net_input.examples()
    check_net_targets(pending_fixtures)
    cells, pending_stats = layer3_alternate_sources.apply_pending(
        cells, pending_fixtures, records, domain_records, pattern_records + workstation,
        roundtrip_targets=roundtrips)
    net_receipts = read_net_runtime_receipts(HERE / "layer3-net-runtime")
    cells, net_matches = layer3_net_runtime.apply(
        cells, net_receipts, primary_roundtrips, alternate_stats, pending_stats)
    other_directions = other_behavior_directions(records, base_cells, suite_evidence, alternate_stats) | net_matches
    if any(cells[src][dest] != "✓" for src, dest in other_directions):
        raise ValueError("an additional observation lacks a measured direction")
    if args.write:
        for (_, paths, frozen), native in zip(alternate_inputs, native_batches, strict=True):
            if paths != [frozen]:
                frozen.write_text(json.dumps(native, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    if args.write and args.workstation_evidence != [layer3_patterns.WORKSTATION_EVIDENCE]:
        layer3_patterns.WORKSTATION_EVIDENCE.write_text(json.dumps(workstation, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    if args.write and args.pattern_evidence != [layer3_patterns.EVIDENCE]:
        layer3_patterns.EVIDENCE.write_text(json.dumps(pattern_records, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    if args.json:
        args.json.write_text(json.dumps(cells, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    if args.write:
        for _, fresh, frozen in batches + overlays:
            if fresh != frozen:
                evidence = json.loads(fresh.read_text(encoding="utf8"))
                frozen.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    if args.write and args.domain_evidence != [DOMAIN_RECORD]:
        by_pair = {(r["source"], r["target"]): r for r in domain_records}
        ordered = [by_pair[r["id"], dest] for r in records for dest in ADDITIONS.get(r["kind"], ())]
        DOMAIN_RECORD.write_text("[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False)
                                 for r in ordered) + "\n]\n", encoding="utf8")
    if args.write and args.collect:
        RECEIPTS.write_text("[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False)
                            for r in records) + "\n]\n", encoding="utf8")
    if args.collect and not args.write:
        frozen_roundtrips = layer3_alternate_sources.unavailable_net_target_keys(published)
        published_primary = {}
        previous_base = previous = matrix(rows, published, deferred_cells=published_primary)
        previous_suites = []
        for suite, _, frozen in batches:
            evidence = json.loads(frozen.read_text(encoding="utf8"))
            previous = apply_examples(previous, evidence, suite=suite)
            previous_suites.append(evidence)
        frozen_patterns = json.loads(layer3_patterns.EVIDENCE.read_text(encoding="utf8"))
        previous = layer3_patterns.apply(rows, published, previous, frozen_patterns + layer3_patterns.workstation_receipts([layer3_patterns.WORKSTATION_EVIDENCE]))
        for suite, _, frozen in overlays:
            evidence = json.loads(frozen.read_text(encoding="utf8"))
            previous = apply_examples(previous, evidence, suite=suite)
            previous_suites.append(evidence)
        for (src, dest), status in published_primary.items():
            if previous[src][dest] == "–":
                previous[src][dest] = status
        previous, previous_stats = layer3_alternate_sources.apply(
            previous, fixtures, [r for _, _, file in alternate_inputs for r in json.loads(file.read_text(encoding="utf8"))], published,
            json.loads(DOMAIN_RECORD.read_text(encoding="utf8")),
            frozen_patterns + layer3_patterns.workstation_receipts([layer3_patterns.WORKSTATION_EVIDENCE]),
            roundtrip_targets=frozen_roundtrips)
        previous, previous_pending = layer3_alternate_sources.apply_pending(
            previous, pending_fixtures, published, json.loads(DOMAIN_RECORD.read_text(encoding="utf8")),
            frozen_patterns + layer3_patterns.workstation_receipts([layer3_patterns.WORKSTATION_EVIDENCE]),
            roundtrip_targets=frozen_roundtrips)
        previous, previous_net_matches = layer3_net_runtime.apply(
            previous, net_receipts, published_primary, previous_stats, previous_pending)
        if pending_stats != previous_pending or primary_roundtrips != published_primary:
            raise ValueError("fresh target evidence differs for source-runtime-pending examples")
        if previous != cells:
            raise ValueError("fresh runtime results differ from the published matrix")
        if (other_behavior_directions(published, previous_base, previous_suites, previous_stats)
                | previous_net_matches) != other_directions:
            raise ValueError("fresh witnesses beyond the common predicate differ from the published results")
        # Tool patch versions can change. Render the checked-in edition with its
        # measured versions, after comparing every freshly observed direction.
        records, alternate_stats = published, previous_stats
    for ja in (False, True):
        path = ROOT / "docs" / ("layer3-matrix.ja.md" if ja else "layer3-matrix.md")
        body = render(rows, records, base_cells, historical, pattern_cells, cells, alternate_stats, pending_stats,
                      primary_roundtrips, len(other_directions), ja, net_receipts=net_receipts, net_matches=net_matches)
        if args.write:
            path.write_text(body, encoding="utf8")
        elif path.read_text(encoding="utf8") != body:
            raise ValueError(f"{path.name} differs from the measured matrix")
    print(dict(Counter(status for values in cells.values() for status in values.values())))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 120, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
