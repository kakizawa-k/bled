"""Bilingual columns and observation vectors for the existing 82-row matrix."""
from collections import Counter
import json
from pathlib import Path

RECORD = Path(__file__).with_name("layer2-results.json")
STATUS = {"PASS": "一致", "UNSUPPORTED": "Bled未対応", "ENV": "環境不足",
          "MISMATCH": "不一致", "ERROR": "実行エラー"}
PURPOSE = {
    "subtract": ("Integer returned by the PL/pgSQL function body", "PL/pgSQL関数が返した整数"),
    "counter": ("Section counter observed after the supplied signed increment", "指定分を加減した後の節カウンターの値"),
    "move": ("Final X, Y and feed in absolute/relative millimetre mode", "絶対座標・相対座標での移動後のX・Y・送り速度"),
    "bindings": ("Matching RDF subjects, sorted with solution multiplicity", "条件に合うRDF主語を解の重複も含めて整列"),
    "store": ("Entire buffer after a 1-D CPU OpenCL launch with an offset", "CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ"),
    "cell": ("DOM query by row and cell index, yielding span and text or null", "行・セル番号でDOMを引き、結合列数と文字列またはnullを取得"),
    "margin": ("Computed left margin in CSS pixels, including class and inline overrides", "クラス一致とインライン指定を含む左余白の計算値（CSSピクセル）"),
    "predicate": ("Boolean result for each integer", "各整数に対する真偽値"),
    "echo-if": ("Lines written to stdout for each integer", "各整数で標準出力に出る行"),
    "awk": ("Projected fields in record order", "条件を満たす行から取り出したフィールド"),
    "select": ("Projected row IDs, sorted with duplicates retained", "抽出した行IDを重複も含めて整列"),
    "rounded": ("Unsigned COMPUTE ROUNDED result or SIZE ERROR", "符号なし金額の四捨五入結果または桁あふれ"),
    "edge": ("Output q after each settled binary clock/data sample", "クロック・信号の各変化が落ち着いた時点の出力q"),
    "nodes": ("Selected element string values in document order", "選択した要素の文字列値を文書順で取得"),
    "first-text": ("Text emitted by the root template", "ルートテンプレートが出力する文字列"),
    "add32": ("Destination register after one assembled instruction, including wraparound", "組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ"),
    "outdated": ("Does GNU make consider the target out of date?", "GNU makeが時刻から再ビルドを要すると判断するか"),
}
REFERENCE = {
    "clojure": "Clojure", "powershell": "PowerShell", "javascript": "Node.js", "typescript": "Node.js", "java": "JDK",
    "c": "GCC", "cpp": "G++", "fortran": "GNU Fortran", "r": "GNU R",
    "ocaml": "OCaml", "verilog": "Icarus/vvp", "systemverilog": "Icarus/vvp",
}
# What is still missing for rows whose structural unit cannot execute.
NEEDS = [
    ("go csharp ada swift kotlin objc pascal apex erlang elixir scala clojure haskell fsharp matlab wolfram gdscript tla alloy lean",
     "threshold result", "しきい値判定の真偽"),
    ("rpg pli", "fixed-point assignment, rounding and overflow", "固定小数点の代入・丸め・桁あふれ"),
    ("abap vba st", "guard or assigned result", "条件による制御または代入結果"),
    ("sas cypher sparql xquery", "selected records or bindings", "選択された行・変数・要素"),
    ("plsql tsql plpgsql dax powerquery", "returned or assigned amount", "計算して返す値または代入結果"),
    ("cuda opencl metal", "per-thread buffer writes", "スレッドごとのバッファ書き込み"),
    ("glsl hlsl wgsl", "shader outputs or workgroup size at dispatch", "シェーダー出力または起動時のグループサイズ"),
    ("verilogams", "current versus applied voltage", "印加した電圧に対する電流"),
    ("ladder", "coil state per scan", "各スキャンのコイル状態"),
    ("gcode", "axis position and feed after a move", "移動後の軸位置と送り速度"),
    ("modelica", "state over time", "時間経過に対する状態"),
    ("powershell", "assigned variable", "代入後の変数"),
    ("cmake hcl nix", "evaluated binding or attribute", "評価後の変数・属性の値"),
    ("html css latex", "table span, computed margin or counter", "表の列幅指定・計算後の余白・カウンター値"),
    ("openqasm", "register width and measurement outcome", "レジスタ幅と測定結果"),
]


def evidence(ids):
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    if [r["id"] for r in record["cases"]] != ids:
        raise ValueError("layer-two evidence must cover the same 82 IDs in order")
    return record


