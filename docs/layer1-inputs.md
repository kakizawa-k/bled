# Source import and execution comparisons

[日本語](layer1-inputs.ja.md)

At level 1, each row measures one source fragment and a second version with one changed operand. The structure column names the enclosing grammar node (or Bled flow operation) and the tokens checked in order inside it. The saved unit must change in exactly one operand. The checker must reject both exchanged units and an erased tree. A pass applies to these inputs. This is a reproducible author measurement with public inputs. Independent blind verification is outstanding.

Level 1 covers importing structure. Level 2 compares execution in the original language and Bled. Level 3 also runs independently generated code. Level 4 reconnects it to the application. Level 5 tests migration under real load, failure and recovery within a defined scope. This matrix keeps the level 1 measurements and records the level 2 result for each row. The separate [shipping example](../repro/discount_shipping.py) tests further stages for a specific Rust/C function.

## Reproduce

From the repository root, use CPython 3.12. The optional extra pins Tree-sitter 0.25.2, the offline language pack 0.9.0 and Lark 1.2.2. Each row names its parser. Only the three assembly rows target a CPU instruction set. All other rows check source structure independently of CPU. The level 1 checks do not invoke vendor compilers or devices. The level 2 reference tools are listed below.

```sh
python -m pip install ".[ingest]"
python -X utf8 -B repro/layer1.py --check-docs
python -X utf8 -B repro/layer1.py --case cobol --out evidence
python -m bled ingest read cobol evidence/cobol/original.src -o fee.json
python -m bled ingest verify cobol evidence/cobol/original.src fee.json
```

Substitute any row ID for `cobol` in `--case cobol` above. `--out` saves both sources, both units and the verdict. The [fixture inventory](../repro/layer1_cases.json) contains the full inputs.

Tree-sitter preserves grammar kinds, order, fields and lexemes. Lark reads individually defined fragments. XML preserves elements, attributes and connection references. XSLT value selection also passes through the XPath parser. Python uses the existing Bled flow reader. The structural check alone does not establish type correctness, ISA immediate ranges, vendor compatibility or execution.

**Level 1 measured 82.** 82 sample passes, 0 Bled import/check failures, 0 unavailable toolchains.

## Level 2 execution comparisons

PASS 43 · UNSUPPORTED 39 · ENV 0 · MISMATCH 0 · ERROR 0

On Ubuntu 24.04 CI the reference tool runs the original source and Bled executes an operation derived from its imported unit. Both versions must match the independent expected outputs. Exchanging the versions must produce a discrepancy. UNSUPPORTED means no executable Bled lowering. ENV means a required tool was unavailable.

Each entry links to its input and expected vectors. PASS records an observed match on both engines. The [measurement record](../repro/layer2-results.json) contains the inputs, Bled operation arguments and both actual vectors per row.

Bled lowers the imported `bled.source/1` structure to the operation linked in each row. The input vectors bound the claim. Examples include binary circuit signals, unsigned COBOL rounded assignment, and a one-dimensional OpenCL kernel on a CPU. The Python reference returns a local variable through an appended observation line. Application integration is outside this measurement.

Use the [CI reference tool setup](../.github/workflows/ci.yml) for full reproduction.

```sh
python repro/layer2.py --case sql --out sql-result.json
python repro/layer2.py --check repro/layer2-results.json --out current.json
```

For a CLI example, extract the original SQL using `python repro/layer1.py --case sql --out evidence`, save `{"orders":[{"id":"A","amount":7}]}` as `orders.json`, and run the command below. The result is `["A"]`.

```sh
python -m bled ingest observe sql evidence/sql/original.src orders.json
```

