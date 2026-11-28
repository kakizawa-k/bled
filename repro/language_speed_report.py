"""Join one complete workflow run with the paired workstation run and render both tables."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import random

from layer1 import ROOT, cases
from layer2 import SUITES, suite_for
from layer2_docs import PURPOSE, REFERENCE
from layer2_host import IDS, source_hashes
from layer2_inputs import vectors

RESULT = ROOT / "repro/language-speed-results.json"
CLOCKS = ("native_ns", "bled_ns", "source_native_ns", "source_bled_ns")
METHODS = {
    "threshold4096": ("Threshold", "しきい値"),
    "resident": ("Resident", "常駐"),
    "launch": ("Launch", "起動込み"),
}
MISSING = {
    "rpg": ("IBM i ILE RPG and a packed-decimal observer unavailable", "IBM iのILE RPG環境と固定小数点の観測経路がない"),
    "pli": ("Enterprise PL/I and a FIXED DEC observer unavailable", "Enterprise PL/I環境と固定小数点の観測経路がない"),
    "apex": ("No authorized Salesforce org", "接続できるSalesforce組織がない"),
    "sas": ("No SAS batch session", "SASバッチの実行環境がない"),
    "vba": ("Excel refused macro execution", "Excelの設定によりマクロを実行できない"),
}


def read_part(directory, prefix, suite):
    [path] = directory.rglob(f"{prefix}-{suite}.json")
    doc = json.loads(path.read_text(encoding="utf-8"))
    ids = [r["id"] for r in cases() if (r["id"] in IDS if suite == "workstation" else suite_for(r["id"]) == suite)]
    if doc["samples"] != 5 or doc["suite"] != suite or [r["id"] for r in doc["cases"]] != ids:
        raise ValueError(f"{path}: wrong suite, inventory or sample count")
    return doc


def collect(directory):
    rows, hosts = {}, {}
    for suite in [*SUITES, "workstation"]:
        source, prepared = [read_part(directory, mode, suite) for mode in ("speed", "prepared")]
        host = {k: v for k, v in source.items() if k != "cases"}
        if host != {k: v for k, v in prepared.items() if k != "cases"}:
            raise ValueError(f"{suite}: timings came from different environments")
        hosts[suite] = host
        for a, b in zip(source["cases"], prepared["cases"], strict=True):
            if any(b[k] != a[k] for k in a.keys() & b.keys()):
                raise ValueError(f"unpaired source and prepared observations: {a['id']}")
            if suite == "workstation" and rows[a["id"]]["status"] == "MEASURED":
                continue
            rows[a["id"]] = dict(a, **{k: v for k, v in b.items() if k not in a}, suite=suite)
    commits = {h["commit"] for h in hosts.values()}
    runs = {hosts[s]["run"] for s in SUITES}
    if len(commits) != 1 or len(runs) != 1 or None in runs or hosts["workstation"]["run"] is not None:
        raise ValueError("use one measurement commit and one hosted run")
    return {"commit": commits.pop(), "run": runs.pop(),
            "protocol": {"timing_unit": "ns per reported input batch", "samples": 5,
                         "source_fields": ["source_native_ns", "source_bled_ns"],
                         "prepared_fields": ["native_ns", "bled_ns"],
                         "bled": "CPython bled.ingest.observe.Plan.execute",
                         "boundary_inputs": "repro/layer2_inputs.py::vectors(kind)",
                         "threshold_inputs": "4096 calls to random.Random(8217).randrange(16) using one generator",
                         "threshold_oracle": "sum(1 + i % 127 for i, x in enumerate(xs) if x >= 7)"},
            "hosts": hosts,
            "cases": [rows[r["id"]] for r in cases()]}


def check(record):
    fixtures = cases()
    if len(fixtures) != 82 or [r["id"] for r in fixtures] != [r["id"] for r in record["cases"]]:
        raise ValueError("inventory differs")
    for row, fixture in zip(record["cases"], fixtures, strict=True):
        key = row["id"]
        if row["source_sha256"] != source_hashes(fixture)[0] or row["inputs"] != len(vectors(row["kind"])[0]):
            raise ValueError(f"{key}: source or input count changed")
        if row["status"] != "MEASURED":
            if (row["status"] not in {"ENV", "NO_REFERENCE", "REFUSED"} or key not in MISSING
                    or not row.get("reason") or any(k in row for k in CLOCKS)):
                raise ValueError(f"{key}: unexplained or incorrectly timed omission")
            continue
        if row["workload"] not in METHODS or not row.get("engine"):
            raise ValueError(f"{key}: unexpected measurement")
        size = 4096 if row["workload"] == "threshold4096" else row["inputs"]
        if row["count"] != size:
            raise ValueError(f"{key}: wrong prepared workload size")
        if row["workload"] == "threshold4096":
            rng = random.Random(8217)
            expected = sum(1 + i % 127 for i in range(size) if rng.randrange(16) >= 7)
            if row["checksum"] != expected:
                raise ValueError(f"{key}: incorrect checksum")
        for clock in CLOCKS:
            samples = row[clock]
            if len(samples) != 5 or not all(type(x) is int and x > 0 for x in samples):
                raise ValueError(f"{key}: invalid samples for {clock}")


def elapsed(row, clock, unit):
    value = median(row[clock]) / unit
    return f"{value:,.0f}" if value >= 1000 else f"{value:.4g}"


def render(record, ja):
    def tr(en, jp):
        return jp if ja else en

    counts = Counter(r.get("workload", "missing") for r in record["cases"])
    ci = f"https://github.com/kakizawa-k/bled/actions/runs/{record['run']}"
    measured = len(record["cases"]) - counts["missing"]
    lines = [
        tr("# Source and Bled execution times", "# 元の処理系とBledの実行時間"),
        tr("[日本語](language-speed.ja.md)", "[English](language-speed.md)"),
        tr(f"Of 82 language and notation fixtures, {measured} have paired timings. Each pair ran on the same host and produced the expected result.",
           f"82言語・記法のうち、{measured}件で元の処理系とBledに同じ入力を与え、同じマシンで時間を測りました。各組の出力を期待値と照合しています。"),
        tr("Bled executes the imported fixture through `bled.ingest.observe.Plan.execute` in CPython. These measurements cover the named operation and adapter. They do not measure native BLEX performance or whole applications.",
           "Bled側は取り込んだ例を実行命令に変換し、CPython上の `bled.ingest.observe.Plan.execute` で動かしています。対象は各行の課題とその呼び出し部分です。BLEXのネイティブ実行やアプリ全体の速度は未測定です。"),
        tr("## Reading the timings", "## 時間の読み方"),
        tr(f"- **Threshold · {counts['threshold4096']} rows.** 4,096 integers from 0 through 15 in the same order (seed 8217). Evaluate ≥7 and compute a position-weighted checksum (143,749). Changing the comparison to ≥8 gives 128,509. Inputs and the routine are loaded before timing. Discard five warm-ups. R and Octave use vector operations and precomputed weights. R, Octave and Pascal batch several passes per sample to resolve their timers. Lua measures CPU time on both sides.",
           f"- **しきい値・{counts['threshold4096']}件**。同じ順序の0〜15の整数4,096個（シード8217）を読み込み、7以上かを判定し、該当位置の重みを合計します。正しい合計は143,749で、条件を8以上に変えると128,509になります。入力・関数の準備後、最初の5回を除外します。RとOctaveはベクトル演算と計算済みの重みを使用。R・Octave・Pascalは時計の分解能を考慮して複数回をまとめて測り、1回分に換算しました。Luaの組は両側ともCPU時間です。"),
        tr(f"- **Resident · {counts['resident']} rows.** Run the published boundary inputs in an initialized engine. This includes dispatch, API calls and observable readback where applicable. Bled computes the same small outputs in memory. The assembly rows use an emulator, and GPU rows include synchronization and readback.",
           f"- **常駐・{counts['resident']}件**。準備済みの処理系で公開済みの境界入力を実行します。API呼び出し、GPUへの投入・同期・読み戻しなど、結果を取得するまでの処理を含みます。Bledは小さな入力に対する同じ出力をメモリ内で計算します。アセンブリ3件はエミュレーターでの測定です。"),
        tr(f"- **Launch · {counts['launch']} rows.** Time a prepared command or simulation through its process interface, including process launch and any front-end work at launch. Bled starts a fresh Python worker for the serialized plan, with the same grouping of inputs. These rows measure interactive command latency.",
           f"- **起動込み・{counts['launch']}件**。準備済みのコマンドやシミュレーターを起動して結果が返るまでを測ります。起動時に処理系が行う解析も含みます。Bledも同じ入力のまとまりごとにPythonを起動し、保存した命令を実行します。この区分から分かるのはコマンドの応答時間です。"),
        tr("The first pair is the median of five samples in microseconds per batch (µs). The ratio is Bled divided by the original. A ratio of 2 means Bled took twice as long. The final pair is in milliseconds (ms) from source text through output on the original boundary inputs. The original adapter performs its usual startup, compilation or connection setup. Bled imports and executes in the already running Python harness. These columns measure the cost of those two entry points. It excludes provisioning the host. Workload sizes can differ between the two pairs. Each source-to-result pair alternates execution order after a warm-up. See the JSON for the five samples in nanoseconds, engines, CPU and OS. Small inputs, warm caches, timer resolution and shared runners affect the results.",
           "表の前半は1組の入力を処理する時間で、単位はµs（マイクロ秒）、5回の中央値です。「Bled÷元」が2ならBledが2倍の時間を要しました。後半の2列は元の境界入力を使い、ソースから結果までをms（ミリ秒）で測った中央値です。元側は通常の呼び出し経路に応じて起動・コンパイル・接続を含みます。Bled側は起動済みPython内で取り込みから実行までを測ります。どちらも環境のインストール時間は除きます。前半と後半では入力件数が異なる場合があります。後半はウォームアップ後、元とBledの測定順を交互に替えました。各5回のナノ秒値と環境情報はJSONにあります。小さな入力、キャッシュ、時計の分解能、共有ランナーの負荷が数値に影響します。"),
        tr("[Raw samples](../repro/language-speed-results.json) · [Fixtures and independent correctness evidence](layer1-inputs.md) · [Measurement CI]("+ci+")",
           "[全サンプル](../repro/language-speed-results.json)・[各例と出力の一致検証](layer1-inputs.ja.md)・[計測したCI]("+ci+")"),
        tr("## Results", "## 測定結果"),
        tr("|Language / notation|Task|Mode × inputs|Original µs|Bled µs|Bled/orig.|Source → result, original ms|Source → result, Bled ms|Reference engine / limitation|",
           "|言語・記法|課題|方式 × 入力数|元 µs|Bled µs|Bled÷元|ソースから結果・元 ms|ソースから結果・Bled ms|元の処理系・制限|")
        + "\n|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    key_labels = {"c": "C", "rust": "Rust", "javascript": "JavaScript", "python": "Python", "powershell": "PowerShell"}
    by_id = {r["id"]: r for r in record["cases"]}
    examples = []
    for key in ("c", "rust", "javascript", "python", "powershell"):
        row = by_id[key]
        orig, bled = (median(row[k]) / 1000 for k in CLOCKS[:2])
        examples.append(f"|{key_labels[key]}|{orig:,.2f}|{bled:,.2f}|{bled/orig:.2f}×|")
    thresholds = [r for r in record["cases"] if r.get("workload") == "threshold4096"]
    original_ahead = sum(max(r["native_ns"]) < min(r["bled_ns"]) for r in thresholds)
    bled_ahead = sum(max(r["bled_ns"]) < min(r["native_ns"]) for r in thresholds)
    overlap = len(thresholds) - original_ahead - bled_ahead
    lines[4:4] = [
        tr("## The same 4,096 threshold decisions", "## 同じ4,096回のしきい値判定"),
        tr("|Source|Original µs|Bled µs|Bled/orig.|", "|元の言語|元の実行時間 µs|変換後のBled µs|Bled÷元|")
        + "\n|---|---:|---:|---:|\n" + "\n".join(examples),
        tr("C and Rust use optimized builds. Node.js runs JavaScript. The Python fixture reads a flow input through an adapter. All five Bled paths execute a lowered predicate through the same interpreter. Differences between their Bled medians include measurement noise.",
           "CとRustは最適化してビルドし、JavaScriptはNode.jsで実行しました。Pythonの元コードはアダプターを通して入力を取得します。変換後の5件は同じBledインタープリターで判定命令を実行します。Bled側の行ごとの時間差には測定のばらつきも含まれます。"),
        tr(f"Across these {len(thresholds)} rows, all five original times were below all five Bled times in {original_ahead} rows. Bled had the lower range in {bled_ahead}. " + (f"The observed ranges overlapped in {overlap}." if overlap else "The ranges did not overlap in any row."),
           f"この{len(thresholds)}件のうち、元の処理系の5回すべてがBledの5回すべてより短かったのは{original_ahead}件、Bled側が同じ条件で短かったのは{bled_ahead}件でした。" + (f"実測範囲が重なったのは{overlap}件です。" if overlap else "")),
        tr("![Threshold batch times on a log scale with the range of five samples](language-speed-threshold.png)",
           "![しきい値課題の処理時間。横軸はミリ秒の対数目盛で、点は中央値、横線は5回の最小値から最大値](language-speed-threshold.png)")]
    table = []
    for row, fixture in zip(record["cases"], cases(), strict=True):
        kind = row["kind"]
        definition = "layer1-inputs.ja.md" if ja else "layer1-inputs.md"
        task = f"[{PURPOSE[kind][int(ja)]}]({definition}#{kind})"
        name = fixture["language"]
        dialect = fixture["dialect"]
        profile = name if dialect == name else f"{name} ({dialect})"
        fields = [profile, task]
        if row["status"] != "MEASURED":
            fields += ["—"] * 6 + [MISSING[row["id"]][int(ja)]]
        else:
            method = METHODS[row["workload"]][int(ja)]
            engine = row["engine"].strip()
            implementation = REFERENCE.get(row["id"], "")
            if implementation.lower() not in engine.lower():
                engine = f"{implementation} {engine}"
            if row["id"] == "plsql":
                engine = engine.partition(" - ")[0]
            if row["id"] == "hcl":
                engine = " ".join(engine.split()[:3])
            fields += [f"{method} × {row['count']:,}", elapsed(row, "native_ns", 1000), elapsed(row, "bled_ns", 1000),
                       f"{median(row['bled_ns'])/median(row['native_ns']):.3g}",
                       elapsed(row, "source_native_ns", 1e6), elapsed(row, "source_bled_ns", 1e6), f"{engine} · {row['suite']}"]
        table.append("|" + "|".join(str(x).replace("|", "\\|").replace("\n", " ") for x in fields) + "|")
    lines[-1] += "\n" + "\n".join(table)
    lines += [tr("## Measurement hosts", "## 計測環境"),
              tr("|Suite|OS|CPU / architecture|CPython|", "|グループ|OS|CPU・アーキテクチャ|CPython|") + "\n|---|---|---|---|\n"
              + "\n".join(f"|{key}|{h['os']}|{h['cpu']} / {h['arch']}|{h['python']}|" for key, h in record["hosts"].items())]
    lines += [tr("## Reproduce", "## 再現手順"),
              tr("Use Python 3.12 and the per-suite tools and settings in the workflow. Replace `original` and its evidence filename for other suites. For CUDA and DAX use `--vendor-host --proof repro/layer2-vendor-host.json` on a Windows workstation equipped with the named engines.",
                 "Python 3.12とCI定義に記録した各処理系を使います。他のグループでは `original` と検証記録のファイル名を置き換えます。CUDAとDAXには記載の処理系があるWindowsマシンで `--vendor-host --proof repro/layer2-vendor-host.json` を指定します。"),
              "```sh\npython -X utf8 -B repro/layer2.py --suite original --out layer2-ci.json\npython -X utf8 -B repro/language_speed.py --suite original --proof layer2-ci.json --out speed-original.json\npython -X utf8 -B repro/language_speed.py --prepared --suite original --proof layer2-ci.json --out prepared-original.json\n```",
              tr("To regenerate, place the six CI artifact groups and both workstation JSON files under one directory, then run `python repro/language_speed_report.py --artifacts DIRECTORY`. To check the published tables against the committed raw record, run `python repro/language_speed_report.py --check`. The optional figure can be rebuilt with Matplotlib and `python repro/language_speed_plot.py`. Results are author measurements with public inputs. An independent replication remains open.",
                 "CIの6組の成果物と手元の2つのJSONを同じディレクトリ配下に置き、`python repro/language_speed_report.py --artifacts DIRECTORY` を実行すると表を再生成できます。`python repro/language_speed_report.py --check` は公開した生データから両方の表を照合します。図の再生成にはMatplotlibと `python repro/language_speed_plot.py` を使います。公開入力を使った開発側の測定で、第三者による追試は未実施です。")]
    return "\n\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--artifacts", type=Path)
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    record = collect(args.artifacts) if args.artifacts else json.loads(RESULT.read_text(encoding="utf-8"))
    check(record)
    if args.artifacts:
        RESULT.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for ja, name in [(False, "language-speed.md"), (True, "language-speed.ja.md")]:
        path = ROOT / "docs" / name
        body = render(record, ja)
        if args.check and body != path.read_text(encoding="utf-8"):
            raise ValueError(f"stale table: {path}")
        if not args.check:
            path.write_text(body, encoding="utf-8")


if __name__ == "__main__":
    main()
