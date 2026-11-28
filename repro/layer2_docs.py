"""Bilingual columns and observation vectors for the existing 82-row matrix."""
from collections import Counter
import json
from pathlib import Path

from layer2_extended import IDS as ADDITIONAL_PROFILES

RECORD = Path(__file__).with_name("layer2-results.json")
STATUS = {"PASS": "一致", "UNSUPPORTED": "Bled未対応", "ENV": "環境不足",
          "REPAIRED": "修正例で一致", "NO_REFERENCE": "参照経路未整備",
          "MISMATCH": "不一致", "ERROR": "実行エラー"}
PURPOSE = {
    "subtract": ("Integer returned or assigned by the procedural query", "手続き型クエリが返した整数または代入した値"),
    "variable": ("CMake variable lookup by name (string or absent)", "CMakeの変数名で取得した文字列または未定義"),
    "attribute": ("Numeric attribute lookup by name, including an absent name", "属性名から取得した数値と未定義名"),
    "bounded-predicate": ("Satisfiability at signed 5-bit integer inputs", "符号付き5ビット整数を与えたときに述語が成立するか"),
    "fee": ("Fee after evaluating the two branches at the threshold", "境界額で条件分岐した後の料金"),
    "graph-nodes": ("IDs of matched Order nodes, sorted", "一致したOrderノードのIDを整列"),
    "filter-rows": ("Rows retained by the DATA step", "DATAステップの条件に該当する行"),
    "current": ("Device current for the applied DC terminal voltages", "端子に直流電圧を印加したときの素子電流"),
    "derivative": ("Initial derivative at each supplied state", "指定した初期状態における時間微分"),
    "block-store": ("Entire output buffer after one race-free CUDA block", "CUDAの1ブロックを起動した後のバッファ全体"),
    "grid-store": ("Entire shared buffer after a Metal dispatch", "Metalのカーネル実行後の共有バッファ全体"),
    "pixel": ("RGBA32F pixels from the compiled HLSL fragment shader", "コンパイルしたHLSLが実際に描画した浮動小数点RGBA画素"),
    "position": ("Four-component gl_Position captured for each submitted vertex", "投入した頂点ごとのgl_Positionを4成分で取得"),
    "invocations": ("Original WGSL dispatch and invocation count from an atomic counter probe", "元のWGSLを起動し、観測用のカウンターを加えた版で呼び出し数を測定"),
    "quantum": ("Unchanged q[0] measurement and outcome of an appended index probe", "元のq[0]測定結果と、指定番号の量子ビットを追加で測定した結果"),
    "decimal-fit": ("Exact signed-decimal representability at the declared precision and scale", "宣言された総桁数・小数桁数で正負の値を丸めず表現できるか"),
    "rung": ("Named coil outputs across successive contact-input scans", "接点の入力を順に切り替えたときのコイル出力"),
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
    "gdscript": "Godot", "clojure": "Clojure", "pascal": "Free Pascal", "fsharp": ".NET SDK", "powershell": "PowerShell", "javascript": "Node.js", "typescript": "Node.js", "java": "JDK",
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
    extra = Counter(r["status"] for r in record["cases"] if r["id"] in ADDITIONAL_PROFILES)
    extra_labels = [f"{STATUS[s] if ja else s} {extra[s]}" for s in STATUS if extra[s]]
    lines.append(("前回未検証だった39件の内訳は " if ja else "Of the 39 previously unverified profiles, ")
                 + " · ".join(extra_labels) + (" でした。" if ja else "."))
    lines.append(
        "一致は表に示した処理系と入力についての結果です。Object PascalはFree PascalのDelphiモード、MATLABはGNU Octave、"
        "Wolfram LanguageはMathics3、ABAPはabaplintの変換器と実行環境を使いました。これらのベンダー純正処理系での再試験は未実施です。"
        "HLSLはglslangでSPIR-Vにコンパイルし、SPIRV-CrossとMesaを通して実際の画素を読みました。MetalはmacOSのデバイスを使用します。"
        if ja else
        "Matches apply to the named implementation and inputs. The compatibility runs use Free Pascal in Delphi mode, "
        "GNU Octave for MATLAB, Mathics3 for Wolfram Language and abaplint for ABAP. Vendor implementations remain unverified for those rows. "
        "HLSL is compiled with glslang and rendered via SPIRV-Cross and Mesa. The Metal job uses a macOS device.")
    lines.append(
        "「参照経路未整備」はBledの演算と期待値まで実行でき、独立した元の処理系との比較を実施できていない行です。"
        "ラダー図の公開例は、レール出力に必須の端子名を加えて修正しました。元・変更後の両方を通常の比較手順で実行します。"
        if ja else
        "NO_REFERENCE means the Bled operation ran against the expected values but has no independent reference integration. "
        "The published ladder fixture now names its required rail output pin. Both source variants run through the regular comparison.")
    lines.append(
        "Linux・macOS・Windowsの専用ジョブで元のソースを各言語の処理系に渡し、Bledでは取り込んだ構造から作った命令を実行しました。"
        "同じ入力で両方の結果が期待値と一致し、元と変更後を入れ替えると食い違うことを確認します。未対応はBledに実行命令がない例、環境不足は必要なツールを利用できなかった例です。"
        if ja else
        "On the Linux, macOS and Windows CI jobs the reference tool runs the original source and Bled executes an operation derived from its imported unit. "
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
                  "Use the [CI reference tool setup](../.github/workflows/ci.yml) for the platform-specific suites."))
    lines.append("```sh\npython repro/layer2.py --case sql --out sql-result.json\n"
                 "python repro/layer2.py --suite original --check repro/layer2-results.json --out current.json\n```")
    lines.append(
        "CI 1回分の6つの測定ファイルから表を更新する手順です。個別に再測定する場合は表の右端のIDを `--case` に渡します。"
        if ja else
        "To rebuild both tables from the six measurement files for one CI run, use the commands below. "
        "For a single comparison, pass the ID in the last column to `--case`.")
    lines.append("```sh\ngh run download RUN_ID --repo kakizawa-k/bled --dir measurements\n"
                 "python repro/layer2.py --combine measurements --out repro/layer2-results.json\n"
                 "python repro/layer1.py --write-docs\n```")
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
    if status == "REPAIRED":
        return ("修正例で一致 · 元の2例は必須の端子名がなく拒否" if ja else
                "REPAIRED · both originals rejected for a missing rail output pin name") + f" · [`rung`](#rung) · {version}"
    if status in ("ENV","NO_REFERENCE") and ja:
        reasons = {
            "rpg": "IBM iのILE RPGで金額欄の代入と桁あふれを観測する接続が未整備",
            "pli": "Enterprise PL/Iで固定小数点代入の結果を読む経路が未整備",
            "dax": "Amountメジャーを評価できるDAX表形式モデルと接続が未整備",
            "apex": "実行に使える認証済みSalesforce検証組織と接続が未整備",
            "sas": "CIにSASバッチ処理系がないためデータセット生成を実行できず",
            "cuda": "CIにnvccとNVIDIA実行デバイスの組み合わせなし",
            "vba": "Windows CIにExcelがなく、元のVBA関数を実行できず",
        }
        version = reasons.get(key,version)
    if key == "vba" and not ja and version == "NO_EXCEL":
        version = "Excel is absent on the Windows reference runner"
    if key == "verilogams":
        version = version.replace("OpenVAF-reloaded unknown", "OpenVAF-Reloaded v24.0.2mob (CI release)")
    name = REFERENCE.get(key, "")
    reference = version if name.casefold() in version.casefold() else f"{name} {version}"
    reference = reference.strip().replace("|", "\\|")
    op = f"[`{kind}`](#{kind})" if kind else "—"
    detail = row.get("reason", "") if "version" in row else ""
    return f"{label} · {op} · {reference}" + (f" · {detail}" if detail else "")