## Web and servers · L2 8/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| JavaScript (ECMAScript) | `function free(amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Node.js v22.18.0 | `javascript` |
| TypeScript | `function free(amount: number): boolean { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Node.js v22.18.0 | `typescript` |
| Python (CPython 3.12 / Bled flow) | `free = amount >= 7` | `flow` · `set free = cmp(amount >= 7)` · `7 → 8` | Bled flow | PASS | PASS · [`predicate`](#predicate) · Python 3.12.16 | `python` |
| Java | `class Fee { boolean free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · openjdk 17.0.21.1 2026-11-17 | `java` |
| C# | `class Fee { bool Free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) | `csharp` |
| PHP | `<?php function free($amount) { return $amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) | `php` |
| Ruby | `amount >= 7` | `binary` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] | `ruby` |
| Go | `func free(amount int) bool { return amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · go version go1.26.11 linux/amd64 | `go` |

## OS and embedded · L2 6/7

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · rustc 1.100.0 (0ef1bc386 2026-11-09) | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `riscv` |

## Mobile and desktop · L2 2/5

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Swift version 6.4.3 (swift-6.4.3-RELEASE) | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `pascal` |

## Enterprise · L2 1/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | PASS | PASS · [`rounded`](#rounded) · cobc (GnuCOBOL) 3.1.2.0 | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | PASS | UNSUPPORTED · fixed-point assignment, rounding and overflow (reference unrun) | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | PASS | UNSUPPORTED · fixed-point assignment, rounding and overflow (reference unrun) | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · guard or assigned result (reference unrun) | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · guard or assigned result (reference unrun) | `vba` |

## Distributed and functional · L2 3/7

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Erlang/OTP 25 | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Clojure 1.11.1 | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · threshold result (reference unrun) | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · The OCaml toplevel, version 4.14.1 | `ocaml` |

## Science and statistics · L2 3/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNU R Rscript (R) version 4.3.3 (2024-02-29) | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · julia version 1.13.4 | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · selected records or bindings (reference unrun) | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · threshold result (reference unrun) | `wolfram` |

## Databases and analytics · L2 3/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`select`](#select) · SQLite 3.45.1 | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · returned or assigned amount (reference unrun) | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · returned or assigned amount (reference unrun) | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | PASS | PASS · [`subtract`](#subtract) · PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · returned or assigned amount (reference unrun) | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · returned or assigned amount (reference unrun) | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · selected records or bindings (reference unrun) | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`bindings`](#bindings) · rdflib 7.1.4 | `sparql` |

## GPU and games · L2 2/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · per-thread buffer writes (reference unrun) | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | PASS | PASS · [`store`](#store) · Portable Computing Language 5.0+debian (CPU) | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | PASS | UNSUPPORTED · shader outputs or workgroup size at dispatch (reference unrun) | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | PASS | UNSUPPORTED · shader outputs or workgroup size at dispatch (reference unrun) | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · shader outputs or workgroup size at dispatch (reference unrun) | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · per-thread buffer writes (reference unrun) | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · threshold result (reference unrun) | `gdscript` |

## Electronics · L2 3/4

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | PASS | UNSUPPORTED · current versus applied voltage (reference unrun) | `verilogams` |

## Industrial · L2 1/4

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | PASS | UNSUPPORTED · coil state per scan (reference unrun) | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · guard or assigned result (reference unrun) | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | PASS | PASS · [`move`](#move) · pygcode 0.2.1 | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | PASS | UNSUPPORTED · state over time (reference unrun) | `modelica` |

## Operations and build · L2 5/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`echo-if`](#echo-if) · GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · PowerShell 7.6.10 | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Perl v5.38.2 | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | PASS | PASS · [`awk`](#awk) · GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | PASS | PASS · [`outdated`](#outdated) · GNU Make 4.3 | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · evaluated binding or attribute (reference unrun) | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · evaluated binding or attribute (reference unrun) | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | UNSUPPORTED · evaluated binding or attribute (reference unrun) | `nix` |

## Documents and transformation · L2 5/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`cell`](#cell) · jsdom 26.1.0 | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | PASS | PASS · [`margin`](#margin) · jsdom 26.1.0 | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`counter`](#counter) · pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | PASS | PASS · [`first-text`](#first-text) · libxslt 1.1.43 | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`nodes`](#nodes) · libxml2 2.13.8 | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | PASS | UNSUPPORTED · selected records or bindings (reference unrun) | `xquery` |

## Verification, logic and quantum · L2 1/5

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · threshold result (reference unrun) | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · threshold result (reference unrun) | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · SWI-Prolog version 9.0.4 for x86_64-linux | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | PASS | UNSUPPORTED · threshold result (reference unrun) | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | PASS | UNSUPPORTED · register width and measurement outcome (reference unrun) | `openqasm` |

## Inputs and expected values by observation

### predicate

Boolean result for each integer

Inputs `[0,6,7,8,9,2147483647]`

Expected (original → changed) `[false,false,true,true,true,true]` → `[false,false,false,true,true,true]`

### add32

Destination register after one assembled instruction, including wraparound

Inputs `[{"eax":0,"w1":0,"a1":0},{"eax":1,"w1":1,"a1":1},{"eax":4294967287,"w1":4294967287,"a1":4294967287},{"eax":4294967288,"w1":4294967288,"a1":4294967288},{"eax":4294967289,"w1":4294967289,"a1":4294967289},{"eax":4294967295,"w1":4294967295,"a1":4294967295}]`

Expected (original → changed) `[7,8,4294967294,4294967295,0,6]` → `[8,9,4294967295,0,1,7]`

### rounded

Unsigned COMPUTE ROUNDED result or SIZE ERROR

Inputs `["0","0.004","0.005","12.345","9999999.994","9999999.995","10000000.00","99999999.995"]`

Expected (original → changed) `["0.00","0.00","0.01","12.35","9999999.99","overflow","overflow","overflow"]` → `["0.00","0.00","0.01","12.35","9999999.99","10000000.00","10000000.00","overflow"]`

### select

Projected row IDs, sorted with duplicates retained

Inputs `[{"orders":[]},{"orders":[{"id":"A","amount":7},{"id":"D","amount":6},{"id":"B","amount":8},{"id":"A","amount":7},{"id":"E","amount":9},{"id":"Z","amount":null}]}]`

Expected (original → changed) `[[],["A","A","B","E"]]` → `[[],["B","E"]]`

### subtract

Integer returned by the PL/pgSQL function body

Inputs `[-1,0,6,7,8]`

Expected (original → changed) `[-8,-7,-1,0,1]` → `[-9,-8,-2,-1,0]`

### bindings

Matching RDF subjects, sorted with solution multiplicity

Inputs `[[],[["urn:a","urn:amount",7],["urn:a","urn:amount",8],["urn:b","urn:amount",6],["urn:c","urn:other",9],["urn:a","urn:amount",8]]]`

Expected (original → changed) `[[],["urn:a","urn:a"]]` → `[[],["urn:a"]]`

### store

Entire buffer after a 1-D CPU OpenCL launch with an offset

Inputs `[{"buffer":[1,-1,0,4],"offset":0,"count":1},{"buffer":[-3,1,2,4],"offset":1,"count":3}]`

Expected (original → changed) `[[7,-1,0,4],[-3,7,7,7]]` → `[[8,-1,0,4],[-3,8,8,8]]`

### edge

Output q after each settled binary clock/data sample

Inputs `[[{"clk":1,"d":0,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":1,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":0,"alt":1},{"clk":1,"d":0,"alt":0}]]`

Expected (original → changed) `[[0,0,0,1,1,0]]` → `[[1,1,1,0,0,0]]`

### move

Final X, Y and feed in absolute/relative millimetre mode

Inputs `[{"mode":"G90","x":5,"y":-2},{"mode":"G91","x":-7,"y":3}]`

Expected (original → changed) `[[7,-2,120],[0,3,120]]` → `[[8,-2,120],[1,3,120]]`

### echo-if

Lines written to stdout for each integer

Inputs `[0,6,7,8,9,2147483647]`

Expected (original → changed) `[[],[],["free"],["free"],["free"],["free"]]` → `[[],[],[],["free"],["free"],["free"]]`

### awk

Projected fields in record order

Inputs `[[],["D 6","A 7","B 8","A 7"]]`

Expected (original → changed) `[[],["A","B","A"]]` → `[[],["B"]]`

### outdated

Does GNU make consider the target out of date?

Inputs `[{"input":1,"source":1},{"build":2,"input":2,"source":2},{"build":2,"input":3,"source":1},{"build":2,"input":1,"source":3}]`

Expected (original → changed) `[true,false,true,false]` → `[true,false,false,true]`

### cell

DOM query by row and cell index, yielding span and text or null

Inputs `[[0,0],[0,1],[1,0]]`

Expected (original → changed) `[[7,"Total"],null,null]` → `[[8,"Total"],null,null]`

### margin

Computed left margin in CSS pixels, including class and inline overrides

Inputs `[{"classes":[],"base":2},{"classes":["fee","big"],"base":2},{"classes":["fee"],"base":2,"inline":11}]`

Expected (original → changed) `[2,7,11]` → `[2,8,11]`

### counter

Section counter observed after the supplied signed increment

Inputs `[-8,-1,0,1]`

Expected (original → changed) `[-1,6,7,8]` → `[0,7,8,9]`

### first-text

Text emitted by the root template

Inputs `["<orders/>","<orders><order amount=\"7\">A</order><order>B</order><other amount=\"9\">X</other><order amount=\"8\">C</order></orders>","<orders><order amount='8'> A &amp; B </order></orders>"]`

Expected (original → changed) `["","A"," A & B "]` → `["","C"," A & B "]`

### nodes

Selected element string values in document order

Inputs `["<orders/>","<orders><order amount=\"7\">A</order><order>B</order><other amount=\"9\">X</other><order amount=\"8\">C</order></orders>","<orders><order amount='8'> A &amp; B </order></orders>"]`

Expected (original → changed) `[[],["A","C"],[" A & B "]]` → `[[],["C"],[" A & B "]]`
