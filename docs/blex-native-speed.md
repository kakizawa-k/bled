# Standalone BLEX native benchmark

[日本語](blex-native-speed.ja.md)

**79/82 fixtures produced BLEX bytecode and standalone Windows x64 PE files.** Both original and modified sources produced the expected output in the BLEX reference VM and in separate PE processes. 74 rows also have previously measured original-language times. RPG, PL/I, Apex and SAS lacked an available original environment. Excel refused macro execution for VBA.

The benchmark adds a bounded connection from the previously imported plans. It emits a verified BLEX3 mouth with a typed procedure. The procedure is read back from its bytes, its opcodes are lowered through Wasm into a verified BLX4 unit, and Bled’s existing x64 compiler and PE image builder generate the executable. The benchmark replaces the mouth’s fixed request/response envelope with batch input/output. The EXE reads runtime input from stdin and runs without Python, Wasmtime or an installed Bled. Wasmtime is used only to assemble text at build time. This path is provided by the benchmark scripts. The product’s contract/flow CLI and sealed HTTP runtime have different entry points.

XPath, XQuery and XSLT stopped at the executable-plan stage. All three require parsing raw XML, selecting elements and decoding their text. The current native bridge has no lowering for those operations. Their earlier source and plan measurements remain in the table.

## Same-host threshold comparisons

8 original implementations were also available on the workstation. All three columns use the same 4,096 integers, the same positional checksum (143,749), and the median of five timed samples after five warm-ups. Times are microseconds per batch. A ratio below 1 means the native executable took less time than the original implementation.

|Source|Original µs|Bled plan µs|BLEX native µs|Native / original|Local toolchain|
|---|---:|---:|---:|---:|---|
|JavaScript|65.8|1,367|13.67|0.208×|v24.18.0|
|TypeScript|64.6|1,411|13.68|0.212×|v24.18.0|
|Python|499.3|1,424|13.67|0.0274×|Python 3.12.13|
|Java|86.4|1,372|12.7|0.147×|java 25 2025-09-16 LTS|
|C|1.9|1,397|13.68|7.2×|Microsoft(R) C/C++ Optimizing Compiler Version 19.44.35224 for x64|
|C++|4.3|1,386|12.71|2.96×|Microsoft(R) C/C++ Optimizing Compiler Version 19.44.35224 for x64|
|Rust|2.2|1,413|13.67|6.21×|rustc 1.94.1 (e408947bf 2026-03-25)|
|PowerShell|4,435|1,467|14.06|0.00317×|PowerShell 7.6.9|

![Three execution paths on the same host, microseconds per batch](blex-native-speed.png)

The workstation had a .NET runtime but lacked the SDK needed to repeat the F# original. Its earlier original time is included below.

## All 82 prepared workloads

All times below are µs per input batch. The two historical columns reproduce the previous medians, with their original host and toolchain. The last two run on the current workstation. Cross-host columns are contextual comparisons. Threshold rows use 4,096 inputs. Resident rows use the published boundary vectors with input packed before timing. Launch rows include process creation, with the same input grouping as the earlier command comparison. New native-only rows with unavailable originals use the boundary vectors. Lua’s old pair and current CPython control use CPU time. The current CPython control batches 128 runs per sample to resolve the Windows CPU clock. The PE clock measures elapsed time.

