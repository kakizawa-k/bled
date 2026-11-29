"""Compare pixel coverage flags and compute-buffer flags with the Bled predicate."""
import argparse
import json
from pathlib import Path
import sys

from bled.ingest import read, shader_comparison_inputs as shader
from bled.ingest.observe import Unsupported, lower
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure
from layer2 import same
from layer2_inputs import vectors
from layer3_evidence import digest, input_digest
import layer3_predicate_gpu
import layer3_predicate_graphics


def examples():
    inputs, expected = vectors("predicate")
    return [dict(language=lang, kind="predicate", sources=[shader.source(lang, n) for n in (7, 8)],
                 inputs=inputs, expected=expected) for lang in shader.TARGETS]


def measure(targets):
    records = []
    for example in examples():
        lang = example["language"]
        if lang not in targets:
            continue
        engine = layer3_predicate_gpu if lang == "wgsl" else layer3_predicate_graphics
        sources, inputs = example["sources"], example["inputs"]
        units = [read(lang, text) for text in sources]
        observed = [engine.run(lang, text, inputs) for text in sources]
        bled = [[lower(unit).execute(x) for x in inputs] for unit in units]
        if not same(observed, bled) or not same(observed, example["expected"]) or same(*observed):
            raise ValueError(f"{lang}: shader classification disagreed")
        limit = 2**31 - 1
        samples = [limit, 0, limit - 1] * 6
        want = [True, False, False] * 6
        source = shader.source(lang, limit)
        plan = lower(read(lang, source))
        if not same(engine.run(lang, source, samples), want) or not same([plan.execute(x) for x in samples], want):
            raise ValueError(f"{lang}: max-int shader or multi-group readback disagreed")
        strict = source.replace(" <= ", " < ")
        if not same(engine.run(lang, strict, samples), [False] * len(samples)):
            raise ValueError(f"{lang}: strict shader mutation escaped detection")
        try:
            lower(read(lang, strict))
        except Unsupported:
            pass
        else:
            raise ValueError(f"{lang}: strict shader lowered as inclusive")
        records.append(dict(language=lang, kind="predicate", source_runtime=engine.runtime(lang),
                            source_sha256=list(map(digest, sources)), unit_sha256=list(map(input_digest, units)),
                            inputs_sha256=input_digest(inputs), source_values=observed))
    return records


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--targets", choices=shader.TARGETS, nargs="+", default=shader.TARGETS)
        parser.add_argument("--out", required=True, type=Path)
        args = parser.parse_args(sys.argv[2:])
        args.out.write_text(json.dumps(measure(args.targets), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]], 4, 180, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
