"""Run the authored CUDA, Metal and OpenCL integer classification kernels."""
import argparse
import json
from pathlib import Path
import sys

from bled.ingest import kernel_flag_inputs as kernel, read
from bled.ingest.observe import lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest
import layer3_predicate_gpu
import layer3_predicate_vendor_gpu


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language=lang, kind="predicate", inputs=inputs, expected=expected,
                 sources=[kernel.source(lang, n) for n in (7, 8)]) for lang in kernel.TARGETS]


def measure(targets):
    records = []
    for fixture in examples():
        lang = fixture["language"]
        if lang not in targets:
            continue
        engine = layer3_predicate_gpu if lang == "opencl" else layer3_predicate_vendor_gpu
        texts, inputs = fixture["sources"], fixture["inputs"]
        units = [read(lang, text) for text in texts]
        observed = [engine.run(lang, text, inputs) for text in texts]
        bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
        if not same(observed, bled) or not same(observed, fixture["expected"]) or same(*observed):
            raise ValueError(f"{lang}: actual device classification disagreed")
        limit = 2**31 - 1
        samples = [0, limit-1, limit] * 6
        want = [False, False, True] * 6
        text = kernel.source(lang, limit)
        plan = lower(read(lang, text))
        if not same(engine.run(lang, text, samples), want) or not same([plan.execute(x) for x in samples], want):
            raise ValueError(f"{lang}: multi-group max-int comparison failed")
        if not same(engine.run(lang, text.replace(" <= ", " < "), samples), [False] * len(samples)):
            raise ValueError(f"{lang}: comparator mutation escaped detection")
        records.append(dict(language=lang, kind="predicate", source_runtime=engine.runtime(lang),
                            source_sha256=list(map(digest, texts)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    return records


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--targets", required=True, choices=kernel.TARGETS, nargs="+")
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(args.targets), indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        run = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(run.stdout, end="")
        print(run.stderr, end="", file=sys.stderr)
        sys.exit(run.returncode)
