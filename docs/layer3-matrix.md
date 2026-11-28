# Layer 3 across 82 input and 82 output formats

[日本語](layer3-matrix.ja.md)

All 6,724 ordered pairs were attempted with two source variants each. 1,592 directions matched, including 77 same-format directions.

The shared integer threshold accounts for 1,444 matched directions. The remaining 148 matched directions cover all other tested observations combined.

## Banking and enterprise source examples

Of the 4,975 directions outside the profiles at 44a90a9, 4 now match. Each source variant was tried against all 82 outputs. The four ✓² cells below had no previous match.

| Source | Standalone targets | Behavior | Observed values in cents |
| --- | --- | --- | --- |
| COBOL | ABAP / SQL | Apply 5% or 15% to a signed posting and round to whole cents, with ties away from zero. | At 5%, 9 / 10 / 11 give 0 / 1 / 1. At 15%, +10 and −10 give +2 and −2. |
| ABAP | COBOL / SQL | Sum signed postings in the selected currency (USD or EUR). Repeated postings count separately. | USD +125, EUR +90, USD −30 give USD 95 or EUR 90. An empty ledger gives 0. Two EUR refunds of 7 give −14. |

The unit contains a COBOL COMPUTE ... ROUNDED statement or an ABAP internal-table loop. Each generated fragment runs in its own host with only declarations, input setup and output collection. GnuCOBOL compiles the COBOL programs, the open-source abaplint transpiler/runtime executes ABAP, and SQLite executes parameterized SQL. SAP application-server behavior is unmeasured.

Inputs use signed integer cents up to 10,000,000 in magnitude, positive whole percentages through 100, and at most 128 ledger rows with three uppercase ASCII currency letters. The fixtures exercise two rates on 11 amounts and two currency filters on six ledgers. Each result is compared with the native source, the Bled operation and a fixed oracle. Currency conversion, other decimal scales, database transactions and overflow behavior are outside this profile.

```sh
python repro/layer3_examples.py --banking --out fresh-banking.json
python repro/layer3.py --banking-evidence fresh-banking.json
```

Use GnuCOBOL, Node and both abaplint packages pinned in CI. Set BLED_ABAP_TOOLS to the npm prefix containing those packages.

[Banking inputs and expected values](../repro/layer3-banking-examples.json) · [Runtime versions, output hashes and observations](../repro/layer3-banking-evidence.json)

## OS and embedded source examples

Of the 4,984 directions outside the profiles at d87ff4e, 9 now match. Both variants of each source were tried against all 82 targets. Each of these three examples emits an x86-32, AArch64 and RV32I instruction block. The full matrix marks these additional source matches with ✓².

| Native source | Compared behavior | Boundary observation |
| --- | --- | --- |
| C17 | Extract five bits from an unsigned 32-bit register value. | For 0x1000, shifting by 4 gives 0 and shifting by 12 gives 1. All bits set gives 31 in either case. |
| C++17 | Advance the index of a power-of-two ring using unsigned addition and a mask. | At index 7, an 8-slot ring wraps to 0 and a 16-slot ring advances to 8. UINT32_MAX advances to 0 in both. |
| Rust 2021 | Decode two unsigned bytes into a 16-bit sample, in either byte order. | [0x34, 0x12] gives 4660 little-endian and 13330 big-endian. [0xff, 0xff] gives 65535 in both. |

The native functions run after compilation with cc, c++ and rustc. LLVM MC assembles the generated target text; Unicorn executes the resulting machine bytes and the checker reads the result register at the end of each block. The input word and zero-extended result use EAX, W0 or a0. The Rust source takes a two-byte array by value. Its target harness places the same bytes in read-only memory and passes their address in EAX, X0 or a0. The decoder also uses EDX, W1 or t0 as a scratch register. It checks an odd address and the last two bytes of a mapped page, and checks every target data read against those two bytes.

These are fall-through instruction blocks with a documented register interface. The comparison covers returned values and reads of the supplied bytes in emulation. Device I/O, hardware timing, interrupts, concurrent ring access and a platform function-call ABI are outside its scope.

```sh
python repro/layer3_examples.py --embedded --out fresh-embedded.json
python repro/layer3.py --embedded-evidence fresh-embedded.json
```

[Embedded inputs and boundary oracles](../repro/layer3-embedded-examples.json) · [Compiler and emulator versions, hashes and measurements](../repro/layer3-embedded-evidence.json)

## Scientific computing and statistics inputs

The R and Julia examples cover 4 of the 4,988 previously uncovered directions at ced8732. Each of the two source variants was tried against all 82 destinations. A ✓² in the full matrix identifies a direction covered by an additional input example.

| Source and operation | Generated targets | Result on a boundary probe |
| --- | --- | --- |
| R · quantile(type = 7) | SQL / GNU awk | Drop missing samples, sort and interpolate. On [8, NA, −4, 0, 4] the 25th percentile is −1 and the 75th is 5. Empty and all-missing samples yield a missing scalar. A single observation yields itself. |
| Julia · diff(diff(x)) ./ h² | SQL / GNU awk | Take the second difference at each interior point and divide by the squared grid spacing. On [0, 1, 4, 9, 16] all three results are 0.5 for h = 2, and 0.125 for h = 4. Fewer than three points give an empty vector. A linear series gives zeros. |

Both profiles use at most 128 finite samples with absolute value up to one million in multiples of 0.25. R also accepts missing values. The input grammar admits percentile operands 0, 25, 50, 75 and 100 or positive grid spacings 1, 2, 4 and 8. The matrix measures the two variants shown per example. The selected numbers and interpolation weights have exact binary representations, so these comparisons use exact numeric results. Arbitrary floating-point error, NaN propagation and irregular grids are outside this measurement.

Run the sources with Rscript and Julia. SQLite takes a JSON array bound to :samples. For GNU awk, feed one series per process, one sample per line, using NA for a missing sample. The quantile returns one number or missing; the stencil returns the interior values in input order. Both output programs run independently of Bled.

```sh
python repro/layer3_examples.py --science --out fresh-science.json
python repro/layer3.py --science-evidence fresh-science.json
```

[Science inputs and explicit expected values](../repro/layer3-science-examples.json) · [Native versions, hashes and observations](../repro/layer3-science-evidence.json)

## Additional web, mobile and functional inputs

These three inputs add 6 unique directions from the 4,994 outside the profiles at 9d30847. Each new example was tried against all 82 outputs with two source variants. A match belongs to the named example. In the full matrix ✓² marks a match from a second input example; each language pair counts once.

| Discipline and source | New outputs | Behavior and boundaries |
| --- | --- | --- |
| Web · JavaScript | SQL / XSLT | Read all values of a decoded query key. Switching tag to lang changes the selection. Empty input, absent keys, case, repeated keys, empty strings, Unicode and literal + or %2B are preserved according to URLSearchParams.getAll. |
| Mobile · Swift | SQL / XPath | Compute the zero-based first visible row of a fixed-height list. Negative overscroll yields row 0. At offset 48 a 48-pixel row yields index 1; a 64-pixel row still yields 0. Both signed 32-bit extremes are included. |
| Functional · OCaml | SQL / XSLT | Left-fold digits into a rolling checksum modulo 97. With multiplier 7, [1,2,3] yields 66 and [3,2,1] yields 65. With multiplier 11 the same lists yield 49 and 95. The empty list yields 0. |

The query input is a sequence of decoded string pairs. Raw URL parsing is outside the probe. The Swift probe covers integer pixel offsets and a fixed row height on a list without a known end. The fold covers up to 128 decimal digits. SQL binds a JSON array or an integer. XML targets receive entries/pair with key and value children, scroll/@offset, or digits/digit. XSLT emits an items/item sequence or one result element.

The native source runs in Node.js, Swift or OCaml. SQLite, libxml2 and libxslt execute the generated queries. Each result is checked against the source, Bled and explicit expected values. A third operand and unsupported edits are tested separately. To reproduce with these source tools, CPython 3.12, the ingest extra and lxml 5.4.0 installed, run the two commands below.

```sh
python repro/layer3_examples.py --out fresh-inputs.json
python repro/layer3.py --input-evidence fresh-inputs.json
```

[Source variants, inputs and oracles](../repro/layer3-input-examples.json) · [Versions, hashes and observations](../repro/layer3-input-evidence.json)

## Earlier expansion of non-predicate outputs

The earlier expansion at 9d30847 moved 68 of the 5,062 directions outside the profiles at 316a61f to matched. Every earlier cell is checked against the matrix at commit 316a61f. New matches are marked ✓+ in the full tables.

| Discipline | New as input | New as output |
| --- | --- | --- |
| Web and servers | 0 | 38 |
| OS and embedded | 6 | 0 |
| Mobile and desktop | 0 | 6 |
| Enterprise | 1 | 0 |
| Distributed and functional | 0 | 6 |
| Science and statistics | 0 | 6 |
| Databases and analytics | 18 | 6 |
| GPU and games | 4 | 2 |
| Electronics | 12 | 0 |
| Industrial | 11 | 1 |
| Operations and build | 6 | 0 |
| Documents and transformation | 9 | 3 |
| Verification, logic and quantum | 1 | 0 |

