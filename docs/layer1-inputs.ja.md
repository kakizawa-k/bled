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

一致 43 · Bled未対応 39 · 環境不足 0 · 不一致 0 · 実行エラー 0

Ubuntu 24.04のCIで元のソースを各言語の処理系に渡し、Bledでは取り込んだ構造から作った命令を実行しました。同じ入力で両方の結果が期待値と一致し、元と変更後を入れ替えると食い違うことを確認します。未対応はBledに実行命令がない例、環境不足は必要なツールを利用できなかった例です。

各行から入力・期待値の組へ移れます。「一致」は両処理系でその出力を実測した判定です。全入力・各行のBled命令の引数・両処理系の実際の出力は[測定記録](../repro/layer2-results.json)にあります。

Bled側では `bled.source/1` の構造を実行可能な命令に変換します。各行のリンク名が命令の種類です。境界の仕様は公開した入力の範囲です。たとえば回路は0と1、COBOLは符号なし金額の四捨五入、OpenCLはCPU上の1次元カーネルを観測します。Pythonでは元の関数のローカル変数を返す観測用の行を加えます。個々の比較は元アプリ全体を実行する試験ではありません。

再現には[CIの参照ツール設定](../.github/workflows/ci.yml)を使います。

```sh
python repro/layer2.py --case sql --out sql-result.json
python repro/layer2.py --check repro/layer2-results.json --out current.json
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

## OS・組み込み・低レベル · L2 6/7

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · rustc 1.100.0 (0ef1bc386 2026-11-09) | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | 合格 | 一致 · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `riscv` |

## スマホ・デスクトップ · L2 2/5

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Swift version 6.4.3 (swift-6.4.3-RELEASE) | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `pascal` |

## 銀行・基幹業務・企業システム · L2 1/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | 合格 | 一致 · [`rounded`](#rounded) · cobc (GnuCOBOL) 3.1.2.0 | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | 合格 | Bled未対応 · 固定小数点の代入・丸め・桁あふれ（参照実行なし） | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | 合格 | Bled未対応 · 固定小数点の代入・丸め・桁あふれ（参照実行なし） | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 条件による制御または代入結果（参照実行なし） | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 条件による制御または代入結果（参照実行なし） | `vba` |

## 通信・分散処理・関数型 · L2 3/7

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Erlang/OTP 25 | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Clojure 1.11.1 | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · The OCaml toplevel, version 4.14.1 | `ocaml` |

## 科学計算・統計 · L2 3/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · GNU R Rscript (R) version 4.3.3 (2024-02-29) | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · julia version 1.13.4 | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 選択された行・変数・要素（参照実行なし） | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `wolfram` |

## データベース・データ分析 · L2 3/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`select`](#select) · SQLite 3.45.1 | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 計算して返す値または代入結果（参照実行なし） | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 計算して返す値または代入結果（参照実行なし） | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | 合格 | 一致 · [`subtract`](#subtract) · PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 計算して返す値または代入結果（参照実行なし） | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 計算して返す値または代入結果（参照実行なし） | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 選択された行・変数・要素（参照実行なし） | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`bindings`](#bindings) · rdflib 7.1.4 | `sparql` |

## GPU・映像・ゲーム · L2 2/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · スレッドごとのバッファ書き込み（参照実行なし） | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | 合格 | 一致 · [`store`](#store) · Portable Computing Language 5.0+debian (CPU) | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | 合格 | Bled未対応 · シェーダー出力または起動時のグループサイズ（参照実行なし） | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | 合格 | Bled未対応 · シェーダー出力または起動時のグループサイズ（参照実行なし） | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · シェーダー出力または起動時のグループサイズ（参照実行なし） | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | 合格 | Bled未対応 · スレッドごとのバッファ書き込み（参照実行なし） | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `gdscript` |

## 半導体・電子回路 · L2 3/4

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | 合格 | 一致 · [`edge`](#edge) · GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | 合格 | Bled未対応 · 印加した電圧に対する電流（参照実行なし） | `verilogams` |

## 工場・工作機械・物理シミュレーション · L2 1/4

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | 合格 | Bled未対応 · 各スキャンのコイル状態（参照実行なし） | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · 条件による制御または代入結果（参照実行なし） | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | 合格 | 一致 · [`move`](#move) · pygcode 0.2.1 | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | 合格 | Bled未対応 · 時間経過に対する状態（参照実行なし） | `modelica` |

## 運用・自動化・ビルド · L2 5/8

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`echo-if`](#echo-if) · GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · PowerShell 7.6.10 | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`predicate`](#predicate) · Perl v5.38.2 | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`awk`](#awk) · GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | 合格 | 一致 · [`outdated`](#outdated) · GNU Make 4.3 | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · 評価後の変数・属性の値（参照実行なし） | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · 評価後の変数・属性の値（参照実行なし） | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | Bled未対応 · 評価後の変数・属性の値（参照実行なし） | `nix` |

## 文書・画面・データ変換 · L2 5/6

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`cell`](#cell) · jsdom 26.1.0 | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`margin`](#margin) · jsdom 26.1.0 | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | 合格 | 一致 · [`counter`](#counter) · pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | 合格 | 一致 · [`first-text`](#first-text) · libxslt 1.1.43 | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`nodes`](#nodes) · libxml2 2.13.8 | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | 合格 | Bled未対応 · 選択された行・変数・要素（参照実行なし） | `xquery` |

## 設計検証・論理・量子計算 · L2 1/5

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | L1 | L2・観測・参照処理系 | 再現用ID |
|---|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | 合格 | 一致 · [`predicate`](#predicate) · SWI-Prolog version 9.0.4 for x86_64-linux | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | 合格 | Bled未対応 · しきい値判定の真偽（参照実行なし） | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | 合格 | Bled未対応 · レジスタ幅と測定結果（参照実行なし） | `openqasm` |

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

### select

抽出した行IDを重複も含めて整列

入力 `[{"orders":[]},{"orders":[{"id":"A","amount":7},{"id":"D","amount":6},{"id":"B","amount":8},{"id":"A","amount":7},{"id":"E","amount":9},{"id":"Z","amount":null}]}]`

期待値（元 → 変更後） `[[],["A","A","B","E"]]` → `[[],["B","E"]]`

### subtract

PL/pgSQL関数が返した整数

入力 `[-1,0,6,7,8]`

期待値（元 → 変更後） `[-8,-7,-1,0,1]` → `[-9,-8,-2,-1,0]`

### bindings

条件に合うRDF主語を解の重複も含めて整列

入力 `[[],[["urn:a","urn:amount",7],["urn:a","urn:amount",8],["urn:b","urn:amount",6],["urn:c","urn:other",9],["urn:a","urn:amount",8]]]`

期待値（元 → 変更後） `[[],["urn:a","urn:a"]]` → `[[],["urn:a"]]`

### store

CPUでOpenCLを1次元実行し、範囲外の要素も含めて確認したバッファ

入力 `[{"buffer":[1,-1,0,4],"offset":0,"count":1},{"buffer":[-3,1,2,4],"offset":1,"count":3}]`

期待値（元 → 変更後） `[[7,-1,0,4],[-3,7,7,7]]` → `[[8,-1,0,4],[-3,8,8,8]]`

### edge

クロック・信号の各変化が落ち着いた時点の出力q

入力 `[[{"clk":1,"d":0,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":1,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":0,"alt":1},{"clk":1,"d":0,"alt":0}]]`

期待値（元 → 変更後） `[[0,0,0,1,1,0]]` → `[[1,1,1,0,0,0]]`

### move

絶対座標・相対座標での移動後のX・Y・送り速度

入力 `[{"mode":"G90","x":5,"y":-2},{"mode":"G91","x":-7,"y":3}]`

期待値（元 → 変更後） `[[7,-2,120],[0,3,120]]` → `[[8,-2,120],[1,3,120]]`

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
