# Source and Bled execution times

[日本語](language-speed.ja.md)

Of 82 language and notation fixtures, 77 have paired timings. Each pair ran on the same host and produced the expected result.

Bled executes the imported fixture through `bled.ingest.observe.Plan.execute` in CPython. These measurements cover the named operation and adapter. They do not measure native BLEX performance or whole applications.

## The same 4,096 threshold decisions

|Source|Original µs|Bled µs|Bled/orig.|
|---|---:|---:|---:|
|C|3.41|2,641.46|775.08×|
|Rust|3.59|2,656.80|740.26×|
|JavaScript|105.02|2,562.95|24.40×|
|Python|786.04|2,687.31|3.42×|
|PowerShell|10,554.93|2,680.24|0.25×|

C and Rust use optimized builds. Node.js runs JavaScript. The Python fixture reads a flow input through an adapter. All five Bled paths execute a lowered predicate through the same interpreter. Differences between their Bled medians include measurement noise.

Across these 34 rows, all five original times were below all five Bled times in 33 rows. Bled had the lower range in 1. The ranges did not overlap in any row.

![Threshold batch times on a log scale with the range of five samples](language-speed-threshold.png)

## Reading the timings

- **Threshold · 34 rows.** 4,096 integers from 0 through 15 in the same order (seed 8217). Evaluate ≥7 and compute a position-weighted checksum (143,749). Changing the comparison to ≥8 gives 128,509. Inputs and the routine are loaded before timing. Discard five warm-ups. R and Octave use vector operations and precomputed weights. R, Octave and Pascal batch several passes per sample to resolve their timers. Lua measures CPU time on both sides.

- **Resident · 27 rows.** Run the published boundary inputs in an initialized engine. This includes dispatch, API calls and observable readback where applicable. Bled computes the same small outputs in memory. The assembly rows use an emulator, and GPU rows include synchronization and readback.

- **Launch · 16 rows.** Time a prepared command or simulation through its process interface, including process launch and any front-end work at launch. Bled starts a fresh Python worker for the serialized plan, with the same grouping of inputs. These rows measure interactive command latency.

The first pair is the median of five samples in microseconds per batch (µs). The ratio is Bled divided by the original. A ratio of 2 means Bled took twice as long. The final pair is in milliseconds (ms) from source text through output on the original boundary inputs. The original adapter performs its usual startup, compilation or connection setup. Bled imports and executes in the already running Python harness. These columns measure the cost of those two entry points. It excludes provisioning the host. Workload sizes can differ between the two pairs. Each source-to-result pair alternates execution order after a warm-up. See the JSON for the five samples in nanoseconds, engines, CPU and OS. Small inputs, warm caches, timer resolution and shared runners affect the results.