| Input discipline | Source | What is compared | New targets | Matches |
| --- | --- | --- | --- | --- |
| OS and embedded | x86 assembly, Arm assembly, RISC-V assembly | Destination register after one assembled instruction, including wraparound | Python, JavaScript | 6 |
| Enterprise | COBOL | Unsigned COMPUTE ROUNDED result or SIZE ERROR | Python | 1 |
| Databases and analytics | PL/SQL, T-SQL, PL/pgSQL | Integer returned or assigned by the procedural query | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 18 |
| GPU and games | Metal Shading Language | Entire shared buffer after a Metal dispatch | OpenCL C | 1 |
| GPU and games | CUDA C++ | Entire output buffer after one race-free CUDA block | OpenCL C | 1 |
| GPU and games | OpenCL C | Entire buffer after a 1-D CPU OpenCL launch with an offset | Python, JavaScript | 2 |
| Electronics | Verilog-AMS | Device current for the applied DC terminal voltages | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| Electronics | Verilog, SystemVerilog, VHDL | Output q after each settled binary clock/data sample | Python, JavaScript | 6 |
| Industrial | Modelica | Initial derivative at each supplied state | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| Industrial | Ladder diagram | Named coil outputs across successive contact-input scans | Python, JavaScript, Structured Text | 3 |
| Industrial | G-code | Final X, Y and feed in absolute/relative millimetre mode | Python, JavaScript | 2 |
| Operations and build | CMake | CMake variable lookup by name (string or absent) | Python, JavaScript | 2 |
| Operations and build | HCL, Nix | Numeric attribute lookup by name, including an absent name | Python, JavaScript | 4 |
| Documents and transformation | LaTeX | Section counter observed after the supplied signed increment | Python, JavaScript, SQL, Object Pascal (Delphi), OCaml, Fortran | 6 |
| Documents and transformation | XPath, XQuery | Selected element string values in document order | XSLT | 2 |
| Documents and transformation | XSLT | Text emitted by the root template | XPath | 1 |
| Verification, logic and quantum | OpenQASM | Unchanged q[0] measurement and outcome of an appended index probe | Python | 1 |

The first expansion added outputs for web, mobile and functional formats. The three additional source examples are listed above. The science group gains Fortran output; the SAS source still lacks a native reference.

CUDA uses a single race-free block with local indexing. Metal uses grid-wide indexing across workgroups. The generated OpenCL C kernels run on a CPU OpenCL device with explicit group sizes. The ladder output is a Structured Text function compiled by MatIEC. Both use the same domain inputs as the source. Scalar current and derivative are compared at −2, 0 and 3, independently of a time-domain simulation. OpenQASM covers a zero-initialized register and a measurement-index probe.

Python and JavaScript expose observe(x) for the additional directions. Scalar SQL uses a bound :x parameter. Free Pascal, OCaml and GNU Fortran execute the generated scalar routines. The generated XSLT returns one item element per selected node, preserving empty strings, order and multiplicity. The reverse first-text operation is a scalar XPath string.

| Code | Directions | Outcome |
| --- | --- | --- |
| ✓ | 1592 | Emitted bytes executed and source, Bled, output and oracle agreed |
| S | 76 | Emitted; source reference unavailable |
| T | 76 | Emitted; target reference unavailable |
| B | 9 | Emitted; both references unavailable |
| – | 4971 | Outside the target observation or fixed operand profile |

Of the matched directions, 275 are within one discipline and 1317 cross disciplines. The unit is the structured source import. Raw machine-code disassembly is outside this experiment.

## What each comparison covers

Each format contributes a primary program, declaration or expression. C, C++, Rust, JavaScript, Swift, OCaml, R, Julia, COBOL and ABAP also contribute a second example. An input is imported once per variant. The writer reads the lowered Bled operation and its operands. Each target has a bounded set of observations. The matrix includes pairs across disciplines when their observation and calling convention match. The three instruction-set examples retain their own input registers.

The shared integer predicate takes nonnegative signed-32-bit-range amounts. Fixtures compare thresholds 7 and 8 at 0, 6, 7, 8, 9 and 2,147,483,647. Hardware instead samples q at each clock/data change. SQL observes sorted IDs including duplicates, XPath observes strings in document order, and XSLT observes only the first string. A controller scan, a rendered pixel and a queried row each have their own input and output contract.

Writers accept the listed profile's fixed fields and one varying operand. Integer literals are limited to 1–9, shader scalars to 1.0–9.0, and named signals or prerequisites to the fixture vocabulary. The two tested values per row appear below. Dialects that return a fragment use the native harness from the level-two experiment, such as a testbench, a relation, or a query host. The generated fragment runs without Bled. The Make example uses query mode only. Numeric performance, production migration and behaviors outside these probes remain unmeasured.

The matrix checks the digest of both generated artifacts for each eligible pair, the observation kind and the runtime input digest. Calls with identical target code, target runtime and inputs share an execution. Native output is compared with both Bled variants and the independent boundary oracle. Exchanging the variants must change at least one observation. Results are developer measurements on public fixtures.

## Reproduce

Install CPython 3.12 and the ingest extra. From the repository root, the first check regenerates all directions in memory and compares both documents with the published native receipts. The last four commands run a small JavaScript-to-Python example.

```sh
python -m pip install ".[ingest]"
python repro/layer3.py
python -c "from pathlib import Path; Path('fee.js').write_text('function free(amount) { return amount >= 7; }')"
python -m bled ingest read javascript fee.js -o unit.json
python -m bled ingest export unit.json --to python -o generated.py
python -I -S -c "import runpy; f = runpy.run_path('generated.py')['free']; print([f(i) for i in (6,7,8)])"
```

For a non-predicate example, export the COBOL decimal field to Python. The probe applies the same rounded assignment used by the COBOL source observer. The three results are 0.00, 0.01 and overflow.

```sh
python -c "from pathlib import Path; Path('amount.cob').write_text('01 AMOUNT PIC 9(7)V9(2).', encoding='ascii')"
python -m bled ingest read cobol amount.cob -o amount.json
python -m bled ingest export amount.json --to python -o amount.py
python -I -S -c "import runpy; f = runpy.run_path('amount.py')['observe']; print([f(x) for x in ('0.004','0.005','9999999.995')])"
```

For a fresh native run, provision the toolchains in the CI workflow, run the corresponding layer2.py suite and pass its JSON to layer3_evidence.py. Collect the six layer3-*.json artifacts with layer3.py --collect DIR. The published receipts also include CUDA and DAX target runs on the vendor workstation with the recorded layer-two source observations. The CI jobs cover the hosted profiles. See the receipts for runtime versions, input and code hashes and actual outputs.

For the additional targets run repro/layer3_domains.py --out extra.json in a host with the listed target tools. CI measures the portable targets, OpenCL and Structured Text in three jobs. Pass their three JSON files to repro/layer3.py --domain-evidence FILE1 FILE2 FILE3. That checker regenerates every selected output, checks both code hashes and the input digest, and compares the target observations to Bled, the source receipts and the boundary oracle.

[Domain receipts](../repro/layer3-domain-evidence.json) · [CI](../.github/workflows/ci.yml) · [JSON](../repro/layer3-evidence.json) · [Inputs](../repro/layer2_inputs.py) · [Level 1/2](layer1-inputs.md)

## Matched directions by discipline

Rows are input disciplines; columns are output disciplines. Cells show matched / attempted.

| Input / output | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 Web and servers | 64/64 | 32/56 | 40/40 | 8/48 | 56/56 | 40/48 | 1/64 | 16/64 | 0/32 | 8/32 | 16/64 | 1/48 | 24/40 |
| 2 OS and embedded | 38/56 | 28/49 | 20/35 | 4/42 | 28/49 | 20/42 | 0/56 | 8/56 | 0/28 | 4/28 | 8/56 | 0/42 | 12/35 |
| 3 Mobile and desktop | 40/40 | 20/35 | 25/25 | 5/30 | 35/35 | 25/30 | 1/40 | 10/40 | 0/20 | 5/20 | 10/40 | 1/30 | 15/25 |
| 4 Enterprise | 9/48 | 4/42 | 5/30 | 4/36 | 7/42 | 5/36 | 2/48 | 2/48 | 0/24 | 1/24 | 2/48 | 0/36 | 3/30 |
| 5 Distributed and functional | 56/56 | 28/49 | 35/35 | 7/42 | 49/49 | 35/42 | 1/56 | 14/56 | 0/28 | 7/28 | 14/56 | 1/42 | 21/35 |
| 6 Science and statistics | 40/48 | 20/42 | 25/30 | 5/36 | 35/42 | 25/36 | 2/48 | 10/48 | 0/24 | 5/24 | 12/48 | 0/36 | 15/30 |
| 7 Databases and analytics | 6/64 | 0/56 | 3/40 | 0/48 | 3/56 | 3/48 | 19/64 | 0/64 | 0/32 | 0/32 | 0/64 | 0/48 | 0/40 |
| 8 GPU and games | 18/64 | 8/56 | 10/40 | 2/48 | 14/56 | 10/48 | 0/64 | 12/64 | 0/32 | 2/32 | 4/64 | 0/48 | 6/40 |
| 9 Electronics | 8/32 | 0/28 | 1/20 | 0/24 | 1/28 | 1/24 | 1/32 | 0/32 | 10/16 | 0/16 | 0/32 | 0/24 | 0/20 |
| 10 Industrial | 14/32 | 4/28 | 6/20 | 1/24 | 8/28 | 6/24 | 1/32 | 2/32 | 0/16 | 5/16 | 2/32 | 0/24 | 3/20 |
| 11 Operations and build | 22/64 | 8/56 | 10/40 | 2/48 | 14/56 | 10/48 | 0/64 | 4/64 | 0/32 | 2/32 | 12/64 | 0/48 | 6/40 |
| 12 Documents and transformation | 2/48 | 0/42 | 1/30 | 0/36 | 1/42 | 1/36 | 1/48 | 0/48 | 0/24 | 0/24 | 0/48 | 11/36 | 0/30 |
| 13 Verification, logic and quantum | 25/40 | 12/35 | 15/25 | 3/30 | 21/35 | 15/30 | 0/40 | 6/40 | 0/20 | 3/20 | 6/40 | 0/30 | 11/25 |

