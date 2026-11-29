"""Execute the additional domain outputs with ordinary target-language tools."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from layer1 import cases
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import call, version
from layer3_evidence import digest, input_digest, variants
from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


# Measurement selection, independent of the writer's dispatch.
SCALARS = ("python", "javascript", "sql", "pascal", "ocaml", "fortran")
SCRIPTS = ("python", "javascript")
ADDITIONS = {
    "subtract": SCALARS, "counter": SCALARS, "current": SCALARS, "derivative": SCALARS,
    "add32": SCRIPTS, "variable": SCRIPTS, "attribute": SCRIPTS, "edge": SCRIPTS,
    "rung": (*SCRIPTS, "st"), "grid-store": ("opencl",), "block-store": ("opencl",), "move": SCRIPTS, "store": SCRIPTS, "rounded": ("python",),
    "quantum": ("python",), "nodes": ("xslt",), "first-text": ("xpath",),
}
DOMAIN_RECORD = Path(__file__).with_name("layer3-domain-evidence.json")


@lru_cache(maxsize=None)
def runtime(dest):
    if dest == "python":
        return "CPython " + sys.version.split()[0]
    if dest in ("opencl", "st", "x86", "arm", "riscv", "cobol", "abap", "html", "ladder"):
        with TemporaryDirectory() as temp:
            return version(dest, Path(temp))
    if dest == "sql":
        return "SQLite " + sqlite3.sqlite_version
    if dest in ("xpath", "xslt"):
        from lxml import etree
        name, numbers = (("libxml2", etree.LIBXML_VERSION) if dest == "xpath" else
                         ("libxslt", etree.LIBXSLT_VERSION))
        return name + " " + ".".join(map(str, numbers))
    commands = {"awk": ["gawk", "--version"], "fortran": ["gfortran", "--version"], "pascal": ["fpc", "-iV"],
                "ocaml": ["ocaml", "-version"], "javascript": ["node", "--version"]}
    with TemporaryDirectory() as tmp:
        value = call(commands[dest], Path(tmp))[0].strip().splitlines()[0]
        return dest + " " + value


def execute(dest, source, kind, data):
    if dest == "opencl":
        from layer2_domains import store
        return store(source, data, workgroups=True)
    if dest == "st":
        from layer2_industrial import observe_motor
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "fee.st").write_bytes(source.encode())
            return observe_motor(data, path, call)
    if dest == "sql":
        conn = sqlite3.connect(":memory:")
        try:
            return [conn.execute(source, {"x": x}).fetchone()[0] for x in data]
        finally:
            conn.close()
    if dest in ("xpath", "xslt"):
        from lxml import etree
        program = (etree.XPath(source) if dest == "xpath" else
                   etree.XSLT(etree.fromstring(source.encode()), access_control=etree.XSLTAccessControl.DENY_ALL))
        results = []
        for value in data:
            result = program(etree.fromstring(value.encode()))
            results.append(str(result) if dest == "xpath" else
                           [item.text or "" for item in result.getroot().findall("item")])
        return results
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        if dest in ("python", "javascript"):
            if dest == "python":
                (path / "unit.py").write_bytes(source.encode())
                harness = ("import json,runpy,sys\nf=runpy.run_path('unit.py')['observe']\n"
                           "print(json.dumps([f(x) for x in json.load(sys.stdin)]))\n")
                command = [sys.executable, "-I", "-S", "-c", harness]
            else:
                (path / "unit.mjs").write_bytes(source.encode())
                harness = ("import {observe} from './unit.mjs'; import {readFileSync} from 'node:fs';"
                           "console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(x=>observe(x))));")
                command = ["node", "--disable-wasm-trap-handler", "--input-type=module", "-e", harness]
            return json.loads(call(command, path, json.dumps(data))[0])
        real = kind in ("current", "derivative")
        if dest == "pascal":
            (path / "unit.inc").write_bytes(source.encode())
            dtype = "Double" if real else "Int64"
            harness = ("program test;\n{$mode objfpc}\n{$I unit.inc}\n" + f"var x: {dtype};\n"
                       "begin while not eof(input) do begin readln(x); writeln(Observe(x)); end; end.")
            (path / "driver.pas").write_text(harness, encoding="ascii")
            call(["fpc", "-odriver", "driver.pas"], path)
            command = [path / "driver"]
        elif dest == "ocaml":
            (path / "unit.ml").write_bytes(source.encode())
            report = 'Printf.printf "%.17g\\n" (observe (read_float ()))' if real else 'print_endline (string_of_int (observe (read_int ())))'
            (path / "driver.ml").write_text('#use "unit.ml";;\ntry while true do ' + report + ' done with End_of_file -> ();;\n', encoding="ascii")
            command = ["ocaml", "driver.ml"]
        elif dest == "fortran":
            (path / "unit.f90").write_bytes(source.encode())
            dtype = "real(real64)" if real else "integer(int64)"
            fmt = "es24.15" if real else "i0"
            harness = (f"program test\nuse observation\nimplicit none\n{dtype} :: x\ninteger :: status\n"
                       f"do\nread(*,*,iostat=status) x\nif (status /= 0) exit\nprint '({fmt})', observe(x)\n"
                       "end do\nend program")
            (path / "driver.f90").write_text(harness, encoding="ascii")
            call(["gfortran", "-std=f2008", "unit.f90", "driver.f90", "-o", "driver"], path)
            command = [path / "driver"]
        else:
            raise ValueError(f"unknown measurement target {dest}")
        text = call(command, path, "".join(f"{x}\n" for x in data))[0]
        if real:
            values = [float(line) for line in text.splitlines()]
            return [int(v) if v.is_integer() else v for v in values]
        return [int(line.strip()) for line in text.splitlines()]


def controls(targets):
    if "opencl" in targets:
        row = next(r for r in cases() if r["id"] == "metal")
        unit = ingest.read("metal", variants(row)[0])
        code = export_unit(unit, "opencl")
        data, expected = vectors("grid-store")
        changed = code.replace("get_global_id", "get_local_id")
        if same(execute("opencl", changed, "grid-store", data), expected[0]):
            raise ValueError("workgroup-local indexing escaped the grid-store check")
    if "xslt" in targets:
        unit = ingest.read("xpath", "/orders/order[@amount >= 9]")
        xml = ["<orders><order amount='8'>skip</order><order amount='10'/>"
               "<order amount='11'>A<b>B</b></order><order amount='12'>AB</order></orders>"]
        code = export_unit(unit, "xslt")
        observed = execute("xslt", code, "nodes", xml)
        if observed != [["", "AB", "AB"]] or observed != [lower(unit).execute(xml[0])]:
            raise ValueError("XML lost an empty node, nested text, order or a duplicate")
    data = [{"eax": 10, "w1": 100, "a1": 1000}]
    for target in set(SCRIPTS).intersection(targets):
        for lang, source, want in (("x86", "add eax, 9", 19), ("arm", "add w0, w1, #9", 109),
                                   ("riscv", "addi a0, a1, 9", 1009)):
            code = export_unit(ingest.read(lang, source), target)
            if execute(target, code, "add32", data) != [want]:
                raise ValueError(f"{lang} -> {target}: wrong input register")
    unit = ingest.read("modelica", "equation der(x) = 9 * x;")
    for target in set(SCALARS).intersection(targets):
        code = export_unit(unit, target)
        if not same(execute(target, code, "derivative", [-0.5, 0.5]), [-4.5, 4.5]):
            raise ValueError(f"{target}: lost fractional input or changed coefficient")


def measure(targets=None):
    evidence, cache = [], {}
    for row in cases():
        key = row["id"]
        sources = variants(row)
        units = [ingest.read(key, src) for src in sources]
        kind = lower(units[0]).kind
        data, expected = vectors(kind)
        for dest in ADDITIONS.get(kind, ()):
            if targets and dest not in targets:
                continue
            generated = [export_unit(unit, dest) for unit in units]
            outputs = []
            for code in generated:
                token = (dest, kind, code, input_digest(data))
                if token not in cache:
                    cache[token] = execute(dest, code, kind, data)
                outputs.append(cache[token])
            if not same(outputs, expected) or same(outputs[0], outputs[1]):
                raise ValueError(f"{key} -> {dest}: expected {expected!r}, observed {outputs!r}")
            evidence.append(dict(source=key, target=dest, kind=kind, runtime=runtime(dest),
                                 source_sha256=list(map(digest, sources)), output=list(map(digest, generated)),
                                 inputs_sha256=input_digest(data), values=outputs))
    controls({r["target"] for r in evidence})
    return evidence


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--targets", nargs="+", choices=sorted(set().union(*ADDITIONS.values())))
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    records = measure(args.targets)
    args.out.write_text("[\n" + ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in records)
                        + "\n]\n", encoding="utf8")
    print(f"{len(records)} new ordered directions executed in the target runtimes")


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
