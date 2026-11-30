"""Count recorded policy decisions by change, including unmodified controls."""
import csv
from pathlib import Path


def main():
    changes = ["T1", "T2", "R", "A", "E", "S", "W"]
    controls = ["clean", "equivalent_canonical", "equivalent"]
    columns = ["rust_invariants", "bled_source", "rust_release", "bled_release"]
    with Path(__file__).with_name("release-decisions.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    expected = {(op, variant) for op in range(100) for variant in changes + controls}
    observed = {(int(r["op"]), r["candidate"]) for r in rows}
    if expected != observed or len(rows) != len(expected):
        raise ValueError("missing, unexpected or duplicated candidate")
    if any(row[c] not in {"0", "1"} for row in rows for c in columns):
        raise ValueError("decision must be 0 (rejected) or 1 (accepted)")
    print("Rejected candidates:", *columns)
    for name in changes + ["all seven changes"] + controls:
        variants = changes if name == "all seven changes" else [name]
        group = [r for r in rows if r["candidate"] in variants]
        print(name, *(sum(r[c] == "0" for r in group) for c in columns))


if __name__ == "__main__":
    main()