|Language / notation|Fixture task|Mode|Previous original µs|Previous plan µs|Current plan µs|Native EXE µs|
|---|---|---|---:|---:|---:|---:|
|JavaScript|Boolean result for each integer|4,096 decisions|105|2,563|1,367|13.67|
|TypeScript|Boolean result for each integer|4,096 decisions|114.7|2,610|1,411|13.68|
|Python|Boolean result for each integer|4,096 decisions|786|2,687|1,424|13.67|
|Java|Boolean result for each integer|4,096 decisions|107.8|2,625|1,372|12.7|
|C#|Boolean result for each integer|4,096 decisions|29.7|2,643|1,403|13.62|
|PHP|Boolean result for each integer|4,096 decisions|709.9|2,628|1,365|13.67|
|Ruby|Boolean result for each integer|4,096 decisions|302.2|2,685|1,369|13.22|
|Go|Boolean result for each integer|4,096 decisions|5.958|2,747|1,380|12.7|
|C|Boolean result for each integer|4,096 decisions|3.408|2,641|1,397|13.68|
|C++|Boolean result for each integer|4,096 decisions|3.407|2,634|1,386|12.71|
|Rust|Boolean result for each integer|4,096 decisions|3.589|2,657|1,413|13.67|
|Ada|Boolean result for each integer|4,096 decisions|13.91|2,468|1,375|13.71|
|x86 assembly|Destination register after one assembled instruction, including wraparound|resident|649.4|5.302|2.9|0.013|
|Arm assembly|Destination register after one assembled instruction, including wraparound|resident|656|4.93|2.9|0.012|
|RISC-V assembly|Destination register after one assembled instruction, including wraparound|resident|623.7|4.948|2.8|0.012|
|Swift|Boolean result for each integer|4,096 decisions|5.06|2,699|1,364|13.68|
|Kotlin|Boolean result for each integer|4,096 decisions|92.88|2,602|1,403|13.67|
|Objective-C|Boolean result for each integer|4,096 decisions|28.22|2,556|1,374|13.75|
|Dart|Boolean result for each integer|4,096 decisions|11.41|2,629|1,377|14.64|
|Object Pascal (Delphi)|Boolean result for each integer|4,096 decisions|10|2,555|1,366|13.37|
|COBOL|Unsigned COMPUTE ROUNDED result or SIZE ERROR|with launch|5,494|66,907|80,016|5,581|
|RPG|Exact signed-decimal representability at the declared precision and scale|resident|—|—|6|0.572|
|PL/I|Exact signed-decimal representability at the declared precision and scale|resident|—|—|5.7|0.572|
|ABAP|Boolean result for each integer|with launch|116,848|66,692|93,153|5,411|
|Apex|Boolean result for each integer|resident|—|—|2.2|0.013|
|VBA|Boolean result for each integer|resident|—|—|2.2|0.013|
|Erlang|Boolean result for each integer|4,096 decisions|74.25|2,646|1,387|13.67|
|Elixir|Boolean result for each integer|4,096 decisions|78.88|2,494|1,410|14.65|
|Scala|Boolean result for each integer|4,096 decisions|174.2|2,700|1,369|14.65|
|Clojure|Boolean result for each integer|4,096 decisions|1,073|2,643|1,369|13.69|
|Haskell|Boolean result for each integer|4,096 decisions|2,020|2,470|1,449|14.16|
|F#|Boolean result for each integer|4,096 decisions|8.679|2,996|1,396|14.65|
|OCaml|Boolean result for each integer|4,096 decisions|154|2,633|1,436|14.19|
|Fortran|Boolean result for each integer|4,096 decisions|7.783|2,715|1,388|14.65|
|R|Boolean result for each integer|4,096 decisions|18|2,629|1,362|13.68|
|Julia|Boolean result for each integer|4,096 decisions|3.982|2,615|1,366|14.65|
|MATLAB|Boolean result for each integer|4,096 decisions|17.4|2,486|1,380|14.65|
|SAS|Rows retained by the DATA step|resident|—|—|1.1|0.046|
|Wolfram Language|Boolean result for each integer|resident|1,822|3.769|2.1|0.013|
|SQL|Projected row IDs, sorted with duplicates retained|resident|5.398|3.537|2.3|0.122|
|PL/SQL|Integer returned or assigned by the procedural query|resident|497.1|3.277|1.9|0.011|
|T-SQL|Integer returned or assigned by the procedural query|resident|971.9|6.9|2|0.011|
|PL/pgSQL|Integer returned or assigned by the procedural query|resident|185|5.646|1.8|0.011|
|DAX|Fee after evaluating the two branches at the threshold|resident|13,710|1.3|1.4|0.014|
|Power Query M|Fee after evaluating the two branches at the threshold|with launch|2,870,727|85,714|81,378|4,753|
|Cypher|IDs of matched Order nodes, sorted|resident|6,664|3.531|1.6|0.122|
|SPARQL|Matching RDF subjects, sorted with solution multiplicity|resident|263.9|3.872|2.1|0.267|
|CUDA C++|Entire output buffer after one race-free CUDA block|resident|105.1|1.3|1.5|0.05|
|OpenCL C|Entire buffer after a 1-D CPU OpenCL launch with an offset|resident|145.4|2.062|1.3|0.045|
|GLSL|Four-component gl_Position captured for each submitted vertex|resident|34.54|2.136|1.2|0.02|
|HLSL|RGBA32F pixels from the compiled HLSL fragment shader|resident|240.9|1.899|1.2|0.02|
|WGSL|Original WGSL dispatch and invocation count from an atomic counter probe|resident|971.2|1.881|1.1|0.006|
|Metal Shading Language|Entire shared buffer after a Metal dispatch|resident|1,184|1.209|1.3|0.05|
|Lua|Boolean result for each integer|4,096 decisions|233|2,681|1,343|13.67|
|GDScript|Boolean result for each integer|4,096 decisions|628|2,495|1,393|13.66|
|Verilog|Output q after each settled binary clock/data sample|with launch|7,660|69,813|77,302|5,222|
|SystemVerilog|Output q after each settled binary clock/data sample|with launch|7,602|69,956|78,250|5,072|
|VHDL|Output q after each settled binary clock/data sample|with launch|21,253|70,013|88,679|5,438|
|Verilog-AMS|Device current for the applied DC terminal voltages|with launch|9,441|66,570|81,887|5,489|
|Ladder diagram|Named coil outputs across successive contact-input scans|resident|2.003|0.829|0.6|0.005|
|Structured Text|Boolean result for each integer|resident|2.004|3.083|2.3|0.014|
|G-code|Final X, Y and feed in absolute/relative millimetre mode|resident|1,264|1.769|1|0.007|
|Modelica|Initial derivative at each supplied state|with launch|350,181|199,679|258,029|15,367|
|Bash|Lines written to stdout for each integer|with launch|30,748|418,914|505,790|36,996|
|PowerShell|Boolean result for each integer|4,096 decisions|10,555|2,680|1,467|14.06|
|Perl|Boolean result for each integer|4,096 decisions|410.8|2,665|1,418|14.8|
|AWK|Projected fields in record order|with launch|9,743|138,232|163,726|11,722|
|Make|Does GNU make consider the target out of date?|with launch|19,699|383,493|353,789|22,681|
|CMake|CMake variable lookup by name (string or absent)|with launch|7,532|70,090|86,190|5,833|
|HCL|Numeric attribute lookup by name, including an absent name|resident|0.44|1.386|0.7|0.013|
|Nix|Numeric attribute lookup by name, including an absent name|with launch|20,025|70,459|86,781|5,773|
|HTML|DOM query by row and cell index, yielding span and text or null|resident|167.4|3.91|2.2|0.012|
|CSS|Computed left margin in CSS pixels, including class and inline overrides|resident|388|2.348|1.3|0.066|
|LaTeX|Section counter observed after the supplied signed increment|with launch|119,852|68,950|89,040|6,441|
|XSLT|Text emitted by the root template|No native lowering|65.97|29.75|—|—|
|XPath|Selected element string values in document order|No native lowering|19.4|29.27|—|—|
|XQuery|Selected element string values in document order|No native lowering|2,023,486|212,348|—|—|
|TLA+|Boolean result for each integer|with launch|774,945|70,932|84,674|5,664|
|Alloy|Satisfiability at signed 5-bit integer inputs|resident|13,686|2.908|1.5|0.011|
|Prolog|Boolean result for each integer|4,096 decisions|851.2|2,548|1,382|14.53|
|Lean|Boolean result for each integer|4,096 decisions|1,016|2,480|1,405|13.68|
|OpenQASM|Unchanged q[0] measurement and outcome of an appended index probe|resident|4,309|2.017|1.7|0.008|