def section(record, ja):
    counts = Counter(r["status"] for r in record["cases"])
    lines = ["## " + ("レイヤー2の実行比較" if ja else "Level 2 execution comparisons")]
    labels = [f"{STATUS[s] if ja else s} {counts[s]}" for s in STATUS]
    lines.append(" · ".join(labels))
    lines.append(
        "Ubuntu 24.04のCIで元のソースを各言語の処理系に渡し、Bledでは取り込んだ構造から作った命令を実行しました。"
        "同じ入力で両方の結果が期待値と一致し、元と変更後を入れ替えると食い違うことを確認します。未対応はBledに実行命令がない例、環境不足は必要なツールを利用できなかった例です。"
        if ja else
        "On Ubuntu 24.04 CI the reference tool runs the original source and Bled executes an operation derived from its imported unit. "
        "Both versions must match the independent expected outputs. Exchanging the versions must produce a discrepancy. "
        "UNSUPPORTED means no executable Bled lowering. ENV means a required tool was unavailable.")
    lines.append(
        "各行から入力・期待値の組へ移れます。「一致」は両処理系でその出力を実測した判定です。全入力・各行のBled命令の引数・両処理系の実際の出力は[測定記録](../repro/layer2-results.json)にあります。"
        if ja else
        "Each entry links to its input and expected vectors. PASS records an observed match on both engines. "
        "The [measurement record](../repro/layer2-results.json) contains the inputs, Bled operation arguments and both actual vectors per row.")
    lines.append(
        "Bled側では `bled.source/1` の構造を実行可能な命令に変換します。各行のリンク名が命令の種類です。"
        "境界の仕様は公開した入力の範囲です。たとえば回路は0と1、COBOLは符号なし金額の四捨五入、OpenCLはCPU上の1次元カーネルを観測します。"
        "Pythonでは元の関数のローカル変数を返す観測用の行を加えます。個々の比較は元アプリ全体を実行する試験ではありません。"
        if ja else
        "Bled lowers the imported `bled.source/1` structure to the operation linked in each row. "
        "The input vectors bound the claim. Examples include binary circuit signals, unsigned COBOL rounded assignment, "
        "and a one-dimensional OpenCL kernel on a CPU. The Python reference returns a local variable through an appended observation line. "
        "Application integration is outside this measurement.")
    lines.append(("再現には[CIの参照ツール設定](../.github/workflows/ci.yml)を使います。" if ja else
                  "Use the [CI reference tool setup](../.github/workflows/ci.yml) for full reproduction."))
    lines.append("```sh\npython repro/layer2.py --case sql --out sql-result.json\n"
                 "python repro/layer2.py --check repro/layer2-results.json --out current.json\n```")
    lines.append(
        "個別に実行するには、`python repro/layer1.py --case sql --out evidence` で元のSQLを取り出し、"
        '`orders.json` に `{"orders":[{"id":"A","amount":7}]}` を保存して、次のコマンドを実行します。出力は `["A"]` です。'
        if ja else
        "For a CLI example, extract the original SQL using `python repro/layer1.py --case sql --out evidence`, "
        'save `{"orders":[{"id":"A","amount":7}]}` as `orders.json`, and run the command below. The result is `["A"]`.')
    lines.append("```sh\npython -m bled ingest observe sql evidence/sql/original.src orders.json\n```")
    return lines


def appendix(record, ja):
    lines = ["## " + ("観測ごとの入力と期待値" if ja else "Inputs and expected values by observation")]
    for kind, item in record["observations"].items():
        compact = lambda value: json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        lines.append("### " + kind)
        lines.append(PURPOSE[kind][ja])
        lines.append(("入力 " if ja else "Inputs ") + "`" + compact(item["inputs"]) + "`")
        lines.append(("期待値（元 → 変更後） " if ja else "Expected (original → changed) ") +
                     "`" + compact(item["expected"][0]) + "` → `" + compact(item["expected"][1]) + "`")
    return lines


def cell(row, ja):
    key, status = row["id"], row["status"]
    if status == "UNSUPPORTED":
        reason = next((r[1 + int(ja)] for r in NEEDS if key in r[0].split()), None)
        if reason is None:
            raise ValueError("missing coverage note: " + key)
        return ("Bled未対応 · " if ja else "UNSUPPORTED · ") + reason + ("（参照実行なし）" if ja else " (reference unrun)")
    kind = row.get("kind")
    label = STATUS[status] if ja else status
    version = row.get("version", row.get("reason", "—"))
    name = REFERENCE.get(key, "")
    reference = version if name.casefold() in version.casefold() else f"{name} {version}"
    reference = reference.strip().replace("|", "\\|")
    op = f"[`{kind}`](#{kind})" if kind else "—"
    detail = row.get("reason", "") if "version" in row else ""
    return f"{label} · {op} · {reference}" + (f" · {detail}" if detail else "")
