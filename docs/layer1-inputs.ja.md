# 元の言語からの取り込みと実行結果の比較

[English](layer1-inputs.md)

レイヤー1では各行で元の入力と、値や名前を1か所変えた入力を読み込みました。「確認した構造」には、その値を含む構文と、その中で順番を確認した記号や名前を示しています。保存した結果でも対応する値だけが変わり、元と変更後を取り違えたり、構造を消したりすると検査が失敗することが合格条件です。判定は掲載した例の範囲に限ります。公開した入力による開発者の実測です。第三者による未知の入力での検証は今後の課題です。

レイヤー1は元の構造の取り込み、2は原言語とBledの実行結果の比較、3は生成した他言語コードの単体実行と結果の比較です。4では元のアプリとの接続、5では範囲を決めた上で実負荷・障害・復旧を検証します。表の各行にレイヤー1と2の到達範囲を記録しました。RustとCの特定の関数については、別の[送料計算の実験](../repro/discount_shipping.py)でその先も検証しています。

## 再現手順

リポジトリ直下でCPython 3.12を使います。追加パッケージはTree-sitter 0.25.2、文法同梱のlanguage pack 0.9.0、Lark 1.2.2です。各行に使用した読み取り方法を示しました。対象CPUを定めたのはアセンブリ3件です。他の行はCPUに依存しないソース構造を調べています。レイヤー1の検査にはベンダー製コンパイラや実機を使いません。レイヤー2の各参照処理系は下表に記載しています。

```sh
python -m pip install ".[ingest]"
python -X utf8 -B repro/layer1.py --check-docs
python -X utf8 -B repro/layer1.py --case cobol --out evidence
python -m bled ingest read cobol evidence/cobol/original.src -o fee.json
python -m bled ingest verify cobol evidence/cobol/original.src fee.json
```

各行のIDを上の `--case cobol` の `cobol` と置き換えると、その行を再現できます。`--out` は両方の全文・取り込み結果・判定を保存します。[全入力](../repro/layer1_cases.json)も参照できます。

Tree-sitterでは構文の種類・順序・文法上の役割と字句、Larkでは個別に実装した限定構文の命令・引数を保存します。XMLでは要素・属性・接続参照を読み、XSLTの対象式はXPathとしても解析します。Pythonには既存のBled flow読み戻しを使います。ソース検査だけでは型の正しさ、ISAの即値の範囲、ベンダーとの互換性、実行結果は確かめられません。

**レイヤー1実測 82 件**。掲載例の合格 82 件、Bled側の取り込み・検査失敗 0 件、環境・依存ツール不足 0 件。

## レイヤー2の実行比較

**全82件中77件で一致**。CIで再実行した例 75 件、手元の処理系で一致した追加例 2 件、実行結果を比較できなかった例 5 件。

今回の8件はCIで一致 1 件、手元で一致 2 件、引き継ぎ 5 件です。

一致は表に示した処理系と入力についての結果です。Object PascalはFree PascalのDelphiモード、MATLABはGNU Octave、Wolfram LanguageはMathics3、ABAPはabaplintの変換器と実行環境を使いました。これらのベンダー純正処理系での再試験は未実施です。HLSLはglslangでSPIR-Vにコンパイルし、SPIRV-CrossとMesaを通して実際の画素を読みました。MetalはmacOSのデバイスを使用します。

「参照経路未整備」はBledの演算と期待値まで実行でき、独立した元の処理系との比較を実施できていない行です。ラダー図の公開例は、レール出力に必須の端子名を加えて修正しました。元・変更後の両方を通常の比較手順で実行します。

Linux・macOS・Windowsの専用ジョブで元のソースを各言語の処理系に渡し、Bledでは取り込んだ構造から作った命令を実行しました。同じ入力で両方の結果が期待値と一致し、元と変更後を入れ替えると食い違うことを確認します。未対応はBledに実行命令がない例、環境不足は必要なツールを利用できなかった例です。

