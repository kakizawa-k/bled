"""Measure shared target programs once and validate each source direction separately."""
import argparse
import json
from pathlib import Path
import sys

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer1 import cases
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest, variants


# Independent of the writer dispatch. Different source units may emit identical programs.
FAMILIES = {
    "decimal-dynamic": (("decimal-fit",), ("ruby", "php")),
    "record-powershell": (("filter-rows",), ("powershell",)),
    "ladder-comparison": (("predicate", "bounded-predicate"), ("ladder",)),
    "predicate-gcode": (("predicate", "bounded-predicate"), ("gcode",)),
    "predicate-openqasm": (("predicate",), ("openqasm",)),
    "predicate-analog": (("predicate", "bounded-predicate"), ("verilogams",)),
    "predicate-alloy": (("predicate",), ("alloy",)),
    "gcode-travel": (("subtract", "counter"), ("gcode",)),
    "predicate-css": (("predicate", "bounded-predicate"), ("css",)),
    "predicate-html": (("predicate", "bounded-predicate"), ("html",)),
    "scalar-swift-ts": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("swift", "typescript")),
    "scalar-build": (("subtract", "counter", "fee", "bounded-predicate", "invocations"), ("bash", "cmake")),
    "scalar-modelica": (("predicate", "bounded-predicate", "fee", "subtract", "counter", "invocations"), ("modelica",)),
    "make-comparison": (("predicate", "fee", "echo-if"), ("make",)),
    "record-lua": (("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated"), ("lua",)),
    "xml-dynamic": (("first-text", "nodes"), ("ruby", "php")),
    "scalar-st": (("subtract", "counter", "fee", "bounded-predicate", "invocations"), ("st",)),
    "scalar-hdl": (("subtract", "counter", "fee", "bounded-predicate", "invocations"), ("verilog", "systemverilog", "vhdl")),
    "config-scripts": (("variable", "attribute"), ("ruby", "php", "perl")),
    "record-nix": (("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated"), ("nix",)),
    "scalar-nix": (("subtract", "counter", "fee", "bounded-predicate", "invocations"), ("nix",)),
    "predicate-metal": (("predicate",), ("metal",)),
    "predicate-cuda": (("predicate",), ("cuda",)),
    "predicate-dax": (("predicate",), ("dax",)),
    "scalar-fortran-csharp": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("fortran", "csharp")),
    "scalar-tsql": (("counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("tsql",)),
    "scalar-powerquery": (("subtract", "counter", "bounded-predicate", "invocations", "current", "derivative"), ("powerquery",)),
    "predicate-cobol": (("predicate",), ("cobol",)),
    "predicate-nix": (("predicate",), ("nix",)),
    "record-hcl": (("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated"), ("hcl",)),
    "predicate-hcl": (("predicate",), ("hcl",)),
    "predicate-windows": (("predicate",), ("tsql", "powerquery")),
    "record-perl": (("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated"), ("perl",)),
    "scalar-r-julia": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("r", "julia")),
    "scalar-matlab": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("matlab",)),
    "conductance-modelica": (("current",), ("modelica",)),
    "scalar-jvm": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("java", "kotlin", "scala")),
    "record-dynamic": (("select", "graph-nodes", "bindings", "filter-rows", "echo-if", "awk", "outdated"), ("ruby", "php")),
    "record-sql": (("graph-nodes", "bindings", "filter-rows"), ("sql",)),
    "make-variable": (("variable",), ("make",)),
    "scalar-xslt": (("predicate", "bounded-predicate", "fee", "subtract", "counter", "invocations"), ("xslt",)),
    "scalar-dynamic": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("ruby", "php", "perl")),
    "scalar-query-arithmetic": (("subtract", "counter", "current", "derivative"), ("xpath", "awk")),
    "scalar-query-values": (("fee", "bounded-predicate", "invocations"), ("sql", "xpath", "awk")),
    "predicate-postgres": (("predicate",), ("plpgsql",)),
    "predicate-database": (("predicate",), ("plsql", "cypher")),
    "predicate-opencl": (("predicate",), ("opencl",)),
    "predicate-wgsl": (("predicate",), ("wgsl",)),
    "predicate-build": (("predicate",), ("bash", "cmake", "latex")),
    "predicate-hdl": (("predicate",), ("verilog", "systemverilog", "vhdl")),
    "xml-scripts": (("first-text", "nodes"), ("python", "javascript")),
    "predicate-graphics": (("predicate",), ("glsl", "hlsl")),
    "remaining-scripts": (("fee", "grid-store", "block-store", "decimal-fit"), ("python", "javascript")),
    "remaining-js": (("rounded", "quantum"), ("javascript",)),
    "predicate-queries": (("predicate",), ("sql", "xpath", "awk")),
    "predicate-xml-rdf": (("predicate",), ("xquery", "sparql")),
    "predicate-machine": (("predicate",), ("x86", "arm", "riscv")),
    "host-scripts": (("echo-if", "awk", "outdated", "cell", "margin", "bounded-predicate"), ("python", "javascript")),
    "scalar-machine": (("subtract", "counter", "fee", "bounded-predicate", "invocations"), ("x86", "arm", "riscv")),
    "shader-scripts": (("position", "pixel", "invocations"), ("python", "javascript")),
    "scalar-compiled": (("subtract", "counter", "fee", "bounded-predicate", "invocations", "current", "derivative"), ("c", "cpp", "rust", "go")),
    "query-scripts": (("select", "graph-nodes", "bindings", "filter-rows"), ("python", "javascript")),
}
EVIDENCE = Path(__file__).with_name("layer3-pattern-evidence.json")
WORKSTATION_EVIDENCE = Path(__file__).with_name("layer3-workstation-pattern-evidence.json")
WORKSTATION_FAMILIES = {"predicate-cuda", "predicate-dax"}


