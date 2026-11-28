"""Measure the two inputs for each layer-one profile, with a structural oracle."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bled import ingest
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure

GROUP_SIZES = [8, 7, 5, 6, 7, 6, 8, 8, 4, 4, 8, 6, 5]


def cases():
    rows = json.loads(Path(__file__).with_name("layer1_cases.json").read_text(encoding="utf-8"))
    groups = Counter(row["group"] for row in rows)
    if (sorted(groups) != list(range(1, 14)) or [groups[i] for i in sorted(groups)] != GROUP_SIZES
            or len({r["id"] for r in rows}) != 82 or len({r["language"] for r in rows}) != 82):
        raise ValueError("inventory differs from the 13 requested groups of 82 unique inputs")
    return rows


def nodes(node):
    yield node
    if isinstance(node[2], list):
        for child in node[2]:
            yield from nodes(child)


def sequence_contains(values, expected):
    stream = iter(values)
    return all(any(item == wanted for item in stream) for wanted in expected)


def ladder_connections(tree, contact):
    # Check endpoint identifiers on the correct elements. Coordinate values
    # in the same LD element can contain exactly the same digits.
    ns = "{" + ingest.PLC + "}"
    def children(node, tag):
        return [c for c in node[2] if c[0] == ns + tag]

    def attribute(node, name):
        return [c[2] for c in node[2] if c[:2] == ["attribute", name]]

    wiring = []
    for node in tree[2]:
        if node[0] == ns + "leftPowerRail":
            pins = children(node, "connectionPointOut")
            if len(pins) != 1 or attribute(pins[0], "formalParameter") != ["OUT"]:
                return False
        ids = attribute(node, "localId")
        variables = [c[2] for var in children(node, "variable") for c in var[2] if c[0] == "text"]
        refs = [ref for point in children(node, "connectionPointIn")
                for edge in children(point, "connection") for ref in attribute(edge, "refLocalId")]
        wiring.append((node[0], ids, variables, refs))
    return wiring == [(ns + "leftPowerRail", ["1"], [], []),
                      (ns + "contact", ["2"], [contact], ["1"]),
                      (ns + "coil", ["3"], ["Motor"], ["2"])]


def observes(row, unit, value):
    tree = unit["tree"]
    if row["id"] == "ladder":
        return ladder_connections(tree, value)
    if row["id"] == "python":
        return tree["main"]["steps"] == [
            {"op": "in", "field": "amount", "to": "amount"},
            {"op": "set", "to": "free", "v": ["cmp", ">=", ["l", "amount"], ["c", int(value)]]},
        ]
    expected = [value if token == "~" else token for token in row["tokens"]]
    for scope in nodes(tree):
        if scope[0].rsplit("}", 1)[-1] != row["scope"]:
            continue
        leaves = [n[2] for n in nodes(scope) if isinstance(n[2], str)]
        if sequence_contains(leaves, expected):
            return True
    return False


def differences(a, b):
    if type(a) is not type(b):
        return [(a, b)]
    if isinstance(a, dict) and a.keys() == b.keys():
        return [pair for k in a for pair in differences(a[k], b[k])]
    if isinstance(a, list) and len(a) == len(b):
        return [pair for x, y in zip(a, b) for pair in differences(x, y)]
    return [] if a == b else [(a, b)]


def save(path, name, data):
    if path is not None:
        path.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(data, encoding="utf-8")


def measure(row, output):
    key, old, new = row["id"], row["old"], row["changed"]
    if row["source"].count("~") != 1 or old == new:
        raise ValueError(f"invalid fixture {key}")
    sources = [row["source"].replace("~", v) for v in (old, new)]
    units = []
    for name, source, value in zip(("original", "changed"), sources, (old, new)):
        save(output, name + ".src", source)
        unit = ingest.read(key, source)
        serialized = json.dumps(unit, ensure_ascii=False, indent=2)
        save(output, name + ".json", serialized)
        unit = json.loads(serialized)
        if not ingest.verify(key, source, unit):
            raise ValueError(f"{name}: source and saved unit disagree")
        if not observes(row, unit, value):
            raise ValueError(f"{name}: expected operand {value!r} in {row['scope']}")
        units.append(unit)
    changes = differences(*units)
    if [(str(a), str(b)) for a, b in changes] != [(old, new)]:
        raise ValueError("expected exactly one changed operand in the entire unit")
    if observes(row, units[0], new) or observes(row, units[1], old):
        raise ValueError("structure oracle accepted the other operand")
    if ingest.verify(key, sources[0], units[1]) or ingest.verify(key, sources[1], units[0]):
        raise ValueError("source verifier accepted exchanged units")
    corrupt = deepcopy(units[0])
    corrupt["tree"] = []
    if ingest.verify(key, sources[0], corrupt):
        raise ValueError("source verifier accepted erased structure")


def main(argv):
    from layer1_docs import render
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case", choices=[row["id"] for row in cases()])
    p.add_argument("--out", type=Path, help="save sources, units and verdict per case")
    docs = p.add_mutually_exclusive_group()
    docs.add_argument("--check-docs", action="store_true")
    docs.add_argument("--write-docs", action="store_true")
    args = p.parse_args(argv)
    if args.case and (args.check_docs or args.write_docs):
        p.error("both tables require all 82 cases")
    results = []
    for row in cases():
        if args.case and row["id"] != args.case:
            continue
        output = args.out / row["id"] if args.out else None
        try:
            measure(row, output)
            status, detail = "PASS", ""
        except ingest.ToolUnavailable as exc:
            status, detail = "ENV", str(exc)
        except ValueError as exc:
            status, detail = "FAIL", str(exc)
        print(row["id"], status, detail)
        save(output, "result.json", json.dumps({"status": status, "detail": detail}))
        results.append((row, status, detail))
    ok = all(status == "PASS" for _, status, _ in results)
    print(dict(Counter(status for _, status, _ in results)))
    if args.check_docs or args.write_docs:
        for ja, name in ((False, "layer1-inputs.md"), (True, "layer1-inputs.ja.md")):
            path = ROOT / "docs" / name
            content = render(results, ja)
            if args.write_docs:
                path.write_text(content, encoding="utf-8")
            elif path.read_text(encoding="utf-8") != content:
                print(f"table differs: {name}")
                ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        sys.exit(main(sys.argv[2:]))
    if under_pressure():
        sys.exit("memory pressure flag is set")
    result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                        2, 120, cwd=str(Path.cwd()))
    print(result.stdout, end="")
    print(result.stderr, file=sys.stderr, end="")
    sys.exit(result.returncode)