各行から入力・期待値の組へ移れます。CIで使った全入力、Bled命令の引数、取得できた出力は[CI測定記録](../repro/layer2-results.json)にあります。

Bled側では `bled.source/1` の構造を実行可能な命令に変換します。各行のリンク名が命令の種類です。境界の仕様は公開した入力の範囲です。たとえば回路は0と1、COBOLは符号なし金額の四捨五入、OpenCLはCPU上の1次元カーネルを観測します。Pythonでは元の関数のローカル変数を返す観測用の行を加えます。個々の比較は元アプリ全体を実行する試験ではありません。

CUDAはNVIDIAのNVRTCでソースをコンパイルしてRTX 4090でバッファを読み戻しました。DAXはExcelのMicrosoftデータモデルに実際の注文表を作り、金額で絞り込んでメジャーの結果を取得しました。標準CIにはこのGPUとExcelがありません。CIでは[手元の測定記録](../repro/layer2-vendor-host.json)のソースのハッシュ、入力、両方の出力、変更を入れ替えた場合の不一致を検査します。

同じ手元試験には、WindowsのExcel、対応するNVIDIAドライバーとGPUを使います。Excel VBAではブック内に元の関数を保存して読み直し、既存のOfficeマクロ設定で実行を試みます。Salesforceの実行先は認証済みの検証組織を `BLED_APEX_ORG` に指定します。

```sh
python -m pip install '.[ingest]' cupy-cuda12x==13.6.0 nvidia-cuda-nvrtc-cu12==12.9.86 pyopenvba==3.5.1
python repro/layer2.py --vendor-host --out host.json
```

RPGとPL/Iの引き継ぎ用には、それぞれの元の宣言を含む2本のソースを生成できます。広い桁数の入力を実際に代入し、保持できた値を元の値と比較するプログラムです。IBM iのCRTBNDRPG、またはz/OSのEnterprise PL/Iでのコンパイルと実行が残っています。

```sh
python repro/layer2_vendor.py rpg probes/rpg
python repro/layer2_vendor.py pli probes/pli
python repro/layer2_vendor.py apex probes/apex
```

再現には[CIの参照ツール設定](../.github/workflows/ci.yml)を使います。

```sh
python repro/layer2.py --case sql --out sql-result.json
python repro/layer2.py --suite original --check repro/layer2-results.json --out current.json
```

CI 1回分の6つのファイルからCI記録を更新し、保存済みの手元記録と合わせて表を生成します。個別に再測定する場合は表の右端のIDを `--case` に渡します。

```sh
gh run download RUN_ID --repo kakizawa-k/bled --dir measurements
python repro/layer2.py --combine measurements --out repro/layer2-results.json
python repro/layer1.py --write-docs
```

個別に実行するには、`python repro/layer1.py --case sql --out evidence` で元のSQLを取り出し、`orders.json` に `{"orders":[{"id":"A","amount":7}]}` を保存して、次のコマンドを実行します。出力は `["A"]` です。

```sh
python -m bled ingest observe sql evidence/sql/original.src orders.json
```