def workstation_receipts(paths):
    records = [r for path in paths for r in json.loads(path.read_text(encoding="utf8"))]
    if {r["family"] for r in records} != WORKSTATION_FAMILIES:
        raise ValueError("expected actual CUDA and Excel DAX target receipts")
    return records



def scheduled_pairs():
    pairs = [(kind, dest) for kinds, targets in FAMILIES.values() for kind in kinds for dest in targets]
    if len(set(pairs)) != len(pairs):
        raise ValueError("a behavior and target are assigned to multiple execution families")
    return set(pairs)


def adapters(family):
    from layer3_domains import execute, runtime
    if family == "decimal-dynamic":
        import layer3_decimal_dynamic as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "record-powershell":
        import layer3_record_powershell as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family in ("scalar-query-values", "scalar-query-arithmetic"):
        import layer3_scalar_queries as queries
        return queries.execute, queries.runtime, queries.controls
    if family == "ladder-comparison":
        import layer3_ladder_comparison as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-gcode":
        import layer3_gcode_flag as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-openqasm":
        import layer3_openqasm_comparison as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-analog":
        import layer3_analog_comparison as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-alloy":
        import layer3_predicate_alloy as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "gcode-travel":
        import layer3_gcode_increment as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-css":
        import layer3_predicate_css as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "predicate-html":
        import layer3_html_number as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "scalar-swift-ts":
        import layer3_scalar_swift_ts as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "scalar-build":
        import layer3_scalar_build as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "scalar-modelica":
        import layer3_scalar_modelica as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "make-comparison":
        import layer3_make_comparison as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "record-lua":
        import layer3_record_lua as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "xml-dynamic":
        import layer3_xml_dynamic as adapter
        return adapter.execute, adapter.runtime, adapter.controls
    if family == "scalar-st":
        import layer3_scalar_st as plc
        return plc.execute, plc.runtime, plc.controls
    if family == "scalar-hdl":
        import layer3_scalar_hdl as hdl
        return hdl.execute, hdl.runtime, hdl.controls
    if family == "config-scripts":
        import layer3_config_scripts as config
        return config.execute, config.runtime, config.controls
    if family in ("record-nix", "scalar-nix"):
        import layer3_nix_observations as nix
        return nix.execute, nix.runtime, nix.record_controls if family == "record-nix" else nix.scalar_controls
    if family in ("predicate-metal", "predicate-cuda"):
        import layer3_predicate_vendor_gpu as gpu
        return lambda dest, code, kind, values: gpu.run(dest, code, values), gpu.runtime, lambda: gpu.controls(FAMILIES[family][1])
    if family == "predicate-dax":
        import layer3_predicate_dax as dax
        return dax.execute, dax.runtime, dax.controls
    if family == "scalar-fortran-csharp":
        import layer3_scalar_fortran_csharp as compiler
        return compiler.execute, compiler.runtime, compiler.controls
    if family in ("scalar-tsql", "scalar-powerquery"):
        import layer3_scalar_windows as windows
        return windows.execute, windows.runtime, lambda: windows.controls(FAMILIES[family][1])
    if family in ("predicate-cobol", "predicate-nix"):
        import layer3_predicate_cobol_nix as config
        return config.execute, config.runtime, lambda: config.controls(FAMILIES[family][1])
    if family == "record-hcl":
        import layer3_record_hcl as records
        return records.execute, records.runtime, records.controls
    if family == "predicate-hcl":
        import layer3_predicate_hcl as hcl
        return hcl.execute, hcl.runtime, hcl.controls
    if family == "predicate-windows":
        import layer3_predicate_windows as windows
        return lambda dest, code, kind, values: windows.run(dest, code, values), windows.runtime, windows.controls
    if family == "record-perl":
        import layer3_record_perl as perl
        return perl.execute, perl.runtime, perl.controls
    if family in ("scalar-r-julia", "scalar-matlab"):
        import layer3_scalar_science as science
        return science.execute, science.runtime, lambda: science.controls(FAMILIES[family][1])
    if family == "conductance-modelica":
        import layer3_conductance_modelica as modelica
        return modelica.execute, modelica.runtime, modelica.controls
    if family == "scalar-jvm":
        import layer3_scalar_jvm as jvm
        return jvm.execute, jvm.runtime, jvm.controls
    if family == "scalar-dynamic":
        import layer3_scalar_dynamic as dynamic
        return dynamic.execute, dynamic.runtime, dynamic.controls
    if family == "scalar-xslt":
        import layer3_scalar_xslt as xslt
        return xslt.execute, xslt.runtime, xslt.controls
    if family == "record-dynamic":
        import layer3_record_dynamic as records
        return records.execute, records.runtime, records.controls
    if family == "record-sql":
        import layer3_record_sql as records
        return records.execute, records.runtime, records.controls
    if family == "make-variable":
        import layer3_make_variable as make
        return make.execute, make.runtime, make.controls
    if family in ("predicate-opencl", "predicate-wgsl"):
        import layer3_predicate_gpu as gpu
        return (lambda dest, code, kind, values: gpu.run(dest, code, values),
                gpu.runtime, lambda: gpu.controls(FAMILIES[family][1]))
    if family == "xml-scripts":
        import layer3_xml_scripts as xml
        return xml.execute, xml.runtime, xml.controls
    if family == "predicate-hdl":
        import layer3_predicate_hdl as hdl
        return lambda dest, code, kind, values: hdl.run(dest, code, values), hdl.runtime, hdl.controls
    if family == "predicate-graphics":
        import layer3_predicate_graphics as graphics
        return lambda dest, code, kind, values: graphics.run(dest, code, values), graphics.runtime, graphics.controls
    if family in ("remaining-scripts", "remaining-js"):
        import layer3_remaining_scripts as remaining
        return remaining.execute, remaining.runtime, remaining.controls
    if family == "predicate-build":
        import layer3_predicate_build as build
        return lambda dest, code, kind, values: build.run(dest, code, values), build.runtime, build.controls
    if family in ("predicate-postgres", "predicate-database"):
        import layer3_predicate_database as db
        return (lambda dest, code, kind, values: db.run(dest, code, values),
                db.runtime, lambda: db.controls(FAMILIES[family][1]))
    if family == "scalar-compiled":
        import layer3_scalar_compiled as compiler
        return compiler.execute, compiler.runtime, compiler.controls
    if family == "shader-scripts":
        import layer3_shader_scripts as shader
        return shader.execute, shader.runtime, shader.controls
    if family == "scalar-machine":
        import layer3_scalar_machine as machine
        return machine.execute, machine.runtime, machine.controls
    if family == "host-scripts":
        from layer3_host_scripts import controls
        return execute, runtime, controls
    if family == "query-scripts":
        from layer3_query_scripts import controls
        return execute, runtime, controls
    if family == "predicate-queries":
        import layer3_predicate_queries as adapter
    elif family == "predicate-xml-rdf":
        import layer3_predicate_xml_rdf as adapter
    elif family == "predicate-machine":
        import layer3_predicate_machine as adapter
    else:
        raise ValueError(f"unknown family {family}")
    return lambda dest, code, kind, inputs: adapter.run(dest, code, inputs), adapter.runtime, adapter.controls


