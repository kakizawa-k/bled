"""Measure the original HTML's applied CSS through jsdom."""

import argparse
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bled.ingest import read, style_inputs
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import ReferenceError, call, version
from layer3_evidence import digest, input_digest


LANGUAGE = "html"
KIND = "margin"
DRIVER = """
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const [source, inputs] = JSON.parse(fs.readFileSync(0, 'utf8'));

function observe(input, useOriginalClasses) {
    const {window} = new JSDOM(source);
    try {
        const doc = window.document;
        if (doc.compatMode !== 'CSS1Compat' || doc.styleSheets.length !== 1) {
            throw new Error('expected a standards-mode HTML document with one stylesheet');
        }
        doc.styleSheets[0].insertRule('div { margin: ' + input.base + 'px; }', 0);
        const elements = Array.from(doc.querySelectorAll('div'));
        if (elements.length !== 2) throw new Error('expected two authored sample elements');
        if (!useOriginalClasses) {
            elements[0].className = input.classes.join(' ');
            if (input.inline != null) elements[0].style.margin = input.inline + 'px';
        }
        const results = (useOriginalClasses ? elements : elements.slice(0, 1)).map(element => {
            const style = window.getComputedStyle(element);
            const sides = [style.marginTop, style.marginRight, style.marginBottom, style.marginLeft];
            if (!sides.every(value => value === sides[0] && value.endsWith('px')
                    && Number.isFinite(Number(value.slice(0, -2))))) {
                throw new Error('expected one uniform computed margin in pixels');
            }
            return Number(sides[0].slice(0, -2));
        });
        return useOriginalClasses ? results : results[0];
    } finally {
        window.close();
    }
}
const result = inputs === null
    ? observe({base: 2}, true)
    : inputs.map(input => observe(input, false));
console.log(JSON.stringify(result));
"""


def examples():
    """Describe the authored HTML variants and the existing fixed margin vectors."""
    inputs, expected = vectors(KIND)
    return [dict(language=LANGUAGE, kind=KIND, sources=[style_inputs.source(n) for n in (7, 8)],
                 inputs=inputs, expected=expected)]


def _sized(value):
    return type(value) in (int, float) and abs(value) <= 10**6


def _input(sample):
    return (type(sample) is dict and type(sample.get("classes")) is list
            and all(type(name) is str and bool(name) and not any(c.isspace() for c in name)
                    for name in sample["classes"])
            and _sized(sample.get("base")) and (sample.get("inline") is None or _sized(sample["inline"])))


def _render(source, inputs):
    guard_input(source, 4096, "HTML style source")
    wire = json.dumps([source, inputs], allow_nan=False)
    guard_input(wire, 65536, "HTML style probe")
    with TemporaryDirectory() as temp:
        output, _ = call(["node", "--max-old-space-size=128", "-e", DRIVER], Path(temp), wire)
    try:
        observed = json.loads(output)
    except ValueError as exc:
        raise ReferenceError("jsdom did not return a valid observation array") from exc
    count = 2 if inputs is None else len(inputs)
    if (type(observed) is not list or len(observed) != count
            or any(type(value) not in (int, float) or not math.isfinite(value) for value in observed)):
        raise ReferenceError("jsdom did not return one finite margin per observed element")
    return observed


def native(source, inputs):
    """Observe effective margins in the original HTML using per-element inputs."""
    if len(inputs) > 128 or any(not _input(sample) for sample in inputs):
        raise ValueError("expected at most 128 valid HTML margin inputs")
    return _render(source, inputs)


def controls():
    """Check actual element styles, changed operands, and strict cascade scope."""
    data = [{"classes": [], "base": -2}, {"classes": ["Fee"], "base": 1.25},
            {"classes": ["other", "fee"], "base": 2}, {"classes": ["fee"], "base": 8, "inline": 0},
            {"classes": [], "base": 2, "inline": -1.5}, {"classes": ["fee"], "base": 3, "inline": None}]
    for size in (1, 3, 9):
        source = style_inputs.source(size)
        expected = [-2, 1.25, size, 0, -1.5, size]
        plan = lower(read(LANGUAGE, source))
        if plan != Plan(KIND, {"class": "fee", "n": size}) or not same([plan.execute(x) for x in data], expected):
            raise ValueError("HTML: Bled lost the changed rule or cascade observation")
        if not same(native(source, data), expected) or _render(source, None) != [size, 2]:
            raise ValueError("HTML: authored example or external styles disagreed in jsdom")

    original = style_inputs.source(9)
    different_property = original.replace("margin:", "padding:")
    if _render(different_property, None) != [2, 2]:
        raise ValueError("HTML: changing the property did not alter the native observation")
    second_rule = original.replace("</style>", ".fee { margin: 3px; }</style>")
    if _render(second_rule, None) != [3, 2]:
        raise ValueError("HTML: added cascade rule did not alter the native observation")
    mutations = (
        different_property, second_rule, original.replace(".fee {", "div.fee {"),
        original.replace(".fee {", ".fee.fee {"), original.replace(".fee {", ".other {"),
        original.replace('class="fee"', 'class="other"'), original.replace("9px", "9em"),
        original.replace("9px;", "9px !important;"), original.replace("9px", "10px"),
        original.replace("<div></div>", '<div style="margin: 1px"></div>'),
    )
    for changed in mutations:
        if changed == original:
            raise ValueError("HTML: could not plant a structural fault")
        try:
            lower(read(LANGUAGE, changed))
        except ValueError:
            continue
        raise ValueError("HTML: importer accepted a changed selector, property, or cascade")


def measure():
    """Collect a source-only receipt for the generic alternate-source verifier."""
    example, = examples()
    codes, inputs, expected = example["sources"], example["inputs"], example["expected"]
    units = [read(LANGUAGE, code) for code in codes]
    plans = [lower(unit) for unit in units]
    if plans != [Plan(KIND, {"class": "fee", "n": n}) for n in (7, 8)]:
        raise ValueError("HTML: both embedded margins must survive lowering")
    bled = [[plan.execute(value) for value in inputs] for plan in plans]
    observed = [native(code, inputs) for code in codes]
    if not same(observed, expected) or not same(bled, expected) or same(observed[0], observed[1]):
        raise ValueError("HTML: source, Bled or fixed vectors disagree")
    for code, size in zip(codes, (7, 8), strict=True):
        if _render(code, None) != [size, 2]:
            raise ValueError("HTML: embedded stylesheet does not apply to the authored elements")
    controls()
    with TemporaryDirectory() as temp:
        engine = version(LANGUAGE, Path(temp))
    return [dict(language=LANGUAGE, kind=KIND, source_runtime=engine,
                 source_sha256=list(map(digest, codes)), unit_sha256=list(map(input_digest, units)),
                 inputs_sha256=input_digest(inputs), source_values=observed)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = measure()
    args.out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"{len(records)} native HTML style input matched")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
