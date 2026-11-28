"""Observe the opacity and animated stacking order of independently authored CSS."""
import argparse
import json
from pathlib import Path
import re
import sys

from bled.ingest import css_comparison_inputs as css
from bled.ingest import read
from bled.ingest.observe import Plan, lower
from bled.measure.memcap import guard_input, run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest
from layer3_predicate_css import _read, runtime


def examples():
    result = []
    for kind in css.SOURCES:
        inputs, expected = vectors(kind)
        result.append(dict(language="css", kind=kind, sources=[css.source(kind, n) for n in (7, 8)],
                           inputs=inputs, expected=expected))
    return result


def native(text, kind, inputs):
    guard_input(text, 4096, "authored amount stylesheet")
    if kind == "predicate":
        tag, custom, prop, lo, hi = "aside", "--amount", "opacity", 0, css.MAX_AMOUNT
    elif kind == "subtract":
        tag, custom, prop, lo, hi = "article", "--level", "zIndex", -css.MAX_OFFSET, css.MAX_OFFSET
    else:
        raise ValueError(kind)
    if len(inputs) > 128 or any(type(n) is not int or not lo <= n <= hi for n in inputs):
        raise ValueError("input outside the stylesheet's integer range")
    elements = "".join(f'<{tag} style="{custom}: {n}"></{tag}>' for n in inputs)
    script = f"""const values = Array.from(document.querySelectorAll('{tag}'), el => {{
  const style = getComputedStyle(el);
  return style.{prop};
}});
document.getElementById('result').textContent = JSON.stringify(values);"""
    values = _read(text, elements, script)
    if type(values) is not list or len(values) != len(inputs):
        raise ValueError("expected one computed style per element")
    if kind == "predicate":
        if not all(v in ("0", "1") for v in values):
            raise ValueError("expected a completely hidden or opaque element")
        return [v == "1" for v in values]
    if not all(type(v) is str and re.fullmatch(r"-?(?:0|[1-9][0-9]*)", v) for v in values):
        raise ValueError("expected an integral stacking level")
    return list(map(int, values))


def _check(kind, n, inputs, expected):
    text = css.source(kind, n)
    plan = lower(read("css", text))
    args = {"op": ">=", "n": n} if kind == "predicate" else {"n": n}
    if plan != Plan(kind, args) or not same([plan.execute(x) for x in inputs], expected):
        raise ValueError(f"CSS {kind}: incorrect Bled observation")
    if not same(native(text, kind, inputs), expected):
        raise ValueError(f"CSS {kind}: unexpected computed styles")


def controls():
    for n in (1, 9, css.MAX_AMOUNT):
        inputs = sorted({0, n - 1, n, min(n + 1, css.MAX_AMOUNT), css.MAX_AMOUNT})
        _check("predicate", n, inputs, [x >= n for x in inputs])
    for n in (1, 9, css.MAX_OFFSET):
        inputs = [-css.MAX_OFFSET, -1, 0, 1, css.MAX_OFFSET]
        _check("subtract", n, inputs, [x - n for x in inputs])
    predicate, subtract = (css.source(kind, 9) for kind in ("predicate", "subtract"))
    rounded_up = predicate.replace("round(down", "round(up")
    replaced = subtract.replace("composition: add", "composition: replace")
    if native(rounded_up, "predicate", [8, 9, 10]) != [True, True, True]:
        raise ValueError("CSS rounding direction control failed")
    if native(replaced, "subtract", [-1, 0, 1]) != [-9, -9, -9]:
        raise ValueError("CSS additive stacking control failed")
    for text in (rounded_up, replaced, predicate.replace("aside", "article"), predicate.replace(" / 9", " * 9"),
                 predicate.replace(" / 9", " / 0"), subtract.replace("-9;", "9;"),
                 subtract.replace("relative", "static"), subtract.replace("forwards", "backwards")):
        try:
            lower(read("css", text))
        except ValueError:
            continue
        raise ValueError("accepted a changed CSS rendering operation")


def measure():
    receipts = []
    for case in examples():
        texts, kind, inputs = case["sources"], case["kind"], case["inputs"]
        units = [read("css", text) for text in texts]
        results = [native(text, kind, inputs) for text in texts]
        expected = case["expected"]
        if (not same(results, expected) or same(*results)
                or not same(results, [[lower(unit).execute(x) for x in inputs] for unit in units])):
            raise ValueError(f"CSS {kind}: browser, Bled or oracle values disagree")
        receipts.append(dict(language="css", kind=kind, source_runtime=runtime("css"),
                             source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                             inputs_sha256=input_digest(inputs), source_values=results))
    controls()
    return receipts


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--out", type=Path, required=True)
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
