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

**77 of 82 matched.** Hosted CI repeated 75 matches. A Windows workstation supplied 2 additional matches. 5 profiles have no independent output comparison.

Of the eight follow-ups, 1 matched in hosted CI, 2 matched on the workstation, and 5 remain for handoff.

Matches apply to the named implementation and inputs. The compatibility runs use Free Pascal in Delphi mode, GNU Octave for MATLAB, Mathics3 for Wolfram Language and abaplint for ABAP. Vendor implementations remain unverified for those rows. HLSL is compiled with glslang and rendered via SPIRV-Cross and Mesa. The Metal job uses a macOS device.

NO_REFERENCE means the Bled operation ran against the expected values but has no independent reference integration. The published ladder fixture now names its required rail output pin. Both source variants run through the regular comparison.

On the Linux, macOS and Windows CI jobs the reference tool runs the original source and Bled executes an operation derived from its imported unit. Both versions must match the independent expected outputs. Exchanging the versions must produce a discrepancy. UNSUPPORTED means no executable Bled lowering. ENV means a required tool was unavailable.

Each entry links to its inputs and expected vectors. The [hosted CI record](../repro/layer2-results.json) contains its inputs, Bled operation arguments and available outputs.

Bled lowers the imported `bled.source/1` structure to the operation linked in each row. The input vectors bound the claim. Examples include binary circuit signals, unsigned COBOL rounded assignment, and a one-dimensional OpenCL kernel on a CPU. The Python reference returns a local variable through an appended observation line. Application integration is outside this measurement.

NVIDIA NVRTC compiled the CUDA fixture and an RTX 4090 produced the output buffers. Microsoft’s Excel Data Model evaluated the DAX measure over an order table filtered by amount. Hosted CI lacks that GPU and Excel. It checks the [workstation record](../repro/layer2-vendor-host.json) against the source hashes, input vectors, both outputs and the crossed-variant check.

To repeat the workstation measurements, use Windows with Excel, a compatible NVIDIA driver and GPU. The VBA probe packages and rereads the function, then attempts execution under the existing Office macro policy. For Salesforce, set `BLED_APEX_ORG` to an authorized sandbox alias.

```sh
python -m pip install '.[ingest]' cupy-cuda12x==13.6.0 nvidia-cuda-nvrtc-cu12==12.9.86 pyopenvba==3.5.1
python repro/layer2.py --vendor-host --out host.json
```

Generate the two RPG or PL/I source files for a reviewer with the vendor compiler. Each wraps the fixture declaration, assigns a wide decimal and tests the stored value against the input. Native compilation and execution on IBM i with CRTBNDRPG or z/OS with Enterprise PL/I remain outstanding.

```sh
python repro/layer2_vendor.py rpg probes/rpg
python repro/layer2_vendor.py pli probes/pli
python repro/layer2_vendor.py apex probes/apex
```

Use the [CI reference tool setup](../.github/workflows/ci.yml) for the platform-specific suites.

```sh
python repro/layer2.py --case sql --out sql-result.json
python repro/layer2.py --suite original --check repro/layer2-results.json --out current.json
```

The commands below combine the six files from one CI run and rebuild both tables alongside the saved workstation record. For a single comparison, pass the ID in the last column to `--case`.

```sh
gh run download RUN_ID --repo kakizawa-k/bled --dir measurements
python repro/layer2.py --combine measurements --out repro/layer2-results.json
python repro/layer1.py --write-docs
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

## OS and embedded · L2 7/7

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| C (ISO C99) | `int free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `c` |
| C++ (ISO C++17) | `constexpr bool free_fee(int amount) { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `cpp` |
| Rust (Rust 2021) | `pub fn free(amount: u32) -> bool { amount >= 7 }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · rustc 1.100.0 (0ef1bc386 2026-11-09) | `rust` |
| Ada (Ada 2012) | `return Amount >= 7;` | `expression` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNATMAKE 13.3.0 | `ada` |
| x86 assembly (x86-32 / Intel) | `add eax, 7` | `add_immediate` · `add eax 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `x86` |
| Arm assembly (AArch64 / A64) | `add w0, w1, #7` | `add_immediate` · `add w0 w1 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `arm` |
| RISC-V assembly (RV32I) | `addi a0, a1, 7` | `add_immediate` · `addi a0 a1 7` · `7 → 8` | Lark | PASS | PASS · [`add32`](#add32) · Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 | `riscv` |

## Mobile and desktop · L2 5/5

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Swift | `func free(_ amount: Int) -> Bool { return amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Swift version 6.4.3 (swift-6.4.3-RELEASE) | `swift` |
| Kotlin | `fun free(amount: Int): Boolean = amount >= 7` | `comparison_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) | `kotlin` |
| Objective-C | `- (int)freeFee:(int)amount { return amount >= 7; }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `objc` |
| Dart | `bool free(int amount) => amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" | `dart` |
| Object Pascal (Delphi) (Delphi / Object Pascal) | `Result := Amount >= 7;` | `exprBinary` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Free Pascal 3.2.2 | `pascal` |

