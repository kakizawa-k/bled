"""Read the predicate's computed CSS integer and opacity in headless Chrome."""
from functools import lru_cache
from html import unescape
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from bled.ingest.observe import Plan
from bled.ingest.predicate_css import KINDS, MAX_AMOUNT, emit
from bled.measure.memcap import guard_input
from layer2_reference import MissingReference, ReferenceError, call


@lru_cache(maxsize=1)
def _chrome():
    configured = os.environ.get("BLED_CHROME")
    candidates = [configured] if configured else [
        shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome"),
        *(str(Path(base) / "Google/Chrome/Application/chrome.exe")
          for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if (base := os.environ.get(key))),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    raise MissingReference("headless Chrome or Chromium (BLED_CHROME)")


def _read(css, elements, script):
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work / "unit.css").write_text(css, encoding="utf-8")
        document = ("<!doctype html><meta charset=utf-8>"
                    "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; "
                    "style-src file: 'unsafe-inline'; script-src 'unsafe-inline'\">"
                    "<link rel=stylesheet href=unit.css>" + elements
                    + '<output id="result"></output><script>' + script + "</script>")
        page = work / "probe.html"
        page.write_text(document, encoding="utf-8")
        flags = ["--headless", "--disable-gpu", "--disable-extensions", "--disable-background-networking",
                 "--no-first-run", "--no-default-browser-check", "--virtual-time-budget=2000", "--dump-dom",
                 f"--user-data-dir={work / 'profile'}"]
        dom, _ = call([_chrome(), *flags, page.as_uri()], work)
    result = re.search(r'<output id="result">([^<]*)</output>', dom)
    if result is None or not result[1]:
        raise ReferenceError("headless browser returned no CSS observation")
    return json.loads(unescape(result[1]))


@lru_cache(maxsize=1)
def runtime(target):
    if target != "css":
        raise ValueError(target)
    script = ("navigator.userAgentData.getHighEntropyValues(['fullVersionList']).then(data => "
              "document.querySelector('output').textContent = JSON.stringify(data.fullVersionList));")
    versions = _read("", "", script)
    for item in versions:
        if item["brand"] == "Chromium" and re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", item["version"]):
            return "Chromium " + item["version"] + " (headless)"
    raise ReferenceError("missing browser version")


def execute(target, source, kind, inputs):
    if target != "css" or kind not in KINDS:
        raise ValueError((target, kind))
    low, high = (-16, 15) if kind == "bounded-predicate" else (0, MAX_AMOUNT)
    if len(inputs) > 128 or any(type(x) is not int or not low <= x <= high for x in inputs):
        raise ValueError("amount outside the CSS integer input range")
    guard_input(source, 4096, "amount stylesheet")
    elements = "".join(f'<div class="amount" style="--amount: {x}"></div>' for x in inputs)
    script = """const rows = Array.from(document.querySelectorAll('.amount'), element => {
  const style = getComputedStyle(element);
  return [style.getPropertyValue('--matches').trim(), style.opacity];
});
document.querySelector('output').textContent = JSON.stringify(rows);"""
    styles = _read(source, elements, script)
    if (type(styles) is not list or len(styles) != len(inputs)
            or any(row not in (["0", "0"], ["1", "1"]) for row in styles)):
        raise ReferenceError("expected a computed integer Boolean and matching CSS opacity")
    return [row[0] == "1" for row in styles]


def controls():
    for kind, low, high in (("predicate", 0, MAX_AMOUNT), ("bounded-predicate", -16, 15)):
        for n in (low, 8, high - 1, high):
            values = sorted({low, high, *(x for x in (n - 1, n, n + 1) if low <= x <= high)})
            for op in (">=", ">"):
                plan = Plan(kind, {"op": op, "n": n})
                result = execute("css", emit(plan, "css"), kind, values)
                if result != [plan.execute(x) for x in values]:
                    raise ValueError(f"CSS {kind} lost precision or equality at {n}")
    plan = Plan("predicate", {"op": ">=", "n": 8})
    css = emit(plan, "css")
    mutated = css.replace(" + 1,", " + 0,")
    if execute("css", mutated, "predicate", [7, 8, 9]) != [False, False, True]:
        raise ValueError("CSS comparison mutant was not observable")
    for mutated in (css.replace(".amount {", ".other {"), css.replace("opacity: var(--matches)", "opacity: 1")):
        try:
            execute("css", mutated, "predicate", [0, 8])
        except ReferenceError as exc:
            if "expected a computed integer Boolean" in str(exc):
                continue
            raise
        raise ValueError("the CSS check accepted a missing rule or a different applied opacity")
