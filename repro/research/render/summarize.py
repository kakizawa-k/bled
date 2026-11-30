"""Recalculate resvg rendering-phase medians from the recorded trials."""

import csv
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import median


def main():
    windows_engines = ("lto-rust", "stack-light", "portable-branch")
    series = {
        "windows-p": (windows_engines, 90),
        "windows-e": (windows_engines, 72),
        "linux": (("before", "scalar", "simd"), 48),
    }
    samples = defaultdict(list)
    with Path(__file__).with_name("trials.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            platform, engine = row["series"], row["implementation"]
            if platform not in series or engine not in series[platform][0]:
                raise ValueError(f"Unknown series or implementation on line {reader.line_num}")
            elapsed = Decimal(row["draw_ms"])
            if not elapsed.is_finite() or elapsed <= 0:
                raise ValueError(f"Invalid duration on line {reader.line_num}")
            samples[platform, engine].append(elapsed)

    print("series,implementation,trials,median_draw_ms")
    for platform, (engines, count) in series.items():
        for engine in engines:
            values = samples[platform, engine]
            if len(values) != count:
                raise ValueError(f"{platform}/{engine}: expected {count} trials, found {len(values)}")
            duration = median(values).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            print(f"{platform},{engine},{count},{duration}")


if __name__ == "__main__":
    main()
