# 元の言語からBledに取り込めた範囲

[English](layer1-inputs.md)

各行で元の入力と、値や名前を1か所変えた入力を読み込みました。「確認した構造」には、その値を含む構文と、その中で順番を確認した記号や名前を示しています。保存した結果でも対応する値だけが変わり、元と変更後を取り違えたり、構造を消したりすると検査が失敗することが合格条件です。判定は掲載した例の範囲に限ります。公開した入力による開発者の実測です。第三者による未知の入力での検証は今後の課題です。

レイヤー1は元の構造の取り込み、2は原言語とBledの実行結果の比較、3は生成した他言語コードの単体実行と結果の比較です。4では元のアプリとの接続、5では範囲を決めた上で実負荷・障害・復旧を検証します。この82行の対象はレイヤー1です。RustとCの特定の関数については、別の[送料計算の実験](../repro/discount_shipping.py)でその先も検証しています。

## 再現手順

リポジトリ直下でCPython 3.12を使います。追加パッケージはTree-sitter 0.25.2、文法同梱のlanguage pack 0.9.0、Lark 1.2.2です。各行に使用した読み取り方法を示しました。対象CPUを定めたのはアセンブリ3件です。他の行はCPUに依存しないソース構造を調べています。ベンダー製コンパイラ、商用ライセンス、実機、データベース、回路合成は今回の検査には使っていません。

```sh
python -m pip install ".[ingest]"
python -X utf8 -B repro/layer1.py --check-docs
python -X utf8 -B repro/layer1.py --case cobol --out evidence
python -m bled ingest read cobol evidence/cobol/original.src -o fee.json
python -m bled ingest verify cobol evidence/cobol/original.src fee.json
```

各行のIDを上の `--case cobol` の `cobol` と置き換えると、その行を再現できます。`--out` は両方の全文・取り込み結果・判定を保存します。[全入力](../repro/layer1_cases.json)も参照できます。

Tree-sitterでは構文の種類・順序・文法上の役割と字句、Larkでは個別に実装した限定構文の命令・引数を保存します。XMLでは要素・属性・接続参照を読み、XSLTの対象式はXPathとしても解析します。Pythonには既存のBled flow読み戻しを使います。ソース検査だけでは型の正しさ、ISAの即値の範囲、ベンダーとの互換性、実行結果は確かめられません。

**実測 82 件**。掲載例の合格 82 件、Bled側の取り込み・検査失敗 0 件、環境・依存ツール不足 0 件。

## Web・サーバー

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| JavaScript (ECMAScript) | `function free(amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `javascript` |
| TypeScript | `function free(amount: number): boolean { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `typescript` |
| Python (CPython 3.12 / Bled flow) | `free = amount >= 7` | `flow` · `set free = cmp(amount >= 7)` · `7 → 8` | Bled flow | 合格 | `python` |
| Java | `class Fee { boolean free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `java` |
| C# | `class Fee { bool Free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `csharp` |
| PHP | `<?php function free($amount) { return $amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `php` |
| Ruby | `amount >= 7` | `binary` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `ruby` |
| Go | `func free(amount int) bool { return amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `go` |

## OS・組み込み・低レベル

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | 合格 | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | 合格 | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | 合格 | `riscv` |

## スマホ・デスクトップ

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `pascal` |

## 銀行・基幹業務・企業システム

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | 合格 | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | 合格 | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | 合格 | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `vba` |

## 通信・分散処理・関数型

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | 合格 | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `ocaml` |

## 科学計算・統計

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | 合格 | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `wolfram` |

## データベース・データ分析

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | 合格 | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | 合格 | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | 合格 | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | 合格 | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | 合格 | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | 合格 | `sparql` |

## GPU・映像・ゲーム

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | 合格 | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | 合格 | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | 合格 | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | 合格 | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | 合格 | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | 合格 | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `gdscript` |

## 半導体・電子回路

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | 合格 | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | 合格 | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | 合格 | `verilogams` |

## 工場・工作機械・物理シミュレーション

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | 合格 | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | 合格 | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | 合格 | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | 合格 | `modelica` |

## 運用・自動化・ビルド

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | 合格 | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | 合格 | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | 合格 | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | 合格 | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | 合格 | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | 合格 | `nix` |

## 文書・画面・データ変換

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | 合格 | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | 合格 | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | 合格 | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | 合格 | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | 合格 | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | 合格 | `xquery` |

## 設計検証・論理・量子計算

| 言語・方言 | 試した箇所 | 確認した構造・変更 | 読み取り方法 | 実測 | 再現用ID |
|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | 合格 | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | 合格 | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | 合格 | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | 合格 | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | 合格 | `openqasm` |