## Web・サーバー · L2 8/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| JavaScript (ECMAScript) | `function free(amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Node.js v22.18.0 | `javascript` |
| TypeScript | `function free(amount: number): boolean { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Node.js v22.18.0 | `typescript` |
| Python (CPython 3.12 / Bled flow) | `free = amount >= 7` | `flow` · `set free = cmp(amount >= 7)` · `7 → 8` | Bled flow | 合格 | 一致 · [`predicate`](#predicate) · Python 3.12.16 | `python` |
| Java | `class Fee { boolean free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · openjdk 17.0.21.1 2026-11-17 | `java` |
| C# | `class Fee { bool Free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) | `csharp` |
| PHP | `<?php function free($amount) { return $amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) | `php` |
| Ruby | `amount >= 7` | `binary` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] | `ruby` |
| Go | `func free(amount int) bool { return amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · go version go1.26.11 linux/amd64 | `go` |

## OS・組み込み・低レベル · L2 7/7

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · rustc 1.100.0 (0ef1bc386 2026-11-09) | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNATMAKE 13.3.0 | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `riscv` |

## スマホ・デスクトップ · L2 5/5

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Swift version 6.4.3 (swift-6.4.3-RELEASE) | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Free Pascal 3.2.2 | `pascal` |

## 銀行・基幹業務・企業システム · L2 2/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | 合格 | 一致 · [`rounded`](#rounded) · cobc (GnuCOBOL) 3.1.2.0 | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | 合格 | 参照経路未整備 · [`decimal-fit`](#decimal-fit) · ILE RPGを使えるIBM iがなく、代入試験の2本のソースまで用意 | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | 合格 | 参照経路未整備 · [`decimal-fit`](#decimal-fit) · Enterprise PL/Iを使えるz/OSがなく、代入試験の2本のソースまで用意 | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · abaplint transpiler/runtime 2.14.41 | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 環境不足 · [`predicate`](#predicate) · Salesforce CLI 2.159.7の認証済み組織は0件。元・変更後とも実行先未設定 | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 呼び出し不可 · [`predicate`](#predicate) · Excel VBA 16.0.20625 · Excelは2冊とも開けたが、既存の設定ではどちらのマクロも呼び出せず | `vba` |

## 通信・分散処理・関数型 · L2 7/7

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Erlang/OTP 25 | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Elixir 1.14.0 (compiled with Erlang/OTP 24) | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Clojure 1.11.1 | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · runghc 9.14.1 | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · .NET SDK 11.0.100 | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · The OCaml toplevel, version 4.14.1 | `ocaml` |

## 科学計算・統計 · L2 5/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNU R Rscript (R) version 4.3.3 (2024-02-29) | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · julia version 1.13.4 | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNU Octave, version 8.4.0 | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | 合格 | 環境不足 · [`filter-rows`](#filter-rows) · Base SASのバッチ処理系と利用できるSAS環境がなく、元のDATAステップは未実行 | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · Mathics3 9.0.0 | `wolfram` |

## データベース・データ分析 · L2 8/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`select`](#select) · SQLite 3.45.1 | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | 合格 | 一致 · [`subtract`](#subtract) · Oracle AI Database 26ai Free Release 23.26.4.0.0 | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | 合格 | 一致 · [`subtract`](#subtract) · Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | 合格 | 一致 · [`subtract`](#subtract) · PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | 合格 | 手元で一致 · [`fee`](#fee) · Excel Data Model DAX 16.0.20625 · 標準CIは環境不足 | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`fee`](#fee) · Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`graph-nodes`](#graph-nodes) · Neo4j/5.26.34 | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`bindings`](#bindings) · rdflib 7.1.4 | `sparql` |

## GPU・映像・ゲーム · L2 8/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | 合格 | 手元で一致 · [`block-store`](#block-store) · NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 · 標準CIは環境不足 | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | 合格 | 一致 · [`store`](#store) · Portable Computing Language 5.0+debian (CPU) | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | 合格 | 一致 · [`position`](#position) · moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | 合格 | 一致 · [`pixel`](#pixel) · moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`invocations`](#invocations) · wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | 合格 | 一致 · [`grid-store`](#grid-store) · Metal / Apple Paravirtual device / 26.7.2 | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Godot 4.4.1.stable.official.49a5bc7b6 | `gdscript` |

## 半導体・電子回路 · L2 4/4

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | 合格 | 一致 · [`current`](#current) · OpenVAF-Reloaded v24.0.2mob (CI release) / ngspice-45.2 : Circuit level simulation program | `verilogams` |

## 工場・工作機械・物理シミュレーション · L2 4/4

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | 合格 | 一致 · [`rung`](#rung) · Beremiz 1.5.1 + MatIEC dd35fae5004b | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | 合格 | 一致 · [`move`](#move) · pygcode 0.2.1 | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | 合格 | 一致 · [`derivative`](#derivative) · OpenModelica 1.25.3 | `modelica` |

## 運用・自動化・ビルド · L2 8/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`echo-if`](#echo-if) · GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · PowerShell 7.6.10 | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Perl v5.38.2 | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`awk`](#awk) · GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | 合格 | 一致 · [`outdated`](#outdated) · GNU Make 4.3 | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`variable`](#variable) · cmake version 3.31.6 | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`attribute`](#attribute) · dep	github.com/hashicorp/hcl/v2	v2.23.0	h1:Fphj1/gCylPxHutVSEOf2fBOh1VE4AuLV7+kbJf3qos= | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`attribute`](#attribute) · nix-instantiate (Nix) 2.18.1 | `nix` |

## 文書・画面・データ変換 · L2 6/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`cell`](#cell) · jsdom 26.1.0 | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`margin`](#margin) · jsdom 26.1.0 | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`counter`](#counter) · pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | 合格 | 一致 · [`first-text`](#first-text) · libxslt 1.1.43 | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`nodes`](#nodes) · libxml2 2.13.8 | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | 合格 | 一致 · [`nodes`](#nodes) · BaseX 10.5-1 | `xquery` |

## 設計検証・論理・量子計算 · L2 5/5

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · tla2tools-1.7.4.jar sha256 936a262061c91469 | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`bounded-predicate`](#bounded-predicate) · alloy-6.2.0.jar sha256 6037cbeee0e8423c | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · SWI-Prolog version 9.0.4 for x86_64-linux | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | 合格 | 一致 · [`quantum`](#quantum) · amazon-braket-default-simulator 1.32.0 | `openqasm` |

## 観測ごとの入力と期待値

### predicate

各整数に対する真偽値

入力 `[0,6,7,8,9,2147483647]`

期待値（元 → 変更後） `[false,false,true,true,true,true]` → `[false,false,false,true,true,true]`

### add32

組み立てた1命令の実行後のレジスタ値と32ビットの桁あふれ

入力 `[{"eax":0,"w1":0,"a1":0},{"eax":1,"w1":1,"a1":1},{"eax":4294967287,"w1":4294967287,"a1":4294967287},{"eax":4294967288,"w1":4294967288,"a1":4294967288},{"eax":4294967289,"w1":4294967289,"a1":4294967289},{"eax":4294967295,"w1":4294967295,"a1":4294967295}]`

期待値（元 → 変更後） `[7,8,4294967294,4294967295,0,6]` → `[8,9,4294967295,0,1,7]`

### rounded

符号なし金額の四捨五入結果または桁あふれ

入力 `["0","0.004","0.005","12.345","9999999.994","9999999.995","10000000.00","99999999.995"]`

期待値（元 → 変更後） `["0.00","0.00","0.01","12.35","9999999.99","overflow","overflow","overflow"]` → `["0.00","0.00","0.01","12.35","9999999.99","10000000.00","10000000.00","overflow"]`

### decimal-fit

宣言された総桁数・小数桁数で正負の値を丸めず表現できるか

入力 `["0","-99999.99","100000.00","999999.99","1000000","0.001"]`

期待値（元 → 変更後） `[true,true,false,false,false,false]` → `[true,true,true,true,false,false]`

### filter-rows

DATAステップの条件に該当する行

入力 `[[],[{"id":"D","amount":6},{"id":"A","amount":7},{"id":"C","amount":8},{"id":"B","amount":null}]]`

期待値（元 → 変更後） `[[],[{"id":"A","amount":7},{"id":"C","amount":8}]]` → `[[],[{"id":"C","amount":8}]]`

### select

抽出した行IDを重複も含めて整列

入力 `[{"orders":[]},{"orders":[{"id":"A","amount":7},{"id":"D","amount":6},{"id":"B","amount":8},{"id":"A","amount":7},{"id":"E","amount":9},{"id":"Z","amount":null}]}]`

期待値（元 → 変更後） `[[],["A","A","B","E"]]` → `[[],["B","E"]]`

### subtract

手続き型クエリが返した整数または代入した値

入力 `[-1,0,6,7,8]`

期待値（元 → 変更後） `[-8,-7,-1,0,1]` → `[-9,-8,-2,-1,0]`

### fee

境界額で条件分岐した後の料金

入力 `[0,6,7,8,9]`

期待値（元 → 変更後） `[6,6,0,0,0]` → `[6,6,6,0,0]`

### graph-nodes

一致したOrderノードのIDを整列

入力 `[[],[{"id":"D","amount":6},{"id":"A","amount":7},{"id":"C","amount":8},{"id":"B","amount":null}]]`

期待値（元 → 変更後） `[[],["A","C"]]` → `[[],["C"]]`

### bindings

条件に合うRDF主語を解の重複も含めて整列

入力 `[[],[["urn:a","urn:amount",7],["urn:a","urn:amount",8],["urn:b","urn:amount",6],["urn:c","urn:other",9],["urn:a","urn:amount",8]]]`

期待値（元 → 変更後） `[[],["urn:a","urn:a"]]` → `[[],["urn:a"]]`

### block-store

CUDAの1ブロックを起動した後のバッファ全体

入力 `[{"buffer":[1,2,3,4],"lanes":1,"groups":1},{"buffer":[9,3,-1,4,2],"lanes":2,"groups":1}]`

期待値（元 → 変更後） `[[7,2,3,4],[7,7,-1,4,2]]` → `[[8,2,3,4],[8,8,-1,4,2]]`

### store

CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ

入力 `[{"buffer":[1,-1,0,4],"offset":0,"count":1},{"buffer":[-3,1,2,4],"offset":1,"count":3}]`

期待値（元 → 変更後） `[[7,-1,0,4],[-3,7,7,7]]` → `[[8,-1,0,4],[-3,8,8,8]]`

### position

投入した頂点ごとのgl_Positionを4成分で取得

入力 `[1,2]`

期待値（元 → 変更後） `[[[7.0,7.0,7.0,7.0]],[[7.0,7.0,7.0,7.0],[7.0,7.0,7.0,7.0]]]` → `[[[8.0,8.0,8.0,8.0]],[[8.0,8.0,8.0,8.0],[8.0,8.0,8.0,8.0]]]`

### pixel

コンパイルしたHLSLが実際に描画した浮動小数点RGBA画素

入力 `[1,2]`

期待値（元 → 変更後） `[[[7.0,0.0,0.0,1.0]],[[7.0,0.0,0.0,1.0],[7.0,0.0,0.0,1.0]]]` → `[[[8.0,0.0,0.0,1.0]],[[8.0,0.0,0.0,1.0],[8.0,0.0,0.0,1.0]]]`

### invocations

元のWGSLを起動し、観測用のカウンターを加えた版で呼び出し数を測定

入力 `[0,1,3]`

期待値（元 → 変更後） `[0,7,21]` → `[0,8,24]`

### grid-store

Metalのカーネル実行後の共有バッファ全体

入力 `[{"buffer":[1,2,3,4],"lanes":1,"groups":1},{"buffer":[9,3,-1,4,2],"lanes":2,"groups":2}]`

期待値（元 → 変更後） `[[7,2,3,4],[7,7,7,7,2]]` → `[[8,2,3,4],[8,8,8,8,2]]`

### edge

クロック・信号の各変化が落ち着いた時点の出力q

入力 `[[{"clk":1,"d":0,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":1,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":0,"alt":1},{"clk":1,"d":0,"alt":0}]]`

期待値（元 → 変更後） `[[0,0,0,1,1,0]]` → `[[1,1,1,0,0,0]]`

### current

端子に直流電圧を印加したときの素子電流

入力 `[-2,0,3]`

期待値（元 → 変更後） `[-14,0,21]` → `[-16,0,24]`

### rung

接点の入力を順に切り替えたときのコイル出力

入力 `[[{"Start":false,"Enable":true},{"Start":true,"Enable":false},{"Start":true,"Enable":true}]]`

期待値（元 → 変更後） `[[{"Motor":false},{"Motor":true},{"Motor":true}]]` → `[[{"Motor":true},{"Motor":false},{"Motor":true}]]`

### move

絶対座標・相対座標での移動後のX・Y・送り速度

入力 `[{"mode":"G90","x":5,"y":-2},{"mode":"G91","x":-7,"y":3}]`

期待値（元 → 変更後） `[[7,-2,120],[0,3,120]]` → `[[8,-2,120],[1,3,120]]`

### derivative

指定した初期状態における時間微分

入力 `[-2,0,3]`

期待値（元 → 変更後） `[-14,0,21]` → `[-16,0,24]`

### echo-if

各整数で標準出力に出る行

入力 `[0,6,7,8,9,2147483647]`

期待値（元 → 変更後） `[[],[],["free"],["free"],["free"],["free"]]` → `[[],[],[],["free"],["free"],["free"]]`

### awk

条件を満たす行から取り出したフィールド

入力 `[[],["D 6","A 7","B 8","A 7"]]`

期待値（元 → 変更後） `[[],["A","B","A"]]` → `[[],["B"]]`

### outdated

GNU makeが時刻から再ビルドを要すると判断するか

入力 `[{"input":1,"source":1},{"build":2,"input":2,"source":2},{"build":2,"input":3,"source":1},{"build":2,"input":1,"source":3}]`

期待値（元 → 変更後） `[true,false,true,false]` → `[true,false,false,true]`

### variable

CMakeの変数名で取得した文字列または未定義

入力 `["WORKERS","workers","missing"]`

期待値（元 → 変更後） `["7",null,null]` → `["8",null,null]`

### attribute

属性名から取得した数値と未定義名

入力 `["WORKERS","workers","missing"]`

期待値（元 → 変更後） `[null,7,null]` → `[null,8,null]`

### cell

行・セル番号でDOMを引き、結合列数と文字列またはnullを取得

入力 `[[0,0],[0,1],[1,0]]`

期待値（元 → 変更後） `[[7,"Total"],null,null]` → `[[8,"Total"],null,null]`

### margin

クラス一致とインライン指定を含む左余白の計算値（CSSピクセル）

入力 `[{"classes":[],"base":2},{"classes":["fee","big"],"base":2},{"classes":["fee"],"base":2,"inline":11}]`

期待値（元 → 変更後） `[2,7,11]` → `[2,8,11]`

### counter

指定分を加減した後の節カウンターの値

入力 `[-8,-1,0,1]`

期待値（元 → 変更後） `[-1,6,7,8]` → `[0,7,8,9]`

### first-text

ルートテンプレートが出力する文字列

入力 `["<orders/>","<orders><order amount=\"7\">A</order><order>B</order><other amount=\"9\">X</other><order amount=\"8\">C</order></orders>","<orders><order amount='8'> A &amp; B </order></orders>"]`

期待値（元 → 変更後） `["","A"," A & B "]` → `["","C"," A & B "]`

### nodes

選択した要素の文字列値を文書順で取得

入力 `["<orders/>","<orders><order amount=\"7\">A</order><order>B</order><other amount=\"9\">X</other><order amount=\"8\">C</order></orders>","<orders><order amount='8'> A &amp; B </order></orders>"]`

期待値（元 → 変更後） `[[],["A","C"],[" A & B "]]` → `[[],["C"],[" A & B "]]`

### bounded-predicate

符号付き5ビット整数を与えたときに述語が成立するか

入力 `[-16,6,7,8,15]`

期待値（元 → 変更後） `[false,false,true,true,true]` → `[false,false,false,true,true]`

### quantum

元のq[0]測定結果と、指定番号の量子ビットを追加で測定した結果

入力 `[6,7,8]`

期待値（元 → 変更後） `[[0,0],[0,"out-of-range"],[0,"out-of-range"]]` → `[[0,0],[0,0],[0,"out-of-range"]]`