## Enterprise · L2 2/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| COBOL (COBOL free-format / DATA DIVISION) | `01 AMOUNT PIC 9(7)V9(2).` | `decimal_picture` · `9 7 V 9 2` · `7 → 8` | Lark | PASS | PASS · [`rounded`](#rounded) · cobc (GnuCOBOL) 3.1.2.0 | `cobol` |
| RPG (ILE RPG free form) | `dcl-s amount packed(7:2);` | `packed_type` · `packed 7 2` · `7 → 8` | Lark | PASS | NO_REFERENCE · [`decimal-fit`](#decimal-fit) · No IBM i host with ILE RPG; paired assignment probes prepared | `rpg` |
| PL/I (Enterprise PL/I) | `dcl amount fixed decimal(7,2);` | `fixed_decimal` · `fixed decimal 7 2` · `7 → 8` | Lark | PASS | NO_REFERENCE · [`decimal-fit`](#decimal-fit) · No z/OS host with Enterprise PL/I; paired assignment probes prepared | `pli` |
| ABAP | `CHECK amount >= 7.` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · abaplint transpiler/runtime 2.14.41 | `abap` |
| Apex (Salesforce Apex) | `public class Fee { public static Boolean free(Integer amount) { return amount >= 7; } }` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | ENV · [`predicate`](#predicate) · Salesforce CLI 2.159.7 found no authorized org; both attempts returned NoDefaultEnvError | `apex` |
| VBA (Excel VBA) | `freeFee = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | REFUSED · [`predicate`](#predicate) · Excel VBA 16.0.20625 · Excel opened both workbooks but could not invoke the macros under the current settings | `vba` |

## Distributed and functional · L2 7/7

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Erlang (Erlang/OTP) | `free(Amount) -> Amount >= 7.` | `binary_op_expr` · `Amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Erlang/OTP 25 | `erlang` |
| Elixir | `def free(amount), do: amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Elixir 1.14.0 (compiled with Erlang/OTP 24) | `elixir` |
| Scala (Scala 2) | `object Fee { def free(amount: Int): Boolean = amount >= 7 }` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL | `scala` |
| Clojure | `(defn free [amount] (>= amount 7))` | `list_lit` · `>= amount 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Clojure 1.11.1 | `clojure` |
| Haskell (Haskell 2010) | `free amount = amount >= 7` | `infix` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · runghc 9.14.1 | `haskell` |
| F# | `let free amount = amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · .NET SDK 11.0.100 | `fsharp` |
| OCaml | `let free amount = amount >= 7` | `infix_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · The OCaml toplevel, version 4.14.1 | `ocaml` |

## Science and statistics · L2 5/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Fortran (Fortran 90 free form) | `free_fee = amount >= 7` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 | `fortran` |
| R | `free <- function(amount) amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNU R Rscript (R) version 4.3.3 (2024-02-29) | `r` |
| Julia | `free(amount) = amount >= 7` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · julia version 1.13.4 | `julia` |
| MATLAB | `ok = amount >= 7;` | `comparison_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · GNU Octave, version 8.4.0 | `matlab` |
| SAS (Base SAS DATA step) | `data big; set orders; where amount >= 7; run;` | `where_clause` · `amount >= 7` · `7 → 8` | Lark | PASS | ENV · [`filter-rows`](#filter-rows) · No Base SAS batch executable or configured SAS environment | `sas` |
| Wolfram Language | `free[amount_] := amount >= 7` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · Mathics3 9.0.0 | `wolfram` |

## Databases and analytics · L2 8/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| SQL (SQL SELECT) | `SELECT id FROM orders WHERE amount >= 7;` | `where` · `WHERE amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`select`](#select) · SQLite 3.45.1 | `sql` |
| PL/SQL (Oracle PL/SQL block body) | `BEGIN net := amount - 7; END;` | `assignment` · `net := amount - 7` · `7 → 8` | Lark | PASS | PASS · [`subtract`](#subtract) · Oracle AI Database 26ai Free Release 23.26.4.0.0 | `plsql` |
| T-SQL (Transact-SQL batch statement) | `SET @net = @amount - 7;` | `subtraction` · `@ amount - 7` · `7 → 8` | Lark | PASS | PASS · [`subtract`](#subtract) · Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) | `tsql` |
| PL/pgSQL (PostgreSQL PL/pgSQL function body) | `BEGIN RETURN amount - 7; END;` | `subtraction` · `amount - 7` · `7 → 8` | Lark | PASS | PASS · [`subtract`](#subtract) · PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) | `plpgsql` |
| DAX (Power BI DAX measure) | `Fee = IF([Amount] >= 7, 0, 6)` | `comparison` · `Amount >= 7` · `7 → 8` | Lark | PASS | PASS on workstation · [`fee`](#fee) · Excel Data Model DAX 16.0.20625 · hosted CI lacks this runtime | `dax` |
| Power Query M | `if amount >= 7 then 0 else 6` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`fee`](#fee) · Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff | `powerquery` |
| Cypher (openCypher) | `MATCH (o:Order) WHERE o.amount >= 7 RETURN o` | `where_clause` · `o . amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`graph-nodes`](#graph-nodes) · Neo4j/5.26.34 | `cypher` |
| SPARQL (SPARQL 1.1) | `SELECT ?o WHERE { ?o <urn:amount> ?a . FILTER (?a >= 7) }` | `filter` · `FILTER ?a >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`bindings`](#bindings) · rdflib 7.1.4 | `sparql` |

## GPU and games · L2 8/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| CUDA C++ | `__global__ void scale(int *out) { out[threadIdx.x] = 7; }` | `assignment_expression` · `out threadIdx . x = 7` · `7 → 8` | Tree-sitter | PASS | PASS on workstation · [`block-store`](#block-store) · NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 · hosted CI lacks this runtime | `cuda` |
| OpenCL C (OpenCL C 1.2) | `__kernel void scale(__global int *out) { out[get_global_id(0)] = 7; }` | `store` · `out get_global_id 0 = 7` · `7 → 8` | Lark | PASS | PASS · [`store`](#store) · Portable Computing Language 5.0+debian (CPU) | `opencl` |
| GLSL (GLSL 450) | `void main() { gl_Position = vec4(7.0); }` | `assignment_expression` · `gl_Position = vec4 7.0` · `7.0 → 8.0` | Tree-sitter | PASS | PASS · [`position`](#position) · moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 | `glsl` |
| HLSL (HLSL pixel shader) | `float4 main() : SV_Target { return float4(7.0, 0.0, 0.0, 1.0); }` | `call_expression` · `float4 7.0 0.0` · `7.0 → 8.0` | Tree-sitter | PASS | PASS · [`pixel`](#pixel) · moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 | `hlsl` |
| WGSL (WebGPU WGSL) | `@compute @workgroup_size(7) fn main() {}` | `attribute` · `workgroup_size 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`invocations`](#invocations) · wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) | `wgsl` |
| Metal Shading Language (Metal kernel parameter) | `kernel void scale(device int *out, uint i [[thread_position_in_grid]]) { out[i] = 7; }` | `store` · `out i = 7` · `7 → 8` | Lark | PASS | PASS · [`grid-store`](#grid-store) · Metal / Apple Paravirtual device / 26.7.2 | `metal` |
| Lua (Lua 5.4) | `function free(amount) return amount >= 7 end` | `binary_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio | `lua` |
| GDScript (Godot 4 GDScript) | `return amount >= 7` | `binary_operator` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Godot 4.4.1.stable.official.49a5bc7b6 | `gdscript` |

## Electronics · L2 4/4

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Verilog (IEEE 1364) | `always @(posedge clk) q <= d;` | `always_construct` · `always posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `verilog` |
| SystemVerilog (IEEE 1800) | `always_ff @(posedge clk) q <= d;` | `always_construct` · `always_ff posedge clk q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · Icarus/vvp Icarus Verilog version 12.0 (stable) () | `systemverilog` |
| VHDL (VHDL RTL) | `architecture rtl of ff is begin process(clk) begin if clk'event and clk = '1' then q <= d; end if; end process; end rtl;` | `if_statement` · `clk ' event and clk = '1' then q <= d` · `d → alt` | Tree-sitter | PASS | PASS · [`edge`](#edge) · GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] | `vhdl` |
| Verilog-AMS (Verilog-AMS analog block) | `analog I(p,n) <+ 7 * V(p,n);` | `contribution` · `I p n <+ 7 * V p n` · `7 → 8` | Lark | PASS | PASS · [`current`](#current) · OpenVAF-Reloaded v24.0.2mob (CI release) / ngspice-45.2 : Circuit level simulation program | `verilogams` |

## Industrial · L2 4/4

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD) | `<variable>Start</variable>` | `LD` · `rail(1) → contact(2, Start ) → coil(3,Motor)` · `Start → Enable` | XML | PASS | PASS · [`rung`](#rung) · Beremiz 1.5.1 + MatIEC dd35fae5004b | `ladder` |
| Structured Text (IEC 61131-3 ST) | `freeFee := amount >= 7;` | `comparison` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b | `st` |
| G-code (RS274 / G1) | `G1 X7 F120` | `linear_move` · `G1 X 7 F 120` · `7 → 8` | Lark | PASS | PASS · [`move`](#move) · pygcode 0.2.1 | `gcode` |
| Modelica (Modelica equation section) | `equation der(x) = 7 * x;` | `equation_section` · `der x = 7 * x` · `7 → 8` | Lark | PASS | PASS · [`derivative`](#derivative) · OpenModelica 1.25.3 | `modelica` |

## Operations and build · L2 8/8

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| Bash (GNU Bash) | `if [[ $amount -ge 7 ]]; then echo free; fi` | `binary_expression` · `amount -ge 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`echo-if`](#echo-if) · GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) | `bash` |
| PowerShell | `$free = $amount -ge 7` | `comparison_expression` · `$amount -ge 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · PowerShell 7.6.10 | `powershell` |
| Perl (Perl 5) | `my $free = $amount >= 7;` | `relational_expression` · `amount >= 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`predicate`](#predicate) · Perl v5.38.2 | `perl` |
| AWK (POSIX awk) | `$2 >= 7 { print $1 }` | `comparison` · `$ 2 >= 7` · `7 → 8` | Lark | PASS | PASS · [`awk`](#awk) · GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) | `awk` |
| Make (GNU Make) | `build: input` | `rule` · `build : input` · `input → source` | Tree-sitter | PASS | PASS · [`outdated`](#outdated) · GNU Make 4.3 | `make` |
| CMake (CMake language) | `set(WORKERS 7)` | `normal_command` · `set WORKERS 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`variable`](#variable) · cmake version 3.31.6 | `cmake` |
| HCL (HCL2 native syntax) | `workers = 7` | `attribute` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`attribute`](#attribute) · dep	github.com/hashicorp/hcl/v2	v2.23.0	h1:Fphj1/gCylPxHutVSEOf2fBOh1VE4AuLV7+kbJf3qos= | `hcl` |
| Nix (Nix expression) | `{ workers = 7; }` | `binding` · `workers = 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`attribute`](#attribute) · nix-instantiate (Nix) 2.18.1 | `nix` |

## Documents and transformation · L2 6/6

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| HTML (HTML5 table cell fragment) | `<table><tr><td colspan="7">Total</td></tr></table>` | `attribute` · `colspan = 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`cell`](#cell) · jsdom 26.1.0 | `html` |
| CSS | `.fee { margin: 7px; }` | `declaration` · `margin : 7 px` · `7 → 8` | Tree-sitter | PASS | PASS · [`margin`](#margin) · jsdom 26.1.0 | `css` |
| LaTeX (LaTeX2e) | `\setcounter{section}{7}` | `generic_command` · `\setcounter section 7` · `7 → 8` | Tree-sitter | PASS | PASS · [`counter`](#counter) · pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) | `latex` |
| XSLT (XSLT 1.0) | `<xsl:value-of select="/orders/order[@amount &gt;= 7]"/>` | `value-of` · `orders order amount >= 7` · `7 → 8` | XML + Lark | PASS | PASS · [`first-text`](#first-text) · libxslt 1.1.43 | `xslt` |
| XPath (XPath 1.0) | `/orders/order[@amount >= 7]` | `predicate` · `amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`nodes`](#nodes) · libxml2 2.13.8 | `xpath` |
| XQuery (XQuery 3.1) | `for $o in /orders/order where $o/@amount >= 7 return $o` | `flwor` · `for $ o in orders order where $ o amount >= 7 return $ o` · `7 → 8` | Lark | PASS | PASS · [`nodes`](#nodes) · BaseX 10.5-1 | `xquery` |

## Verification, logic and quantum · L2 5/5

| Language and dialect | Tested excerpt | Checked structure and change | Reader | L1 | L2, observation and reference | Repro ID |
|---|---|---|---|---|---|---|
| TLA+ (TLA+ operator definition) | `Free(amount) == amount >= 7` | `definition` · `Free amount == amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · tla2tools-1.7.4.jar sha256 936a262061c91469 | `tla` |
| Alloy (Alloy 6) | `pred free[amount: Int] { amount >= 7 }` | `predicate` · `pred free amount Int amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`bounded-predicate`](#bounded-predicate) · alloy-6.2.0.jar sha256 6037cbeee0e8423c | `alloy` |
| Prolog (ISO Prolog) | `free(Amount) :- Amount >= 7.` | `clause` · `free Amount :- Amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · SWI-Prolog version 9.0.4 for x86_64-linux | `prolog` |
| Lean (Lean 4) | `def free (amount : Nat) : Prop := amount >= 7` | `definition` · `def free amount Nat Prop := amount >= 7` · `7 → 8` | Lark | PASS | PASS · [`predicate`](#predicate) · Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) | `lean` |
| OpenQASM (OpenQASM 3.0) | `OPENQASM 3.0; qubit[7] q; measure q[0];` | `declaration` · `qubit 7 q` · `7 → 8` | Lark | PASS | PASS · [`quantum`](#quantum) · amazon-braket-default-simulator 1.32.0 | `openqasm` |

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

### decimal-fit

Exact signed-decimal representability at the declared precision and scale

Inputs `["0","-99999.99","100000.00","999999.99","1000000","0.001"]`

Expected (original → changed) `[true,true,false,false,false,false]` → `[true,true,true,true,false,false]`

### filter-rows

Rows retained by the DATA step

Inputs `[[],[{"id":"D","amount":6},{"id":"A","amount":7},{"id":"C","amount":8},{"id":"B","amount":null}]]`

Expected (original → changed) `[[],[{"id":"A","amount":7},{"id":"C","amount":8}]]` → `[[],[{"id":"C","amount":8}]]`

### select

Projected row IDs, sorted with duplicates retained

Inputs `[{"orders":[]},{"orders":[{"id":"A","amount":7},{"id":"D","amount":6},{"id":"B","amount":8},{"id":"A","amount":7},{"id":"E","amount":9},{"id":"Z","amount":null}]}]`

Expected (original → changed) `[[],["A","A","B","E"]]` → `[[],["B","E"]]`

### subtract

Integer returned or assigned by the procedural query

Inputs `[-1,0,6,7,8]`

Expected (original → changed) `[-8,-7,-1,0,1]` → `[-9,-8,-2,-1,0]`

### fee

Fee after evaluating the two branches at the threshold

Inputs `[0,6,7,8,9]`

Expected (original → changed) `[6,6,0,0,0]` → `[6,6,6,0,0]`

### graph-nodes

IDs of matched Order nodes, sorted

Inputs `[[],[{"id":"D","amount":6},{"id":"A","amount":7},{"id":"C","amount":8},{"id":"B","amount":null}]]`

Expected (original → changed) `[[],["A","C"]]` → `[[],["C"]]`

### bindings

Matching RDF subjects, sorted with solution multiplicity

Inputs `[[],[["urn:a","urn:amount",7],["urn:a","urn:amount",8],["urn:b","urn:amount",6],["urn:c","urn:other",9],["urn:a","urn:amount",8]]]`

Expected (original → changed) `[[],["urn:a","urn:a"]]` → `[[],["urn:a"]]`

### block-store

Entire output buffer after one race-free CUDA block

Inputs `[{"buffer":[1,2,3,4],"lanes":1,"groups":1},{"buffer":[9,3,-1,4,2],"lanes":2,"groups":1}]`

Expected (original → changed) `[[7,2,3,4],[7,7,-1,4,2]]` → `[[8,2,3,4],[8,8,-1,4,2]]`

### store

Entire buffer after a 1-D CPU OpenCL launch with an offset

Inputs `[{"buffer":[1,-1,0,4],"offset":0,"count":1},{"buffer":[-3,1,2,4],"offset":1,"count":3}]`

Expected (original → changed) `[[7,-1,0,4],[-3,7,7,7]]` → `[[8,-1,0,4],[-3,8,8,8]]`

### position

Four-component gl_Position captured for each submitted vertex

Inputs `[1,2]`

Expected (original → changed) `[[[7.0,7.0,7.0,7.0]],[[7.0,7.0,7.0,7.0],[7.0,7.0,7.0,7.0]]]` → `[[[8.0,8.0,8.0,8.0]],[[8.0,8.0,8.0,8.0],[8.0,8.0,8.0,8.0]]]`

### pixel

RGBA32F pixels from the compiled HLSL fragment shader

Inputs `[1,2]`

Expected (original → changed) `[[[7.0,0.0,0.0,1.0]],[[7.0,0.0,0.0,1.0],[7.0,0.0,0.0,1.0]]]` → `[[[8.0,0.0,0.0,1.0]],[[8.0,0.0,0.0,1.0],[8.0,0.0,0.0,1.0]]]`

### invocations

Original WGSL dispatch and invocation count from an atomic counter probe

Inputs `[0,1,3]`

Expected (original → changed) `[0,7,21]` → `[0,8,24]`

### grid-store

Entire shared buffer after a Metal dispatch

Inputs `[{"buffer":[1,2,3,4],"lanes":1,"groups":1},{"buffer":[9,3,-1,4,2],"lanes":2,"groups":2}]`

Expected (original → changed) `[[7,2,3,4],[7,7,7,7,2]]` → `[[8,2,3,4],[8,8,8,8,2]]`

### edge

Output q after each settled binary clock/data sample

Inputs `[[{"clk":1,"d":0,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":1,"alt":1},{"clk":1,"d":1,"alt":0},{"clk":0,"d":0,"alt":1},{"clk":1,"d":0,"alt":0}]]`

Expected (original → changed) `[[0,0,0,1,1,0]]` → `[[1,1,1,0,0,0]]`

### current

Device current for the applied DC terminal voltages

Inputs `[-2,0,3]`

Expected (original → changed) `[-14,0,21]` → `[-16,0,24]`

### rung

Named coil outputs across successive contact-input scans

Inputs `[[{"Start":false,"Enable":true},{"Start":true,"Enable":false},{"Start":true,"Enable":true}]]`

Expected (original → changed) `[[{"Motor":false},{"Motor":true},{"Motor":true}]]` → `[[{"Motor":true},{"Motor":false},{"Motor":true}]]`

### move

Final X, Y and feed in absolute/relative millimetre mode

Inputs `[{"mode":"G90","x":5,"y":-2},{"mode":"G91","x":-7,"y":3}]`

Expected (original → changed) `[[7,-2,120],[0,3,120]]` → `[[8,-2,120],[1,3,120]]`

### derivative

Initial derivative at each supplied state

Inputs `[-2,0,3]`

Expected (original → changed) `[-14,0,21]` → `[-16,0,24]`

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

### variable

CMake variable lookup by name (string or absent)

Inputs `["WORKERS","workers","missing"]`

Expected (original → changed) `["7",null,null]` → `["8",null,null]`

### attribute

Numeric attribute lookup by name, including an absent name

Inputs `["WORKERS","workers","missing"]`

Expected (original → changed) `[null,7,null]` → `[null,8,null]`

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

### bounded-predicate

Satisfiability at signed 5-bit integer inputs

Inputs `[-16,6,7,8,15]`

Expected (original → changed) `[false,false,true,true,true]` → `[false,false,false,true,true]`

### quantum

Unchanged q[0] measurement and outcome of an appended index probe

Inputs `[6,7,8]`

Expected (original → changed) `[[0,0],[0,"out-of-range"],[0,"out-of-range"]]` → `[[0,0],[0,0],[0,"out-of-range"]]`
