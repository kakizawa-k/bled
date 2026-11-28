"""Execute generated XML observations against parsed documents."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled import ingest
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from layer1 import cases
from layer2 import same
from layer2_reference import call
from layer3_domains import execute as run_script, runtime as script_version


def runtime(dest):
    if dest == "python":
        return script_version(dest)
    with TemporaryDirectory() as tmp:
        version = call(["node", "-p", "require('jsdom/package.json').version"], Path(tmp))[0].strip()
    return f"{script_version(dest)} / jsdom {version}"


def execute(dest, source, kind, inputs):
    if dest == "python":
        return run_script(dest, source, kind, inputs)
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.mjs").write_bytes(source.encode())
        harness = """import {observe} from './unit.mjs';
import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
const {JSDOM} = createRequire(import.meta.url)('jsdom');
const results = JSON.parse(readFileSync(0, 'utf8')).map(xml => {
  const dom = new JSDOM(xml, {contentType: 'application/xml'});
  try { return observe(dom.window.document); } finally { dom.window.close(); }
});
console.log(JSON.stringify(results));
"""
        result = call(["node", "--disable-wasm-trap-handler", "--input-type=module", "-e", harness],
                      work, json.dumps(inputs))[0]
        return json.loads(result)


def controls():
    rows = {r["id"]: r for r in cases()}
    docs = ["<orders><order amount='9'>A<b>B</b></order><order amount='9'/><order amount='9'>AB</order>"
            "<order xmlns='urn:other' amount='99'>wrong</order></orders>",
            "<orders xmlns='urn:other'><order amount='99'>wrong</order></orders>",
            "<orders><order amount='8'>below</order><order>missing</order></orders>"]
    for lang in ("xpath", "xquery", "xslt"):
        row = rows[lang]
        unit = ingest.read(lang, row["source"].replace("~", "9"))
        plan = lower(unit)
        expected = (["AB", "", ""] if plan.kind == "first-text" else [["AB", "", "AB"], [], []])
        if not same([plan.execute(x) for x in docs], expected):
            raise ValueError(f"{lang}: unexpected Bled XML selection")
        for dest in ("python", "javascript"):
            code = export_unit(unit, dest)
            if not same(execute(dest, code, plan.kind, docs), expected):
                raise ValueError(f"{lang} -> {dest}: XML node order or text contents changed")
            mutated = code.replace(" >= ", " > ")
            if same(execute(dest, mutated, plan.kind, docs), expected):
                raise ValueError(f"{lang} -> {dest}: boundary mutant escaped detection")