## Assumptions by discipline

| Discipline | Observation boundary |
| --- | --- |
| Web and servers | The examples observe an amount predicate and JavaScript query-value selection. Network I/O is outside scope. |
| OS and embedded | Alongside the predicates and single-instruction addition examples, C bitfields, C++ ring indices and Rust byte decoding are checked on three target ISAs. Flags and scratch registers are outside the result comparison. |
| Mobile and desktop | Methods and functions are called directly. The probes do not enter an app lifecycle or UI event loop. |
| Enterprise | COBOL observes rounding on assignment and overflow. RPG and PL/I test decimal representability. Additional profiles compare rounded percentage postings and single-currency ledger totals. |
| Distributed and functional | The examples include scalar predicates and an ordered OCaml left fold. Message order, lazy evaluation of streams and distributed failure are outside the fixtures. |
| Science and statistics | The R sample quantile and Julia interior stencil add vector inputs alongside the scalar predicates. The SAS table filter has a separate observation. |
| Databases and analytics | Each query has a fixed schema and observation: projected IDs, scalar fees, graph matches or RDF bindings. Order and duplicates follow the per-query oracle. |
| GPU and games | Kernel stores distinguish block and grid indexing. Vertex outputs, RGBA pixels and invocation counts are separate observations. Game-script predicates do not run a frame. |
| Electronics | Digital circuits use binary, settled clock samples; the analog example uses static current at applied voltages. Delay, X/Z propagation and transients are outside these probes. |
| Industrial | PLC scans, absolute/relative machine moves and initial derivatives each preserve a different observable. No physical machine is driven. |
| Operations and build | Boolean results, emitted lines, timestamp-based rebuild decisions and configuration lookups are separate. The Make recipe itself is outside query mode. |
| Documents and transformation | DOM cell state, computed CSS margin, TeX counter values and XML result sequences are observed through their own hosts. Page appearance as a whole is outside scope. |
| Verification, logic and quantum | Predicates use their stated domains, including Alloy's signed five-bit integers. OpenQASM probes zero-initialized qubits and register bounds. These cases do not establish a general proof or circuit equivalence. |

## Observations and native availability

