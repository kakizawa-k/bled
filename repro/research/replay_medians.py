"""Recompute four compute-time medians and the sampled MiniJinja multiply gap."""
import csv
from pathlib import Path
from statistics import median


def records(filename):
    with Path(__file__).with_name(filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def check_trials(rows, sessions, trials):
    observed = {(int(row["session"]), int(row["trial"])) for row in rows}
    expected = {(s, t) for s in range(1, sessions + 1) for t in range(1, trials + 1)}
    if observed != expected or len(rows) != len(expected):
        raise ValueError("incomplete or duplicated session/trial observations")


def main():
    data = records("compute-times.csv")
    print("app        trials    Rust ms    before ms    after ms")
    for app in ("minijinja", "jaq", "resvg", "base64"):
        rows = [row for row in data if row["app"] == app]
        check_trials(rows, 8, 24)
        times = [median(int(row[key]) for row in rows) / 1_000_000
                 for key in ("rust_ns", "before_ns", "after_ns")]
        print(f"{app:9} {len(rows):7} {times[0]:10.5f} {times[1]:12.5f} {times[2]:11.5f}")

    data = records("multiply-samples.csv")
    estimates = {}
    for version in ("rust", "before", "limb", "after"):
        rows = [row for row in data if row["version"] == version]
        check_trials(rows, 16, 16)
        render_ms = median(int(row["plain_render_ns"]) for row in rows) / 1_000_000
        samples = sum(int(row["profile_samples"]) for row in rows)
        hits = sum(int(row["multiply_samples"]) for row in rows)
        estimates[version] = render_ms * hits / samples
    for version in ("before", "after"):
        print(f"estimated multiply gap to Rust ({version}): "
              f"{estimates[version] - estimates['rust']:.3f} ms")


if __name__ == "__main__":
    main()
