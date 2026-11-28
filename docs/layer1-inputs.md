# Reading source into Bled

[日本語](layer1-inputs.ja.md)

Each row measures one source fragment and a second version with one changed operand. The structure column names the enclosing grammar node (or Bled flow operation) and the tokens checked in order inside it. The saved unit must change in exactly one operand. The checker must reject both exchanged units and an erased tree. A pass applies to these inputs. This is a reproducible author measurement with public inputs. Independent blind verification is outstanding.

Level 1 covers importing structure. Level 2 compares execution in the original language and Bled. Level 3 also runs independently generated code. Level 4 reconnects it to the application. Level 5 tests migration under real load, failure and recovery within a defined scope. These 82 results cover level 1. The separate [shipping example](../repro/discount_shipping.py) tests further stages for a specific Rust/C function.

## Reproduce

From the repository root, use CPython 3.12. The optional extra pins Tree-sitter 0.25.2, the offline language pack 0.9.0 and Lark 1.2.2. Each row names its parser. Only the three assembly rows target a CPU instruction set. All other rows check source structure independently of CPU. Vendor compilers, licenses, devices, databases and synthesis tools are outside this measurement.

```sh
python -m pip install ".[ingest]"
python -X utf8 -B repro/layer1.py --check-docs
python -X utf8 -B repro/layer1.py --case cobol --out evidence
python -m bled ingest read cobol evidence/cobol/original.src -o fee.json
python -m bled ingest verify cobol evidence/cobol/original.src fee.json
```

Substitute any row ID for `cobol` in `--case cobol` above. `--out` saves both sources, both units and the verdict. The [fixture inventory](../repro/layer1_cases.json) contains the full inputs.

Tree-sitter preserves grammar kinds, order, fields and lexemes. Lark reads individually defined fragments. XML preserves elements, attributes and connection references. XSLT value selection also passes through the XPath parser. Python uses the existing Bled flow reader. Type correctness, ISA immediate ranges, vendor compatibility and execution are unmeasured.

**82 measured.** 82 sample passes, 0 Bled import/check failures, 0 unavailable toolchains.

## Web and servers

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| JavaScript (ECMAScript) | `function free(amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `javascript` |
| TypeScript | `function free(amount: number): boolean { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `typescript` |
| Python (CPython 3.12 / Bled flow) | `free = amount >= 7` | `flow` · `set free = cmp(amount >= 7)` · `7 → 8` | Bled flow | PASS | `python` |
| Java | `class Fee { boolean free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `java` |
| C# | `class Fee { bool Free(int amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `csharp` |
| PHP | `<?php function free($amount) { return $amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `php` |
| Ruby | `amount >= 7` | `binary` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `ruby` |
| Go | `func free(amount int) bool { return amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `go` |

## OS and embedded

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | PASS | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | PASS | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | PASS | `riscv` |

## Mobile and desktop

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | `pascal` |

## Enterprise

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | PASS | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | PASS | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | PASS | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `vba` |

## Distributed and functional

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | PASS | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `ocaml` |

## Science and statistics

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | PASS | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `wolfram` |

## Databases and analytics

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | PASS | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | PASS | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | PASS | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | PASS | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | PASS | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | PASS | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | PASS | `sparql` |

## GPU and games

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | PASS | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | PASS | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | PASS | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | PASS | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | PASS | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | PASS | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `gdscript` |

## Electronics

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | PASS | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | PASS | `verilogams` |

## Industrial

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | PASS | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | PASS | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | PASS | `modelica` |

## Operations and build

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | PASS | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | PASS | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | PASS | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | PASS | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | PASS | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | `nix` |

## Documents and transformation

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | PASS | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | PASS | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | PASS | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | PASS | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | PASS | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | PASS | `xquery` |

## Verification, logic and quantum

| Language and dialect | Tested excerpt | Checked structure and change | Reader | Result | Repro ID |
|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | PASS | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | PASS | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | PASS | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | PASS | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | PASS | `openqasm` |
