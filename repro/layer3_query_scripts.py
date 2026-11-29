"""Run native script controls for the bounded relational, graph and SAS profiles."""
from pathlib import Path
import sys

from layer1 import cases
from layer3_domains import execute
from bled.ingest import read
from bled.ingest.export import export_unit
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def _observations(language):
    # >=7, >=8, then >=9. Distinct results detect ignored source thresholds.
    if language == "sparql":
        triples = [["urn:z", "urn:amount", 9], ["urn:a", "urn:other", 100],
                   ["urn:a", "urn:amount", 7], ["urn:a", "urn:amount", 8],
                   ["urn:a", "urn:amount", 8], ["urn:a", "urn:amount", 9],
                   ["urn:z", "urn:amount", 9], ["urn:\ufffd", "urn:amount", 11],
                   ["urn:\U0001f3c1", "urn:amount", 10], ["urn:z", "urn:amount", 6]]
        tail = ["urn:z", "urn:\ufffd", "urn:\U0001f3c1"]
        return [[], triples], [[[], ["urn:a"] * count + tail] for count in (3, 2, 1)]

    rows = [{"id": ident, "amount": amount} for ident, amount in
            [("Z", 9), ("Q", None), ("A", 7), ("M", 8), ("A", 7), ("N", 6)]]
    if language == "sas":
        return [[], rows], [[[], [rows[i] for i in indices]] for indices in
                            [(0, 2, 3, 4), (0, 3), (0,)]]

    tail = ["Z", "\ufffd", "\U0001f3c1"]
    rows += [{"id": "\U0001f3c1", "amount": 10}, {"id": "\ufffd", "amount": 11}]
    # A matching row in another table must not affect SQL's output.
    data = [{"orders": value, "other": [{"id": "X", "amount": 99}]} for value in ([], rows)]
    expected = [[[], ["A", "A", "M"] + tail], [[], ["M"] + tail], [[], tail]]
    return (data if language == "sql" else [[], rows]), expected


def _check_mutants(language, target, code, kind, data, expected):
    mutants = [("inclusive boundary", ">= 7", "> 7")]
    extra = {
        ("sparql", "python"): ("RDF triple identity", "{tuple(triple) for triple in x}", "x"),
        ("sparql", "javascript"): ("RDF triple identity", "if (!seen.has(key)) selected.push(subject);",
                                    "selected.push(subject);"),
        ("sas", "python"): ("DATA step order", "for row in x", "for row in reversed(x)"),
        ("sas", "javascript"): ("DATA step order", "x.filter", "x.slice().reverse().filter"),
    }.get((language, target))
    if extra:
        mutants.append(extra)
    if target == "javascript" and language != "sas":
        mutants.append(("code point order", ".sort(compareText)", ".sort()"))

    for label, before, after in mutants:
        changed = code.replace(before, after)
        if changed == code:
            raise ValueError(f"{language} -> {target}: could not plant mutation of {label}")
        if execute(target, changed, kind, data) == expected:
            raise ValueError(f"{language} -> {target}: undetected mutation of {label}")


def controls(targets=("python", "javascript")):
    """Check generated functions with changed source and independent result fixtures."""
    selected = set(targets)
    fixtures = {row["id"]: row["source"] for row in cases()}
    for language in ("sql", "cypher", "sparql", "sas"):
        data, expected = _observations(language)
        source = fixtures[language]
        variants = list(zip((">= 7", ">= 8", ">= 9"), expected, strict=True))
        if language in ("sql", "sparql"):
            variants.append(("> 7", expected[1]))
        for mutation, want in variants:
            text = source.replace(">= ~", mutation)
            unit = read(language, text)
            plan = lower(unit)
            if [plan.execute(x) for x in data] != want:
                raise ValueError(f"{language}: Bled disagreed with the query control for {mutation}")
            for target in ("python", "javascript"):
                if target not in selected:
                    continue
                code = export_unit(unit, target)
                if execute(target, code, plan.kind, data) != want:
                    raise ValueError(f"{language} -> {target}: wrong query output for {mutation}")
                if mutation == ">= 7":
                    _check_mutants(language, target, code, plan.kind, data, want)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        controls()
        print("Query controls exercised on CPython and Node.js")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker"],
                         4, 120, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
