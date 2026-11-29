"""Render the two published layer-one tables from the same measured rows."""
from collections import Counter
import layer2_docs
from bled.ingest import backend

GROUPS = [
    ("Web and servers", "Web・サーバー"), ("OS and embedded", "OS・組み込み・低レベル"),
    ("Mobile and desktop", "スマホ・デスクトップ"), ("Enterprise", "銀行・基幹業務・企業システム"),
    ("Distributed and functional", "通信・分散処理・関数型"), ("Science and statistics", "科学計算・統計"),
    ("Databases and analytics", "データベース・データ分析"), ("GPU and games", "GPU・映像・ゲーム"),
    ("Electronics", "半導体・電子回路"), ("Industrial", "工場・工作機械・物理シミュレーション"),
    ("Operations and build", "運用・自動化・ビルド"), ("Documents and transformation", "文書・画面・データ変換"),
    ("Verification, logic and quantum", "設計検証・論理・量子計算"),
]

INTRO_EN = """# Source import and execution comparisons

[日本語](layer1-inputs.ja.md)

At level 1, each row measures one source fragment and a second version with one changed operand. The structure column names the enclosing grammar node (or Bled flow operation) and the tokens checked in order inside it. The saved unit must change in exactly one operand. The checker must reject both exchanged units and an erased tree. A pass applies to these inputs. This is a reproducible author measurement with public inputs. Independent blind verification is outstanding.

Level 1 covers importing structure. Level 2 compares execution in the original language and Bled. Level 3 also runs independently generated code. Level 4 reconnects it to the application. Level 5 tests migration under real load, failure and recovery within a defined scope. This matrix keeps the level 1 measurements and records the level 2 result for each row. The separate [shipping example](../repro/discount_shipping.py) tests further stages for a specific Rust/C function.

## Reproduce

From the repository root, use CPython 3.12. The optional extra pins Tree-sitter 0.25.2, the offline language pack 0.9.0 and Lark 1.2.2. Each row names its parser. Only the three assembly rows target a CPU instruction set. All other rows check source structure independently of CPU. The level 1 checks do not invoke vendor compilers or devices. The level 2 reference tools are listed below.

"""
INTRO_JA = """# 元の言語からの取り込みと実行結果の比較

[English](layer1-inputs.md)

レイヤー1では各行で元の入力と、値や名前を1か所変えた入力を読み込みました。「確認した構造」には、その値を含む構文と、その中で順番を確認した記号や名前を示しています。保存した結果でも対応する値だけが変わり、元と変更後を取り違えたり、構造を消したりすると検査が失敗することが合格条件です。判定は掲載した例の範囲に限ります。公開した入力による開発者の実測です。第三者による未知の入力での検証は今後の課題です。

レイヤー1は元の構造の取り込み、2は原言語とBledの実行結果の比較、3は生成した他言語コードの単体実行と結果の比較です。4では元のアプリとの接続、5では範囲を決めた上で実負荷・障害・復旧を検証します。表の各行にレイヤー1と2の到達範囲を記録しました。RustとCの特定の関数については、別の[送料計算の実験](../repro/discount_shipping.py)でその先も検証しています。

## 再現手順

リポジトリ直下でCPython 3.12を使います。追加パッケージはTree-sitter 0.25.2、文法同梱のlanguage pack 0.9.0、Lark 1.2.2です。各行に使用した読み取り方法を示しました。対象CPUを定めたのはアセンブリ3件です。他の行はCPUに依存しないソース構造を調べています。レイヤー1の検査にはベンダー製コンパイラや実機を使いません。レイヤー2の各参照処理系は下表に記載しています。

"""
COMMANDS = """```sh
python -m pip install ".[ingest]"
python -X utf8 -B repro/layer1.py --check-docs
python -X utf8 -B repro/layer1.py --case cobol --out evidence
python -m bled ingest read cobol evidence/cobol/original.src -o fee.json
python -m bled ingest verify cobol evidence/cobol/original.src fee.json
```
"""
METHODS = {
    "tree-sitter": "Tree-sitter", "fragment": "Lark", "bled-flow": "Bled flow", "xml": "XML",
}


