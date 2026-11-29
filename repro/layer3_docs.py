"""Render both language editions from one ordered-pair measurement."""
from collections import Counter

from layer1_docs import GROUPS
from layer2_docs import PURPOSE
from layer3_domains import ADDITIONS
from layer3_patterns import FAMILIES


def check_matrix_tables(document, rows, cells, ja):
    """Read the published cells back independently, including every status and direction."""
    by_name = {r["language"]: r["id"] for r in rows}
    header = "入力 ↓ ／ 出力 →" if ja else "Input ↓ / Output →"
    marks = {"✓", "✓+", "✓²", "✓³", "✓⁴", "✓⁵", "✓⁶"}
    observed = {}
    lines = document.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith(f"| {header} |"):
            continue
        columns = [by_name[name.strip()] for name in line.strip("|").split("|")[1:]]
        for data in lines[i + 2:i + 2 + len(rows)]:
            label, *values = [value.strip() for value in data.strip("|").split("|")]
            for dest, value in zip(columns, values, strict=True):
                key = by_name[label], dest
                if key in observed:
                    raise ValueError(f"duplicate published cell {key}")
                observed[key] = "✓" if value in marks else value
    if observed != {(src, dest): value for src in cells for dest, value in cells[src].items()}:
        raise ValueError(f"published {'Japanese' if ja else 'English'} table differs from measured directions")