def routes(rows, families, registry=FAMILIES, export=export_unit):
    for row in rows:
        units = [ingest.read(row["id"], src) for src in variants(row)]
        plans = [lower(unit) for unit in units]
        kind = plans[0].kind
        for family in families:
            kinds, targets = registry[family]
            if kind not in kinds:
                continue
            inputs, oracle = vectors(kind)
            values = [[p.execute(x) for x in inputs] for p in plans]
            if plans[1].kind != kind or not same(values, oracle) or same(*values):
                raise ValueError(f"{row['id']}: Bled or variant-sensitivity check failed")
            for dest in targets:
                code = [export(unit, dest) for unit in units]
                key = (family, kind, dest, input_digest(inputs), *map(digest, code))
                yield row["id"], key, inputs, code, values


def evidence_key(record):
    return (record["family"], record["kind"], record["target"], record["inputs_sha256"], *record["outputs"])


def measure(families, rows=None):
    jobs = routes(cases() if rows is None else rows, families)
    return _measure(jobs, {family: adapters(family) for family in families})


def seed(family, kinds, targets, writer, execute, version, controls):
    """Obtain first native receipts before publishing a family in the matrix.
    The aggregate subsequently verifies every digest through export_unit.
    """
    registry = {family: (kinds, targets)}
    jobs = routes(cases(), [family], registry, lambda unit, dest: writer(lower(unit), dest))
    return _measure(jobs, {family: (execute, version, controls)})