The matrix counts source fixtures. Their 158 source variants produced 58 distinct PE images because some languages lower to identical operations. Both hosts produced the same artifact hashes.

## Including conversion and executable creation

Milliseconds per original boundary batch. For each sample the native path reimports the source, emits BLEX, builds a fresh standalone PE, starts it and reads the result. The Python measurement process, loaded packages and shared port definitions are warm. The source path does not reuse an existing compiled executable.

|Language / notation|Previous original ms|Previous plan ms|Source → EXE → output ms|BLEX bytes|PE bytes|
|---|---:|---:|---:|---:|---:|
|JavaScript|34.89|0.08744|57.37|127|2,296,320|
|TypeScript|117.2|0.08218|61.26|127|2,296,320|
|Python|18.44|0.2242|59.97|127|2,296,320|
|Java|468.5|0.08333|61|127|2,296,320|
|C#|186.1|0.0808|56.72|127|2,296,320|
|PHP|67.3|0.07515|55.82|127|2,296,320|
|Ruby|66.71|0.07362|60.49|127|2,296,320|
|Go|217.4|0.07774|52.58|127|2,296,320|
|C|37.43|0.06907|62.25|127|2,296,320|
|C++|70.09|0.08237|63.81|127|2,296,320|
|Rust|123.1|0.0776|57.96|127|2,296,320|
|Ada|121.1|0.1318|55.63|127|2,296,320|
|x86 assembly|21.28|0.07191|55.23|126|2,296,320|
|Arm assembly|22.54|0.08693|60.43|126|2,296,320|
|RISC-V assembly|21.8|0.07934|54.08|126|2,296,320|
|Swift|118|0.09281|54.21|127|2,296,320|
|Kotlin|3,832|0.1106|55.46|127|2,296,320|
|Objective-C|37.27|0.1057|61.76|127|2,296,320|
|Dart|218.5|0.08884|57.37|127|2,296,320|
|Object Pascal (Delphi)|37.17|0.1472|57.65|127|2,296,320|
|COBOL|123.8|0.1298|68.99|4,161|2,310,144|
|RPG|—|—|72.14|2,803|2,306,048|
|PL/I|—|—|74.33|2,803|2,306,048|
|ABAP|485|0.06668|56.99|127|2,296,320|
|Apex|—|—|65.92|127|2,296,320|
|VBA|—|—|53.77|127|2,296,320|
|Erlang|386.1|0.09566|59.95|127|2,296,320|
|Elixir|367.7|0.08477|61.84|127|2,296,320|
|Scala|2,380|0.08273|61.12|127|2,296,320|
|Clojure|770.2|0.06975|56.92|127|2,296,320|
|Haskell|167.4|0.07276|60.66|127|2,296,320|
|F#|1,520|0.07005|67.16|127|2,296,320|
|OCaml|34.7|0.06278|60.14|127|2,296,320|
|Fortran|71.15|0.1005|57.53|127|2,296,320|
|R|167.8|0.06419|55.17|127|2,296,320|
|Julia|218.2|0.06254|65.12|127|2,296,320|
|MATLAB|67|0.07602|58.25|127|2,296,320|
|SAS|—|—|61.43|898|2,298,880|
|Wolfram Language|2,573|0.07602|57.93|127|2,296,320|
|SQL|0.3165|0.08934|60.92|1,718|2,302,976|
|PL/SQL|118.8|0.1604|54.92|126|2,296,320|
|T-SQL|2,813|0.2221|57.03|126|2,296,320|
|PL/pgSQL|67.96|0.119|54.45|126|2,296,320|
|DAX|4,407|0.1107|56.51|145|2,296,832|
|Power Query M|2,740|0.1115|60.9|145|2,296,832|
|Cypher|21.2|0.1393|63.12|1,718|2,302,976|
|SPARQL|6.144|0.09002|68.77|3,330|2,311,168|
|CUDA C++|18.45|0.0593|64.07|672|2,298,880|
|OpenCL C|30.25|0.2077|64.63|640|2,298,880|
|GLSL|21.09|0.07451|54.94|504|2,297,856|
|HLSL|72.91|0.09177|58.81|504|2,297,856|
|WGSL|14.1|0.05563|59.95|126|2,296,320|
|Metal Shading Language|453.5|0.08254|58.51|672|2,298,880|
|Lua|5.67|0.08798|61.39|127|2,296,320|
|GDScript|1,177|0.07974|62.19|127|2,296,320|
|Verilog|19.98|0.1717|63.06|438|2,297,856|
|SystemVerilog|20.19|0.1538|55.53|438|2,297,856|
|VHDL|44.4|0.3313|62.09|438|2,297,856|
|Verilog-AMS|44.59|0.07977|60.39|126|2,296,320|
|Ladder diagram|554.3|0.05772|62.74|232|2,296,832|
|Structured Text|337.6|0.05371|63.37|127|2,296,320|
|G-code|1.648|0.07211|61.86|160|2,296,832|
|Modelica|2,310|0.05823|62.23|126|2,296,320|
|Bash|29.49|0.07651|65.95|187|2,296,832|
|PowerShell|221.3|0.162|65.85|127|2,296,320|
|Perl|7.216|0.09963|64.01|127|2,296,320|
|AWK|9.436|0.09557|112.2|12,090|2,332,160|
|Make|20.39|0.07039|57.72|137|2,296,832|
|CMake|9.422|0.05625|63.57|248|2,296,832|
|HCL|9.14|0.04204|57.67|200|2,296,832|
|Nix|21.69|0.0472|62.12|200|2,296,832|
|HTML|420.9|0.09398|63.17|201|2,296,832|
|CSS|472.2|0.0599|65.38|856|2,299,392|
|LaTeX|170.1|0.05158|60.37|126|2,296,320|
|XSLT|0.4261|0.1739|—|—|—|
|XPath|0.1249|0.1292|—|—|—|
|XQuery|2,030|0.1825|—|—|—|
|TLA+|776.2|0.07082|61.86|127|2,296,320|
|Alloy|829.2|0.08278|65.47|133|2,296,320|
|Prolog|36.6|0.07945|62.26|127|2,296,320|
|Lean|174.5|0.1076|57.77|127|2,296,320|
|OpenQASM|4.694|0.08784|55.75|139|2,296,320|