def render(rows, records, base_cells, historical, pattern_cells, cells, alternate_stats, pending_stats,
           primary_roundtrips, other_count, ja, *, net_receipts=(), net_matches=()):
    def tr(en, jp):
        return jp if ja else en

    def table(headers, body):
        def escape(value):
            return str(value).replace("|", "\\|").replace("\n", " ")
        lines.extend(["| " + " | ".join(map(escape, header)) + " |"
                      for header in (headers, ["---"] * len(headers), *body)])
        lines.append("")

    def group(i):
        return GROUPS[i-1][ja]

    lines = [tr("# Layer 3 across 82 input and 82 output formats", "# レイヤー3の82入力×82出力の検証"), "",
             tr("[日本語](layer3-matrix.ja.md)", "[English](layer3-matrix.md)"), ""]
    counts = Counter(code for targets in cells.values() for code in targets.values())
    simple = sum(code == "✓" for row in records if row["kind"] == "predicate"
                 for code in base_cells[row["id"]].values())
    gained = {(a, b) for a in cells for b in cells[a] if pattern_cells[a][b] == "✓" and historical[a][b] != "✓"}
    additional = {(a, b) for a in cells for b in cells[a] if cells[a][b] == "✓" and pattern_cells[a][b] != "✓"}
    predicate_targets = {target for kinds, targets in FAMILIES.values() if "predicate" in kinds for target in targets}
    simple += sum((r["id"], t) in gained for r in records if r["kind"] == "predicate" for t in predicate_targets)
    simple += sum(row["new"] for row in alternate_stats if row["kind"] == "predicate")
    diagonal = sum(cells[r["id"]][r["id"]] == "✓" for r in rows)
    lines += [tr(f"All 6,724 ordered pairs were attempted with two source variants each. {counts['✓']:,} directions matched, including {diagonal} same-format directions.",
                 f"6,724方向のすべてで、元の例とオペランドを1か所変えた例の両方を書き出す試験を行いました。{counts['✓']:,}方向で結果が一致し、そのうち{diagonal}方向は同一形式への書き戻しです。"), ""]
    lines += [tr(f"Counting each direction at its first matching example, the shared integer threshold accounts for {simple:,} matched directions. The remaining {counts['✓'] - simple:,} matched directions cover all other tested observations combined.",
                 f"各方向を最初に一致した例で数えると、{simple:,}方向は共通の整数しきい値判定です。それ以外の観測で一致したのは合計{counts['✓'] - simple:,}方向です。"), ""]
    lines += [tr(f"Across all examples, {other_count:,} directions matched on at least one behavior beyond the shared integer threshold, including directions that also matched on that threshold.",
                 f"すべての例を見ると、{other_count:,}方向で共通の整数しきい値判定以外の処理が少なくとも1つ一致しました。共通判定でも一致した方向を含みます。"), ""]
    across = [(a, b) for a in cells for b, status in cells[a].items() if a != b and status == "✓"]
    source_count, target_count = len({a for a, _ in across}), len({b for _, b in across})
    unresolved = sum(counts.values()) - counts["✓"]
    lines += [tr(f"Of the 6,642 cross-format directions, {len(across):,} matched. {source_count}/82 inputs have a measured route to a different format, and {target_count}/82 outputs have one from a different format. {unresolved:,} of all 6,724 directions still lack an execution match.",
                 f"異なる形式間の6,642方向のうち{len(across):,}方向で一致しました。他形式へ変換して一致した入力は{source_count}/82、他形式から変換して一致した出力は{target_count}/82です。全6,724方向のうち、実行一致を確認できていないのは{unresolved:,}方向です。"), ""]
    by_id = {row["id"]: row for row in rows}
    native_net = {r["id"]: r for r in net_receipts}
    available = {r["id"] for r in records if r["source_status"] == "PASS"}
    available.update(r["language"] for r in alternate_stats)
    available.update(native_net)
    both_scripts = sum(all(cells[key][dest] == "✓" for dest in ("python", "javascript")) for key in available)
    lines += [tr(f"Of the {len(available)} formats with native source observations, {both_scripts} have matched examples in both Python and JavaScript. The two targets may use different bounded operations.",
                 f"元の処理系で観測できた{len(available)}形式のうち、{both_scripts}形式でPython・JavaScriptの両方への一致例があります。生成先ごとに試した例が異なる場合があります。"), ""]
    native_pairs = len(available) ** 2
    native_matches = sum(cells[src][dest] == "✓" for src in available for dest in available)
    outside_native = sum(counts.values()) - native_pairs
    lines += [tr(f"Among the {len(available)} formats with native source observations, {native_matches:,}/{native_pairs:,} directions matched on at least one bounded example. The other {outside_native:,} ordered pairs involve a format still awaiting a native source observation. That figure counts the pairs by their formats. Each cell retains its measured status.",
                 f"元の処理系で実測できた{len(available)}形式の間では、{native_matches:,}/{native_pairs:,}方向で少なくとも1つの限定した例が一致しました。残りの{outside_native:,}方向は、元コードの実測を待つ形式が片側または両側にある組み合わせです。これは形式の組み合わせ数であり、個々の判定は各セルに示します。"), ""]
    missing_sources = [row["language"] for row in rows if row["id"] not in available]
    if missing_sources:
        lines += [tr(f"Independent source execution still awaits a suitable environment for {', '.join(missing_sources)}.",
                     f"{'・'.join(missing_sources)}は、元コードを独立した処理系で実行できる環境を引き続き待っています。"), ""]
    lines += [tr("## Decimal precision and row selection", "## 固定小数点の桁数とデータ行の抽出"), "",
              tr("The RPG and PL/I examples declare a decimal with two fractional digits. The Ruby and PHP outputs check whether an amount is exactly representable. With seven total digits, −99,999.99 fits and 100,000.00 exceeds the range. With eight digits, both fit. An input of 0.001 exceeds the scale in both variants.",
                 "RPGとPL/Iの例は小数部2桁の金額を宣言します。生成したRubyとPHPで、金額を正確に表せるか調べました。全体が7桁なら−99,999.99は収まり、100,000.00は桁あふれです。8桁なら両方とも収まります。0.001はどちらも小数部の桁数を超えます。"), "",
              tr("The SAS example selects complete rows by amount. The generated PowerShell selected A (7) and C (8) at a threshold of 7, and only C at 8. The controls also checked empty inputs, duplicates, extra columns and input order. For these five directions, the standalone targets and Bled agreed with the expected observations. The source runtimes are still needed to establish three-way agreement.",
                 "SASの例は金額を条件に行全体を抽出します。生成したPowerShellでは、しきい値が7ならA（金額7）とC（金額8）が残り、8ならCだけが残りました。空の入力、重複行、追加列、行の順序も検査しました。この5方向では、生成先の単体実行とBledが期待値に一致しました。三者一致の確認には元の処理系での実測が必要です。"), ""]
    lines += [tr("## Net amounts from RPG, PL/I and SAS", "## RPG・PL/I・SASの差引額の計算"), "",
              tr("The RPG and PL/I functions deduct a fixed fee from an integer amount. The SAS DATA step reads one observation containing a numeric amount and writes the net amount. At an input of 7 the two fees, 7 and 8, produce 0 and −1. The five inputs were −1, 0, 6, 7 and 8.",
                 "RPGとPL/Iの関数は整数の金額から定額手数料を引きます。SASのDATAステップは数値の金額を1行読み、差引額を出力します。金額7に対し、手数料7なら0、手数料8なら−1です。入力は−1、0、6、7、8の5件です。"), "",
              tr("For each source, both units ran in Bled and the exporter attempted all 82 targets. A target execution record must cover the exact generated bytes of both variants, the same inputs and the same expected values.",
                 "元の例ごとに手数料を変えた2つの版をBledで実行し、82形式すべてへの書き出しを試しました。両方の生成物が実測済みのコードとバイト単位で一致し、入力と期待値も同じ場合に、生成先を実行済みと数えました。"), ""]
    waiting = tr("Awaiting execution", "実測待ち")
    observed_net_targets = {r["language"]: set(r["observed_targets"]) | (set(r["unmeasured_targets"]) & native_net.keys())
                            for r in pending_stats}
    table([tr("Source", "入力"), tr("Native source runtime", "元コードの実行環境"),
           tr("Targets executed", "実行済みの生成先数")],
          [[by_id[src]["language"], native_net.get(src, {}).get("source_runtime", waiting), len(targets)]
           for src, targets in observed_net_targets.items()])
    common = set.intersection(*observed_net_targets.values())
    target_names = [r["language"] for r in rows if r["id"] in common]
    lines += [tr("All three inputs have target observations in " + ", ".join(target_names) + ".",
                 "3入力すべてで生成先の実測がそろった形式は、" + "、".join(target_names) + "です。"), "",
              tr("With the ingest extra installed, this command checks the records and runs the Python and SQLite outputs directly from all six source variants.",
                 "ingest追加パッケージを入れた環境で次のコマンドを実行すると、記録との照合に加え、3入力の各2版から生成したPythonとSQLiteをその場で実行します。"),
              "", "```sh", "python -X utf8 -B repro/layer3.py", "```", ""]
    lines += [tr("## Writing the deduction to RPG, PL/I and SAS", "## 差引額をRPG・PL/I・SASへ書き出す"), "",
              tr("For each source, the exporter wrote two programs, one deducting 7 and one deducting 8. Each output matched the bytes of its target fixture. Bled read those bytes back and checked the subtraction and its operand. With an input of 7 the results were 0 and −1. The destination runtime column reports separate native executions.",
                 "各入力から、手数料7と8を引く2つのプログラムを書き出しました。それぞれの生成物が出力先の参照例とバイト単位で一致することを確かめ、Bledに読み戻して減算命令と手数料の値を検査しました。入力7の結果は0と−1でした。生成先での独立実行の有無は表に示します。"), ""]
    target_contracts = {
        "rpg": tr("IBM i ILE RPG procedure with a signed INT(10) parameter and result",
                  "IBM i ILE RPG。引数と戻り値は符号付きのINT(10)"),
        "pli": tr("Enterprise PL/I procedure with a FIXED BINARY(31) parameter and result",
                  "Enterprise PL/I。引数と戻り値はFIXED BINARY(31)"),
        "sas": tr("DATA step reading one numeric amount from WORK.ORDERS and keeping NET in WORK.NET_ORDERS",
                  "WORK.ORDERSの数値AMOUNTを1行読み、WORK.NET_ORDERSにNET列だけを残すDATAステップ"),
    }
    result_rows = []
    for dest, contract in target_contracts.items():
        measured = {src for (src, target), status in primary_roundtrips.items() if target == dest and status == "T"}
        measured.update(r["language"] for r in alternate_stats
                        if r["kind"] == "subtract" and dest in r["unmeasured_targets"])
        pending = {r["language"] for r in pending_stats
                   if r["kind"] == "subtract" and dest in r["unmeasured_targets"]}
        measured.update(pending & native_net.keys())
        result_rows.append([by_id[dest]["language"], contract, native_net.get(dest, {}).get("output_runtime", waiting),
                            len(measured), len(pending - native_net.keys())])
    table([tr("Destination", "生成先"), tr("Generated program", "生成物"),
           tr("Native destination runtime", "生成先での実行環境"),
           tr("Sources executed independently", "元の処理系を実測済みの入力数"),
           tr("Sources awaiting execution", "元の処理系も実測待ちの入力数")], result_rows)
    lines += [tr("### Running the deduction on a SAS host", "### SAS環境で差引額を実測する"), "",
              tr("From a checkout with Python 3.12, the ingest extra and a licensed SAS batch executable on PATH, run the following commands. The first measures the authored and generated SAS programs in separate sessions and records the actual runtime versions and outputs. The second checks the record and updates both editions of the matrix.",
                 "Python 3.12、ingest追加パッケージ、ライセンス付きのSASバッチ実行環境を用意し、sasコマンドが使える状態でリポジトリ直下から実行します。1つ目のコマンドは元のSASコードと生成したSASコードを別のセッションで動かし、処理系の版と結果を記録します。2つ目のコマンドはその記録を照合して日英の表を更新します。"), "",
              "```sh", "python -X utf8 -B repro/layer3_sas_net_runtime.py --out repro/layer3-net-runtime/sas.json",
              "python -X utf8 -B repro/layer3.py --write", "```", "",
              tr("Include the resulting JSON and both tables in the review. CI replays the host record against the source and target bytes, boundary inputs, and measured counterpart programs. A ✓⁶ identifies agreement on the net deduction. The primary SAS row-filtering example has its own observations.",
                 "生成したJSONと日英の表を一緒にレビュー対象とします。CIでは記録を元コード・生成物・境界入力・変換相手の実測と照合します。✓⁶は差引額で三者一致した方向です。SASの基本例である行抽出には別の実測が必要です。"), ""]
    extra = {(key, dest) for key in cells for dest in cells[key]
             if base_cells[key][dest] != historical[key][dest]}
    domain_rows = [row for row in alternate_stats if row["kind"] != "subtract"]
    circuit_rows = [r for r in alternate_stats if r["kind"] == "subtract"
                    and r["language"] in ("verilog", "systemverilog", "vhdl")]
    alternate_routes = {(row["language"], dest) for row in alternate_stats for dest in row["new_targets"]}
    lines += [tr("## Signed subtraction from three circuit descriptions", "## 3種類の回路記述言語から符号付きの減算を変換"), "",
              tr("Each combinational circuit subtracts 7 or 8 from its signed input. Inputs −1, 0, 6, 7 and 8 test negative results and the change through zero. For example, an input of 7 produces 0 in the first circuit and −1 in the second. Icarus Verilog and GHDL simulated the source circuits. Each target match requires its own recorded execution over the same inputs and identical generated bytes for both variants.",
                 "符号付きの入力から7または8を引く組み合わせ回路です。−1、0、6、7、8を入力し、負の結果とゼロをまたぐ変化を確認しました。たとえば入力が7のとき、7を引く版では0、8を引く版では−1です。元の回路はIcarus VerilogとGHDLでシミュレーションしました。各生成先について、両方の生成コードが同じ入力で実行済みのコードとバイト単位で一致し、結果も一致した方向を数えました。"), ""]
    table([tr("Circuit source","入力の回路"), tr("Matched targets","一致した出力先"), tr("New directions (✓⁵)","新規方向（✓⁵）"), tr("New target formats","新たに一致した出力形式")],
          [[by_id[row["language"]]["language"], row["matched"], row["new"],
            ", ".join(by_id[dest]["language"] for dest in row["new_targets"])] for row in circuit_rows])
    lines += ['```sh', 'python repro/layer3_hdl_inputs.py --out hdl-inputs.json',
              'python repro/layer3.py --hdl-input-evidence hdl-inputs.json', '```', "",
              tr("[Source fixtures and native driver](../repro/layer3_hdl_inputs.py) · [Native source results](../repro/layer3-hdl-input-evidence.json)",
                 "[回路の入力例と実行手順](../repro/layer3_hdl_inputs.py)・[元の処理系の実測値](../repro/layer3-hdl-input-evidence.json)"), ""]
    lines += [tr("## Net amounts and subtraction in queries, native instructions and GPU kernels", "## 基幹業務・問い合わせ・CPU命令・GPUでの減算"), "",
              tr("SQLite, Neo4j and RDFLib evaluated parameterized expressions for a net amount. Separate CUDA and Metal kernels applied the same deduction to buffer elements on an RTX 4090 and a macOS Metal device. An input of −1 returned −8 for a deduction of 7 and −9 for a deduction of 8. The GPU probe also checked multiple blocks and the guard words around the buffer. The database probes required one integer result per bound input.",
                 "SQLite・Neo4j・RDFLibでは、金額をパラメーターで渡して差引額を求めました。CUDAとMetalでは同じ減算をバッファの各要素に適用し、RTX 4090とmacOSのMetalデバイスで実行しました。入力が−1なら、7を引く版が−8、8を引く版が−9になります。GPUでは複数ブロックでの実行とバッファ前後の保護領域を、データベースでは各入力に対して整数が1件返ることを確認しました。"), ""]
    lines += [tr("A COBOL receiving field uses signed binary storage. The three assembly fixtures use the result register of the selected x86-32, AArch64 or RV32I instruction. LLVM MC and Unicorn assembled and executed the original instructions. OpenCL C and WGSL kernels ran on PoCL and WebGPU, including empty and multi-workgroup inputs and guard-word checks. The same signed result batch and source variants determine matches for all rows.",
                 "COBOLでは符号付きのバイナリ項目に差引額を格納しました。x86-32、AArch64、RV32Iの元命令をLLVM MCでアセンブルし、Unicornで実行して結果レジスタを読みました。OpenCL CとWGSLはPoCLとWebGPUで実行し、空入力・複数ワークグループ・バッファ前後の保護領域も検証しました。各行で同じ符号付き入力と2通りのソースを使っています。"), ""]
    lines += [tr("XPath, XQuery and XSLT read an invoice total from an external XML document and subtract the configured deduction. The two variants deduct 7 and 8.",
                 "XPath・XQuery・XSLTでは、外部XMLに記録した請求額から控除額を引きます。控除額を7と8に変えて比較しました。"), ""]
    lines += [tr("A CSS fixture subtracts a keyframe offset from an element’s stacking order. Chromium reports the final animated z-index.",
                 "CSSではキーフレームで要素の重なり順を下げ、アニメーション適用後のz-indexをChromiumから読み取りました。"), ""]
    table([tr("Input","入力"), tr("Matched outputs","一致した出力先"), tr("New directions (✓⁵)","新規方向（✓⁵）")],
          [[by_id[r["language"]]["language"], r["matched"], r["new"]] for r in alternate_stats if r["kind"] == "subtract" and r not in circuit_rows])
    lines += ['```sh', 'python repro/layer3_query_inputs.py --targets sql sparql --out queries.json',
              'python repro/layer3_query_inputs.py --targets cypher --out cypher.json',
              'python repro/layer3_compute_inputs.py --targets opencl --out opencl-source.json',
              'python repro/layer3_compute_inputs.py --targets wgsl --out wgsl-source.json',
              'python repro/layer3_cobol_inputs.py --out cobol-source.json',
              'python repro/layer3_isa_inputs.py --out isa-sources.json',
              'python repro/layer3_gpu_inputs.py --targets cuda --out cuda-source.json',
              'python repro/layer3.py --query-input-evidence queries.json cypher.json --cuda-input-evidence cuda-source.json --compute-input-evidence opencl-source.json wgsl-source.json --cobol-input-evidence cobol-source.json --isa-input-evidence isa-sources.json', '```', "",
              tr("[Database source measurements](../repro/layer3-query-input-evidence.json) · [CUDA source measurement](../repro/layer3-cuda-input-evidence.json)",
                 "[データベースの元処理系の実測値](../repro/layer3-query-input-evidence.json)・[CUDA入力の実測値](../repro/layer3-cuda-input-evidence.json)"), ""]
    lines += [tr("## Additional domain-specific source fixtures", "## 分野ごとの追加の入力例"), ""]
    lines += [tr("For integer comparisons, GLSL and HLSL return a flag in a rendered pixel; WGSL writes flags to a buffer. HTML reports the validity of a number input. Bash, AWK and CMake evaluate decimal amounts, and Terraform, Nix and Make evaluate configuration values. The common comparison uses nonnegative integers through 2,147,483,647.",
                 "同じ整数比較でも、GLSL・HLSLでは描画したピクセル、WGSLではバッファに書いた値、HTMLでは数値入力欄の妥当性を観測します。Bash・AWK・CMakeには10進の金額を、Terraform・Nix・Makeには設定値を渡しました。共通の比較範囲は0から2,147,483,647です。"), ""]
    lines += [tr("The signed x86, AArch64 and RV32I comparisons were assembled and executed. OpenQASM uses a classical input to control a one-qubit measurement. Alloy evaluates a closed integer expression at 32 bits; relational instance search is measured separately at five bits. The G-code fixture measures only the final X coordinate of an incremental millimetre move in pygcode, with Y, Z and the programmed feed checked independently. The Verilog-AMS comparator encodes one integer step as 2⁻³⁰ volts and switches halfway between adjacent samples. A switching voltage exactly at a sample misclassified equality in ngspice. Midpoint thresholds preserved the inclusive and strict cases tested.",
                 "x86・AArch64・RV32Iの符号付き比較をアセンブルして実行しました。OpenQASMでは外部整数に応じて1量子ビットを反転して測定します。Alloyの32ビット検証は値を与えた整数式の評価で、関係のモデル探索は別途5ビットで検証しています。Gコードはpygcodeの仮想マシンでミリ単位の相対移動後のX座標を測り、Y・Z・送り速度も検査しました。Verilog-AMSでは整数の1刻みを2⁻³⁰ボルトに対応させました。入力点と切替電圧を重ねるとngspiceで等号を誤判定したため、隣り合う入力点の中間を切替電圧にすると、試した範囲で等号の有無を区別できました。"), ""]
    lines += [tr("The new comparison fixtures use the same six inputs and thresholds 7 and 8. The input 7 sets the flag with threshold 7 and clears it with threshold 8. The examples use a circuit output bit, a typed database result, an Excel model value, a GPU buffer, a G-code parameter, or a Ladder output. Each native run checks how its own engine exposes that result.",
                 "新しい比較例でも、同じ6入力としきい値7・8を使います。入力が7なら、しきい値7で真、しきい値8で偽です。回路の出力ビット、型付きのデータベースの結果、Excelデータモデルの値、GPUバッファ、Gコードの変数、ラダー図の出力を、それぞれ元の処理系から取得します。"), ""]
    source_predicates = {
        **dict.fromkeys(("verilog", "systemverilog", "vhdl"), tr(
            "Compare a 31-bit unsigned port and sample the settled output bit.", "符号なし31ビットの入力ポートを比較し、安定後の出力ビットを読み取ります。")),
        "cobol": tr("Read the external amount and emit a decimal 0 or 1 from the COBOL program.",
                    "COBOLのプログラムに外部の金額を渡し、出力された10進数の0または1を読み取ります。"),
        "modelica": tr("Evaluate the integer-input Modelica function and observe its Boolean result.",
                       "Modelicaの関数に整数を渡し、返された真偽値を読み取ります。"),
        "latex": tr("Bind an integer macro and read the TeX comparison result.",
                    "TeXの整数マクロで入力を渡し、比較結果を読み取ります。"),
        **dict.fromkeys(("plsql", "plpgsql", "tsql", "cypher"), tr(
            "Bind an integer and read the database Boolean or its exact 0/1 projection.",
            "データベースに整数を渡し、真偽値または0・1で表した同等の結果を取得します。")),
        "powerquery": tr("Apply the M function to the supplied integers and require logical results.",
                         "Mの関数に整数を渡し、logical型の結果を取得します。"),
        "dax": tr("Read one typed Boolean per input row through the Excel Data Model.",
                  "Excelデータモデルから入力行ごとに真偽値を取得します。"),
        "xslt": tr("Bind an external XSLT parameter and require the serialized XPath Boolean.",
                   "XSLTの外部パラメーターに整数を渡し、文字列化したXPathの真偽値を取得します。"),
        **dict.fromkeys(("opencl", "cuda", "metal"), tr(
            "Run the integer kernel on a compute device and verify its output and buffer guards.",
            "計算デバイスで整数の比較カーネルを実行し、結果とバッファ前後の保護領域を検査します。")),
        "alloy": tr("Bind an integer and evaluate the closed scalar formula in 32-bit Kodkod.",
                    "整数を渡し、自由変数のない式をKodkodの32ビット整数演算で評価します。"),
        "gcode": tr("Read the named 0/1 flag in standalone LinuxCNC rs274.",
                    "LinuxCNCの単体rs274処理系で、名前付き変数の0または1を読み取ります。"),
        "ladder": tr("Compile the wired PLCopen DINT comparison and observe the Boolean output.",
                     "PLCopenのラダー図で配線したDINT型の比較をコンパイルし、真偽値の出力を読み取ります。"),
    }
    contracts = {
        "current": tr("Two-terminal Modelica component. The measured terminal currents have equal magnitudes and opposite signs.", "Modelicaの2端子素子。両端の電流の大きさが等しく、符号が逆になることを測定。"),
        "predicate": tr("Native integer amount constraints. At the minimum, the inclusive variant accepts the input.", "整数の金額に下限を設定。下限ちょうどの金額を含むかを元の処理系で確認しました。"),
        "counter": tr("Positive incremental X travel in a virtual G-code machine, with unchanged Y and Z.", "Gコードの仮想マシンでX軸を正方向に相対移動し、Y座標とZ座標も確認しました。"),
        "graph-nodes": tr("Select order identifiers by amount and sort the identifiers, preserving repeated matches.", "金額条件に合う注文IDを並べ替え、同じIDが複数あればその個数を保持します。"),
        "nodes": tr("An HTML list renders matching orders from external XML in document order. jsdom reads the resulting list items.", "外部XMLから条件を満たす注文を文書順にHTMLのリストに表示し、jsdomで各項目を読み取りました。"),
        "margin": tr("HTML page with an embedded style. A matching class applies the declared margin, while an inline declaration overrides it.", "スタイルを含むHTML文書。クラスに合う要素の余白と、インライン指定による上書きを観測。"),
        "move": tr("Rust CNC move. At X = −7 a relative move of 7 reaches 0. An absolute move of 7 reaches 7, with Y and feed preserved.", "Rustの水平移動。Xが−7のとき相対指定7なら0、絶対指定7なら7。Y座標と送り速度も保持。"),
        "quantum": tr("A JavaScript circuit initializes 7 or 8 qubits in the zero state. Measuring index 7 is out of range for 7 qubits and returns 0 for 8. The target uses a separate OpenQASM simulator.", "JavaScriptの回路が7個または8個の量子ビットをゼロ状態で準備します。添字7の測定は7個のときは範囲外、8個のときは0です。生成先は別のOpenQASMシミュレーターで照合しました。"),
        "bounded-predicate": tr("A signed five-bit C field. An Alloy predicate and the compiled C field agree across the published input batch; C controls cover all 32 representable values.", "Cの符号付き5ビット項目。Alloy述語とコンパイルしたCで共通入力の結果が一致。Cの追加検査では表現可能な32個の値をすべて確認。"),
    }
    table([tr("Input", "入力"), tr("Observation", "比較した振る舞い"), tr("Source runtime", "元の処理系"), tr("Matched", "一致"), tr("New targets", "新たに一致した生成先")],
          [[by_id[r["language"]]["language"],
            source_predicates.get(r["language"], contracts["predicate"]) if r["kind"] == "predicate" else contracts[r["kind"]],
            r["source_runtime"], r["matched"],
            ", ".join(by_id[dest]["language"] for dest in r["new_targets"])] for r in domain_rows])
    observed_predicates = {r["language"] for r in domain_rows if r["kind"] == "predicate"}
    pending_predicates = [(language, name) for language, name in (
        ("plsql", "Oracle PL/SQL"), ("tsql", "SQL Server T-SQL"), ("metal", "Metal Shading Language")
    ) if language not in observed_predicates]
    if pending_predicates:
        pending = [(name, sum(cells[language][dest] != "✓" for dest in available))
                   for language, name in pending_predicates]
        en_pending = ", ".join(f"{name} ({n} directions)" for name, n in pending)
        ja_pending = "・".join(f"{name}（{n}方向）" for name, n in pending)
        lines += [tr(f"New original comparisons still await native runs on {en_pending}. The counts are the currently unmatched destinations within the {len(available)} formats for those source rows. The commands below produce source receipts on the provisioned hosts.",
                     f"新しい元コードの比較で実測を待っているのは{ja_pending}です。括弧内は元の処理系で実測できた{len(available)}形式のうち、各入力から一致をまだ確認できていない出力先の数です。下記のコマンドを各処理系がそろったホストで実行すると、元コードの実測記録を作成できます。"), ""]
    else:
        lines += [tr("The new Oracle PL/SQL, SQL Server T-SQL and Metal comparisons have independent original-source observations from their provisioned hosts.",
                     "Oracle PL/SQL・SQL Server T-SQL・Metalの新しい比較例も、それぞれのホストで元コードを独立した処理系で実行しました。"), ""]
    lines += ['```sh', 'python repro/layer3_modelica_inputs.py --out modelica-source.json',
              'python repro/layer3_analog_comparison.py --out analog-source.json',
              'python repro/layer3_isa_comparison_inputs.py --out isa-conditions.json',
              'python repro/layer3_query_comparison_inputs.py --out query-conditions.json',
              'python repro/layer3_gcode_increment.py --out gcode-source.json',
              'python repro/layer3_openqasm_comparison.py --out openqasm-source.json',
              'python repro/layer3_css_comparison_inputs.py --out css-source.json',
              'python repro/layer3_config_predicate_inputs.py --out config-conditions.json',
              'python repro/layer3_shell_predicate_inputs.py --out shell-conditions.json',
              'python repro/layer3_shader_comparison_inputs.py --out shader-conditions.json',
              'python repro/layer3_script_record_inputs.py --out script-orders.json',
              'python repro/layer3_xml_amount_inputs.py --out xml-amounts.json',
              'python repro/layer3_html_query_inputs.py --out html-orders.json',
              'python repro/layer3_style_inputs.py --out html-source.json', 'python repro/layer3_cnc_inputs.py --out rust-cnc.json',
              'python repro/layer3_bitfield_inputs.py --out c-five-bit.json',
              'python repro/layer3_gpu_inputs.py --targets metal --out metal-input.json',
              'python repro/layer3_quantum_inputs.py --out js-quantum.json', '```', "",
              tr("[Native source measurements](../repro/layer3-domain-source-evidence.json)", "[元の処理系による測定記録](../repro/layer3-domain-source-evidence.json)"), ""]
    lines += [tr("### Hosted source runs for the new comparisons", "### 新しい比較例をCIの処理系で再現"),
              "",
              tr("Use the toolchains and disposable databases from the corresponding CI jobs. Run the Metal case on the macOS worker, the T-SQL and Power Query cases on Windows, and the other cases on their Linux workers. The commands save separate receipts so each host runs only the sources it supports.",
                 "各CIジョブで用意する処理系と検証用データベースを使います。MetalはmacOS、T-SQLとPower QueryはWindows、それ以外は対応するLinuxジョブで実行します。ホストごとに対象を選び、別々のファイルに実測値を保存します。"), "",
              '```sh',
              'python repro/layer3_circuit_numeric_inputs.py --targets verilog systemverilog vhdl cobol latex --out circuit-numeric.json',
              'python repro/layer3_circuit_numeric_inputs.py --targets modelica --out modelica-comparison.json',
              'python repro/layer3_native_comparison_inputs.py --targets plsql cypher --out oracle-neo4j-source.json',
              'python repro/layer3_native_comparison_inputs.py --targets plpgsql --out postgres-source.json',
              'python repro/layer3_native_comparison_inputs.py --targets tsql powerquery --out windows-source.json',
              'python repro/layer3_native_comparison_inputs.py --targets xslt --out xslt-comparison.json',
              'python repro/layer3_kernel_flag_inputs.py --targets opencl --out opencl-comparison.json',
              'python repro/layer3_kernel_flag_inputs.py --targets metal --out metal-comparison.json',
              'python repro/layer3_alloy_scalar_input.py --out alloy-source.json',
              'python repro/layer3_gcode_flag.py --out rs274-source.json',
              'python repro/layer3_ladder_comparison.py --out ladder-comparison-source.json',
              '```', "",
              tr("Pass the complete set of hosted domain source receipts, including the earlier examples above, as files to layer3.py --domain-source-evidence. Running layer3.py without options replays the published receipts.",
                 "上の既存例も含めたホスト実測ファイル一式を、layer3.py --domain-source-evidenceに渡します。オプションを指定せずにlayer3.pyを実行すると、公開済みの実測記録を再照合します。"), "",
              tr("### Workstation source runs for CUDA and DAX", "### CUDAとDAXの元コードを実機で再現"),
              "",
              tr("Run CUDA on an NVIDIA workstation with the CUDA runtime and run DAX on a Windows workstation with Excel Data Model. The hosted aggregate checks the saved source hashes and observed values against the current fixtures.",
                 "CUDAはCUDA実行環境のあるNVIDIA搭載機、DAXはExcelデータモデルを使えるWindows実機で実行します。CIの集約ジョブで、保存した元コードのハッシュと実測値を現在の例に照合します。"), "",
              '```sh',
              'python repro/layer3_kernel_flag_inputs.py --targets cuda --out cuda-comparison.json',
              'python repro/layer3_native_comparison_inputs.py --targets dax --out dax-comparison.json',
              'python repro/layer3.py --workstation-source-evidence cuda-comparison.json dax-comparison.json',
              '```', "",
              tr("[Workstation source measurements](../repro/layer3-workstation-source-evidence.json) · [Hosted job setup](../.github/workflows/ci.yml)",
                 "[実機での元コードの測定記録](../repro/layer3-workstation-source-evidence.json)・[各CIジョブの設定](../.github/workflows/ci.yml)"), ""]
    lines += [tr("## Literal table from an XSLT stylesheet", "## XSLTの表をHTMLに書き出す"), "",
              tr("A root template produces a one-cell table. For colspan 7 and 8, libxslt, Bled and the standalone HTML document observed through jsdom all returned the corresponding span and the text Total at row 0, column 0. An absent row or cell returned no value. Python and JavaScript outputs matched on the same coordinates. XSLT to HTML is a new direction (✓⁴). The other two directions already had a measured example.",
                 "ルートテンプレートが1行1セルの表を生成する例です。セルがまたぐ列数を7から8に変えると、libxslt・Bled・生成したHTMLを読み込んだjsdomで、先頭セルの列数が7から8に変わり、文字列はいずれもTotalでした。存在しない行や列の結果も一致しました。Python・JavaScriptでも同じ座標を確認しました。XSLT→HTMLが新規の1方向（✓⁴）で、ほかの2方向は以前の例と重複します。"), "",
              '```sh', 'python repro/layer3_examples.py --documents --out literal-table.json',
              'python repro/layer3.py --document-evidence literal-table.json', '```', "",
              tr("[Fixtures](../repro/layer3-document-examples.json) · [Native results and artifact hashes](../repro/layer3-document-evidence.json)",
                 "[入力と期待値](../repro/layer3-document-examples.json)・[処理系ごとの実測値と生成物のハッシュ](../repro/layer3-document-evidence.json)"), ""]
    lines += [tr("## C switch input to PLC Ladder", "## Cで選んだ接点をPLCのラダー図に書き出す"), "",
              tr("A C17 function follows either Start or Enable. On a scan with Start on and Enable off, the first variant turns Motor on and the second turns it off. The compiled C function, Bled, PLCopen Ladder compiled by Beremiz and MatIEC, Structured Text, Python and JavaScript agreed on all seven scans, including repeated inputs. The fixture covers one contact and one coil.",
                 "C17の関数がStartとEnableのどちらの接点を読むかを切り替えました。Startだけがオンのとき、Startを読む版ではMotorがオンになり、Enableを読む版ではオフになりました。連続して同じ値を入力する場合を含む7回のスキャンで、コンパイルしたC、Bled、BeremizとMatIECでコンパイルしたラダー図、Structured Text、Python、JavaScriptの結果が一致しました。対象は接点1つとコイル1つです。"), "",
              '```sh', 'python repro/layer3_examples.py --contacts --out contacts.json',
              'python repro/layer3.py --contact-evidence contacts.json', '```', "",
              tr("[Fixtures](../repro/layer3-contact-examples.json) · [Native results and hashes](../repro/layer3-contact-evidence.json)",
                 "[入力と期待値](../repro/layer3-contact-examples.json)・[処理系ごとの実測値とハッシュ](../repro/layer3-contact-evidence.json)"), ""]
    lines += [tr("## Shared target programs by behavior", "## 同じ処理を共有する変換方向"), "",
              tr(f"The banking baseline at fb4e242 matched 1,592 directions. The shared target programs add {len(gained)} distinct matches before the later source examples are applied. Each direction is counted once.",
                 f"銀行・基幹業務の追加時点（fb4e242）は1,592方向で一致していました。共通の生成コードにより、その後の元コード例の追加分に先立って{len(gained)}方向で一致しました。各方向は1回だけ数えます。"), ""]
    details = {
        "decimal-dynamic": tr("Fixed decimal precision and scale in Ruby and PHP", "RubyとPHPで固定小数点の桁数と小数位数を検査"),
        "record-powershell": tr("Order-preserving row selection in PowerShell", "PowerShellで元の順序を保って行を抽出"),
        "conductance-modelica": tr("Verilog-AMS two-terminal current simulated in OpenModelica", "Verilog-AMSの2端子の電流をOpenModelicaでシミュレーション"),
        "scalar-jvm": tr("Primitive integer, Boolean and binary64 methods in Java, Kotlin and Scala", "Java・Kotlin・Scalaの整数、真偽値、倍精度実数のメソッド"),
        "scalar-swift-ts": tr("Swift and TypeScript integer, Boolean and floating-point results", "SwiftとTypeScriptでの整数・真偽値・浮動小数点の結果"),
        "gcode-travel": tr("Resulting virtual X coordinate after an incremental move in millimetres", "相対移動後の仮想X座標をミリ単位で観測"),
        "predicate-gcode": tr("Integer comparisons observed in the standalone LinuxCNC rs274 interpreter",
                              "LinuxCNCの単体rs274処理系で整数比較のフラグを観測"),
        "ladder-comparison": tr("PLCopen DINT comparisons compiled through Beremiz and MatIEC",
                                "BeremizとMatIECでコンパイルしたPLCopenラダー図でDINT型の整数を比較"),
        "predicate-analog": tr("OpenVAF and ngspice electrical comparator output at adjacent encoded voltages", "隣り合う整数を表す電圧を与え、OpenVAFとngspiceで比較器の出力電圧を測定"),
        "predicate-alloy": tr("Closed scalar Alloy predicates translated by Alloy Analyzer and evaluated in 32-bit Kodkod", "具体的な整数を渡した述語をAlloy Analyzerで変換し、Kodkodの32ビット演算で評価"),
        "predicate-openqasm": tr("One measured qubit controlled by an external classical integer in OpenQASM 3", "OpenQASM 3で外部の整数に応じて1量子ビットを反転し、測定"),
        "predicate-css": tr("CSS computed opacity from a registered integer custom property", "CSSに整数のカスタムプロパティを渡し、ブラウザーで要素の不透明度を取得"),
        "predicate-html": tr("HTML number input validity observed through the DOM", "数値入力欄に金額を設定し、HTMLの入力制約を満たすかをDOMから取得"),
        "scalar-build": tr("Signed integer arithmetic and comparisons in Bash and CMake", "BashとCMakeでの符号付き整数の計算と比較"),
        "scalar-modelica": tr("Pure Modelica integer and Boolean functions evaluated by OpenModelica", "OpenModelicaで実行した整数と真偽値を返す関数"),
        "make-comparison": tr("GNU Make decimal comparison, fee and conditional variable value", "GNU Makeでの金額比較・料金・条件付き変数の値"),
        "record-lua": tr("Lua tables for ordered selections, RDF bindings, filters and build dependencies", "Luaのテーブルで順序付き抽出・RDFの束縛・絞り込み・ビルド依存関係を処理"),
        "xml-dynamic": tr("Ruby REXML and PHP DOM queries over XML elements and text", "RubyのREXMLとPHPのDOMでXMLの要素とテキストを抽出"),
        "scalar-st": tr("Industrial Structured Text functions with LINT and BOOL results", "LINT型とBOOL型の結果を返す産業用Structured Textの関数"),
        "scalar-hdl": tr("Signed 64-bit combinational logic and one-bit Boolean ports in three HDLs", "3種の回路記述言語による符号付き64ビットの組み合わせ回路と1ビットの真偽出力"),
        "config-scripts": tr("String and integer binding lookups in Ruby, PHP and Perl", "Ruby・PHP・Perlで設定値を文字列・整数の型を保って取得"),
        "predicate-metal": tr("Comparison kernels on the macOS Metal device", "macOSのMetalデバイスで判定カーネルを実行"),
        "predicate-cuda": tr("NVRTC-compiled CUDA kernels on an NVIDIA GPU", "NVRTCでコンパイルした判定カーネルをNVIDIA GPUで実行"),
        "predicate-dax": tr("Native Boolean results from the Excel Data Model", "ExcelデータモデルのDAXで真偽値を取得"),
        "scalar-fortran-csharp": tr("Typed scalar functions in Fortran and C#", "Fortran・C#での型付きスカラー関数"),
        "scalar-tsql": tr("Parameterized scalar calculations in SQL Server", "SQL Serverでのパラメーター付きスカラー計算"),
        "scalar-powerquery": tr("Scalar functions executed by Power Query", "Power Queryでのスカラー関数"),
        "scalar-nix": tr("Integer arithmetic and Boolean functions in Nix", "Nixでの整数計算と真偽値を返す関数"),
        "record-nix": tr("Record filtering, projection and set operations in Nix", "Nixでの行抽出、射影、集合演算"),
        "predicate-cobol": tr("Signed-width integer comparison in GNU COBOL", "GnuCOBOLでの整数比較"),
        "predicate-nix": tr("An integer-to-Boolean function in Nix", "Nixで整数を真偽値へ変換する関数"),
        "record-hcl": tr("Ordered and set-valued queries and build conditions in Terraform", "Terraformでの行抽出、集合の問い合わせ、ビルド条件"),
        "record-perl": tr("Row projection, RDF set semantics and conditional lists in Perl", "Perlでの列の射影、RDFの重複除去、条件付きリスト"),
        "predicate-hcl": tr("Integer comparisons in a Terraform HCL module", "TerraformのHCLモジュールで整数を比較"),
        "predicate-windows": tr("SQL Server bit and Power Query logical results", "SQL Serverのbit型とPower Queryのlogical型の比較結果"),
        "scalar-r-julia": tr("Integer, Boolean and physical quantities in R and Julia", "RとJuliaでの整数、真偽値、物理量の計算"),
        "scalar-matlab": tr("MATLAB scalar functions executed by GNU Octave", "GNU Octaveで実行したMATLABのスカラー関数"),
        "record-dynamic": tr("Row selection, RDF projections and conditional lists in Ruby and PHP", "Ruby・PHPでの行抽出、RDFの射影、条件付きリスト"),
        "record-sql": tr("Graph query bindings and filtered dataset rows in SQLite", "グラフの検索結果と条件に合うデータ行をSQLiteで取得"),
        "make-variable": tr("CMake variable declarations read by GNU Make", "CMakeの変数宣言をGNU Makeで読み出す"),
        "scalar-xslt": tr("Integer amounts, dispatch counts and Boolean comparisons in XSLT 1.0", "整数金額、実行数、真偽値をXSLT 1.0で計算"),
        "scalar-dynamic": tr("Integer, Boolean and floating-point functions in Ruby, PHP and Perl", "Ruby・PHP・Perlの関数で整数、真偽値、浮動小数点数を計算"),
        "scalar-query-arithmetic": tr("Signed and floating-point arithmetic in XPath and GNU awk", "XPathとGNU awkで符号付き整数と浮動小数点数の演算を実行"),
        "scalar-query-values": tr("Fees, dispatch counts and five-bit comparisons in SQLite, XPath and GNU awk", "SQLite、XPath、GNU awkで料金、実行数、5ビット整数の比較を実行"),
        "predicate-queries": tr("Nonnegative integer comparison in SQLite, XPath and GNU awk", "非負整数の比較をSQLite、XPath、GNU awkで実行"),
        "predicate-xml-rdf": tr("Externally bound integer in XQuery and SPARQL ASK", "外部から渡した整数をXQueryとSPARQLのASKで判定"),
        "predicate-postgres": tr("Integer parameter passed to a session-local PL/pgSQL Boolean function", "整数をセッション内のPL/pgSQL関数に渡して真偽値を取得"),
        "predicate-database": tr("Bound integer in an Oracle PL/SQL block and a Neo4j Cypher query", "整数をOracleのPL/SQLブロックとNeo4jのCypherクエリに渡して判定"),
        "predicate-build": tr("Integer tests in Bash, CMake script mode and LaTeX", "Bash、CMakeスクリプト、LaTeXで整数を判定"),
        "predicate-opencl": tr("Integer buffer comparison in an OpenCL C compute kernel", "OpenCL Cのカーネルで整数バッファを比較"),
        "predicate-wgsl": tr("Integer buffer comparison in a WGSL compute shader", "WGSLの計算シェーダーで整数バッファを比較"),
        "predicate-hdl": tr("Combinational integer comparators in Verilog, SystemVerilog and VHDL", "Verilog・SystemVerilog・VHDLの組み合わせ回路で整数を比較"),
        "xml-scripts": tr("XML element selection and first string value in Python and JavaScript", "XML要素列と先頭の文字列値をPythonとJavaScriptで取得"),
        "predicate-graphics": tr("Exact integer comparison read back from OpenGL pixels for GLSL and HLSL", "GLSLとHLSLによる整数比較の結果をOpenGLの画素から取得"),
        "remaining-scripts": tr("Fees, GPU stores and decimal representability in Python and JavaScript", "料金、GPUのバッファ書き込み、十進数の表現可能範囲をPythonとJavaScriptで実行"),
        "remaining-js": tr("Rounded decimal assignment and a quantum measurement-index probe in JavaScript", "丸めを伴う十進数代入と量子レジスタの測定添字をJavaScriptで観測"),
        "predicate-machine": tr("Nonnegative integer comparison in x86-32, AArch64 and RV32I machine code", "非負整数の比較をx86-32、AArch64、RV32Iの機械語で実行"),
        "host-scripts": tr("Shell output, AWK fields, make freshness, DOM cells, CSS margins and signed five-bit predicates in Python and JavaScript",
                           "シェル出力、AWKのフィールド、Makeの更新要否、DOMセル、CSS余白、符号付き5ビットの判定をPythonとJavaScriptで実行"),
        "scalar-machine": tr("Signed arithmetic, fees, workgroup counts and five-bit comparison on three machine targets",
                             "符号付き整数の加減算、料金、ワークグループの実行数、5ビット整数の判定を3命令セットで実行"),
        "shader-scripts": tr("Vertex positions, RGBA fragment values and invocation counts in Python and JavaScript",
                             "頂点位置、RGBA色、シェーダーの実行数をPythonとJavaScriptで観測"),
        "scalar-compiled": tr("Typed integer, Boolean and binary64 functions in C17, C++17, Rust and Go",
                              "整数・真偽値・倍精度実数の関数をC17、C++17、Rust、Goでコンパイル"),
        "query-scripts": tr("Row selection, projection or RDF solutions in standalone Python and JavaScript", "行の抽出・列の選択・RDFの検索結果をPythonとJavaScriptで単独実行"),
    }
    summary = []
    for family, (kinds, targets) in FAMILIES.items():
        pairs = [(r, t) for r in records if r["kind"] in kinds for t in targets]
        proven = [(r["id"], t) for r, t in pairs if r["source_status"] == "PASS"]
        summary.append([details[family], len(pairs), len(proven), sum(p in gained for p in proven), len(pairs) - len(proven)])
    table([tr("Behavior and targets", "処理と生成先"), tr("Emitted", "生成"), tr("Matched", "実行一致"),
           tr("New matches", "新規一致"), tr("Source unavailable", "元の実行環境不足")], summary)
    lines += [tr("Each source variant goes through the public exporter. Identical generated bytes with the same inputs and target runtime share an execution record. A direction matches only when its own source runtime, Bled and the target agree with the fixture oracle. The full tables mark newly matched directions with ✓³.",
                 "各入力の変更前後を公開の書き出し機能で変換しました。生成コード・入力値・生成先の処理系が同じ場合は実行記録を共有します。各方向で元の処理系・Bled・生成先が固定した期待値と一致した場合に合格とし、全表では新規一致を✓³で示します。"), "",
              tr("For predicate outputs, the comparison uses one input integer and returns a Boolean. The machine blocks return exactly 0 or 1 in the full result register. Query examples compare observable records, including empty results, duplicates and RDF graph set semantics. SAS target programs ran, but their source requires a licensed runtime.",
                 "条件判定では整数1つを渡し、真偽値を比較します。機械語では結果レジスタ全体が0または1かを検査します。問い合わせの例では空の結果、重複、RDFグラフで同一トリプルを1件と数える規則を含めて照合します。SASから生成したコードは動作し、元のSASでの実行にはライセンス付き環境が必要です。"), "",
              tr("Integer machine outputs use a 32-bit word in EAX, X0 or A0. Signed amounts use two’s complement and the upper 32 bits of X0 are zero. GLSL and HLSL script outputs reproduce the observed four-component vectors for exactly representable float32 constants. WGSL script outputs count invocations for a bounded dispatch. These script checks measure outputs of the original shaders on fixed inputs.",
                 "機械語ではEAX・X0・A0に32ビット値を渡し、符号付き金額は2の補数で表現し、X0の上位32ビットは0とします。GLSL・HLSLのスクリプト出力は、float32で正確に表せる定数を持つシェーダーの4成分ベクトルを再現します。WGSLでは指定範囲のディスパッチでの実行数を比較します。"), "",
              tr("The OpenCL and WGSL kernels compare integer buffers in groups of eight. The host checks every 0/1 result and the untouched guard words. The recorded devices are a PoCL CPU and a Vulkan software adapter. Oracle, PostgreSQL and Neo4j run their generated code on disposable services. Bash takes a decimal argument, CMake takes a variable, and pdfTeX reads a decimal macro. The strict and inclusive tests include 2,147,483,647.",
                 "OpenCLとWGSLは8要素単位のワークグループで整数バッファを比較し、各結果が0または1で、前後の保護領域が書き換わらないことを調べました。実測環境はPoCLのCPUデバイスとVulkanのソフトウェア実装です。Oracle・PostgreSQL・Neo4jでは一時的な検証環境で生成コードを実行しました。Bashには10進整数の引数、CMakeには変数、pdfTeXには10進整数のマクロを渡し、厳密な不等号と等号を含む不等号を2,147,483,647でも検証しました。"), "",
              tr("The HDL simulations sample a one-bit result after settling a 31-bit unsigned input. Unknown and high-impedance results fail the check. Graphics targets pass the integer through a flat attribute and read the result from an unsigned integer pixel. The XML scripts traverse a parsed tree and preserve document order, empty strings and descendant text. Node uses jsdom to supply the XML DOM.",
                 "回路の試験では符号なし31ビットの入力を与え、信号が安定した時点の1ビットの結果を読みます。不定値やハイインピーダンスは不合格です。描画用シェーダーには補間しない整数属性を渡し、符号なし整数の画素から判定結果を読みます。XMLのスクリプトでは文書順、空文字、子孫を含むテキストを保持し、Nodeでの実行にはjsdomのXML DOMを使います。"), "",
              tr("The G-code comparison runs in standalone LinuxCNC rs274 and writes a named 0/1 parameter. The PLCopen comparison runs as a Beremiz and MatIEC compiled DINT block with a Boolean output. Both generated targets exercise inclusive and strict comparisons on nonnegative int32 and signed five-bit inputs.",
                 "Gコードの比較はLinuxCNCの単体rs274処理系で実行し、名前付き変数に0または1を書き込みます。PLCopenの比較はBeremizとMatIECでコンパイルしたDINTブロックから真偽値を取得します。両方の生成先で、非負32ビット整数と符号付き5ビット整数について、等号の有無を変えて確認します。"), "",
              '```sh', 'python repro/layer3_patterns.py --portable --out portable.json',
              'python repro/layer3_patterns.py --families decimal-dynamic record-powershell --out decimal-and-rows.json',
              'python repro/layer3_patterns.py --families predicate-postgres --out postgres.json',
              'python repro/layer3_patterns.py --families predicate-database --out oracle-neo4j.json',
              'python repro/layer3_patterns.py --families predicate-wgsl --out wgsl.json',
              'python repro/layer3_patterns.py --families predicate-graphics --out graphics.json',
              'python repro/layer3_patterns.py --families scalar-jvm --out jvm.json',
              'python repro/layer3_patterns.py --families conductance-modelica scalar-modelica predicate-analog --out conductance.json',
              'python repro/layer3_patterns.py --families predicate-hcl predicate-nix record-hcl record-nix scalar-nix --out hcl-predicates.json',
              'python repro/layer3_patterns.py --families predicate-windows predicate-css --out windows-predicates.json',
              'python repro/layer3_patterns.py --families scalar-r-julia --out scalar-r-julia.json',
              'python repro/layer3_patterns.py --families scalar-matlab --out scalar-matlab.json',
              'python repro/layer3_patterns.py --families predicate-metal --out predicate-metal.json',
              'python repro/layer3_patterns.py --families scalar-tsql scalar-powerquery --out scalar-windows.json',
              'python repro/layer3_patterns.py --families scalar-fortran-csharp scalar-hdl --out fortran-csharp.json',
              'python repro/layer3_patterns.py --families scalar-st --out scalar-st.json',
              'python repro/layer3_patterns.py --families predicate-alloy predicate-openqasm --out formal-patterns.json',
              'python repro/layer3_patterns.py --families scalar-swift-ts --out swift-ts.json',
              'python repro/layer3_patterns.py --families scalar-build make-comparison record-lua xml-dynamic predicate-html gcode-travel --out scripts.json',
              'python repro/layer3_patterns.py --families predicate-gcode --out rs274-patterns.json',
              'python repro/layer3_patterns.py --families ladder-comparison --out ladder-comparison-patterns.json',
              'python repro/layer3.py --pattern-evidence portable.json postgres.json oracle-neo4j.json wgsl.json graphics.json jvm.json conductance.json hcl-predicates.json windows-predicates.json scalar-r-julia.json scalar-matlab.json predicate-metal.json scalar-windows.json fortran-csharp.json scalar-st.json swift-ts.json scripts.json formal-patterns.json rs274-patterns.json ladder-comparison-patterns.json', '```', "",
              tr("CUDA and Excel DAX were measured on a workstation with an NVIDIA RTX 4090 and Excel Data Model. Hosted CI verifies those saved target results and program hashes against each applicable source and Bled. Metal, SQL Server, Power Query, GNU Octave and the other hosted target families run again on their provisioned CI jobs.",
                 "CUDAとExcel DAXはRTX 4090とExcelデータモデルのある実機で測定しました。ホストCIではその実測値と生成コードのハッシュを各入力・Bledと再照合します。Metal、SQL Server、Power Query、GNU Octaveなどホストに処理系がある生成先では、CIで生成コードも再実行します。"), "",
              '```sh', 'python repro/layer3_patterns.py --families predicate-cuda predicate-dax --out workstation.json',
              'python repro/layer3.py --workstation-evidence workstation.json', '```', "",
              tr("[Workstation results](../repro/layer3-workstation-pattern-evidence.json)",
                 "[実機での生成先の測定結果](../repro/layer3-workstation-pattern-evidence.json)"), "",
              tr("[Execution records](../repro/layer3-pattern-evidence.json) · [Target tools and CI setup](../.github/workflows/ci.yml)",
                 "[生成先の実測記録](../repro/layer3-pattern-evidence.json)・[各処理系とCIの設定](../.github/workflows/ci.yml)"), ""]
    scientific = {pair for pair in extra if pair[0] in ("r", "julia")}
    embedded = {pair for pair in extra if pair[0] in ("c", "cpp", "rust")}
    banking = {pair for pair in extra if pair[0] in ("cobol", "abap")}
    lines += [tr("## Banking and enterprise source examples", "## 銀行・基幹業務からの追加入力"), "",
              tr(f"Of the 4,975 directions outside the profiles at 44a90a9, {len(banking)} now match. Each source variant was tried against all 82 outputs. The four ✓² cells below had no previous match.",
                 f"44a90a9で範囲外だった4,975方向のうち、{len(banking)}方向で新たに一致しました。各例の変更前後を82出力すべてに試しました。下記4方向は全対応表で✓²と表示します。"), ""]
    table([tr("Source", "入力"), tr("Standalone targets", "生成先"), tr("Behavior", "処理"), tr("Observed values in cents", "実測値（セント）")],
          [["COBOL", "ABAP / SQL", tr("Apply 5% or 15% to a signed posting and round to whole cents, with ties away from zero.",
                                      "正負の金額に5%または15%を掛け、最も近い整数セントに丸める。ちょうど半分は絶対値が大きい方へ。"),
            tr("At 5%, 9 / 10 / 11 give 0 / 1 / 1. At 15%, +10 and −10 give +2 and −2.",
               "5%では9・10・11が順に0・1・1。15%では+10が+2、−10が−2。")],
           ["ABAP", "COBOL / SQL", tr("Sum signed postings in the selected currency (USD or EUR). Repeated postings count separately.",
                                      "指定通貨（USDまたはEUR）の金額を合計。同じ明細も件数分を計上。"),
            tr("USD +125, EUR +90, USD −30 give USD 95 or EUR 90. An empty ledger gives 0. Two EUR refunds of 7 give −14.",
               "USD +125、EUR +90、USD −30の3明細はUSD指定で95、EUR指定で90。空の台帳は0。EURの7セントの返金2件は−14。")]])
    lines += [tr("The unit contains a COBOL COMPUTE ... ROUNDED statement or an ABAP internal-table loop. Each generated fragment runs in its own host with only declarations, input setup and output collection. GnuCOBOL compiles the COBOL programs, the open-source abaplint transpiler/runtime executes ABAP, and SQLite executes parameterized SQL. SAP application-server behavior is unmeasured.",
                 "BledにはCOBOLのCOMPUTE ... ROUNDED文またはABAPの内部テーブルのループを取り込みます。生成した処理は変数宣言・入力の準備・結果の取得を補ったホスト上で単独実行しました。COBOLはGnuCOBOL、ABAPはオープンソースのabaplint変換器と実行環境、SQLはSQLiteで実行しました。SAP純正サーバーでの動作は未検証です。"), "",
              tr("Inputs use signed integer cents up to 10,000,000 in magnitude, positive whole percentages through 100, and at most 128 ledger rows with three uppercase ASCII currency letters. The fixtures exercise two rates on 11 amounts and two currency filters on six ledgers. Each result is compared with the native source, the Bled operation and a fixed oracle. Currency conversion, other decimal scales, database transactions and overflow behavior are outside this profile.",
                 "入力は絶対値1,000万以下の整数セント、率は1～100の整数%、台帳は最大128明細、通貨コードは英大文字3文字です。11通りの金額に2種類の率を適用し、6通りの台帳を2種類の通貨で集計して、元の処理系・Bled・生成先の実測値を固定した期待値と照合しました。為替換算、別の小数桁数、データベースの取引処理、桁あふれは対象外です。"), "",
              '```sh', 'python repro/layer3_examples.py --banking --out fresh-banking.json',
              'python repro/layer3.py --banking-evidence fresh-banking.json', '```', "",
              tr("Use GnuCOBOL, Node and both abaplint packages pinned in CI. Set BLED_ABAP_TOOLS to the npm prefix containing those packages.",
                 "GnuCOBOLとNode、およびCIで版を固定したabaplintの2パッケージを使います。BLED_ABAP_TOOLSにはそのnpmのインストール先を指定します。"), "",
              tr("[Banking inputs and expected values](../repro/layer3-banking-examples.json) · [Runtime versions, output hashes and observations](../repro/layer3-banking-evidence.json)",
                 "[入力と期待値](../repro/layer3-banking-examples.json)・[処理系の版、生成物のハッシュ、実測値](../repro/layer3-banking-evidence.json)"), ""]
    lines += [tr("## OS and embedded source examples", "## OS・組み込みからの追加入力"), "",
              tr(f"Of the 4,984 directions outside the profiles at d87ff4e, {len(embedded)} now match. Both variants of each source were tried against all 82 targets. Each of these three examples emits an x86-32, AArch64 and RV32I instruction block. The full matrix marks these additional source matches with ✓².",
                 f"d87ff4eで範囲外だった4,984方向のうち、{len(embedded)}方向が新たに一致しました。各例の変更前後を82出力すべてに試し、3例ともx86-32・AArch64・RV32Iの命令列を書き出せました。全対応表では追加した例での一致を✓²で示します。"), ""]
    table([tr("Native source", "元の処理系"), tr("Compared behavior", "比較した振る舞い"),
           tr("Boundary observation", "境界での実測結果")],
          [["C17", tr("Extract five bits from an unsigned 32-bit register value.", "符号なし32ビットのレジスタ値から連続する5ビットを抽出。"),
            tr("For 0x1000, shifting by 4 gives 0 and shifting by 12 gives 1. All bits set gives 31 in either case.",
               "0x1000の開始位置をビット4にすると0、ビット12にすると1。全ビットが1ならどちらも31。")],
           ["C++17", tr("Advance the index of a power-of-two ring using unsigned addition and a mask.", "符号なし加算とマスクで2の累乗長のリングバッファの位置を進める。"),
            tr("At index 7, an 8-slot ring wraps to 0 and a 16-slot ring advances to 8. UINT32_MAX advances to 0 in both.",
               "現在位置7は容量8なら0に戻り、容量16なら8に進む。32ビット符号なし整数の最大値はどちらも0に戻る。")],
           ["Rust 2021", tr("Decode two unsigned bytes into a 16-bit sample, in either byte order.", "2バイトの符号なしデータから16ビット値を復元。"),
            tr("[0x34, 0x12] gives 4660 little-endian and 13330 big-endian. [0xff, 0xff] gives 65535 in both.",
               "[0x34, 0x12]はリトルエンディアンで4660、ビッグエンディアンで13330。[0xff, 0xff]はどちらも65535。")]])
    lines += [tr("The native functions run after compilation with cc, c++ and rustc. LLVM MC assembles the generated target text; Unicorn executes the resulting machine bytes and the checker reads the result register at the end of each block. The input word and zero-extended result use EAX, W0 or a0. The Rust source takes a two-byte array by value. Its target harness places the same bytes in read-only memory and passes their address in EAX, X0 or a0. The decoder also uses EDX, W1 or t0 as a scratch register. It checks an odd address and the last two bytes of a mapped page, and checks every target data read against those two bytes.",
                 "元の関数はcc・c++・rustcでコンパイルして実行しました。生成した命令列をLLVM MCでアセンブルし、Unicornで機械語を実行して、命令列の終端でレジスタの値を比較します。入力の32ビット値と結果にはEAX・W0・a0を使います。Rust側は2バイト配列を値で受け取ります。生成先では同じ2バイトを読み取り専用メモリに置き、EAX・X0・a0にそのアドレスを渡します。復元には作業レジスタEDX・W1・t0も使います。奇数アドレスとページ末尾の2バイトで繰り返し、データの読み取りがその2バイト内に収まることも調べます。"), "",
              tr("These are fall-through instruction blocks with a documented register interface. The comparison covers returned values and reads of the supplied bytes in emulation. Device I/O, hardware timing, interrupts, concurrent ring access and a platform function-call ABI are outside its scope.",
                 "生成物は指定レジスタで値を受け渡す直線的な命令列です。エミュレータ上の結果と入力バイトの読み取りを観測しました。実デバイスの入出力、実機での所要時間、割り込み、リングの並行アクセス、OSの関数呼び出し規約は今回の範囲外です。"), "",
              '```sh', 'python repro/layer3_examples.py --embedded --out fresh-embedded.json',
              'python repro/layer3.py --embedded-evidence fresh-embedded.json', '```', "",
              tr("[Embedded inputs and boundary oracles](../repro/layer3-embedded-examples.json) · [Compiler and emulator versions, hashes and measurements](../repro/layer3-embedded-evidence.json)",
                 "[組み込みの入力と期待値](../repro/layer3-embedded-examples.json)・[コンパイラとエミュレータのバージョン、ハッシュ、実測結果](../repro/layer3-embedded-evidence.json)"), ""]
    lines += [tr("## Scientific computing and statistics inputs", "## 科学計算・統計からの追加入力"), "",
              tr(f"The R and Julia examples cover {len(scientific)} of the 4,988 previously uncovered directions at ced8732. Each of the two source variants was tried against all 82 destinations. A ✓² in the full matrix identifies a direction covered by an additional input example.",
                 f"ced8732で範囲外だった4,988方向のうち、RとJuliaの入力例で{len(scientific)}方向が一致しました。各例でオペランドを変えた2種類を82出力すべてに試しました。全対応表では、追加した例での一致に✓²を付けています。"), ""]
    table([tr("Source and operation", "元の形式と処理"), tr("Generated targets", "出力先"), tr("Result on a boundary probe", "境界入力での実測結果")],
          [["R · quantile(type = 7)", "SQL / GNU awk",
            tr("Drop missing samples, sort and interpolate. On [8, NA, −4, 0, 4] the 25th percentile is −1 and the 75th is 5. Empty and all-missing samples yield a missing scalar. A single observation yields itself.",
               "欠損を除いて並べ替え、隣り合う値の間を補間。[8, NA, −4, 0, 4]では25パーセンタイルが−1、75パーセンタイルが5。空列・全欠損は欠損値、観測値1個ならその値。")],
           ["Julia · diff(diff(x)) ./ h²", "SQL / GNU awk",
            tr("Take the second difference at each interior point and divide by the squared grid spacing. On [0, 1, 4, 9, 16] all three results are 0.5 for h = 2, and 0.125 for h = 4. Fewer than three points give an empty vector. A linear series gives zeros.",
               "等間隔格子の各内点で二階差分を取り、間隔の二乗で割る。[0, 1, 4, 9, 16]では間隔2で3点とも0.5、間隔4で3点とも0.125。3点未満は空列、直線状の系列はすべて0。")]])
    lines += [tr("Both profiles use at most 128 finite samples with absolute value up to one million in multiples of 0.25. R also accepts missing values. The input grammar admits percentile operands 0, 25, 50, 75 and 100 or positive grid spacings 1, 2, 4 and 8. The matrix measures the two variants shown per example. The selected numbers and interpolation weights have exact binary representations, so these comparisons use exact numeric results. Arbitrary floating-point error, NaN propagation and irregular grids are outside this measurement.",
                 "両例の範囲は最大128点、絶対値100万以下の0.25刻みの有限値です。Rでは欠損値も扱います。取り込み可能なパーセンタイルは0・25・50・75・100、格子間隔は1・2・4・8です。表の実測は各例に示した2種類です。選んだ数値と補間の重みは2進数で正確に表現できるため、結果は許容誤差なしで比較しました。一般の浮動小数点誤差、NaNの伝播、不等間隔格子は今回の範囲外です。"), "",
              tr("Run the sources with Rscript and Julia. SQLite takes a JSON array bound to :samples. For GNU awk, feed one series per process, one sample per line, using NA for a missing sample. The quantile returns one number or missing; the stencil returns the interior values in input order. Both output programs run independently of Bled.",
                 "元のコードはRscriptとJuliaで実行します。SQLiteにはJSON配列を:samplesに渡します。GNU awkには1回の起動につき1系列を1行1点で与え、欠損はNAと書きます。分位点は数値1個または欠損を、二階差分は内点の値を入力順に返します。生成コードはBledなしで実行できます。"), "",
              '```sh', 'python repro/layer3_examples.py --science --out fresh-science.json',
              'python repro/layer3.py --science-evidence fresh-science.json', '```', "",
              tr("[Science inputs and explicit expected values](../repro/layer3-science-examples.json) · [Native versions, hashes and observations](../repro/layer3-science-evidence.json)",
                 "[科学計算の入力と期待値](../repro/layer3-science-examples.json)・[処理系のバージョン、ハッシュ、実測結果](../repro/layer3-science-evidence.json)"), ""]
    lines += [tr("## Additional web, mobile and functional inputs", "## Web・モバイル・関数型からの追加入力"), "",
              tr(f"These three inputs add {len(extra - scientific - embedded - banking)} unique directions from the 4,994 outside the profiles at 9d30847. Each new example was tried against all 82 outputs with two source variants. A match belongs to the named example. In the full matrix ✓² marks a match from a second input example; each language pair counts once.",
                 f"前版9d30847で範囲外だった4,994方向のうち、3つの追加入力で{len(extra - scientific - embedded - banking)}方向が一致しました。各例で元と変更後の2種類を82出力すべてに試しました。全対応表の✓²は追加した例での一致を表し、各言語ペアは1回だけ数えます。"), ""]
    table([tr("Discipline and source", "分野・元の形式"), tr("New outputs", "追加した出力先"), tr("Behavior and boundaries", "振る舞いと境界")],
          [[tr("Web · JavaScript", "Web・JavaScript"), "SQL / XSLT",
            tr("Read all values of a decoded query key. Switching tag to lang changes the selection. Empty input, absent keys, case, repeated keys, empty strings, Unicode and literal + or %2B are preserved according to URLSearchParams.getAll.",
               "デコード済みのクエリから、指定キーの値を出現順に取得。tagとlangを切り替え、キーなし・空文字・大小文字・重複・日本語・文字としての+と%2Bを比較。")],
           [tr("Mobile · Swift", "モバイル・Swift"), "SQL / XPath",
            tr("Compute the zero-based first visible row of a fixed-height list. Negative overscroll yields row 0. At offset 48 a 48-pixel row yields index 1; a 64-pixel row still yields 0. Both signed 32-bit extremes are included.",
               "固定行高のリストで最初に見える行番号を0始まりで計算。負のスクロール位置は0行目。48ピクセルの位置は行高48なら1行目、行高64なら0行目。符号付き32ビットの両端も比較。")],
           [tr("Functional · OCaml", "関数型・OCaml"), "SQL / XSLT",
            tr("Left-fold digits into a rolling checksum modulo 97. With multiplier 7, [1,2,3] yields 66 and [3,2,1] yields 65. With multiplier 11 the same lists yield 49 and 95. The empty list yields 0.",
               "数字列を左から畳み込み、97で割った余りをチェックサムとする。係数7では[1,2,3]と逆順の結果は66と65、係数11では49と95。空列は0。")]])
    lines += [tr("The query input is a sequence of decoded string pairs. Raw URL parsing is outside the probe. The Swift probe covers integer pixel offsets and a fixed row height on a list without a known end. The fold covers up to 128 decimal digits. SQL binds a JSON array or an integer. XML targets receive entries/pair with key and value children, scroll/@offset, or digits/digit. XSLT emits an items/item sequence or one result element.",
                 "クエリの入力はデコード済み文字列のペア列で、生のURLの解析は範囲外です。Swiftは整数ピクセル位置と固定行高から位置を求め、リスト末尾の補正は扱いません。畳み込みは最大128桁です。SQLにはJSON配列または整数を渡します。XMLではentries/pairのkeyとvalue、scroll/@offset、digits/digitを使い、XSLTはitems内のitem列または1つのresult要素を返します。"), "",
              tr("The native source runs in Node.js, Swift or OCaml. SQLite, libxml2 and libxslt execute the generated queries. Each result is checked against the source, Bled and explicit expected values. A third operand and unsupported edits are tested separately. To reproduce with these source tools, CPython 3.12, the ingest extra and lxml 5.4.0 installed, run the two commands below.",
                 "元のコードはNode.js・Swift・OCamlで実行し、生成したクエリはSQLite・libxml2・libxsltで実行します。結果を元の処理系・Bled・明示した期待値と照合し、3番目のオペランドと未対応な書き換えも別に検査します。再測定にはこれらの元の処理系、CPython 3.12、ingest追加パッケージ、lxml 5.4.0を用意します。"), "",
              '```sh', 'python repro/layer3_examples.py --out fresh-inputs.json',
              'python repro/layer3.py --input-evidence fresh-inputs.json', '```', "",
              tr("[Source variants, inputs and oracles](../repro/layer3-input-examples.json) · [Versions, hashes and observations](../repro/layer3-input-evidence.json)",
                 "[元のコード・入力・期待値](../repro/layer3-input-examples.json)・[処理系のバージョン・ハッシュ・実測結果](../repro/layer3-input-evidence.json)"), ""]
    new_routes = {(e["id"], dest) for e in records for dest in ADDITIONS.get(e["kind"], ())
                  if cells[e["id"]][dest] == "✓"}
    lines += [tr("## Earlier expansion of non-predicate outputs", "## 前回追加したしきい値判定以外の出力"), "",
              tr(f"The earlier expansion at 9d30847 moved {len(new_routes)} of the 5,062 directions outside the profiles at 316a61f to matched. Every earlier cell is checked against the matrix at commit 316a61f. New matches are marked ✓+ in the full tables.",
                 f"316a61fで範囲外だった5,062方向のうち、前回の9d30847で{len(new_routes)}方向が一致になりました。以前の全セルの判定をコミット316a61fと照合しています。全対応表では新規一致に✓+を付けました。"), ""]
    table([tr("Discipline", "分野"), tr("New as input", "入力として新規"), tr("New as output", "出力として新規")],
          [[group(i), sum(by_id[a]["group"] == i for a,b in new_routes),
            sum(by_id[b]["group"] == i for a,b in new_routes)] for i in range(1, 14)])
    detail = []
    for i in range(1, 14):
        for kind, targets in ADDITIONS.items():
            srcs = [e["id"] for e in records if e["kind"] == kind and by_id[e["id"]]["group"] == i]
            if srcs:
                detail.append([group(i), ", ".join(by_id[k]["language"] for k in srcs), PURPOSE[kind][ja],
                               ", ".join(by_id[k]["language"] for k in targets),
                               sum((a,b) in new_routes for a in srcs for b in targets)])
    table([tr("Input discipline", "入力分野"), tr("Source", "元の形式"), tr("What is compared", "比較した振る舞い"),
           tr("New targets", "新しい出力先"), tr("Matches", "一致方向数")], detail)
    lines += [tr("The first expansion added outputs for web, mobile and functional formats. The three additional source examples are listed above. The science group gains Fortran output. The original SAS row-filtering example still awaits a native observation.",
                 "前回はWeb・モバイル・関数型分野の出力側を拡張しました。今回の追加入力3件は上表に掲載しています。科学計算ではFortranへの出力が増えました。元のSASの行抽出は実測待ちです。"), "",
              tr("CUDA uses a single race-free block with local indexing. Metal uses grid-wide indexing across workgroups. The generated OpenCL C kernels run on a CPU OpenCL device with explicit group sizes. The ladder output is a Structured Text function compiled by MatIEC. Both use the same domain inputs as the source. Scalar current and derivative are compared at −2, 0 and 3, independently of a time-domain simulation. OpenQASM covers a zero-initialized register and a measurement-index probe.",
                 "CUDAは競合のない1ブロック内の添字、Metalはグリッド全体の添字を使います。生成したOpenCL CはCPUのOpenCL処理系でグループサイズを指定して実行しました。ラダー図から生成したStructured TextはMatIECでコンパイルし、同じ入力を各スキャンで比較しました。電流と初期微分は−2・0・3での観測です。OpenQASMはゼロ初期化したレジスタの測定と添字の境界を扱います。"), "",
              tr("Python and JavaScript expose observe(x) for the additional directions. Scalar SQL uses a bound :x parameter. Free Pascal, OCaml and GNU Fortran execute the generated scalar routines. The generated XSLT returns one item element per selected node, preserving empty strings, order and multiplicity. The reverse first-text operation is a scalar XPath string.",
                 "追加分のPython・JavaScriptはobserve(x)を呼び出します。SQLは:xに値を渡し、スカラー関数の出力はFree Pascal・OCaml・GNU Fortranで実行しました。生成したXSLTは選択したノードごとにitem要素を作り、空文字・順序・重複を保持します。先頭の文字列を取り出す逆向きの変換はXPathで文字列を返します。"), ""]
    meanings = {
        "✓": tr("Emitted bytes executed and source, Bled, output and oracle agreed", "生成コードを実行し、元の処理系・Bled・生成先・期待値が一致"),
        "S": tr("Emitted; source reference unavailable", "生成済み。元の処理系で観測できず"),
        "T": tr("Emitted; target reference unavailable", "生成済み。出力先の処理系で観測できず"),
        "B": tr("Emitted; both references unavailable", "生成済み。元と出力先の両方で観測できず"),
        "–": tr("Outside the target observation or fixed operand profile", "出力先に実装した観測範囲または固定オペランド条件の対象外"),
    }
    table([tr("Code","記号"),tr("Directions","方向数"),tr("Outcome","判定")],
          [[code, counts[code], text] for code, text in meanings.items()])
    same_group = sum(cells[x["id"]][y["id"]] == "✓" for x in rows for y in rows if x["group"] == y["group"])
    lines += [tr(f"Of the matched directions, {same_group} are within one discipline and {counts['✓'] - same_group} cross disciplines. The unit is the structured source import. Raw machine-code disassembly is outside this experiment.",
                 f"一致した方向のうち、同一分野内は{same_group}方向、分野をまたぐものは{counts['✓'] - same_group}方向です。出発点は元のソースを構造化したBledのunitです。機械語からソースを復元する試験は今回の範囲外です。"), ""]
    lines += [tr("## What each comparison covers","## 比較の範囲"), "",
        tr("Each format contributes a primary program, declaration or expression. C, C++, Rust, JavaScript, Swift, OCaml, R, Julia, COBOL and ABAP also contribute a second example. An input is imported once per variant. The writer reads the lowered Bled operation and its operands. Each target has a bounded set of observations. The matrix includes pairs across disciplines when their observation and calling convention match. The three instruction-set examples retain their own input registers.",
           "各形式で表に記載した方言の基本例を使い、C・C++・Rust・JavaScript・Swift・OCaml・R・Julia・COBOL・ABAPでは2つ目の例も使います。2種類の入力をそれぞれ一度Bledに取り込み、同じBledの命令とオペランドから各出力を書き出します。出力形式ごとに扱う振る舞いを定め、分野をまたいでも観測内容と値の受け渡し方が合う組み合わせを試します。3種類のアセンブリでは元の入力レジスタを保持します。"), "",
        tr("The shared integer predicate takes nonnegative signed-32-bit-range amounts. Fixtures compare thresholds 7 and 8 at 0, 6, 7, 8, 9 and 2,147,483,647. The clocked circuit fixture samples q at each clock/data change. The primary SQL, XPath and XSLT fixtures respectively observe sorted IDs with duplicates, strings in document order and the first string. A controller scan, a rendered pixel and a queried row each have their own input and output contract.",
           "整数の条件判定では、符号付き32ビット整数の非負範囲を共通部分とし、しきい値7と8を入力0・6・7・8・9・2,147,483,647で比較します。クロック付き回路ではクロックやデータが変化するたびにqを観測します。基本例では、SQLは重複を含めて整列したID、XPathは文書順の文字列、XSLTは最初の文字列を観測します。制御装置のスキャン、描画した画素、取得した行には、それぞれ専用の入力と期待値があります。"), "",
        tr("Writers accept the listed profile's fixed fields and one varying operand. Integer literals are limited to 1–9, shader scalars to 1.0–9.0, and named signals or prerequisites to the fixture vocabulary. The two tested values per row appear below. Dialects that return a fragment use the native harness from the level-two experiment, such as a testbench, a relation, or a query host. The generated fragment runs without Bled. The Make example uses query mode only. Numeric performance, production migration and behaviors outside these probes remain unmeasured.",
           "各出力は固定したフィールドと可変オペランド1つを扱います。整数リテラルは1～9、シェーダー定数は1.0～9.0、信号名や依存先の名前は各例にある候補に限定しました。実測した2値は下表に示します。生成物が言語の断片である場合、テストベンチ・テーブル・クエリホストなどはレイヤー2と同じものを用意します。生成部分はBledなしで動作します。Makeは更新要否の問い合わせに限定しました。速度、実アプリ全体の移行、例の外の振る舞いは今回の測定範囲外です。"), "",
        tr("The matrix checks the digest of both generated artifacts for each eligible pair, the observation kind and the runtime input digest. Calls with identical target code, target runtime and inputs share an execution. Native output is compared with both Bled variants and the independent boundary oracle. Exchanging the variants must change at least one observation. Results are developer measurements on public fixtures.",
           "生成できた各方向で2種類の生成コードのハッシュ、観測の種類、実行入力のハッシュを照合します。同じ出力コード・同じ処理系・同じ入力なら実行結果を共有します。生成先で得た出力をBledと境界値の期待結果の両方に照合し、変更前後を交換すると少なくとも1つの観測値が異なることも確認します。公開例を使った開発者による測定です。"), "",
        tr("## Reproduce","## 再現手順"), "",
        tr("Install CPython 3.12 and the ingest extra. From the repository root, the first check regenerates all directions in memory and compares both documents with the published native receipts. The last four commands run a small JavaScript-to-Python example.",
           "CPython 3.12を使用します。リポジトリ直下で次を実行すると、全方向のコードを再生成し、保存した実測記録と日英の表に照合できます。最後の4コマンドはJavaScriptの例をPythonに変換し、実行する手順です。"), "",
        '```sh', 'python -m pip install ".[ingest]"', 'python repro/layer3.py',
        '''python -c "from pathlib import Path; Path('fee.js').write_text('function free(amount) { return amount >= 7; }')"''',
        'python -m bled ingest read javascript fee.js -o unit.json',
        'python -m bled ingest export unit.json --to python -o generated.py',
        '''python -I -S -c "import runpy; f = runpy.run_path('generated.py')['free']; print([f(i) for i in (6,7,8)])"''', '```', "",
        tr("For a non-predicate example, export the COBOL decimal field to Python. The probe applies the same rounded assignment used by the COBOL source observer. The three results are 0.00, 0.01 and overflow.",
           "しきい値判定以外では、次の例でCOBOLの十進数フィールドをPythonに書き出せます。COBOL側の観測と同じ丸めを伴う代入を行い、結果は順に0.00、0.01、overflowになります。"), "",
        '```sh',
        """python -c "from pathlib import Path; Path('amount.cob').write_text('01 AMOUNT PIC 9(7)V9(2).', encoding='ascii')" """.strip(),
        'python -m bled ingest read cobol amount.cob -o amount.json',
        'python -m bled ingest export amount.json --to python -o amount.py',
        """python -I -S -c "import runpy; f = runpy.run_path('amount.py')['observe']; print([f(x) for x in ('0.004','0.005','9999999.995')])" """.strip(),
        '```', "",
        tr("For a fresh native run, provision the toolchains in the CI workflow, run the corresponding layer2.py suite and pass its JSON to layer3_evidence.py. Collect the six layer3-*.json artifacts with layer3.py --collect DIR. The published receipts also include CUDA and DAX target runs on the vendor workstation with the recorded layer-two source observations. The CI jobs cover the hosted profiles. See the receipts for runtime versions, input and code hashes and actual outputs.",
           "処理系から再測定する場合はCIと同じ環境でlayer2.pyの対象スイートを実行し、そのJSONをlayer3_evidence.pyに渡します。6組のCI成果物layer3-*.jsonをlayer3.py --collect DIRで集約できます。公開記録には手元のCUDA・DAXでの生成コード実行と、以前同じソースで記録した元の処理系の観測値も含みます。CIはホスト上で利用可能な処理系を担当します。バージョン、入力とコードのハッシュ、実際の出力は実測記録に収録しています。"), "",
        tr("For the additional targets run repro/layer3_domains.py --out extra.json in a host with the listed target tools. CI measures the portable targets, OpenCL and Structured Text in three jobs. Pass their three JSON files to repro/layer3.py --domain-evidence FILE1 FILE2 FILE3. That checker regenerates every selected output, checks both code hashes and the input digest, and compares the target observations to Bled, the source receipts and the boundary oracle.",
           "追加分は対象の処理系を用意し、repro/layer3_domains.py --out extra.jsonで再実行できます。CIは共通の出力先・OpenCL・Structured Textの3組に分けて実行します。3件のJSONをrepro/layer3.py --domain-evidence FILE1 FILE2 FILE3に渡すと、対象コードを再生成し、変更前後のコード・入力のハッシュと、生成先・Bled・元の処理系・期待値を照合します。"), "",
        "[Domain receipts](../repro/layer3-domain-evidence.json) · " +
        "[CI](../.github/workflows/ci.yml) · [JSON](../repro/layer3-evidence.json) · [Inputs](../repro/layer2_inputs.py) · " + tr("[Level 1/2](layer1-inputs.md)", "[レイヤー1・2](layer1-inputs.ja.md)"), "",
        tr("## Matched directions by discipline","## 分野ごとの一致方向数"), "",
        tr("Rows are input disciplines; columns are output disciplines. Cells show matched / attempted.", "縦が入力分野、横が出力分野です。各セルは一致した方向数／試した方向数です。"), ""]
    groups = [[r for r in rows if r["group"] == i] for i in range(1, 14)]
    def tally(a, b):
        return f"{sum(cells[x['id']][y['id']] == '✓' for x in a for y in b)}/{len(a)*len(b)}"
    table([tr("Input / output", "入力／出力"), *range(1, 14)],
          [[str(i) + " " + group(i), *[tally(a,b) for b in groups]] for i,a in enumerate(groups,1)])
    lines += [tr("## Assumptions by discipline", "## 分野ごとに置いた前提"), ""]
    scope = [
        ("The examples observe an amount predicate and JavaScript query-value selection. Network I/O is outside scope.",
         "注文額の条件式とJavaScriptでのクエリ値の取得を観測。ネットワーク入出力は範囲外。"),
        ("Alongside the predicates and single-instruction addition examples, C bitfields, C++ ring indices and Rust byte decoding are checked on three target ISAs. Flags and scratch registers are outside the result comparison.",
         "条件式と1命令の加算に加え、Cのビット抽出・C++のリング位置・Rustのバイト復元を3命令セットで比較。フラグや作業レジスタは結果比較の範囲外。"),
        ("Methods and functions are called directly. The probes do not enter an app lifecycle or UI event loop.",
         "メソッドや関数を直接呼び出す。アプリのライフサイクルと画面のイベント処理は範囲外。"),
        ("COBOL observes rounding on assignment and overflow. RPG and PL/I test decimal representability. Additional profiles compare rounded percentage postings and single-currency ledger totals.",
         "COBOLは代入時の丸めと桁あふれ、RPG・PL/Iは指定桁数で表現できるかを扱う。追加入力例では端数を丸めた金額と通貨別の台帳合計を比較。"),
        ("The examples include scalar predicates and an ordered OCaml left fold. Message order, lazy evaluation of streams and distributed failure are outside the fixtures.",
         "スカラー述語と、OCamlでの順序付き左畳み込みを扱う。メッセージ順序、ストリームの遅延評価、分散処理の障害は範囲外。"),
        ("The R sample quantile and Julia interior stencil add vector inputs alongside the scalar predicates. The SAS table filter has a separate observation.",
         "スカラー述語に加え、Rの分位点とJuliaの内点の二階差分でベクトル入力を観測。SASの行抽出は別の観測項目。"),
        ("Each query has a fixed schema and observation: projected IDs, scalar fees, graph matches or RDF bindings. Order and duplicates follow the per-query oracle.",
         "スキーマを固定。行ID、金額、グラフの一致、RDFの変数束縛を個別に扱い、順序・重複はクエリごとの期待値に従う。"),
        ("Kernel stores distinguish block and grid indexing. Vertex outputs, RGBA pixels and invocation counts are separate observations. Game-script predicates do not run a frame.",
         "カーネルのブロック内添字とグリッド全体の添字を区別。頂点・画素・起動数を個別に観測し、ゲームスクリプトの条件式はフレーム全体を扱わない。"),
        ("Digital circuits use binary, settled clock samples; the analog example uses static current at applied voltages. Delay, X/Z propagation and transients are outside these probes.",
         "デジタル回路は安定後の2値クロック波形、アナログ回路は印加電圧での静的な電流。遅延、X/Zの伝播、過渡応答は範囲外。"),
        ("PLC scans, absolute/relative machine moves and initial derivatives each preserve a different observable. No physical machine is driven.",
         "PLCのスキャン、工作機械の絶対・相対移動、初期状態での時間微分は別々の観測。実機の駆動は範囲外。"),
        ("Boolean results, emitted lines, timestamp-based rebuild decisions and configuration lookups are separate. The Make recipe itself is outside query mode.",
         "真偽値・出力行・タイムスタンプによる更新判定・設定値の取得を区別。Makeのレシピ本体の実行は範囲外。"),
        ("DOM cell state, computed CSS margin, TeX counter values and XML result sequences are observed through their own hosts. Page appearance as a whole is outside scope.",
         "表セルの状態、CSSの計算後の余白、TeXカウンター、XMLの結果列をそれぞれの処理系で観測。ページ全体の見た目は範囲外。"),
        ("Predicates use their stated domains, including Alloy's signed five-bit integers. OpenQASM probes zero-initialized qubits and register bounds. These cases do not establish a general proof or circuit equivalence.",
         "述語ごとの値域を使用し、Alloyは符号付き5ビット整数。OpenQASMはゼロ初期化した量子ビットと添字の境界を確認。一般的な定理や量子回路の等価性は範囲外。"),
    ]
    table([tr("Discipline", "分野"), tr("Observation boundary", "観測の範囲")],
          [[group(i), entry[ja]] for i, entry in enumerate(scope, 1)])
    lines += [tr("## Primary examples and native availability","## 基本例の観測内容と実行環境"), ""]
    limits = {
        "rpg": tr("IBM i ILE RPG packed-decimal reference required", "IBM iのILE RPGでパック十進数の代入と桁あふれを観測する環境が必要"),
        "pli": tr("Enterprise PL/I fixed-decimal reference required", "Enterprise PL/Iで固定小数点の代入と桁あふれを観測する環境が必要"),
        "apex": tr("Authenticated Salesforce sandbox required", "認証済みSalesforceサンドボックスが必要"),
        "sas": tr("SAS batch executable and session required", "SASのバッチ処理系と実行セッションが必要"),
        "vba": tr("No Excel on the hosted runner; earlier desktop Excel declined both macro calls",
                  "CIにExcelがなく、手元の過去の試験でも両方のマクロ呼び出しをExcelが拒否"),
    }
    table([tr("Format","形式"),tr("Dialect","方言"),tr("Operand change","変更前→変更後"),
           tr("Observation","観測内容"),tr("Native runtime or limitation","処理系または制限")],
          [[r["language"], r["dialect"], r["old"] + " → " + r["changed"],
            PURPOSE[e["kind"]][ja], e.get("output_runtime") or limits.get(r["id"], e.get("reason"))]
           for r,e in zip(rows, records, strict=True)])
    def cell_label(source, target):
        status = cells[source][target]
        if status == "✓":
            for matches, mark in ((net_matches, "✓⁶"), (alternate_routes, "✓⁵"), (additional, "✓⁴"), (gained, "✓³"),
                                  (extra, "✓²"), (new_routes, "✓+")):
                if (source, target) in matches:
                    return mark
        return status


    for i, dests in enumerate(groups,1):
        lines += [f"## {i}. " + group(i) + tr(" outputs","への出力"), ""]
        table([tr("Input ↓ / Output →","入力 ↓ ／ 出力 →"), *[d["language"] for d in dests]],
              [[r["language"], *[cell_label(r["id"], d["id"]) for d in dests]] for r in rows])
    document = "\n".join(lines)
    check_matrix_tables(document, rows, cells, ja)
    return document