def _measure(jobs, engines):
    receipts = {}
    for _, key, inputs, code, expected in jobs:
        if key in receipts:
            continue
        family, kind, dest, input_hash, *outputs = key
        execute, version, _ = engines[family]
        actual = [execute(dest, text, kind, inputs) for text in code]
        if not same(actual, expected):
            raise ValueError(f"{family}/{kind} -> {dest}: expected {expected!r}, observed {actual!r}")
        receipts[key] = dict(family=family, kind=kind, target=dest, inputs_sha256=input_hash,
                             outputs=outputs, runtime=version(dest), values=actual)
    for _, _, check in engines.values():
        check()
    return list(receipts.values())


def apply(rows, sources, earlier, receipts):
    evidence = {evidence_key(r): r for r in receipts}
    if len(evidence) != len(receipts):
        raise ValueError("duplicate pattern execution receipt")
    by_source = {r["id"]: r for r in sources}
    used = set()
    cells = {key: dict(record) for key, record in earlier.items()}
    for source, key, _, _, wanted in routes(rows, FAMILIES):
        rec = evidence.get(key)
        target = key[2]
        if (rec is None or not isinstance(rec.get("runtime"), str) or not rec["runtime"].strip()
                or not same(rec["values"], wanted)):
            raise ValueError(f"{source} -> {target}: missing or inconsistent execution evidence")
        original = by_source[source]
        if original["source_status"] == "PASS":
            if not same(original["source_values"], wanted):
                raise ValueError(f"{source} -> {target}: native source differs from Bled or target")
            cells[source][target] = "✓"
        elif cells[source][target] == "–":
            cells[source][target] = "S"
        used.add(key)
    if used != evidence.keys():
        raise ValueError("unreferenced pattern execution receipt")
    return cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--families", nargs="+", choices=FAMILIES)
    group.add_argument("--portable", action="store_true", help="run families provisioned on the main Linux reference job")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    families = args.families or list(FAMILIES)
    if args.portable:
        separately_provisioned = {"ladder-comparison", "predicate-gcode", "predicate-openqasm", "predicate-analog", "predicate-alloy", "gcode-travel", "predicate-css", "predicate-html", "scalar-modelica", "scalar-swift-ts", "scalar-build", "make-comparison", "record-lua", "xml-dynamic",
                                  "predicate-postgres", "predicate-database", "predicate-wgsl", "predicate-graphics",
                                  "scalar-jvm", "conductance-modelica", "predicate-windows", "predicate-hcl",
                                  "scalar-r-julia", "scalar-matlab", "predicate-nix", "record-hcl",
                                  "scalar-fortran-csharp", "scalar-tsql", "scalar-powerquery",
                                  "predicate-metal", "predicate-cuda", "predicate-dax", "record-nix", "scalar-nix", "scalar-hdl", "scalar-st"}
        families = [family for family in families if family not in separately_provisioned]
    records = measure(families)
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} distinct pairs of standalone target programs matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        r = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                       4, 240, cwd=str(Path.cwd()))
        print(r.stdout, end="")
        print(r.stderr, end="", file=sys.stderr)
        sys.exit(r.returncode)
