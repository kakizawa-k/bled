"""Verify the two 82-row measurements and render the English and Japanese comparisons."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from layer1 import ROOT, cases
from layer2 import same
from layer2_docs import PURPOSE
from layer2_inputs import vectors

PREVIOUS = ROOT/"repro/language-speed-results.json"
RESULTS = ROOT/"repro/blex-native-results.json"
UNIMPLEMENTED = {"xslt","xpath","xquery"}
METHOD = {"threshold4096":("4,096 decisions","4,096件判定"), "resident":("resident","常駐"),
          "launch":("with launch","起動込み")}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fingerprint(path):
    return sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def capture(folder):
    record = read(folder/"results.json")
    files = {}
    for row in record["cases"]:
        for var in row.get("variants",[]):
            for name in (var["blex"],var["unit"],var["exe"],var["stdin"]):
                if name not in files:
                    path = folder/"objects"/name
                    actual = sha256(path.read_bytes()).hexdigest()
                    if actual != path.stem or path.name != name:
                        raise ValueError("invalid stored binary or input " + name)
                    files[name] = path.stat().st_size
    record["object_bytes"] = files
    record["original_controls"] = read(folder/"controls.json")
    return record


def validate(doc):
    previous = read(PREVIOUS)["cases"]
    if len(previous)!=82:
        raise ValueError("previous inventory")
    if len(doc["commit"])!=40 or any(c not in "0123456789abcdef" for c in doc["commit"]):
        raise ValueError("invalid experiment commit")
    signatures = []
    for rec in doc["runs"].values():
        if rec["previous_sha256"]!=fingerprint(PREVIOUS):
            raise ValueError("previous measurement differs")
        for name,h in rec["sources"].items():
            if fingerprint(ROOT/name)!=h:
                raise ValueError(f"measurement source differs: {name}")
        run_signature = []
        for fixture,old,row in zip(cases(),previous,rec["cases"],strict=True):
            key = row["id"]
            if key!=old["id"] or key!=fixture["id"] or old["kind"]!=row["kind"]:
                raise ValueError("inventory mismatch")
            hashes = [sha256(fixture["source"].replace("~",fixture[v]).encode()).hexdigest()
                      for v in ("old","changed")]
            if key in UNIMPLEMENTED:
                if (row["status"]!="NO_LOWERING" or row["source_sha256"]!=hashes
                        or "native_ns" in row or not row.get("detail")):
                    raise ValueError(f"{key}: invalid unmeasured row")
            else:
                if row["status"]!="EXECUTED" or old["status"]!=row["previous_status"]:
                    raise ValueError(f"{key}: incomplete measurement")
                if old.get("workload","resident")!=row["workload"]:
                    raise ValueError("different workload")
                _,expected=vectors(row["kind"])
                for i,(v,h) in enumerate(zip(row["variants"],hashes,strict=True)):
                    if v["source_sha256"]!=h or not same(v["output"],expected[i]) or same(v["output"],expected[1-i]):
                        raise ValueError(f"{key}: changed source or incorrect output")
                    for part in ("blex","unit","exe","stdin"):
                        if rec["object_bytes"][v[part]]<=0:
                            raise ValueError(f"{key}: missing {part}")
                for part in ("blex","unit","exe"):
                    if row["variants"][0][part]==row["variants"][1][part]:
                        raise ValueError(f"{key}: identical source variants")
                for field in ("native_ns","native_source_ns","plan_here_ns"):
                    if len(row[field])!=5 or not all(type(x)is int and x>0 for x in row[field]):
                        raise ValueError(f"{key}: invalid timed samples")
                if key=="lua" and [round(v/row["plan_cpu_repeats"]) for v in row["plan_cpu_spans_ns"]]!=row["plan_here_ns"]:
                    raise ValueError("Lua CPU batches disagree")
                if row["workload"]!="launch" and [round(v/row["repeat"]) for v in row["spans_ns"]]!=row["native_ns"]:
                    raise ValueError(f"{key}: raw elapsed times disagree")
                if row["workload"]=="threshold4096" and row["checksum"]!=old["checksum"]:
                    raise ValueError(f"{key}: different bulk result")
            run_signature.append((key,row["status"],row.get("variants"),row.get("source_sha256")))
        for key,control in rec["original_controls"].items():
            if "unavailable" in control:
                continue
            if (control["checksum"]!=143749 or not control["engine"] or len(control["native_ns"])!=5
                    or min(control["native_ns"])<=0):
                raise ValueError(f"{key}: incorrect same-host control")
        signatures.append(run_signature)
    if len(signatures)!=2 or signatures[0]!=signatures[1]:
        raise ValueError("the two hosts did not produce the same binaries, inputs and outputs")


def elapsed(samples,divisor=1000):
    if samples is None:
        return "—"
    value=median(samples)/divisor
    return f"{value:,.0f}" if value>=1000 else f"{value:.4g}"


def render(doc,ja):
    def t(en,jp):
        return jp if ja else en
    host,ci=doc["runs"]["workstation"],doc["runs"]["ci"]
    prior=read(PREVIOUS)["cases"]
    rows=host["cases"]
    counts=Counter(r["status"] for r in rows)
    measured=counts["EXECUTED"]
    matched=sum(r["status"]=="EXECUTED" and o["status"]=="MEASURED" for r,o in zip(rows,prior))
    unique_exes=sum(name.endswith(".exe") for name in host["object_bytes"])
    compare=sum("native_ns" in v for v in host["original_controls"].values())
    platform_text=f"{host['host']} / {host['cpu']} / CPython {host['python']}"
    url=f"https://github.com/kakizawa-k/bled/actions/runs/{doc['run']}"
    twin="blex-native-speed.md" if ja else "blex-native-speed.ja.md"
    previous_doc="language-speed.ja.md" if ja else "language-speed.md"
    lines=[
        t("# Standalone BLEX native benchmark","# BLEXから生成したネイティブ実行ファイルの速度"),
        f"[{t('日本語','English')}]({twin})",
        t(f"**{measured}/82 fixtures produced BLEX bytecode and standalone Windows x64 PE files.** Both original and modified sources produced the expected output in the BLEX reference VM and in separate PE processes. {matched} rows also have previously measured original-language times. RPG, PL/I, Apex and SAS lacked an available original environment. Excel refused macro execution for VBA.",
          f"**82件中{measured}件で、元ソースからBLEXバイナリとWindows x64の単体実行ファイルを生成できました。** 元ソースと条件を変えたソースの両方で、BLEX参照VMと実際に起動したexeの出力がそれぞれ期待値に一致しました。前回の元言語の実測時間までそろうのは{matched}件です。RPG・PL/I・Apex・SASは元環境がなく、VBAはExcelでマクロを呼び出せなかったため、5件には元処理系の実測値がありません。"),
        t("The benchmark adds a bounded connection from the previously imported plans. It emits a verified BLEX3 mouth with a typed procedure. The procedure is read back from its bytes, its opcodes are lowered through Wasm into a verified BLX4 unit, and Bled’s existing x64 compiler and PE image builder generate the executable. The benchmark replaces the mouth’s fixed request/response envelope with batch input/output. The EXE reads runtime input from stdin and runs without Python, Wasmtime or an installed Bled. Wasmtime is used only to assemble text at build time. This path is provided by the benchmark scripts. The product’s contract/flow CLI and sealed HTTP runtime have different entry points.",
          "今回追加した測定用の変換処理は、前回取り込んだBledの命令から、型と入出力を限定した手続き入りのBLEX3バイナリを生成・検査します。そのバイト列から読み直した手続きをWasm経由でBLX4に変換・検査し、Bled既存のx64コンパイラとPE生成器でexeにします。BLEX側の固定リクエスト／応答部分は測定用の一括入出力に置き換えます。exeは標準入力から値を読み、Python・Wasmtime・Bledのインストールなしで動きます。Wasmtimeはビルド時のテキスト組み立てにだけ使用します。製品の契約・フロー用CLIや署名付きHTTPサーバーとは別の呼び出し経路です。"),
        t("XPath, XQuery and XSLT stopped at the executable-plan stage. All three require parsing raw XML, selecting elements and decoding their text. The current native bridge has no lowering for those operations. Their earlier source and plan measurements remain in the table.",
          "XPath・XQuery・XSLTの3件はBledの命令への取り込みまでです。元のXMLから要素を選び、実体参照を含むテキストを読み取る処理を、この変換経路ではBLEXにできませんでした。3件とも前回測った元言語とBledの時間を表に残しました。"),
        t("## Same-host threshold comparisons","## 同じマシンで測ったしきい値判定"),
        t(f"{compare} original implementations were also available on the workstation. All three columns use the same 4,096 integers, the same positional checksum (143,749), and the median of five timed samples after five warm-ups. Times are microseconds per batch. A ratio below 1 means the native executable took less time than the original implementation.",
          f"手元で元の処理系も動かせた{compare}件を再計測しました。同じ4,096個の整数を7以上か判定し、合計143,749になることを確認しました。5回のウォームアップ後、5回の中央値を表示します。単位は1組あたりのマイクロ秒です。右端が1未満なら、今回のexeが元の処理系より短い時間で終了しました。"),
    ]
    header=t("|Source|Original µs|Bled plan µs|BLEX native µs|Native / original|Local toolchain|",
             "|元言語|元 µs|Bledの命令 µs|BLEXネイティブ µs|ネイティブ÷元|今回の処理系|")
    local=[header,"|---|---:|---:|---:|---:|---|"]
    by_id={r["id"]:r for r in rows}
    for f in cases():
        c=host["original_controls"].get(f["id"],{})
        if "native_ns" in c:
            r=by_id[f["id"]]
            local.append(f"|{f['language']}|{elapsed(c['native_ns'])}|{elapsed(r['plan_here_ns'])}|"
                         f"{elapsed(r['native_ns'])}|{median(r['native_ns'])/median(c['native_ns']):.3g}×|{c['engine']}|")
    lines.append("\n".join(local))
    lines.append(t("![Three execution paths on the same host, microseconds per batch](blex-native-speed.png)",
                   "![同じマシンでの3経路。点は中央値、線は5回の範囲、横軸はマイクロ秒の対数目盛](blex-native-speed.png)"))
    unavailable = [k for k,c in host["original_controls"].items() if "unavailable" in c]
    if unavailable == ["fsharp"]:
        lines.append(t("The workstation had a .NET runtime but lacked the SDK needed to repeat the F# original. Its earlier original time is included below.",
                       "手元ではF#の再実行に必要な.NET SDKを利用できませんでした。F#の元処理系での前回値は下の表に掲載しています。"))
    lines+= [
        t("## All 82 prepared workloads","## 全82件の実行時間"),
        t("All times below are µs per input batch. The two historical columns reproduce the previous medians, with their original host and toolchain. The last two run on the current workstation. Cross-host columns are contextual comparisons. Threshold rows use 4,096 inputs. Resident rows use the published boundary vectors with input packed before timing. Launch rows include process creation, with the same input grouping as the earlier command comparison. New native-only rows with unavailable originals use the boundary vectors. Lua’s old pair and current CPython control use CPU time. The current CPython control batches 128 runs per sample to resolve the Windows CPU clock. The PE clock measures elapsed time.",
          "単位はすべて入力1組あたりのµsです。「前回」の2列は前回のマシンと処理系での中央値、「今回」の2列は今回の手元のマシンでの値です。異なるマシンの列は参考比較です。4,096件判定の行は同じ4,096個を使用。常駐の行は前回の境界入力を実行前に整形して渡し、起動込みの行は前回と同じ入力のまとまりごとにプロセスを起動します。元処理系のない5件には境界入力を使用しました。Luaの前回値と今回のCPythonはCPU時間です。今回はWindowsのCPU時計で区別できるよう、128回まとめて測って1回に換算しました。PEは経過時間です。"),
    ]
    table=[t("|Language / notation|Fixture task|Mode|Previous original µs|Previous plan µs|Current plan µs|Native EXE µs|",
             "|言語・記法|今回の課題|測定方式|元・前回 µs|Bledの命令・前回 µs|Bledの命令・今回 µs|ネイティブexe・今回 µs|"),
           "|---|---|---|---:|---:|---:|---:|"]
    setup=[t("|Language / notation|Previous original ms|Previous plan ms|Source → EXE → output ms|BLEX bytes|PE bytes|",
             "|言語・記法|元・前回 ms|Bledの命令・前回 ms|ソース→exe生成→出力・今回 ms|BLEX バイト|exe バイト|"),"|---|---:|---:|---:|---:|---:|"]
    for f,o,r in zip(cases(),prior,rows,strict=True):
        done=r["status"]=="EXECUTED"
        mode=METHOD[r["workload"]][int(ja)] if done else t("No native lowering","ネイティブ変換未対応")
        table.append("|"+"|".join([f["language"],PURPOSE[r["kind"]][int(ja)],mode,elapsed(o.get("native_ns")),
                                   elapsed(o.get("bled_ns")),elapsed(r.get("plan_here_ns")),elapsed(r.get("native_ns"))])+"|")
        sizes = ([f"{host['object_bytes'][r['variants'][0][part]]:,}" for part in ("blex","exe")]
                 if done else ["—","—"])
        setup.append("|"+"|".join([f["language"],elapsed(o.get("source_native_ns"),1e6),
                                   elapsed(o.get("source_bled_ns"),1e6),elapsed(r.get("native_source_ns"),1e6),*sizes])+"|")
    lines.append("\n".join(table))
    lines.append(t(f"The matrix counts source fixtures. Their {2*measured} source variants produced {unique_exes} distinct PE images because some languages lower to identical operations. Both hosts produced the same artifact hashes.",
                   f"表の単位は元言語の例です。合格した{2*measured}通りのソース（元と変更後）から、異なるexeが{unique_exes}個できました。異なる言語でも同じ命令になるとexeは共通です。両方のマシンで各成果物のハッシュが一致しました。"))
    lines+= [t("## Including conversion and executable creation","## 変換・実行ファイルの生成を含む時間"),
             t("Milliseconds per original boundary batch. For each sample the native path reimports the source, emits BLEX, builds a fresh standalone PE, starts it and reads the result. The Python measurement process, loaded packages and shared port definitions are warm. The source path does not reuse an existing compiled executable.",
               "単位は元の境界入力1組あたりのmsです。今回の列は毎回ソースを再度取り込み、BLEXと新しいexeを組み立て、起動して結果を読むまでを測ります。計測用Pythonプロセス・パッケージ・共通入出力定義は読み込み済みです。"),
             "\n".join(setup),
             t("## Scope and reproduction","## 対応範囲と再現方法"),
             t("These are the named examples. Shader and circuit results are x64 CPU calculations of the observable pixels, buffers or waveforms. Assembly fixtures compute the named register result on x64, including the Arm and RISC-V fixtures. Decimal operations parse the input text in native code. The fixed-width ABI bounds buffers, relations and waveforms at eight entries and key text at 16 UTF-8 bytes. The SQL fixture accepts the published nullable amount / one-character ID schema. The RDF fixture preserves distinct triples and solution multiplicity for its bounded IRIs. The AWK fixture reads raw ASCII records with one letter and one signed integer. General XML input is outside the bridge.",
               "対象は各行の例です。シェーダーや回路では、観測対象の画素・バッファ・波形をx64 CPU上で計算しています。ArmやRISC-Vのアセンブリの例も、指定レジスタの結果をx64上で求めます。固定小数点の例は入力の文字列をネイティブコードで読み取ります。固定幅の入出力形式はバッファ・行・波形が最大8件、キー文字列がUTF-8で16バイトまでです。SQLの例は1文字のIDとNULLを許す金額、RDFの例は対象IRIでの三つ組の一意性と結果の重複、AWKの例は英字1文字と符号付き整数を含む生のASCII行を対象とします。"),
             t("The PE warms up five times and reports five samples. For resident timing it repeats each batch until the shortest of the five spans reaches 12 ms, using the standalone Windows clock. The number of repeats and the unnormalized elapsed spans are preserved in the JSON. Reading stdin and writing the timing report are outside those intervals. All recorded sample processes used the resource-capped harness. One manual check of the shell example ran outside that harness and supplied no samples. The command mode measures the process from the caller. Prior source implementations can include database calls, emulators, SIMD or GPU transfer. The workload and execution boundary matter for interpreting each number.",
               "exe内で測る場合は最初の5回を捨て、続く5回の最短が12 ms以上になるまで1試行中の反復数を増やして、1組に換算しています。時計はWindowsの実時間です。反復数と換算前の時間はJSONに保存しました。標準入力の読み取りと計測結果の書き出しは計測区間の外です。公開値の採取にはメモリ・時間制限付きの計測器を使いました。末尾のシェル例の動作確認1回はその制限外で実行し、計測値から除外しました。起動込みの行は呼び出し元で計時しています。元処理系側には、行によってDB通信・エミュレーション・SIMD・GPU転送が含まれます。"),
             t("Workstation","手元のマシン")+" · "+platform_text+"\n\n"+t("Hosted repeat","CIの再実行")+" · "
             +f"{ci['host']} / {ci['cpu']} / CPython {ci['python']}",
             t("[Raw timings, executable hashes and observations](../repro/blex-native-results.json) · ",
               "[生の計測値・バイナリのハッシュ・出力](../repro/blex-native-results.json)・")
             + f"[{t('Previous measurements','前回の測定表')}]({previous_doc}) · [Windows CI]({url}) · [Git {doc['commit'][:7]}](https://github.com/kakizawa-k/bled/commit/{doc['commit']})",
             t("On x64 Windows with Python 3.12, run the commands below from the repository root. The output directory includes original and changed source hashes, PE files, BLEX files, verified BLX4 units and binary stdin samples. The CI artifact contains the same file layout. A copied C executable was also run in an empty directory with only System32 on PATH. The fault checks exercise 128 source variants on additional inputs, reject damaged BLEX bytes and detect a native executable with a changed comparison. Two runs with public inputs are recorded. A third-party replication with independent inputs remains open.",
               "Windows x64・Python 3.12でリポジトリのルートから次を実行します。出力先には元・変更後のソースハッシュ、exe、BLEX、検査済みBLX4、入力ファイルと結果がそろいます。CIの成果物も同じ構成です。Cのexeは、空のディレクトリに単独でコピーし、PATHにSystem32だけを指定しても実行できました。追加試験では128通りのソースで別入力の出力を確認し、破損BLEXの拒否と、比較命令を書き換えたexeの誤答を検出しました。ここに記録したのは公開入力での2環境の再実行です。第三者による独自入力での追試は未実施です。"),
             '```powershell\npython -m pip install ".[ingest]" wasmtime==36.0.0\npython -X utf8 -B repro/blex_speed.py --output native-evidence\npython -X utf8 -B repro/blex_speed_controls.py --out native-evidence/controls.json\npython -X utf8 -B repro/blex_speed_faults.py native-evidence\npython -X utf8 -B repro/blex_speed_report.py --check\n```',
             t("Run the C fixture directly from an extracted artifact in PowerShell. It prints six 32-bit words in hexadecimal for the six original boundary inputs.",
               "展開した成果物のフォルダーで、Cの例をPowerShellから単体で実行する手順です。元の6個の境界入力に対する答えが、32ビット整数6個分の16進数で表示されます。"),
             '```powershell\n$r = (Get-Content -Raw results.json | ConvertFrom-Json).cases | Where-Object id -eq c\n$v = $r.variants[0]\ncmd.exe /d /c "objects\\$($v.exe) < objects\\$($v.stdin)"\n```']
    return "\n\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture",nargs=2,type=Path,metavar=("WORKSTATION","CI"))
    p.add_argument("--run")
    p.add_argument("--commit")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    if bool(a.capture)==a.check or (a.capture and not (a.run and a.commit)):
        p.error("use --capture WORKSTATION CI --run ID --commit SHA or --check")
    doc=({"run":a.run,"commit":a.commit,"runs":{k:capture(d) for k,d in zip(("workstation","ci"),a.capture,strict=True)}}
         if a.capture else read(RESULTS))
    validate(doc)
    if a.capture:
        RESULTS.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for ja,name in ((False,"blex-native-speed.md"),(True,"blex-native-speed.ja.md")):
        path=ROOT/"docs"/name
        body=render(doc,ja)
        if a.check:
            if body!=path.read_text(encoding="utf-8"):
                raise ValueError("stale report: "+name)
        else:
            path.write_text(body,encoding="utf-8")


if __name__=="__main__":
    main()
