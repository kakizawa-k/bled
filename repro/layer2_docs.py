"""Bilingual columns and observation vectors for the existing 82-row matrix."""
from collections import Counter
import json
from pathlib import Path

import layer2_host

RECORD = Path(__file__).with_name("layer2-results.json")
STATUS = {"PASS": "一致", "UNSUPPORTED": "Bled未対応", "ENV": "環境不足",
          "LOCAL_PASS": "手元で一致", "REFUSED": "呼び出し不可", "NO_REFERENCE": "参照経路未整備",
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
    native = json.loads(RECORD.with_name("layer2-vendor-host.json").read_text(encoding="utf-8"))
    fixtures = json.loads(RECORD.with_name("layer1_cases.json").read_text(encoding="utf-8"))
    layer2_host.check(native, record, fixtures)
    local = {r["id"]: r for r in native["cases"]}
    for i, ci in enumerate(record["cases"]):
        host = local.get(ci["id"])
        if host and ci["status"] != "PASS":
            status = "LOCAL_PASS" if host["status"] == "PASS" else host["status"]
            record["cases"][i] = dict(host, status=status, hosted=ci["status"])
    return record


def section(record, ja):
    counts = Counter(r["status"] for r in record["cases"])
    lines = ["## " + ("レイヤー2の実行比較" if ja else "Level 2 execution comparisons")]
    matched = counts["PASS"] + counts["LOCAL_PASS"]
    lines.append((f"**全82件中{matched}件で一致**。CIで再実行した例 {counts['PASS']} 件、"
                  f"手元の処理系で一致した追加例 {counts['LOCAL_PASS']} 件、実行結果を比較できなかった例 {82-matched} 件。"
                  if ja else f"**{matched} of 82 matched.** Hosted CI repeated {counts['PASS']} matches. "
                  f"A Windows workstation supplied {counts['LOCAL_PASS']} additional matches. "
                  f"{82-matched} profiles have no independent output comparison."))
    followup = Counter(r["status"] for r in record["cases"] if r["id"] in layer2_host.IDS | {"ladder"})
    open_count = 8 - followup["PASS"] - followup["LOCAL_PASS"]
    lines.append((f"今回の8件はCIで一致 {followup['PASS']} 件、手元で一致 {followup['LOCAL_PASS']} 件、引き継ぎ {open_count} 件です。"
                  if ja else f"Of the eight follow-ups, {followup['PASS']} matched in hosted CI, "
                  f"{followup['LOCAL_PASS']} matched on the workstation, and {open_count} remain for handoff."))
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
        "各行から入力・期待値の組へ移れます。CIで使った全入力、Bled命令の引数、取得できた出力は[CI測定記録](../repro/layer2-results.json)にあります。"
        if ja else
        "Each entry links to its inputs and expected vectors. "
        "The [hosted CI record](../repro/layer2-results.json) contains its inputs, Bled operation arguments and available outputs.")
    lines.append(
        "Bled側では `bled.source/1` の構造を実行可能な命令に変換します。各行のリンク名が命令の種類です。"
        "境界の仕様は公開した入力の範囲です。たとえば回路は0と1、COBOLは符号なし金額の四捨五入、OpenCLはCPU上の1次元カーネルを観測します。"
        "Pythonでは元の関数のローカル変数を返す観測用の行を加えます。個々の比較は元アプリ全体を実行する試験ではありません。"
        if ja else
        "Bled lowers the imported `bled.source/1` structure to the operation linked in each row. "
        "The input vectors bound the claim. Examples include binary circuit signals, unsigned COBOL rounded assignment, "
        "and a one-dimensional OpenCL kernel on a CPU. The Python reference returns a local variable through an appended observation line. "
        "Application integration is outside this measurement.")
    lines.append(
        "CUDAはNVIDIAのNVRTCでソースをコンパイルしてRTX 4090でバッファを読み戻しました。"
        "DAXはExcelのMicrosoftデータモデルに実際の注文表を作り、金額で絞り込んでメジャーの結果を取得しました。"
        "標準CIにはこのGPUとExcelがありません。CIでは[手元の測定記録](../repro/layer2-vendor-host.json)のソースのハッシュ、"
        "入力、両方の出力、変更を入れ替えた場合の不一致を検査します。"
        if ja else
        "NVIDIA NVRTC compiled the CUDA fixture and an RTX 4090 produced the output buffers. "
        "Microsoft’s Excel Data Model evaluated the DAX measure over an order table filtered by amount. "
        "Hosted CI lacks that GPU and Excel. It checks the [workstation record](../repro/layer2-vendor-host.json) "
        "against the source hashes, input vectors, both outputs and the crossed-variant check.")
    lines.append(
        "同じ手元試験には、WindowsのExcel、対応するNVIDIAドライバーとGPUを使います。Excel VBAではブック内に元の関数を保存して"
        "読み直し、既存のOfficeマクロ設定で実行を試みます。Salesforceの実行先は認証済みの検証組織を `BLED_APEX_ORG` に指定します。"
        if ja else
        "To repeat the workstation measurements, use Windows with Excel, a compatible NVIDIA driver and GPU. "
        "The VBA probe packages and rereads the function, then attempts execution under the existing Office macro policy. "
        "For Salesforce, set `BLED_APEX_ORG` to an authorized sandbox alias.")
    lines.append("```sh\npython -m pip install '.[ingest]' cupy-cuda12x==13.6.0 nvidia-cuda-nvrtc-cu12==12.9.86 pyopenvba==3.5.1\n"
                 "python repro/layer2.py --vendor-host --out host.json\n```")
    lines.append(
        "RPGとPL/Iの引き継ぎ用には、それぞれの元の宣言を含む2本のソースを生成できます。広い桁数の入力を実際に代入し、"
        "保持できた値を元の値と比較するプログラムです。IBM iのCRTBNDRPG、またはz/OSのEnterprise PL/Iでのコンパイルと実行が残っています。"
        if ja else
        "Generate the two RPG or PL/I source files for a reviewer with the vendor compiler. Each wraps the fixture declaration, "
        "assigns a wide decimal and tests the stored value against the input. Native compilation and execution on IBM i "
        "with CRTBNDRPG or z/OS with Enterprise PL/I remain outstanding.")
    lines.append("```sh\npython repro/layer2_vendor.py rpg probes/rpg\npython repro/layer2_vendor.py pli probes/pli\n"
                 "python repro/layer2_vendor.py apex probes/apex\n```")
    lines.append(("再現には[CIの参照ツール設定](../.github/workflows/ci.yml)を使います。" if ja else
                  "Use the [CI reference tool setup](../.github/workflows/ci.yml) for the platform-specific suites."))
    lines.append("```sh\npython repro/layer2.py --case sql --out sql-result.json\n"
                 "python repro/layer2.py --suite original --check repro/layer2-results.json --out current.json\n```")
    lines.append(
        "CI 1回分の6つのファイルからCI記録を更新し、保存済みの手元記録と合わせて表を生成します。個別に再測定する場合は表の右端のIDを `--case` に渡します。"
        if ja else
        "The commands below combine the six files from one CI run and rebuild both tables alongside the saved workstation record. "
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
    if status == "LOCAL_PASS":
        return (("手元で一致" if ja else "PASS on workstation") + f" · [`{kind}`](#{kind}) · {version} · "
                + ("標準CIは環境不足" if ja else "hosted CI lacks this runtime"))
    if "hosted" in row:
        notes = {
            "rpg": ("No IBM i host with ILE RPG; paired assignment probes prepared",
                    "ILE RPGを使えるIBM iがなく、代入試験の2本のソースまで用意"),
            "pli": ("No z/OS host with Enterprise PL/I; paired assignment probes prepared",
                    "Enterprise PL/Iを使えるz/OSがなく、代入試験の2本のソースまで用意"),
            "sas": ("No Base SAS batch executable or configured SAS environment",
                    "Base SASのバッチ処理系と利用できるSAS環境がなく、元のDATAステップは未実行"),
            "apex": ("Salesforce CLI 2.159.7 found no authorized org; both attempts returned NoDefaultEnvError",
                     "Salesforce CLI 2.159.7の認証済み組織は0件。元・変更後とも実行先未設定"),
            "vba": ("Excel opened both workbooks but could not invoke the macros under the current settings",
                    "Excelは2冊とも開けたが、既存の設定ではどちらのマクロも呼び出せず"),
        }
        detail = notes[key][ja]
        engine = f" · {row['version']}" if "version" in row else ""
        return f"{label} · [`{kind}`](#{kind}){engine} · {detail}"
    if key == "verilogams":
        version = version.replace("OpenVAF-reloaded unknown", "OpenVAF-Reloaded v24.0.2mob (CI release)")
    name = REFERENCE.get(key, "")
    reference = version if name.casefold() in version.casefold() else f"{name} {version}"
    reference = reference.strip().replace("|", "\\|")
    op = f"[`{kind}`](#{kind})" if kind else "—"
    detail = row.get("reason", "") if "version" in row else ""
    return f"{label} · {op} · {reference}" + (f" · {detail}" if detail else "")