## Scope and reproduction

These are the named examples. Shader and circuit results are x64 CPU calculations of the observable pixels, buffers or waveforms. Assembly fixtures compute the named register result on x64, including the Arm and RISC-V fixtures. Decimal operations parse the input text in native code. The fixed-width ABI bounds buffers, relations and waveforms at eight entries and key text at 16 UTF-8 bytes. The SQL fixture accepts the published nullable amount / one-character ID schema. The RDF fixture preserves distinct triples and solution multiplicity for its bounded IRIs. The AWK fixture reads raw ASCII records with one letter and one signed integer. General XML input is outside the bridge.

The PE warms up five times and reports five samples. For resident timing it repeats each batch until the shortest of the five spans reaches 12 ms, using the standalone Windows clock. The number of repeats and the unnormalized elapsed spans are preserved in the JSON. Reading stdin and writing the timing report are outside those intervals. All recorded sample processes used the resource-capped harness. One manual check of the shell example ran outside that harness and supplied no samples. The command mode measures the process from the caller. Prior source implementations can include database calls, emulators, SIMD or GPU transfer. The workload and execution boundary matter for interpreting each number.

Workstation · Windows-11-10.0.26300-SP0 / Intel(R) Core(TM) i9-14900K / CPython 3.12.13

Hosted repeat · Windows-2022Server-10.0.20348-SP0 / AMD EPYC 7763 64-Core Processor / CPython 3.12.10

