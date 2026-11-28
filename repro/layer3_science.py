"""Native vector I/O for the R and Julia source fixtures and generated GNU awk."""
import json

from layer2_reference import call


def native(lang, source, data, work):
    lines = [",".join("NA" if x is None else str(x) for x in row) for row in data]
    if lang == "r":
        harness = (
            '\nfor (line in readLines(file("stdin"), warn=FALSE)) {\n'
            '  fields <- if (nzchar(line)) strsplit(line, ",", fixed=TRUE)[[1]] else character()\n'
            '  y <- sample_q(as.numeric(fields))\n'
            '  cat(if (is.na(y)) "NA" else sprintf("%.17g", y), "\\n", sep="")\n}\n')
        (work / "run.R").write_bytes((source + harness).encode())
        cmd = ["Rscript", "--vanilla", "run.R"]
    else:
        harness = ('\nfor line in eachline()\n'
                   '    samples = isempty(line) ? Float64[] : parse.(Float64, split(line, ","))\n'
                   '    println("[", join(curvature(samples), ","), "]")\nend\n')
        (work / "run.jl").write_bytes((source + harness).encode())
        cmd = ["julia", "--startup-file=no", "--threads=1", "run.jl"]
    values = call(cmd, work, "\n".join(lines) + "\n")[0].splitlines()
    if lang == "r":
        return [None if v == "NA" else float(v) for v in values]
    return [json.loads(v) for v in values]


def awk(kind, program, inputs, work):
    (work / "generated.awk").write_bytes(program.encode())
    results = []
    for samples in inputs:
        stdin = "".join(("NA" if x is None else str(x)) + "\n" for x in samples)
        rows = call(["gawk", "-f", "generated.awk"], work, stdin)[0].splitlines()
        if kind == "sample-quantile":
            value, = rows
            results.append(None if value == "NA" else float(value))
        else:
            results.append([float(v) for v in rows])
    return results
