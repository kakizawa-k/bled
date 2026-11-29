"""Observe an authored HTML order list populated from external XML in jsdom."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import html_query_inputs, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
import layer3_html_number
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


DRIVER = """
const {JSDOM} = require('jsdom');
const [source, inputs] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const {window} = new JSDOM(source, {runScripts: 'outside-only'});
try {
  window.eval(window.document.scripts[0].textContent);
  const list = window.document.querySelector('ol');
  const results = inputs.map(xml => {
    window.renderOrders(xml);
    return Array.from(list.children, item => {
      if (item.localName !== 'li') throw new Error('expected a list item');
      return item.textContent;
    });
  });
  console.log(JSON.stringify(results));
} finally {
  window.close();
}
"""


def examples():
    return _order_examples() + layer3_html_number.examples()


def _order_examples():
    inputs, expected = vectors("nodes")
    return [dict(language="html", kind="nodes", sources=[html_query_inputs.source(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


@lru_cache(maxsize=1)
def _authored_sources():
    # Only the authored fixture scripts and the strict-comparison control may run.
    originals = {html_query_inputs.source(n) for n in range(10)}
    return originals | {text.replace(" >= ", " > ") for text in originals}


def native(text, inputs):
    if text not in _authored_sources():
        raise ValueError("expected an authored HTML order list")
    if len(inputs) > 128 or any(type(xml) is not str for xml in inputs):
        raise ValueError("expected a bounded sequence of XML strings")
    wire = json.dumps([text, inputs])
    guard_input(wire, 131_072, "HTML order list inputs")
    with TemporaryDirectory() as temp:
        out = call(["node", "--disable-wasm-trap-handler", "--max-old-space-size=128", "-e", DRIVER],
                   Path(temp), wire)[0]
    results = json.loads(out)
    if (type(results) is not list or len(results) != len(inputs)
            or any(type(items) is not list or any(type(item) is not str for item in items) for items in results)):
        raise ValueError("expected one ordered HTML text list per document")
    return results


def controls():
    from lxml import etree
    from bled.ingest.export import export_unit

    text = html_query_inputs.source(9)
    docs = [
        "<orders xmlns:p='urn:other'><order amount='9'> A&amp;<b>B</b> </order>"
        "<order amount='010'/><order amount='9'> A&amp;B </order><p:order amount='99'>other</p:order>"
        "<order p:amount='99'>other</order><wrapper><order amount='99'>nested</order></wrapper></orders>",
        "<orders xmlns='urn:other'><order amount='99'/></orders>",
        "<wrong><order amount='99'/></wrong>",
        "<orders><order amount='8'>below</order><order>missing</order></orders>",
    ]
    expected = [[" A&B ", "", " A&B "], [], [], []]
    unit = read("html", text)
    plan = lower(unit)
    if plan != Plan("nodes", dict(root="orders", child="order", field="amount", op=">=", n=9)):
        raise ValueError("HTML list lost the selection operands")
    if not same(native(text, docs), expected) or not same([plan.execute(x) for x in docs], expected):
        raise ValueError("ordered HTML output did not preserve XML text and document scope")
    xpath = etree.XPath(export_unit(unit, "xpath"))
    selected = [["".join(node.itertext()) for node in xpath(etree.fromstring(xml.encode()))] for xml in docs]
    if not same(selected, expected):
        raise ValueError("XPath export disagreed with the rendered HTML list")
    strict = text.replace(" >= ", " > ")
    if native(strict, docs) != [[""], [], [], []]:
        raise ValueError("HTML list strict boundary control failed")
    try:
        native(text, ["<!DOCTYPE orders><orders/>"])
    except ReferenceError as exc:
        if "expected XML without a DTD" not in str(exc):
            raise
    else:
        raise ValueError("HTML accepted a DTD")
    for fault in (strict, text.replace("root.children", "root.childNodes"), text.replace("item.textContent", "item.localName"),
                  text.replace('id="matches"', 'id="wrong"'), text.replace("list.replaceChildren();", ""),
                  html_query_inputs.source(10)):
        try:
            lower(read("html", fault))
        except Unsupported:
            continue
        raise ValueError("HTML importer accepted a changed order list")


def measure():
    fixture, = _order_examples()
    texts, inputs = fixture["sources"], fixture["inputs"]
    units = [read("html", text) for text in texts]
    actual = [native(text, inputs) for text in texts]
    if (not same(actual, fixture["expected"]) or same(*actual)
            or not same(actual, [[lower(unit).execute(x) for x in inputs] for unit in units])):
        raise ValueError("HTML, Bled, or expected XML lists differ")
    controls()
    with TemporaryDirectory() as temp:
        runtime = version("html", Path(temp))
    return [dict(language="html", kind="nodes", source_runtime=runtime, source_sha256=list(map(digest, texts)),
                 unit_sha256=list(map(input_digest, units)), inputs_sha256=input_digest(inputs), source_values=actual)] + layer3_html_number.measure()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