[Raw samples](../repro/language-speed-results.json) · [Fixtures and independent correctness evidence](layer1-inputs.md) · [Measurement CI](https://github.com/kakizawa-k/bled/actions/runs/46161692240)

## Results

|Language / notation|Task|Mode × inputs|Original µs|Bled µs|Bled/orig.|Source → result, original ms|Source → result, Bled ms|Reference engine / limitation|
|---|---|---|---:|---:|---:|---:|---:|---|
|JavaScript (ECMAScript)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|105|2,563|24.4|34.89|0.08744|Node.js v22.18.0 · original|
|TypeScript|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|114.7|2,610|22.8|117.2|0.08218|Node.js v22.18.0 · original|
|Python (CPython 3.12 / Bled flow)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|786|2,687|3.42|18.44|0.2242|Python 3.12.16 · original|
|Java|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|107.8|2,625|24.4|468.5|0.08333|openjdk 17.0.21.1 2026-11-17 · original|
|C#|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|29.7|2,643|89|186.1|0.0808|Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) · original|
|PHP|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|709.9|2,628|3.7|67.3|0.07515|PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) · original|
|Ruby|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|302.2|2,685|8.88|66.71|0.07362|ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] · original|
|Go|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|5.958|2,747|461|217.4|0.07774|go version go1.26.11 linux/amd64 · original|
|C (ISO C99)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|3.408|2,641|775|37.43|0.06907|gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|C++ (ISO C++17)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|3.407|2,634|773|70.09|0.08237|g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|Rust (Rust 2021)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|3.589|2,657|740|123.1|0.0776|rustc 1.100.0 (0ef1bc386 2026-11-09) · original|
|Ada (Ada 2012)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|13.91|2,468|177|121.1|0.1318|GNATMAKE 13.3.0 · extended|
|x86 assembly (x86-32 / Intel)|[Destination register after one assembled instruction, including wraparound](layer1-inputs.md#add32)|Resident × 6|649.4|5.302|0.00816|21.28|0.07191|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|Arm assembly (AArch64 / A64)|[Destination register after one assembled instruction, including wraparound](layer1-inputs.md#add32)|Resident × 6|656|4.93|0.00752|22.54|0.08693|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|RISC-V assembly (RV32I)|[Destination register after one assembled instruction, including wraparound](layer1-inputs.md#add32)|Resident × 6|623.7|4.948|0.00793|21.8|0.07934|Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 · original|
|Swift|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|5.06|2,699|533|118|0.09281|Swift version 6.4.3 (swift-6.4.3-RELEASE) · original|
|Kotlin|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|92.88|2,602|28|3,832|0.1106|info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) · extended|
|Objective-C|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|28.22|2,556|90.6|37.27|0.1057|gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · extended|
|Dart|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|11.41|2,629|230|218.5|0.08884|Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" · original|
|Object Pascal (Delphi) (Delphi / Object Pascal)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|10|2,555|255|37.17|0.1472|Free Pascal 3.2.2 · extended|
|COBOL (COBOL free-format / DATA DIVISION)|[Unsigned COMPUTE ROUNDED result or SIZE ERROR](layer1-inputs.md#rounded)|Launch × 8|5,494|66,907|12.2|123.8|0.1298|cobc (GnuCOBOL) 3.1.2.0 · original|
|RPG (ILE RPG free form)|[Exact signed-decimal representability at the declared precision and scale](layer1-inputs.md#decimal-fit)|—|—|—|—|—|—|IBM i ILE RPG and a packed-decimal observer unavailable|
|PL/I (Enterprise PL/I)|[Exact signed-decimal representability at the declared precision and scale](layer1-inputs.md#decimal-fit)|—|—|—|—|—|—|Enterprise PL/I and a FIXED DEC observer unavailable|
|ABAP|[Boolean result for each integer](layer1-inputs.md#predicate)|Launch × 6|116,848|66,692|0.571|485|0.06668|abaplint transpiler/runtime 2.14.41 · extended|
|Apex (Salesforce Apex)|[Boolean result for each integer](layer1-inputs.md#predicate)|—|—|—|—|—|—|No authorized Salesforce org|
|VBA (Excel VBA)|[Boolean result for each integer](layer1-inputs.md#predicate)|—|—|—|—|—|—|Excel refused macro execution|
|Erlang (Erlang/OTP)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|74.25|2,646|35.6|386.1|0.09566|Erlang/OTP 25 · original|
|Elixir|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|78.88|2,494|31.6|367.7|0.08477|Elixir 1.14.0 (compiled with Erlang/OTP 24) · extended|
|Scala (Scala 2)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|174.2|2,700|15.5|2,380|0.08273|Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL · extended|
|Clojure|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|1,073|2,643|2.46|770.2|0.06975|Clojure 1.11.1 · original|
|Haskell (Haskell 2010)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|2,020|2,470|1.22|167.4|0.07276|runghc 9.14.1 · extended|
|F#|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|8.679|2,996|345|1,520|0.07005|.NET SDK 11.0.100 · extended|
|OCaml|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|154|2,633|17.1|34.7|0.06278|The OCaml toplevel, version 4.14.1 · original|
|Fortran (Fortran 90 free form)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|7.783|2,715|349|71.15|0.1005|GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 · original|
|R|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|18|2,629|146|167.8|0.06419|GNU R Rscript (R) version 4.3.3 (2024-02-29) · original|
|Julia|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|3.982|2,615|657|218.2|0.06254|julia version 1.13.4 · original|
|MATLAB|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|17.4|2,486|143|67|0.07602|GNU Octave, version 8.4.0 · extended|
|SAS (Base SAS DATA step)|[Rows retained by the DATA step](layer1-inputs.md#filter-rows)|—|—|—|—|—|—|No SAS batch session|
|Wolfram Language|[Boolean result for each integer](layer1-inputs.md#predicate)|Resident × 6|1,822|3.769|0.00207|2,573|0.07602|Mathics3 9.0.0 · extended|
|SQL (SQL SELECT)|[Projected row IDs, sorted with duplicates retained](layer1-inputs.md#select)|Resident × 2|5.398|3.537|0.655|0.3165|0.08934|SQLite 3.45.1 · original|
|PL/SQL (Oracle PL/SQL block body)|[Integer returned or assigned by the procedural query](layer1-inputs.md#subtract)|Resident × 5|497.1|3.277|0.00659|118.8|0.1604|Oracle AI Database 26ai Free Release 23.26.4.0.0 · database|
|T-SQL (Transact-SQL batch statement)|[Integer returned or assigned by the procedural query](layer1-inputs.md#subtract)|Resident × 5|971.9|6.9|0.0071|2,813|0.2221|Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) · windows|
|PL/pgSQL (PostgreSQL PL/pgSQL function body)|[Integer returned or assigned by the procedural query](layer1-inputs.md#subtract)|Resident × 5|185|5.646|0.0305|67.96|0.119|PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) · original|
|DAX (Power BI DAX measure)|[Fee after evaluating the two branches at the threshold](layer1-inputs.md#fee)|Resident × 5|13,710|1.3|9.48e-05|4,407|0.1107|Excel Data Model DAX 16.0.20625 · workstation|
|Power Query M|[Fee after evaluating the two branches at the threshold](layer1-inputs.md#fee)|Launch × 5|2,870,727|85,714|0.0299|2,740|0.1115|Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff · windows|
|Cypher (openCypher)|[IDs of matched Order nodes, sorted](layer1-inputs.md#graph-nodes)|Resident × 2|6,664|3.531|0.00053|21.2|0.1393|Neo4j/5.26.34 · database|
|SPARQL (SPARQL 1.1)|[Matching RDF subjects, sorted with solution multiplicity](layer1-inputs.md#bindings)|Resident × 2|263.9|3.872|0.0147|6.144|0.09002|rdflib 7.1.4 · original|
|CUDA C++|[Entire output buffer after one race-free CUDA block](layer1-inputs.md#block-store)|Resident × 2|105.1|1.3|0.0124|18.45|0.0593|NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 · workstation|
|OpenCL C (OpenCL C 1.2)|[Entire buffer after a 1-D CPU OpenCL launch with an offset](layer1-inputs.md#store)|Resident × 2|145.4|2.062|0.0142|30.25|0.2077|Portable Computing Language 5.0+debian (CPU) · original|
|GLSL (GLSL 450)|[Four-component gl_Position captured for each submitted vertex](layer1-inputs.md#position)|Resident × 2|34.54|2.136|0.0618|21.09|0.07451|moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 · extended|
|HLSL (HLSL pixel shader)|[RGBA32F pixels from the compiled HLSL fragment shader](layer1-inputs.md#pixel)|Resident × 2|240.9|1.899|0.00788|72.91|0.09177|moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 · extended|
|WGSL (WebGPU WGSL)|[Original WGSL dispatch and invocation count from an atomic counter probe](layer1-inputs.md#invocations)|Resident × 3|971.2|1.881|0.00194|14.1|0.05563|wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) · extended|
|Metal Shading Language (Metal kernel parameter)|[Entire shared buffer after a Metal dispatch](layer1-inputs.md#grid-store)|Resident × 2|1,184|1.209|0.00102|453.5|0.08254|Metal / Apple Paravirtual device / 26.7.2 · apple|
|Lua (Lua 5.4)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|233|2,681|11.5|5.67|0.08798|Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio · original|
|GDScript (Godot 4 GDScript)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|628|2,495|3.97|1,177|0.07974|Godot 4.4.1.stable.official.49a5bc7b6 · extended|
|Verilog (IEEE 1364)|[Output q after each settled binary clock/data sample](layer1-inputs.md#edge)|Launch × 1|7,660|69,813|9.11|19.98|0.1717|Icarus/vvp Icarus Verilog version 12.0 (stable) () · original|
|SystemVerilog (IEEE 1800)|[Output q after each settled binary clock/data sample](layer1-inputs.md#edge)|Launch × 1|7,602|69,956|9.2|20.19|0.1538|Icarus/vvp Icarus Verilog version 12.0 (stable) () · original|
|VHDL (VHDL RTL)|[Output q after each settled binary clock/data sample](layer1-inputs.md#edge)|Launch × 1|21,253|70,013|3.29|44.4|0.3313|GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] · original|
|Verilog-AMS (Verilog-AMS analog block)|[Device current for the applied DC terminal voltages](layer1-inputs.md#current)|Launch × 3|9,441|66,570|7.05|44.59|0.07977|OpenVAF-reloaded unknown / ngspice-45.2 : Circuit level simulation program · industrial|
|Ladder diagram (IEC 61131-3 / PLCopen TC6 2.01 LD)|[Named coil outputs across successive contact-input scans](layer1-inputs.md#rung)|Resident × 1|2.003|0.829|0.414|554.3|0.05772|Beremiz 1.5.1 + MatIEC dd35fae5004b · industrial|
|Structured Text (IEC 61131-3 ST)|[Boolean result for each integer](layer1-inputs.md#predicate)|Resident × 6|2.004|3.083|1.54|337.6|0.05371|matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b · industrial|
|G-code (RS274 / G1)|[Final X, Y and feed in absolute/relative millimetre mode](layer1-inputs.md#move)|Resident × 2|1,264|1.769|0.0014|1.648|0.07211|pygcode 0.2.1 · original|
|Modelica (Modelica equation section)|[Initial derivative at each supplied state](layer1-inputs.md#derivative)|Launch × 3|350,181|199,679|0.57|2,310|0.05823|OpenModelica 1.25.3 · industrial|
|Bash (GNU Bash)|[Lines written to stdout for each integer](layer1-inputs.md#echo-if)|Launch × 6|30,748|418,914|13.6|29.49|0.07651|GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) · original|
|PowerShell|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|10,555|2,680|0.254|221.3|0.162|PowerShell 7.6.10 · original|
|Perl (Perl 5)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|410.8|2,665|6.49|7.216|0.09963|Perl v5.38.2 · original|
|AWK (POSIX awk)|[Projected fields in record order](layer1-inputs.md#awk)|Launch × 2|9,743|138,232|14.2|9.436|0.09557|GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) · original|
|Make (GNU Make)|[Does GNU make consider the target out of date?](layer1-inputs.md#outdated)|Launch × 4|19,699|383,493|19.5|20.39|0.07039|GNU Make 4.3 · original|
|CMake (CMake language)|[CMake variable lookup by name (string or absent)](layer1-inputs.md#variable)|Launch × 3|7,532|70,090|9.31|9.422|0.05625|cmake version 3.31.6 · extended|
|HCL (HCL2 native syntax)|[Numeric attribute lookup by name, including an absent name](layer1-inputs.md#attribute)|Resident × 3|0.44|1.386|3.15|9.14|0.04204|dep github.com/hashicorp/hcl/v2 v2.23.0 · extended|
|Nix (Nix expression)|[Numeric attribute lookup by name, including an absent name](layer1-inputs.md#attribute)|Launch × 3|20,025|70,459|3.52|21.69|0.0472|nix-instantiate (Nix) 2.18.1 · extended|
|HTML (HTML5 table cell fragment)|[DOM query by row and cell index, yielding span and text or null](layer1-inputs.md#cell)|Resident × 3|167.4|3.91|0.0234|420.9|0.09398|jsdom 26.1.0 · original|
|CSS|[Computed left margin in CSS pixels, including class and inline overrides](layer1-inputs.md#margin)|Resident × 3|388|2.348|0.00605|472.2|0.0599|jsdom 26.1.0 · original|
|LaTeX (LaTeX2e)|[Section counter observed after the supplied signed increment](layer1-inputs.md#counter)|Launch × 4|119,852|68,950|0.575|170.1|0.05158|pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) · original|
|XSLT (XSLT 1.0)|[Text emitted by the root template](layer1-inputs.md#first-text)|Resident × 3|65.97|29.75|0.451|0.4261|0.1739|libxslt 1.1.43 · original|
|XPath (XPath 1.0)|[Selected element string values in document order](layer1-inputs.md#nodes)|Resident × 3|19.4|29.27|1.51|0.1249|0.1292|libxml2 2.13.8 · original|
|XQuery (XQuery 3.1)|[Selected element string values in document order](layer1-inputs.md#nodes)|Launch × 3|2,023,486|212,348|0.105|2,030|0.1825|BaseX 10.5-1 · extended|
|TLA+ (TLA+ operator definition)|[Boolean result for each integer](layer1-inputs.md#predicate)|Launch × 6|774,945|70,932|0.0915|776.2|0.07082|tla2tools-1.7.4.jar sha256 936a262061c91469 · extended|
|Alloy (Alloy 6)|[Satisfiability at signed 5-bit integer inputs](layer1-inputs.md#bounded-predicate)|Resident × 5|13,686|2.908|0.000212|829.2|0.08278|alloy-6.2.0.jar sha256 6037cbeee0e8423c · extended|
|Prolog (ISO Prolog)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|851.2|2,548|2.99|36.6|0.07945|SWI-Prolog version 9.0.4 for x86_64-linux · original|
|Lean (Lean 4)|[Boolean result for each integer](layer1-inputs.md#predicate)|Threshold × 4,096|1,016|2,480|2.44|174.5|0.1076|Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) · extended|
|OpenQASM (OpenQASM 3.0)|[Unchanged q[0] measurement and outcome of an appended index probe](layer1-inputs.md#quantum)|Resident × 3|4,309|2.017|0.000468|4.694|0.08784|amazon-braket-default-simulator 1.32.0 · extended|

## Measurement hosts

|Suite|OS|CPU / architecture|CPython|
|---|---|---|---|
|original|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|extended|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|database|Linux-7.0.0-1020-azure-x86_64-with-glibc2.39|INTEL(R) XEON(R) PLATINUM 8573C / x86_64|3.12.16|
|windows|Windows-2025Server-10.0.26100-SP0|AMD64 Family 25 Model 1 Stepping 1, AuthenticAMD / AMD64|3.12.10|
|apple|macOS-26.7.2-arm64-arm-64bit|arm / arm64|3.12.10|
|industrial|Linux-7.0.0-1018-aws-x86_64-with-glibc2.39|Intel(R) Xeon(R) 6975P-C / x86_64|3.12.16|
|workstation|Windows-11-10.0.26300-SP0|Intel64 Family 6 Model 183 Stepping 1, GenuineIntel / AMD64|3.12.13|

## Reproduce

Use Python 3.12 and the per-suite tools and settings in the workflow. Replace `original` and its evidence filename for other suites. For CUDA and DAX use `--vendor-host --proof repro/layer2-vendor-host.json` on a Windows workstation equipped with the named engines.

```sh
python -X utf8 -B repro/layer2.py --suite original --out layer2-ci.json
python -X utf8 -B repro/language_speed.py --suite original --proof layer2-ci.json --out speed-original.json
python -X utf8 -B repro/language_speed.py --prepared --suite original --proof layer2-ci.json --out prepared-original.json
```

To regenerate, place the six CI artifact groups and both workstation JSON files under one directory, then run `python repro/language_speed_report.py --artifacts DIRECTORY`. To check the published tables against the committed raw record, run `python repro/language_speed_report.py --check`. The optional figure can be rebuilt with Matplotlib and `python repro/language_speed_plot.py`. Results are author measurements with public inputs. An independent replication remains open.
