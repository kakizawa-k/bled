"""Collect output-runtime evidence alongside an independent layer-two suite run."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from layer1 import cases
from layer2 import same
from layer2_inputs import vectors
from layer2_reference import call, reference, version
from bled.ingest import read
from bled.ingest.export import export_unit
from bled.measure.memcap import run_capped
from bled.measure.memwatch import under_pressure


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def input_digest(data):
    return digest(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def variants(row):
    return [row["source"].replace("~", row[key]) for key in ("old", "changed")]


def run_output(lang, text, kind, data):
    if lang != "python":
        return reference(lang, text, kind, data)
    with TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "generated.py").write_bytes(text.encode("utf-8"))
        harness = ("import json, runpy\nf = runpy.run_path('generated.py')['free']\n"
                   + f"print(json.dumps([f(x) for x in {data!r}]))\n")
        (path / "test.py").write_text(harness, encoding="ascii")
        out, _ = call([sys.executable, "-I", "-S", "test.py"], path)
        return json.loads(out)


def measure(record, only=None, force=False):
    fixtures = {r["id"]: r for r in cases()}
    receipts = []
    for sample in record["cases"]:
        key = sample["id"]
        if only and key not in only:
            continue
        sources = variants(fixtures[key])
        kind = sample["kind"]
        data, expected = vectors(kind)
        if not same(record["observations"][kind], {"inputs": data, "expected": expected}):
            raise ValueError(f"{key}: changed reference inputs")
        output = [export_unit(read(key, src), key) for src in sources]
        receipt = {"id": key, "source": list(map(digest, sources)),
                   "output": list(map(digest, output)), "kind": kind,
                   "inputs_sha256": input_digest(data), "source_status": sample["status"]}
        if "source_sha256" in sample and sample["source_sha256"] != receipt["source"]:
            raise ValueError(f"{key}: vendor source changed")
        if sample["status"] != "PASS":
            receipt.update(reason=sample["reason"])
        else:
            if not same(sample["reference"], expected):
                raise ValueError(f"{key}: unexpected source results")
            share = output == sources and not force
            with TemporaryDirectory() as temp:
                output_runtime = sample["version"] if share else version(key, Path(temp))
            actual = sample["reference"] if share else [run_output(key, s, kind, data) for s in output]
            if not same(actual, expected) or same(actual[0], actual[1]):
                raise ValueError(f"{key}: generated output failed the independent oracle")
            receipt.update(method="same-bytes" if share else "separate-run",
                           source_runtime=sample["version"], output_runtime=output_runtime,
                           source_values=sample["reference"],
                           output_values=actual)
        receipts.append(receipt)
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--only", nargs="+", choices=[r["id"] for r in cases()])
    parser.add_argument("--force-output-run", action="store_true")
    args = parser.parse_args()
    rows = measure(json.loads(args.reference.read_text(encoding="utf8")), args.only, args.force_output_run)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"{len(rows)} output profiles, {sum('output_values' in r for r in rows)} observed")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        del sys.argv[1]
        main()
    else:
        if under_pressure():
            sys.exit("memory pressure flag is set")
        result = run_capped([sys.executable, "-X", "utf8", "-B", __file__, "--worker", *sys.argv[1:]],
                            8, 540, cwd=str(Path.cwd()))
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        sys.exit(result.returncode)