[Raw timings, executable hashes and observations](../repro/blex-native-results.json) · [Previous measurements](language-speed.md) · [Windows CI](https://github.com/kakizawa-k/bled/actions/runs/46164752415) · [Git ac04156](https://github.com/kakizawa-k/bled/commit/ac04156787c1e02eeb008c966b89734e2570a7c4)

On x64 Windows with Python 3.12, run the commands below from the repository root. The output directory includes original and changed source hashes, PE files, BLEX files, verified BLX4 units and binary stdin samples. The CI artifact contains the same file layout. A copied C executable was also run in an empty directory with only System32 on PATH. The fault checks exercise 128 source variants on additional inputs, reject damaged BLEX bytes and detect a native executable with a changed comparison. Two runs with public inputs are recorded. A third-party replication with independent inputs remains open.

```powershell
python -m pip install ".[ingest]" wasmtime==36.0.0
python -X utf8 -B repro/blex_speed.py --output native-evidence
python -X utf8 -B repro/blex_speed_controls.py --out native-evidence/controls.json
python -X utf8 -B repro/blex_speed_faults.py native-evidence
python -X utf8 -B repro/blex_speed_report.py --check
```

Run the C fixture directly from an extracted artifact in PowerShell. It prints six 32-bit words in hexadecimal for the six original boundary inputs.

```powershell
$r = (Get-Content -Raw results.json | ConvertFrom-Json).cases | Where-Object id -eq c
$v = $r.variants[0]
cmd.exe /d /c "objects\$($v.exe) < objects\$($v.stdin)"
```
