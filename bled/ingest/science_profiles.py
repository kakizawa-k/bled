"""Missing-aware sample quantiles and interior curvature on a uniform grid."""
KINDS = {"sample-quantile", "grid-curvature"}


def execute(kind, operand, data):
    if not isinstance(data, list) or len(data) > 128:
        raise ValueError("expected at most 128 observations")
    samples = []
    for value in data:
        if value is None and kind == "sample-quantile":
            continue
        if (type(value) not in (int, float) or not -1_000_000 <= value <= 1_000_000
                or int(value * 4) != value * 4):
            raise ValueError("expected finite quarter-unit samples within ±1000000")
        samples.append(float(value))
    if kind == "sample-quantile":
        if not samples:
            return None
        samples.sort()
        lo, remainder = divmod((len(samples) - 1) * operand, 100)
        hi = min(lo + 1, len(samples) - 1)
        return samples[lo] + (samples[hi] - samples[lo]) * remainder / 100
    return [((right - middle) - (middle - left)) / (operand * operand)
            for left, middle, right in zip(samples, samples[1:], samples[2:])]


def emit(kind, operand, target):
    if target == "sql":
        if kind == "sample-quantile":
            return (
                "WITH ranked AS (\n"
                "  SELECT CAST(value AS REAL) AS v, row_number() OVER (ORDER BY value) - 1 AS i\n"
                "  FROM json_each(:samples) WHERE type <> 'null'\n"
                "), rank100(h) AS (\n"
                f"  SELECT (count(*) - 1) * {operand} FROM ranked\n"
                "), bounds(lo, hi) AS (\n"
                "  SELECT max(CASE WHEN i = h / 100 THEN v END),\n"
                "         max(CASE WHEN i = (h + 99) / 100 THEN v END) FROM ranked CROSS JOIN rank100\n"
                ")\nSELECT lo + (hi - lo) * (h % 100) / 100.0 FROM bounds CROSS JOIN rank100;\n")
        return (
            "WITH neighbors AS (\n"
            "  SELECT key AS i, value AS v, lag(value) OVER w AS l, lead(value) OVER w AS r\n"
            "  FROM json_each(:samples) WINDOW w AS (ORDER BY key)\n"
            ")\n"
            f"SELECT ((r - v) - (v - l)) / ({operand}.0 * {operand}) FROM neighbors\n"
            "WHERE l IS NOT NULL AND r IS NOT NULL ORDER BY i;\n")
    if target == "awk":
        if kind == "sample-quantile":
            return (
                '$0 != "NA" { values[++n] = $0 + 0 }\n'
                'END {\n  if (!n) { print "NA"; exit }\n'
                '  asort(values, ordered, "@val_num_asc")\n'
                f'  h = (n - 1) * {operand}\n  lo = int(h / 100) + 1\n'
                '  hi = (lo < n ? lo + 1 : lo)\n'
                '  printf "%.17g\\n", ordered[lo] + (ordered[hi] - ordered[lo]) * (h % 100) / 100\n}\n')
        return ('{\n  x = $0 + 0\n'
                f'  if (NR >= 3) printf "%.17g\\n", ((x - middle) - (middle - left)) / ({operand} * {operand})\n'
                '  left = middle\n  middle = x\n}\n')
    return None