def render(results, ja):
    counts = Counter(status for _, status, _ in results)
    lines = [(INTRO_JA if ja else INTRO_EN) + COMMANDS]
    if ja:
        lines.extend([
            "各行のIDを上の `--case cobol` の `cobol` と置き換えると、その行を再現できます。"
            "`--out` は両方の全文・取り込み結果・判定を保存します。[全入力](../repro/layer1_cases.json)も参照できます。",
            "Tree-sitterでは構文の種類・順序・文法上の役割と字句、Larkでは個別に実装した限定構文の命令・引数を保存します。"
            "XMLでは要素・属性・接続参照を読み、XSLTの対象式はXPathとしても解析します。Pythonには既存のBled flow読み戻しを使います。"
            "ソース検査だけでは型の正しさ、ISAの即値の範囲、ベンダーとの互換性、実行結果は確かめられません。",
            f"**レイヤー1実測 {len(results)} 件**。掲載例の合格 {counts['PASS']} 件、Bled側の取り込み・検査失敗 {counts['FAIL']} 件、環境・依存ツール不足 {counts['ENV']} 件。"])
    else:
        lines.extend([
            "Substitute any row ID for `cobol` in `--case cobol` above. `--out` saves both sources, both units and the verdict. "
            "The [fixture inventory](../repro/layer1_cases.json) contains the full inputs.",
            "Tree-sitter preserves grammar kinds, order, fields and lexemes. Lark reads individually defined fragments. "
            "XML preserves elements, attributes and connection references. XSLT value selection also passes through the XPath parser. "
            "Python uses the existing Bled flow reader. The structural check alone does not establish type correctness, ISA immediate ranges, vendor compatibility or execution.",
            f"**Level 1 measured {len(results)}.** {counts['PASS']} sample passes, {counts['FAIL']} Bled import/check failures, {counts['ENV']} unavailable toolchains."])
    record = layer2_docs.evidence([r["id"] for r, _, _ in results])
    lines.extend(layer2_docs.section(record, ja))
    behavioral = {r["id"]: r for r in record["cases"]}
    group = None
    for row, status, detail in results:
        if group != row["group"]:
            group = row["group"]
            members = [r["id"] for r, _, _ in results if r["group"] == group]
            passed = sum(behavioral[key]["status"] in ("PASS", "LOCAL_PASS") for key in members)
            lines.extend([f"## {GROUPS[group-1][ja]} · L2 {passed}/{len(members)}",
                ("| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |" if ja else
                 "| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |"),
                "|---|---|---|---|---|---|---|"])
        snippet = next(line.strip() for line in row["source"].splitlines() if "~" in line)
        if row["id"] == "ladder":
            snippet = "<variable>~</variable>"
        elif row["id"] == "xslt":
            snippet = '<xsl:value-of select="/orders/order[@amount &gt;= ~]"/>'
        tokens = " ".join(row["tokens"]) if row["id"] != "python" else "set free = cmp(amount >= ~)"
        op = tokens.replace("~", row["old"])
        structure = f"`{row['scope']}` · `{op}` · `{row['old']} → {row['changed']}`"
        label = row["language"] if row["dialect"] == row["language"] else f"{row['language']} ({row['dialect']})"
        reader = METHODS[backend(row["id"])]
        if row["id"] == "xslt":
            reader += " + Lark"
        result = {"PASS": "合格", "FAIL": "失敗", "ENV": "環境不足"}.get(status, status) if ja else status
        if detail:
            result += " " + detail.replace("|", "\\|")
        lines.append(f"| {label} | `{snippet.replace('~', row['old'])}` | {structure} | {reader} | {result} | {layer2_docs.cell(behavioral[row['id']], ja)} | `{row['id']}` |")
    lines.extend(layer2_docs.appendix(record, ja))
    output = []
    for line in lines:
        if output and not (line.startswith("|") and output[-1].startswith("|")):
            output.append("")
        output.append(line.rstrip())
    return "\n".join(output) + "\n"
