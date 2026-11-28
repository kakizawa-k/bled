"""Run HTML constraint validation on the input element after setting its raw value."""
from functools import lru_cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bled.ingest import html_number, read
from bled.ingest.observe import Plan, Unsupported, lower
from bled.measure.memcap import guard_input
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


DRIVER = """
const {JSDOM} = require("jsdom");
const [html, inputs] = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const {window} = new JSDOM(html);
try {
    const elements = window.document.querySelectorAll("input");
    if (elements.length !== 1 || elements[0].type !== "number") throw Error("expected one number input");
    console.log(JSON.stringify(inputs.map(amount => {
        elements[0].value = String(amount);
        return elements[0].checkValidity();
    })));
} finally {
    window.close();
}
"""


@lru_cache(maxsize=1)
def runtime(target):
    if target != "html":
        raise ValueError("expected HTML")
    with TemporaryDirectory() as tmp:
        return version(target, Path(tmp))


def execute(target, text, kind, inputs):
    if target != "html" or kind not in ("predicate", "bounded-predicate"):
        raise ValueError("expected an HTML number comparison")
    lo, hi = (-16, 15) if kind == "bounded-predicate" else (0, html_number.MAX_AMOUNT)
    if len(inputs) > 128 or any(type(x) is not int or not lo <= x <= hi for x in inputs):
        raise ValueError("amount outside the configured integer profile")
    guard_input(text, 8192, "HTML number control")
    with TemporaryDirectory() as tmp:
        command = ["node", "--disable-wasm-trap-handler", "--max-old-space-size=128", "-e", DRIVER]
        out, _ = call(command, Path(tmp), json.dumps([text, inputs]))
    result = json.loads(out)
    if type(result) is not list or len(result) != len(inputs) or any(type(x) is not bool for x in result):
        raise ReferenceError("HTML did not yield one validity flag per input")
    return result


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language="html", kind="predicate", sources=[html_number.FORM.format(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


def controls():
    limit = html_number.MAX_AMOUNT
    for n, op, kind, data, want in (
            (limit, ">=", "predicate", [limit-1, limit], [False, True]),
            (limit, ">", "predicate", [limit-1, limit], [False, False]),
            (-16, ">", "bounded-predicate", [-16, -15, 15], [False, True, True])):
        plan = Plan(kind, {"op": op, "n": n})
        text = html_number.emit(plan, "html")
        if not same(execute("html", text, kind, data), want) or not same([plan.execute(x) for x in data], want):
            raise ValueError("HTML min does not preserve integer comparison")
    source = html_number.FORM.format(7)
    mutant = source.replace('min="7"', 'max="7"')
    if execute("html", mutant, "predicate", [6, 7, 8]) != [True, True, False]:
        raise ValueError("HTML ignored the constraint mutation")
    try:
        lower(read("html", mutant))
    except Unsupported:
        return
    raise ValueError("importer misread max as min")


def measure():
    example, = examples()
    texts, inputs = example["sources"], example["inputs"]
    units = [read("html", text) for text in texts]
    observed = [execute("html", text, "predicate", inputs) for text in texts]
    bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
    if not same(observed, example["expected"]) or not same(observed, bled) or same(*observed):
        raise ValueError("HTML form validity disagreed with Bled or the boundary oracle")
    controls()
    return [dict(language="html", kind="predicate", source_runtime=runtime("html"),
                 source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=observed)]
