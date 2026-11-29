"""Exercise generated shell, document and Alloy observations in both script runtimes."""
from pathlib import Path
import sys

from layer1 import cases
from layer2 import same
from layer3_domains import execute
from bled.ingest import read
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def _observations():
    sizes = [0, 8, 9, 10, 2**31 - 1]
    yield "bash", "9", sizes, [[], [], ["free"], ["free"], ["free"]]

    rows = ["below \t 8", "  007\t9  ", "ten 10", "007 +9", "low -12", "9 1"]
    yield "awk", "9", [[], rows], [[], ["007", "ten", "007"]]

    files = [dict(input=10, source=5), dict(build=0, input=1, source=0),
             dict(build=9, input=9, source=10), dict(build=10, input=9, source=11),
             dict(build=10, input=10, source=10)]
    yield "make", "input", files, [True, True, False, False, False]
    yield "make", "source", files, [True, False, True, True, False]

    indices = [[0, 0], [0, 1], [1, 0], [20, 30], [1, 1]]
    yield "html", "9", indices, [[9, "Total"], None, None, None, None]
    yield "html", "1", indices, [[1, "Total"], None, None, None, None]

    elements = [dict(classes=[], base=-2), dict(classes=["Fee"], base=1.25),
                dict(classes=["other", "fee", "fee"], base=2), dict(classes=["fee"], base=8, inline=0),
                dict(classes=[], base=-2, inline=-1.5), dict(classes=["fee"], base=3, inline=None)]
    yield "css", "9", elements, [-2, 1.25, 9, 0, -1.5, 9]

    numbers = [-16, -1, 0, 8, 9, 10, 15]
    yield "alloy", "9", numbers, [False, False, False, False, True, True, True]


def _change(language, target):
    if language == "make":
        return " < ", " <= "
    if language == "html":
        return ("x == [0, 0]", "x[0] == 0") if target == "python" else (
            "x[0] === 0 && x[1] === 0", "x[0] === 0")
    if language == "css":
        return ("if inline is not None", "if inline") if target == "python" else ("x.inline ??", "x.inline ||")
    return ">= 9", "> 9"


def controls():
    """Assert results for altered operands and detect one generated-code fault per probe."""
    fixtures = {row["id"]: row["source"] for row in cases()}
    for language, operand, inputs, expected in _observations():
        unit = read(language, fixtures[language].replace("~", operand))
        plan = lower(unit)
        if not same([plan.execute(item) for item in inputs], expected):
            raise ValueError(f"{language}: Bled disagreed with the control for {operand}")
        for target in ("python", "javascript"):
            code = export_unit(unit, target)
            if not same(execute(target, code, plan.kind, inputs), expected):
                raise ValueError(f"{language} -> {target}: wrong observation for {operand}")
            before, after = _change(language, target)
            changed = code.replace(before, after)
            if changed == code:
                raise ValueError(f"{language} -> {target}: fault could not be planted")
            if same(execute(target, changed, plan.kind, inputs), expected):
                raise ValueError(f"{language} -> {target}: fault escaped detection")


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        controls()
        print("Shell, document and Alloy controls exercised on CPython and Node.js")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker"],
                         4, 120, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