| Format | Dialect | Operand change | Observation | Native runtime or limitation |
| --- | --- | --- | --- | --- |
| JavaScript | ECMAScript | 7 → 8 | Boolean result for each integer | v22.18.0 |
| TypeScript | TypeScript | 7 → 8 | Boolean result for each integer | v22.18.0 |
| Python | CPython 3.12 / Bled flow | 7 → 8 | Boolean result for each integer | Python 3.12.16 |
| Java | Java | 7 → 8 | Boolean result for each integer | openjdk 17.0.21.1 2026-11-17 |
| C# | C# | 7 → 8 | Boolean result for each integer | Mono C# compiler version 6.8.0.105 / Mono JIT compiler version 6.8.0.105 (Debian 6.8.0.105+dfsg-3.6ubuntu2 Sun Mar 31 02:55:28 UTC 2024) |
| PHP | PHP | 7 → 8 | Boolean result for each integer | PHP 8.3.6 (cli) (built: Nov 18 2026 23:42:07) (NTS) |
| Ruby | Ruby | 7 → 8 | Boolean result for each integer | ruby 3.2.3 (2024-01-18 revision 52bb2ac0a6) [x86_64-linux-gnu] |
| Go | Go | 7 → 8 | Boolean result for each integer | go version go1.26.11 linux/amd64 |
| C | ISO C99 | 7 → 8 | Boolean result for each integer | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| C++ | ISO C++17 | 7 → 8 | Boolean result for each integer | g++ (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Rust | Rust 2021 | 7 → 8 | Boolean result for each integer | rustc 1.100.0 (0ef1bc386 2026-11-09) |
| Ada | Ada 2012 | 7 → 8 | Boolean result for each integer | GNATMAKE 13.3.0 |
| x86 assembly | x86-32 / Intel | 7 → 8 | Destination register after one assembled instruction, including wraparound | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| Arm assembly | AArch64 / A64 | 7 → 8 | Destination register after one assembled instruction, including wraparound | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| RISC-V assembly | RV32I | 7 → 8 | Destination register after one assembled instruction, including wraparound | Ubuntu LLVM version 18.1.3 + Unicorn 2.1.4 |
| Swift | Swift | 7 → 8 | Boolean result for each integer | Swift version 6.4.3 (swift-6.4.3-RELEASE) |
| Kotlin | Kotlin | 7 → 8 | Boolean result for each integer | info: kotlinc-jvm 2.4.21 (JRE 17.0.21.1+2) |
| Objective-C | Objective-C | 7 → 8 | Boolean result for each integer | gcc (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| Dart | Dart | 7 → 8 | Boolean result for each integer | Dart SDK version: 3.5.4 (stable) (Wed Oct 16 16:18:51 2024 +0000) on "linux_x64" |
| Object Pascal (Delphi) | Delphi / Object Pascal | 7 → 8 | Boolean result for each integer | 3.2.2 |
| COBOL | COBOL free-format / DATA DIVISION | 7 → 8 | Unsigned COMPUTE ROUNDED result or SIZE ERROR | cobc (GnuCOBOL) 3.1.2.0 |
| RPG | ILE RPG free form | 7 → 8 | Exact signed-decimal representability at the declared precision and scale | IBM i ILE RPG packed-decimal reference required |
| PL/I | Enterprise PL/I | 7 → 8 | Exact signed-decimal representability at the declared precision and scale | Enterprise PL/I fixed-decimal reference required |
| ABAP | ABAP | 7 → 8 | Boolean result for each integer | abaplint transpiler/runtime 2.14.41 |
| Apex | Salesforce Apex | 7 → 8 | Boolean result for each integer | Authenticated Salesforce sandbox required |
| VBA | Excel VBA | 7 → 8 | Boolean result for each integer | No Excel on the hosted runner; earlier desktop Excel declined both macro calls |
| Erlang | Erlang/OTP | 7 → 8 | Boolean result for each integer | Erlang/OTP 25 |
| Elixir | Elixir | 7 → 8 | Boolean result for each integer | Elixir 1.14.0 (compiled with Erlang/OTP 24) |
| Scala | Scala 2 | 7 → 8 | Boolean result for each integer | Scala code runner version 2.11.12 -- Copyright 2002-2017, LAMP/EPFL |
| Clojure | Clojure | 7 → 8 | Boolean result for each integer | 1.11.1 |
| Haskell | Haskell 2010 | 7 → 8 | Boolean result for each integer | runghc 9.14.1 |
| F# | F# | 7 → 8 | Boolean result for each integer | 11.0.100 |
| OCaml | OCaml | 7 → 8 | Boolean result for each integer | The OCaml toplevel, version 4.14.1 |
| Fortran | Fortran 90 free form | 7 → 8 | Boolean result for each integer | GNU Fortran (Ubuntu 13.3.0-6ubuntu2~24.04.1) 13.3.0 |
| R | R | 7 → 8 | Boolean result for each integer | Rscript (R) version 4.3.3 (2024-02-29) |
| Julia | Julia | 7 → 8 | Boolean result for each integer | julia version 1.13.4 |
| MATLAB | MATLAB | 7 → 8 | Boolean result for each integer | GNU Octave, version 8.4.0 |
| SAS | Base SAS DATA step | 7 → 8 | Rows retained by the DATA step | SAS batch executable and session required |
| Wolfram Language | Wolfram Language | 7 → 8 | Boolean result for each integer | Mathics3 9.0.0 |
| SQL | SQL SELECT | 7 → 8 | Projected row IDs, sorted with duplicates retained | SQLite 3.45.1 |
| PL/SQL | Oracle PL/SQL block body | 7 → 8 | Integer returned or assigned by the procedural query | None |
| T-SQL | Transact-SQL batch statement | 7 → 8 | Integer returned or assigned by the procedural query | Microsoft SQL Server 2025 (RTM-CU3) (KB5077896) - 17.0.4025.3 (X64) |
| PL/pgSQL | PostgreSQL PL/pgSQL function body | 7 → 8 | Integer returned or assigned by the procedural query | PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) |
| DAX | Power BI DAX measure | 7 → 8 | Fee after evaluating the two branches at the threshold | Excel Data Model DAX 16.0.20625 |
| Power Query M | Power Query M | 7 → 8 | Fee after evaluating the two branches at the threshold | Microsoft PQTest 2.160.2+54db5752901118d15baa25d39ece72018bd397ff |
| Cypher | openCypher | 7 → 8 | IDs of matched Order nodes, sorted | Neo4j/5.26.34 |
| SPARQL | SPARQL 1.1 | 7 → 8 | Matching RDF subjects, sorted with solution multiplicity | rdflib 7.1.4 |
| CUDA C++ | CUDA C++ | 7 → 8 | Entire output buffer after one race-free CUDA block | NVIDIA NVRTC 12.9 / NVIDIA GeForce RTX 4090 / CUDA driver API 13030 / CuPy 13.6.0 |
| OpenCL C | OpenCL C 1.2 | 7 → 8 | Entire buffer after a 1-D CPU OpenCL launch with an offset | Portable Computing Language 5.0+debian (CPU) |
| GLSL | GLSL 450 | 7.0 → 8.0 | Four-component gl_Position captured for each submitted vertex | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 |
| HLSL | HLSL pixel shader | 7.0 → 8.0 | RGBA32F pixels from the compiled HLSL fragment shader | moderngl 5.12.0 / llvmpipe (LLVM 20.1.2, 256 bits) / 4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5 / Glslang Version: 11:15.1.0 |
| WGSL | WebGPU WGSL | 7 → 8 | Original WGSL dispatch and invocation count from an atomic counter probe | wgpu 0.24.0 / llvmpipe (LLVM 20.1.2, 256 bits) |
| Metal Shading Language | Metal kernel parameter | 7 → 8 | Entire shared buffer after a Metal dispatch | Metal / Apple Paravirtual device / 26.7.2 |
| Lua | Lua 5.4 | 7 → 8 | Boolean result for each integer | Lua 5.4.6  Copyright (C) 1994-2023 Lua.org, PUC-Rio |
| GDScript | Godot 4 GDScript | 7 → 8 | Boolean result for each integer | 4.4.1.stable.official.49a5bc7b6 |
| Verilog | IEEE 1364 | d → alt | Output q after each settled binary clock/data sample | Icarus Verilog version 12.0 (stable) () |
| SystemVerilog | IEEE 1800 | d → alt | Output q after each settled binary clock/data sample | Icarus Verilog version 12.0 (stable) () |
| VHDL | VHDL RTL | d → alt | Output q after each settled binary clock/data sample | GHDL 4.1.0 (Ubuntu 4.1.0+dfsg-0ubuntu2.1) [Dunoon edition] |
| Verilog-AMS | Verilog-AMS analog block | 7 → 8 | Device current for the applied DC terminal voltages | OpenVAF-reloaded unknown / ngspice-45.2 : Circuit level simulation program |
| Ladder diagram | IEC 61131-3 / PLCopen TC6 2.01 LD | Start → Enable | Named coil outputs across successive contact-input scans | Beremiz 1.5.1 + MatIEC dd35fae5004b |
| Structured Text | IEC 61131-3 ST | 7 → 8 | Boolean result for each integer | matiec version 0.1 / dd35fae5004b5c678a8e31d0afe96fd504f7166b |
| G-code | RS274 / G1 | 7 → 8 | Final X, Y and feed in absolute/relative millimetre mode | pygcode 0.2.1 |
| Modelica | Modelica equation section | 7 → 8 | Initial derivative at each supplied state | OpenModelica 1.25.3 |
| Bash | GNU Bash | 7 → 8 | Lines written to stdout for each integer | GNU bash, version 5.2.21(1)-release (x86_64-pc-linux-gnu) |
| PowerShell | PowerShell | 7 → 8 | Boolean result for each integer | PowerShell 7.6.10 |
| Perl | Perl 5 | 7 → 8 | Boolean result for each integer | Perl v5.38.2 |
| AWK | POSIX awk | 7 → 8 | Projected fields in record order | GNU Awk 5.2.1, API 3.2, PMA Avon 8-g1, (GNU MPFR 4.2.1, GNU MP 6.3.0) |
| Make | GNU Make | input → source | Does GNU make consider the target out of date? | GNU Make 4.3 |
| CMake | CMake language | 7 → 8 | CMake variable lookup by name (string or absent) | cmake version 3.31.6 |
| HCL | HCL2 native syntax | 7 → 8 | Numeric attribute lookup by name, including an absent name | dep	github.com/hashicorp/hcl/v2	v2.23.0	h1:Fphj1/gCylPxHutVSEOf2fBOh1VE4AuLV7+kbJf3qos= |
| Nix | Nix expression | 7 → 8 | Numeric attribute lookup by name, including an absent name | nix-instantiate (Nix) 2.18.1 |
| HTML | HTML5 table cell fragment | 7 → 8 | DOM query by row and cell index, yielding span and text or null | jsdom 26.1.0 |
| CSS | CSS | 7 → 8 | Computed left margin in CSS pixels, including class and inline overrides | jsdom 26.1.0 |
| LaTeX | LaTeX2e | 7 → 8 | Section counter observed after the supplied signed increment | pdfTeX 3.141592653-2.6-1.40.25 (TeX Live 2023/Debian) |
| XSLT | XSLT 1.0 | 7 → 8 | Text emitted by the root template | libxslt 1.1.43 |
| XPath | XPath 1.0 | 7 → 8 | Selected element string values in document order | libxml2 2.13.8 |
| XQuery | XQuery 3.1 | 7 → 8 | Selected element string values in document order | BaseX 10.5-1 |
| TLA+ | TLA+ operator definition | 7 → 8 | Boolean result for each integer | tla2tools-1.7.4.jar sha256 936a262061c91469 |
| Alloy | Alloy 6 | 7 → 8 | Satisfiability at signed 5-bit integer inputs | alloy-6.2.0.jar sha256 6037cbeee0e8423c |
| Prolog | ISO Prolog | 7 → 8 | Boolean result for each integer | SWI-Prolog version 9.0.4 for x86_64-linux |
| Lean | Lean 4 | 7 → 8 | Boolean result for each integer | Lean (version 4.19.0, x86_64-unknown-linux-gnu, commit 6caaee842e94, Release) |
| OpenQASM | OpenQASM 3.0 | 7 → 8 | Unchanged q[0] measurement and outcome of an appended index probe | amazon-braket-default-simulator 1.32.0 |

## 1. Web and servers outputs

| Input ↓ / Output → | JavaScript | TypeScript | Python | Java | C# | PHP | Ruby | Go |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | ✓+ | – | ✓+ | – | – | – | – | – |
| Arm assembly | ✓+ | – | ✓+ | – | – | – | – | – |
| RISC-V assembly | ✓+ | – | ✓+ | – | – | – | – | – |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | – | – | ✓+ | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | – | – | – | – | – | – | – | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | – | – | – | – | – | – | – | – |
| PL/SQL | ✓+ | – | ✓+ | – | – | – | – | – |
| T-SQL | ✓+ | – | ✓+ | – | – | – | – | – |
| PL/pgSQL | ✓+ | – | ✓+ | – | – | – | – | – |
| DAX | – | – | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – | – | – |
| OpenCL C | ✓+ | – | ✓+ | – | – | – | – | – |
| GLSL | – | – | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – | – | – |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | ✓+ | – | ✓+ | – | – | – | – | – |
| SystemVerilog | ✓+ | – | ✓+ | – | – | – | – | – |
| VHDL | ✓+ | – | ✓+ | – | – | – | – | – |
| Verilog-AMS | ✓+ | – | ✓+ | – | – | – | – | – |
| Ladder diagram | ✓+ | – | ✓+ | – | – | – | – | – |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | ✓+ | – | ✓+ | – | – | – | – | – |
| Modelica | ✓+ | – | ✓+ | – | – | – | – | – |
| Bash | – | – | – | – | – | – | – | – |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | – | – | – | – | – | – | – | – |
| Make | – | – | – | – | – | – | – | – |
| CMake | ✓+ | – | ✓+ | – | – | – | – | – |
| HCL | ✓+ | – | ✓+ | – | – | – | – | – |
| Nix | ✓+ | – | ✓+ | – | – | – | – | – |
| HTML | – | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – | – |
| LaTeX | ✓+ | – | ✓+ | – | – | – | – | – |
| XSLT | – | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – | – |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | – | – | – | – | – | – | – | – |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | – | – | ✓+ | – | – | – | – | – |

## 2. OS and embedded outputs

| Input ↓ / Output → | C | C++ | Rust | Ada | x86 assembly | Arm assembly | RISC-V assembly |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | – | – | – |
| TypeScript | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Python | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Java | ✓ | ✓ | ✓ | ✓ | – | – | – |
| C# | ✓ | ✓ | ✓ | ✓ | – | – | – |
| PHP | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Ruby | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Go | ✓ | ✓ | ✓ | ✓ | – | – | – |
| C | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓² | ✓² | ✓² |
| Ada | ✓ | ✓ | ✓ | ✓ | – | – | – |
| x86 assembly | – | – | – | – | ✓ | – | – |
| Arm assembly | – | – | – | – | – | ✓ | – |
| RISC-V assembly | – | – | – | – | – | – | ✓ |
| Swift | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Kotlin | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Objective-C | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Dart | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | – | – | – |
| COBOL | – | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Apex | S | S | S | S | – | – | – |
| VBA | S | S | S | S | – | – | – |
| Erlang | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Elixir | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Scala | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Clojure | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Haskell | ✓ | ✓ | ✓ | ✓ | – | – | – |
| F# | ✓ | ✓ | ✓ | ✓ | – | – | – |
| OCaml | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Fortran | ✓ | ✓ | ✓ | ✓ | – | – | – |
| R | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Julia | ✓ | ✓ | ✓ | ✓ | – | – | – |
| MATLAB | ✓ | ✓ | ✓ | ✓ | – | – | – |
| SAS | – | – | – | – | – | – | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | – | – | – |
| SQL | – | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – | – |
| T-SQL | – | – | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – | – | – |
| DAX | – | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – | – |
| Lua | ✓ | ✓ | ✓ | ✓ | – | – | – |
| GDScript | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Verilog | – | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – | – |
| Structured Text | ✓ | ✓ | ✓ | ✓ | – | – | – |
| G-code | – | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – | – |
| Bash | – | – | – | – | – | – | – |
| PowerShell | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Perl | ✓ | ✓ | ✓ | ✓ | – | – | – |
| AWK | – | – | – | – | – | – | – |
| Make | – | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – |
| LaTeX | – | – | – | – | – | – | – |
| XSLT | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – |
| TLA+ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Alloy | – | – | – | – | – | – | – |
| Prolog | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Lean | ✓ | ✓ | ✓ | ✓ | – | – | – |
| OpenQASM | – | – | – | – | – | – | – |

## 3. Mobile and desktop outputs

| Input ↓ / Output → | Swift | Kotlin | Objective-C | Dart | Object Pascal (Delphi) |
| --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | – | – | – | – | – |
| Arm assembly | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | – | – | – | – | – |
| RPG | – | – | – | – | – |
| PL/I | – | – | – | – | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S |
| VBA | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | – | – | – | – | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | – | – | – | – | – |
| PL/SQL | – | – | – | – | ✓+ |
| T-SQL | – | – | – | – | ✓+ |
| PL/pgSQL | – | – | – | – | ✓+ |
| DAX | – | – | – | – | – |
| Power Query M | – | – | – | – | – |
| Cypher | – | – | – | – | – |
| SPARQL | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – |
| OpenCL C | – | – | – | – | – |
| GLSL | – | – | – | – | – |
| HLSL | – | – | – | – | – |
| WGSL | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – |
| VHDL | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | ✓+ |
| Ladder diagram | – | – | – | – | – |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | – | – | – | – | – |
| Modelica | – | – | – | – | ✓+ |
| Bash | – | – | – | – | – |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | – | – | – | – | – |
| Make | – | – | – | – | – |
| CMake | – | – | – | – | – |
| HCL | – | – | – | – | – |
| Nix | – | – | – | – | – |
| HTML | – | – | – | – | – |
| CSS | – | – | – | – | – |
| LaTeX | – | – | – | – | ✓+ |
| XSLT | – | – | – | – | – |
| XPath | – | – | – | – | – |
| XQuery | – | – | – | – | – |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | – | – | – | – | – |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | – | – | – | – | – |

## 4. Enterprise outputs

| Input ↓ / Output → | COBOL | RPG | PL/I | ABAP | Apex | VBA |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | – | – | – | ✓ | T | T |
| TypeScript | – | – | – | ✓ | T | T |
| Python | – | – | – | ✓ | T | T |
| Java | – | – | – | ✓ | T | T |
| C# | – | – | – | ✓ | T | T |
| PHP | – | – | – | ✓ | T | T |
| Ruby | – | – | – | ✓ | T | T |
| Go | – | – | – | ✓ | T | T |
| C | – | – | – | ✓ | T | T |
| C++ | – | – | – | ✓ | T | T |
| Rust | – | – | – | ✓ | T | T |
| Ada | – | – | – | ✓ | T | T |
| x86 assembly | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – |
| Swift | – | – | – | ✓ | T | T |
| Kotlin | – | – | – | ✓ | T | T |
| Objective-C | – | – | – | ✓ | T | T |
| Dart | – | – | – | ✓ | T | T |
| Object Pascal (Delphi) | – | – | – | ✓ | T | T |
| COBOL | ✓ | – | – | ✓² | – | – |
| RPG | – | B | B | – | – | – |
| PL/I | – | B | B | – | – | – |
| ABAP | ✓² | – | – | ✓ | T | T |
| Apex | – | – | – | S | B | B |
| VBA | – | – | – | S | B | B |
| Erlang | – | – | – | ✓ | T | T |
| Elixir | – | – | – | ✓ | T | T |
| Scala | – | – | – | ✓ | T | T |
| Clojure | – | – | – | ✓ | T | T |
| Haskell | – | – | – | ✓ | T | T |
| F# | – | – | – | ✓ | T | T |
| OCaml | – | – | – | ✓ | T | T |
| Fortran | – | – | – | ✓ | T | T |
| R | – | – | – | ✓ | T | T |
| Julia | – | – | – | ✓ | T | T |
| MATLAB | – | – | – | ✓ | T | T |
| SAS | – | – | – | – | – | – |
| Wolfram Language | – | – | – | ✓ | T | T |
| SQL | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – |
| T-SQL | – | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – | – |
| DAX | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – |
| Lua | – | – | – | ✓ | T | T |
| GDScript | – | – | – | ✓ | T | T |
| Verilog | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – |
| Structured Text | – | – | – | ✓ | T | T |
| G-code | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – |
| Bash | – | – | – | – | – | – |
| PowerShell | – | – | – | ✓ | T | T |
| Perl | – | – | – | ✓ | T | T |
| AWK | – | – | – | – | – | – |
| Make | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – |
| LaTeX | – | – | – | – | – | – |
| XSLT | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – |
| TLA+ | – | – | – | ✓ | T | T |
| Alloy | – | – | – | – | – | – |
| Prolog | – | – | – | ✓ | T | T |
| Lean | – | – | – | ✓ | T | T |
| OpenQASM | – | – | – | – | – | – |

## 5. Distributed and functional outputs

| Input ↓ / Output → | Erlang | Elixir | Scala | Clojure | Haskell | F# | OCaml |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| x86 assembly | – | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – | – |
| Swift | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| COBOL | – | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Apex | S | S | S | S | S | S | S |
| VBA | S | S | S | S | S | S | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SAS | – | – | – | – | – | – | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| SQL | – | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – | ✓+ |
| T-SQL | – | – | – | – | – | – | ✓+ |
| PL/pgSQL | – | – | – | – | – | – | ✓+ |
| DAX | – | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – | – |
| Lua | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Verilog | – | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – | ✓+ |
| Ladder diagram | – | – | – | – | – | – | – |
| Structured Text | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| G-code | – | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – | ✓+ |
| Bash | – | – | – | – | – | – | – |
| PowerShell | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| AWK | – | – | – | – | – | – | – |
| Make | – | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – |
| LaTeX | – | – | – | – | – | – | ✓+ |
| XSLT | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – |
| TLA+ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Alloy | – | – | – | – | – | – | – |
| Prolog | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| OpenQASM | – | – | – | – | – | – | – |

## 6. Science and statistics outputs

| Input ↓ / Output → | Fortran | R | Julia | MATLAB | SAS | Wolfram Language |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| TypeScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Python | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Java | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C# | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| PHP | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Ruby | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Go | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| C++ | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Rust | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Ada | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| x86 assembly | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – |
| Swift | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Kotlin | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Objective-C | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Dart | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Object Pascal (Delphi) | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| COBOL | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – |
| ABAP | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Apex | S | S | S | S | – | S |
| VBA | S | S | S | S | – | S |
| Erlang | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Elixir | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Scala | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Clojure | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Haskell | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| F# | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| OCaml | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Fortran | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| R | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Julia | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| MATLAB | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| SAS | – | – | – | – | B | – |
| Wolfram Language | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| SQL | – | – | – | – | – | – |
| PL/SQL | ✓+ | – | – | – | – | – |
| T-SQL | ✓+ | – | – | – | – | – |
| PL/pgSQL | ✓+ | – | – | – | – | – |
| DAX | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – |
| Lua | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| GDScript | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Verilog | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – |
| Verilog-AMS | ✓+ | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – |
| Structured Text | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| G-code | – | – | – | – | – | – |
| Modelica | ✓+ | – | – | – | – | – |
| Bash | – | – | – | – | – | – |
| PowerShell | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Perl | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| AWK | – | – | – | – | – | – |
| Make | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – |
| LaTeX | ✓+ | – | – | – | – | – |
| XSLT | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – |
| TLA+ | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Alloy | – | – | – | – | – | – |
| Prolog | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| Lean | ✓ | ✓ | ✓ | ✓ | – | ✓ |
| OpenQASM | – | – | – | – | – | – |

## 7. Databases and analytics outputs

| Input ↓ / Output → | SQL | PL/SQL | T-SQL | PL/pgSQL | DAX | Power Query M | Cypher | SPARQL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | ✓² | – | – | – | – | – | – | – |
| TypeScript | – | – | – | – | – | – | – | – |
| Python | – | – | – | – | – | – | – | – |
| Java | – | – | – | – | – | – | – | – |
| C# | – | – | – | – | – | – | – | – |
| PHP | – | – | – | – | – | – | – | – |
| Ruby | – | – | – | – | – | – | – | – |
| Go | – | – | – | – | – | – | – | – |
| C | – | – | – | – | – | – | – | – |
| C++ | – | – | – | – | – | – | – | – |
| Rust | – | – | – | – | – | – | – | – |
| Ada | – | – | – | – | – | – | – | – |
| x86 assembly | – | – | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – | – | – |
| Swift | ✓² | – | – | – | – | – | – | – |
| Kotlin | – | – | – | – | – | – | – | – |
| Objective-C | – | – | – | – | – | – | – | – |
| Dart | – | – | – | – | – | – | – | – |
| Object Pascal (Delphi) | – | – | – | – | – | – | – | – |
| COBOL | ✓² | – | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – | – |
| ABAP | ✓² | – | – | – | – | – | – | – |
| Apex | – | – | – | – | – | – | – | – |
| VBA | – | – | – | – | – | – | – | – |
| Erlang | – | – | – | – | – | – | – | – |
| Elixir | – | – | – | – | – | – | – | – |
| Scala | – | – | – | – | – | – | – | – |
| Clojure | – | – | – | – | – | – | – | – |
| Haskell | – | – | – | – | – | – | – | – |
| F# | – | – | – | – | – | – | – | – |
| OCaml | ✓² | – | – | – | – | – | – | – |
| Fortran | – | – | – | – | – | – | – | – |
| R | ✓² | – | – | – | – | – | – | – |
| Julia | ✓² | – | – | – | – | – | – | – |
| MATLAB | – | – | – | – | – | – | – | – |
| SAS | – | – | – | – | – | – | – | – |
| Wolfram Language | – | – | – | – | – | – | – | – |
| SQL | ✓ | – | – | – | – | – | – | – |
| PL/SQL | ✓+ | ✓ | ✓ | ✓ | – | – | – | – |
| T-SQL | ✓+ | ✓ | ✓ | ✓ | – | – | – | – |
| PL/pgSQL | ✓+ | ✓ | ✓ | ✓ | – | – | – | – |
| DAX | – | – | – | – | ✓ | ✓ | – | – |
| Power Query M | – | – | – | – | ✓ | ✓ | – | – |
| Cypher | – | – | – | – | – | – | ✓ | – |
| SPARQL | – | – | – | – | – | – | – | ✓ |
| CUDA C++ | – | – | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – | – | – |
| Lua | – | – | – | – | – | – | – | – |
| GDScript | – | – | – | – | – | – | – | – |
| Verilog | – | – | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – | – | – |
| Verilog-AMS | ✓+ | – | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – | – | – |
| Structured Text | – | – | – | – | – | – | – | – |
| G-code | – | – | – | – | – | – | – | – |
| Modelica | ✓+ | – | – | – | – | – | – | – |
| Bash | – | – | – | – | – | – | – | – |
| PowerShell | – | – | – | – | – | – | – | – |
| Perl | – | – | – | – | – | – | – | – |
| AWK | – | – | – | – | – | – | – | – |
| Make | – | – | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – | – |
| LaTeX | ✓+ | – | – | – | – | – | – | – |
| XSLT | – | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – | – |
| TLA+ | – | – | – | – | – | – | – | – |
| Alloy | – | – | – | – | – | – | – | – |
| Prolog | – | – | – | – | – | – | – | – |
| Lean | – | – | – | – | – | – | – | – |
| OpenQASM | – | – | – | – | – | – | – | – |

## 8. GPU and games outputs

| Input ↓ / Output → | CUDA C++ | OpenCL C | GLSL | HLSL | WGSL | Metal Shading Language | Lua | GDScript |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | – | – | – | – | – | – | ✓ | ✓ |
| TypeScript | – | – | – | – | – | – | ✓ | ✓ |
| Python | – | – | – | – | – | – | ✓ | ✓ |
| Java | – | – | – | – | – | – | ✓ | ✓ |
| C# | – | – | – | – | – | – | ✓ | ✓ |
| PHP | – | – | – | – | – | – | ✓ | ✓ |
| Ruby | – | – | – | – | – | – | ✓ | ✓ |
| Go | – | – | – | – | – | – | ✓ | ✓ |
| C | – | – | – | – | – | – | ✓ | ✓ |
| C++ | – | – | – | – | – | – | ✓ | ✓ |
| Rust | – | – | – | – | – | – | ✓ | ✓ |
| Ada | – | – | – | – | – | – | ✓ | ✓ |
| x86 assembly | – | – | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – | – | – |
| Swift | – | – | – | – | – | – | ✓ | ✓ |
| Kotlin | – | – | – | – | – | – | ✓ | ✓ |
| Objective-C | – | – | – | – | – | – | ✓ | ✓ |
| Dart | – | – | – | – | – | – | ✓ | ✓ |
| Object Pascal (Delphi) | – | – | – | – | – | – | ✓ | ✓ |
| COBOL | – | – | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – | – |
| ABAP | – | – | – | – | – | – | ✓ | ✓ |
| Apex | – | – | – | – | – | – | S | S |
| VBA | – | – | – | – | – | – | S | S |
| Erlang | – | – | – | – | – | – | ✓ | ✓ |
| Elixir | – | – | – | – | – | – | ✓ | ✓ |
| Scala | – | – | – | – | – | – | ✓ | ✓ |
| Clojure | – | – | – | – | – | – | ✓ | ✓ |
| Haskell | – | – | – | – | – | – | ✓ | ✓ |
| F# | – | – | – | – | – | – | ✓ | ✓ |
| OCaml | – | – | – | – | – | – | ✓ | ✓ |
| Fortran | – | – | – | – | – | – | ✓ | ✓ |
| R | – | – | – | – | – | – | ✓ | ✓ |
| Julia | – | – | – | – | – | – | ✓ | ✓ |
| MATLAB | – | – | – | – | – | – | ✓ | ✓ |
| SAS | – | – | – | – | – | – | – | – |
| Wolfram Language | – | – | – | – | – | – | ✓ | ✓ |
| SQL | – | – | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – | – | – |
| T-SQL | – | – | – | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – | – | – | – |
| DAX | – | – | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – | – | – |
| CUDA C++ | ✓ | ✓+ | – | – | – | – | – | – |
| OpenCL C | – | ✓ | – | – | – | – | – | – |
| GLSL | – | – | ✓ | – | – | – | – | – |
| HLSL | – | – | – | ✓ | – | – | – | – |
| WGSL | – | – | – | – | ✓ | – | – | – |
| Metal Shading Language | – | ✓+ | – | – | – | ✓ | – | – |
| Lua | – | – | – | – | – | – | ✓ | ✓ |
| GDScript | – | – | – | – | – | – | ✓ | ✓ |
| Verilog | – | – | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – | – | – |
| Structured Text | – | – | – | – | – | – | ✓ | ✓ |
| G-code | – | – | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – | – | – |
| Bash | – | – | – | – | – | – | – | – |
| PowerShell | – | – | – | – | – | – | ✓ | ✓ |
| Perl | – | – | – | – | – | – | ✓ | ✓ |
| AWK | – | – | – | – | – | – | – | – |
| Make | – | – | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – | – | – |
| HTML | – | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – | – |
| LaTeX | – | – | – | – | – | – | – | – |
| XSLT | – | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – | – |
| TLA+ | – | – | – | – | – | – | ✓ | ✓ |
| Alloy | – | – | – | – | – | – | – | – |
| Prolog | – | – | – | – | – | – | ✓ | ✓ |
| Lean | – | – | – | – | – | – | ✓ | ✓ |
| OpenQASM | – | – | – | – | – | – | – | – |

## 9. Electronics outputs

| Input ↓ / Output → | Verilog | SystemVerilog | VHDL | Verilog-AMS |
| --- | --- | --- | --- | --- |
| JavaScript | – | – | – | – |
| TypeScript | – | – | – | – |
| Python | – | – | – | – |
| Java | – | – | – | – |
| C# | – | – | – | – |
| PHP | – | – | – | – |
| Ruby | – | – | – | – |
| Go | – | – | – | – |
| C | – | – | – | – |
| C++ | – | – | – | – |
| Rust | – | – | – | – |
| Ada | – | – | – | – |
| x86 assembly | – | – | – | – |
| Arm assembly | – | – | – | – |
| RISC-V assembly | – | – | – | – |
| Swift | – | – | – | – |
| Kotlin | – | – | – | – |
| Objective-C | – | – | – | – |
| Dart | – | – | – | – |
| Object Pascal (Delphi) | – | – | – | – |
| COBOL | – | – | – | – |
| RPG | – | – | – | – |
| PL/I | – | – | – | – |
| ABAP | – | – | – | – |
| Apex | – | – | – | – |
| VBA | – | – | – | – |
| Erlang | – | – | – | – |
| Elixir | – | – | – | – |
| Scala | – | – | – | – |
| Clojure | – | – | – | – |
| Haskell | – | – | – | – |
| F# | – | – | – | – |
| OCaml | – | – | – | – |
| Fortran | – | – | – | – |
| R | – | – | – | – |
| Julia | – | – | – | – |
| MATLAB | – | – | – | – |
| SAS | – | – | – | – |
| Wolfram Language | – | – | – | – |
| SQL | – | – | – | – |
| PL/SQL | – | – | – | – |
| T-SQL | – | – | – | – |
| PL/pgSQL | – | – | – | – |
| DAX | – | – | – | – |
| Power Query M | – | – | – | – |
| Cypher | – | – | – | – |
| SPARQL | – | – | – | – |
| CUDA C++ | – | – | – | – |
| OpenCL C | – | – | – | – |
| GLSL | – | – | – | – |
| HLSL | – | – | – | – |
| WGSL | – | – | – | – |
| Metal Shading Language | – | – | – | – |
| Lua | – | – | – | – |
| GDScript | – | – | – | – |
| Verilog | ✓ | ✓ | ✓ | – |
| SystemVerilog | ✓ | ✓ | ✓ | – |
| VHDL | ✓ | ✓ | ✓ | – |
| Verilog-AMS | – | – | – | ✓ |
| Ladder diagram | – | – | – | – |
| Structured Text | – | – | – | – |
| G-code | – | – | – | – |
| Modelica | – | – | – | – |
| Bash | – | – | – | – |
| PowerShell | – | – | – | – |
| Perl | – | – | – | – |
| AWK | – | – | – | – |
| Make | – | – | – | – |
| CMake | – | – | – | – |
| HCL | – | – | – | – |
| Nix | – | – | – | – |
| HTML | – | – | – | – |
| CSS | – | – | – | – |
| LaTeX | – | – | – | – |
| XSLT | – | – | – | – |
| XPath | – | – | – | – |
| XQuery | – | – | – | – |
| TLA+ | – | – | – | – |
| Alloy | – | – | – | – |
| Prolog | – | – | – | – |
| Lean | – | – | – | – |
| OpenQASM | – | – | – | – |

## 10. Industrial outputs

| Input ↓ / Output → | Ladder diagram | Structured Text | G-code | Modelica |
| --- | --- | --- | --- | --- |
| JavaScript | – | ✓ | – | – |
| TypeScript | – | ✓ | – | – |
| Python | – | ✓ | – | – |
| Java | – | ✓ | – | – |
| C# | – | ✓ | – | – |
| PHP | – | ✓ | – | – |
| Ruby | – | ✓ | – | – |
| Go | – | ✓ | – | – |
| C | – | ✓ | – | – |
| C++ | – | ✓ | – | – |
| Rust | – | ✓ | – | – |
| Ada | – | ✓ | – | – |
| x86 assembly | – | – | – | – |
| Arm assembly | – | – | – | – |
| RISC-V assembly | – | – | – | – |
| Swift | – | ✓ | – | – |
| Kotlin | – | ✓ | – | – |
| Objective-C | – | ✓ | – | – |
| Dart | – | ✓ | – | – |
| Object Pascal (Delphi) | – | ✓ | – | – |
| COBOL | – | – | – | – |
| RPG | – | – | – | – |
| PL/I | – | – | – | – |
| ABAP | – | ✓ | – | – |
| Apex | – | S | – | – |
| VBA | – | S | – | – |
| Erlang | – | ✓ | – | – |
| Elixir | – | ✓ | – | – |
| Scala | – | ✓ | – | – |
| Clojure | – | ✓ | – | – |
| Haskell | – | ✓ | – | – |
| F# | – | ✓ | – | – |
| OCaml | – | ✓ | – | – |
| Fortran | – | ✓ | – | – |
| R | – | ✓ | – | – |
| Julia | – | ✓ | – | – |
| MATLAB | – | ✓ | – | – |
| SAS | – | – | – | – |
| Wolfram Language | – | ✓ | – | – |
| SQL | – | – | – | – |
| PL/SQL | – | – | – | – |
| T-SQL | – | – | – | – |
| PL/pgSQL | – | – | – | – |
| DAX | – | – | – | – |
| Power Query M | – | – | – | – |
| Cypher | – | – | – | – |
| SPARQL | – | – | – | – |
| CUDA C++ | – | – | – | – |
| OpenCL C | – | – | – | – |
| GLSL | – | – | – | – |
| HLSL | – | – | – | – |
| WGSL | – | – | – | – |
| Metal Shading Language | – | – | – | – |
| Lua | – | ✓ | – | – |
| GDScript | – | ✓ | – | – |
| Verilog | – | – | – | – |
| SystemVerilog | – | – | – | – |
| VHDL | – | – | – | – |
| Verilog-AMS | – | – | – | – |
| Ladder diagram | ✓ | ✓+ | – | – |
| Structured Text | – | ✓ | – | – |
| G-code | – | – | ✓ | – |
| Modelica | – | – | – | ✓ |
| Bash | – | – | – | – |
| PowerShell | – | ✓ | – | – |
| Perl | – | ✓ | – | – |
| AWK | – | – | – | – |
| Make | – | – | – | – |
| CMake | – | – | – | – |
| HCL | – | – | – | – |
| Nix | – | – | – | – |
| HTML | – | – | – | – |
| CSS | – | – | – | – |
| LaTeX | – | – | – | – |
| XSLT | – | – | – | – |
| XPath | – | – | – | – |
| XQuery | – | – | – | – |
| TLA+ | – | ✓ | – | – |
| Alloy | – | – | – | – |
| Prolog | – | ✓ | – | – |
| Lean | – | ✓ | – | – |
| OpenQASM | – | – | – | – |

## 11. Operations and build outputs

| Input ↓ / Output → | Bash | PowerShell | Perl | AWK | Make | CMake | HCL | Nix |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JavaScript | – | ✓ | ✓ | – | – | – | – | – |
| TypeScript | – | ✓ | ✓ | – | – | – | – | – |
| Python | – | ✓ | ✓ | – | – | – | – | – |
| Java | – | ✓ | ✓ | – | – | – | – | – |
| C# | – | ✓ | ✓ | – | – | – | – | – |
| PHP | – | ✓ | ✓ | – | – | – | – | – |
| Ruby | – | ✓ | ✓ | – | – | – | – | – |
| Go | – | ✓ | ✓ | – | – | – | – | – |
| C | – | ✓ | ✓ | – | – | – | – | – |
| C++ | – | ✓ | ✓ | – | – | – | – | – |
| Rust | – | ✓ | ✓ | – | – | – | – | – |
| Ada | – | ✓ | ✓ | – | – | – | – | – |
| x86 assembly | – | – | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – | – | – |
| Swift | – | ✓ | ✓ | – | – | – | – | – |
| Kotlin | – | ✓ | ✓ | – | – | – | – | – |
| Objective-C | – | ✓ | ✓ | – | – | – | – | – |
| Dart | – | ✓ | ✓ | – | – | – | – | – |
| Object Pascal (Delphi) | – | ✓ | ✓ | – | – | – | – | – |
| COBOL | – | – | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – | – | – |
| ABAP | – | ✓ | ✓ | – | – | – | – | – |
| Apex | – | S | S | – | – | – | – | – |
| VBA | – | S | S | – | – | – | – | – |
| Erlang | – | ✓ | ✓ | – | – | – | – | – |
| Elixir | – | ✓ | ✓ | – | – | – | – | – |
| Scala | – | ✓ | ✓ | – | – | – | – | – |
| Clojure | – | ✓ | ✓ | – | – | – | – | – |
| Haskell | – | ✓ | ✓ | – | – | – | – | – |
| F# | – | ✓ | ✓ | – | – | – | – | – |
| OCaml | – | ✓ | ✓ | – | – | – | – | – |
| Fortran | – | ✓ | ✓ | – | – | – | – | – |
| R | – | ✓ | ✓ | ✓² | – | – | – | – |
| Julia | – | ✓ | ✓ | ✓² | – | – | – | – |
| MATLAB | – | ✓ | ✓ | – | – | – | – | – |
| SAS | – | – | – | – | – | – | – | – |
| Wolfram Language | – | ✓ | ✓ | – | – | – | – | – |
| SQL | – | – | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – | – | – |
| T-SQL | – | – | – | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – | – | – | – |
| DAX | – | – | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – | – | – |
| Lua | – | ✓ | ✓ | – | – | – | – | – |
| GDScript | – | ✓ | ✓ | – | – | – | – | – |
| Verilog | – | – | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – | – | – |
| Structured Text | – | ✓ | ✓ | – | – | – | – | – |
| G-code | – | – | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – | – | – |
| Bash | ✓ | – | – | – | – | – | – | – |
| PowerShell | – | ✓ | ✓ | – | – | – | – | – |
| Perl | – | ✓ | ✓ | – | – | – | – | – |
| AWK | – | – | – | ✓ | – | – | – | – |
| Make | – | – | – | – | ✓ | – | – | – |
| CMake | – | – | – | – | – | ✓ | – | – |
| HCL | – | – | – | – | – | – | ✓ | ✓ |
| Nix | – | – | – | – | – | – | ✓ | ✓ |
| HTML | – | – | – | – | – | – | – | – |
| CSS | – | – | – | – | – | – | – | – |
| LaTeX | – | – | – | – | – | – | – | – |
| XSLT | – | – | – | – | – | – | – | – |
| XPath | – | – | – | – | – | – | – | – |
| XQuery | – | – | – | – | – | – | – | – |
| TLA+ | – | ✓ | ✓ | – | – | – | – | – |
| Alloy | – | – | – | – | – | – | – | – |
| Prolog | – | ✓ | ✓ | – | – | – | – | – |
| Lean | – | ✓ | ✓ | – | – | – | – | – |
| OpenQASM | – | – | – | – | – | – | – | – |

## 12. Documents and transformation outputs

| Input ↓ / Output → | HTML | CSS | LaTeX | XSLT | XPath | XQuery |
| --- | --- | --- | --- | --- | --- | --- |
| JavaScript | – | – | – | ✓² | – | – |
| TypeScript | – | – | – | – | – | – |
| Python | – | – | – | – | – | – |
| Java | – | – | – | – | – | – |
| C# | – | – | – | – | – | – |
| PHP | – | – | – | – | – | – |
| Ruby | – | – | – | – | – | – |
| Go | – | – | – | – | – | – |
| C | – | – | – | – | – | – |
| C++ | – | – | – | – | – | – |
| Rust | – | – | – | – | – | – |
| Ada | – | – | – | – | – | – |
| x86 assembly | – | – | – | – | – | – |
| Arm assembly | – | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – | – |
| Swift | – | – | – | – | ✓² | – |
| Kotlin | – | – | – | – | – | – |
| Objective-C | – | – | – | – | – | – |
| Dart | – | – | – | – | – | – |
| Object Pascal (Delphi) | – | – | – | – | – | – |
| COBOL | – | – | – | – | – | – |
| RPG | – | – | – | – | – | – |
| PL/I | – | – | – | – | – | – |
| ABAP | – | – | – | – | – | – |
| Apex | – | – | – | – | – | – |
| VBA | – | – | – | – | – | – |
| Erlang | – | – | – | – | – | – |
| Elixir | – | – | – | – | – | – |
| Scala | – | – | – | – | – | – |
| Clojure | – | – | – | – | – | – |
| Haskell | – | – | – | – | – | – |
| F# | – | – | – | – | – | – |
| OCaml | – | – | – | ✓² | – | – |
| Fortran | – | – | – | – | – | – |
| R | – | – | – | – | – | – |
| Julia | – | – | – | – | – | – |
| MATLAB | – | – | – | – | – | – |
| SAS | – | – | – | – | – | – |
| Wolfram Language | – | – | – | – | – | – |
| SQL | – | – | – | – | – | – |
| PL/SQL | – | – | – | – | – | – |
| T-SQL | – | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – | – |
| DAX | – | – | – | – | – | – |
| Power Query M | – | – | – | – | – | – |
| Cypher | – | – | – | – | – | – |
| SPARQL | – | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – | – |
| OpenCL C | – | – | – | – | – | – |
| GLSL | – | – | – | – | – | – |
| HLSL | – | – | – | – | – | – |
| WGSL | – | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – | – |
| Lua | – | – | – | – | – | – |
| GDScript | – | – | – | – | – | – |
| Verilog | – | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – | – |
| VHDL | – | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – | – |
| Structured Text | – | – | – | – | – | – |
| G-code | – | – | – | – | – | – |
| Modelica | – | – | – | – | – | – |
| Bash | – | – | – | – | – | – |
| PowerShell | – | – | – | – | – | – |
| Perl | – | – | – | – | – | – |
| AWK | – | – | – | – | – | – |
| Make | – | – | – | – | – | – |
| CMake | – | – | – | – | – | – |
| HCL | – | – | – | – | – | – |
| Nix | – | – | – | – | – | – |
| HTML | ✓ | – | – | – | – | – |
| CSS | – | ✓ | – | – | – | – |
| LaTeX | – | – | ✓ | – | – | – |
| XSLT | – | – | – | ✓ | ✓+ | – |
| XPath | – | – | – | ✓+ | ✓ | ✓ |
| XQuery | – | – | – | ✓+ | ✓ | ✓ |
| TLA+ | – | – | – | – | – | – |
| Alloy | – | – | – | – | – | – |
| Prolog | – | – | – | – | – | – |
| Lean | – | – | – | – | – | – |
| OpenQASM | – | – | – | – | – | – |

## 13. Verification, logic and quantum outputs

| Input ↓ / Output → | TLA+ | Alloy | Prolog | Lean | OpenQASM |
| --- | --- | --- | --- | --- | --- |
| JavaScript | ✓ | – | ✓ | ✓ | – |
| TypeScript | ✓ | – | ✓ | ✓ | – |
| Python | ✓ | – | ✓ | ✓ | – |
| Java | ✓ | – | ✓ | ✓ | – |
| C# | ✓ | – | ✓ | ✓ | – |
| PHP | ✓ | – | ✓ | ✓ | – |
| Ruby | ✓ | – | ✓ | ✓ | – |
| Go | ✓ | – | ✓ | ✓ | – |
| C | ✓ | – | ✓ | ✓ | – |
| C++ | ✓ | – | ✓ | ✓ | – |
| Rust | ✓ | – | ✓ | ✓ | – |
| Ada | ✓ | – | ✓ | ✓ | – |
| x86 assembly | – | – | – | – | – |
| Arm assembly | – | – | – | – | – |
| RISC-V assembly | – | – | – | – | – |
| Swift | ✓ | – | ✓ | ✓ | – |
| Kotlin | ✓ | – | ✓ | ✓ | – |
| Objective-C | ✓ | – | ✓ | ✓ | – |
| Dart | ✓ | – | ✓ | ✓ | – |
| Object Pascal (Delphi) | ✓ | – | ✓ | ✓ | – |
| COBOL | – | – | – | – | – |
| RPG | – | – | – | – | – |
| PL/I | – | – | – | – | – |
| ABAP | ✓ | – | ✓ | ✓ | – |
| Apex | S | – | S | S | – |
| VBA | S | – | S | S | – |
| Erlang | ✓ | – | ✓ | ✓ | – |
| Elixir | ✓ | – | ✓ | ✓ | – |
| Scala | ✓ | – | ✓ | ✓ | – |
| Clojure | ✓ | – | ✓ | ✓ | – |
| Haskell | ✓ | – | ✓ | ✓ | – |
| F# | ✓ | – | ✓ | ✓ | – |
| OCaml | ✓ | – | ✓ | ✓ | – |
| Fortran | ✓ | – | ✓ | ✓ | – |
| R | ✓ | – | ✓ | ✓ | – |
| Julia | ✓ | – | ✓ | ✓ | – |
| MATLAB | ✓ | – | ✓ | ✓ | – |
| SAS | – | – | – | – | – |
| Wolfram Language | ✓ | – | ✓ | ✓ | – |
| SQL | – | – | – | – | – |
| PL/SQL | – | – | – | – | – |
| T-SQL | – | – | – | – | – |
| PL/pgSQL | – | – | – | – | – |
| DAX | – | – | – | – | – |
| Power Query M | – | – | – | – | – |
| Cypher | – | – | – | – | – |
| SPARQL | – | – | – | – | – |
| CUDA C++ | – | – | – | – | – |
| OpenCL C | – | – | – | – | – |
| GLSL | – | – | – | – | – |
| HLSL | – | – | – | – | – |
| WGSL | – | – | – | – | – |
| Metal Shading Language | – | – | – | – | – |
| Lua | ✓ | – | ✓ | ✓ | – |
| GDScript | ✓ | – | ✓ | ✓ | – |
| Verilog | – | – | – | – | – |
| SystemVerilog | – | – | – | – | – |
| VHDL | – | – | – | – | – |
| Verilog-AMS | – | – | – | – | – |
| Ladder diagram | – | – | – | – | – |
| Structured Text | ✓ | – | ✓ | ✓ | – |
| G-code | – | – | – | – | – |
| Modelica | – | – | – | – | – |
| Bash | – | – | – | – | – |
| PowerShell | ✓ | – | ✓ | ✓ | – |
| Perl | ✓ | – | ✓ | ✓ | – |
| AWK | – | – | – | – | – |
| Make | – | – | – | – | – |
| CMake | – | – | – | – | – |
| HCL | – | – | – | – | – |
| Nix | – | – | – | – | – |
| HTML | – | – | – | – | – |
| CSS | – | – | – | – | – |
| LaTeX | – | – | – | – | – |
| XSLT | – | – | – | – | – |
| XPath | – | – | – | – | – |
| XQuery | – | – | – | – | – |
| TLA+ | ✓ | – | ✓ | ✓ | – |
| Alloy | – | ✓ | – | – | – |
| Prolog | ✓ | – | ✓ | ✓ | – |
| Lean | ✓ | – | ✓ | ✓ | – |
| OpenQASM | – | – | – | – | ✓ |
