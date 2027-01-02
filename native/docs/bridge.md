# Migrate and check a function with Bled

[日本語](bridge.ja.md) · [Developer kit](development.md) · [Local ticket desk](desk.md) · [Model generation and test selection](bridge-changes.md)

Extract a trusted Windows x64 or Linux x64 **Bled-dev** kit into a new private directory. Work in the directory containing `bin`. Bled implements translation, compilation, recording, checking, testing and rebuilding. No Python, foreign compiler, package manager or network is required.

## Run the example

On Windows, run the following two commands.

~~~powershell
.\bin\bled-dev.exe bridge-demo Run
.\bin\bled-dev.exe bridge-demo --check Run
~~~

On Linux, use these commands.

~~~sh
chmod +x bin/bled-dev bin/bledc
./bin/bled-dev bridge-demo Run
./bin/bled-dev bridge-demo --check Run
~~~

Open `Run/report.en.html` for the English report or `Run/report.html` for Japanese. The pages contain no scripts, remote resources or external fonts. The machine-readable summary is `Run/report.json`.

The first command creates the inputs, compiles fresh programs, runs them and compares results. The second regenerates the expected files, inspects the recorded runs and repeats the compiler comparison. It never starts executables from a recorded run. Choose a fresh name such as `Run2` to repeat execution. Keep the directory private throughout the test.

This combined exercise requires the OS SQLite library and permission to transition a writable memory page to executable. On a host that blocks dynamic code, keep that policy enabled and use `bledc bridge check` and the individual non-JIT commands. The in-compiler checks exercise models. The demo also runs native executables. All data is synthetic.

| Path | Evidence |
| --- | --- |
| `Run/case/example` | Rust and COBOL inputs, editable plans, contract, test rows and hand-reviewed shipping expectations |
| `Run/case/shipping` and `Run/shipping-run` | Ten normal rows and three expected errors, checked contract, BTO1 image, Bled project with tests, two native ZIPs and a host run |
| `Run/case/legacy` and `Run/legacy-run` | 152 archived COBOL rows. A batch with an invalid suffix exits 2 with no partial output |
| `Run/case/controls` | Deliberate changes, a counterexample, virtual file writes and captured streams |
| `Run/case/desk` and `Run/case/definitions` | Ticket app, preview, OpenAPI, inputs and proposed changes. Its check uses in-memory SQLite without opening a server. Generate a fresh app to run it and keep the records intact. |
| `Run/case/focus` | Selected and full results for a rename, a changed rule, updated expectations and unknown dependencies |
| `Run/logs` | Real in-memory SQLite, restricted JIT and insufficient-fuel checks in separate processes |

The changed version uses a ¥5,500 free-shipping threshold. Four of 13 fixed rows and six of 128 generated rows differ. An amount of ¥5,000 with zero discount should cost ¥0 to ship. The changed program charges ¥600. A separate one-yen change in archived COBOL output is detected at row 11. Expected values are confined to tests.

## 1. Read, edit and emit

For `bledc` and `bled-dev` below, use `.\bin\bledc.exe` and `.\bin\bled-dev.exe` on Windows or `./bin/bledc` and `./bin/bled-dev` on Linux. Choose new outputs with `--out`. Use `--compare` for a read-only comparison.

~~~text
bledc help bridge
bledc bridge sample --out Example
bledc bridge read rust Example/shipping.rs --out Fee.json
bledc bridge read javascript Example/shipping.js --out FromJS.json
bledc bridge read bled Example/shipping.bled --out FromBled.json
bledc bridge emit Fee.json --to bled --out Fee.bled
bledc bridge emit Fee.json --to rust --out Fee.rs
bledc bridge emit Fee.json --to javascript --out Fee.js
bledc bridge drift Fee.json --source Example/shipping.rs --to bled --generated Fee.bled
bledc bridge run Fee.json --inputs Example/rows.json
~~~

A `bled.bridge/1` plan has an `origin` containing the language, the original byte digest and the initial `unit` digest. Edit `unit.body` in a copy and preserve the origin. `drift` compares the original source, the parsed unit and optionally an emitted file. Generated helper code and its unit identifier must match canonical emission. Edit the plan and regenerate. Source-byte changes and edited units are reported separately.

- Use one pure function with 1–6 immutable arguments, 1–6 results and at most 64 locals. `needs` must be empty. Checked signed 32-bit arithmetic includes addition, subtraction, multiplication, division and remainder. Division truncates toward zero. Both division and remainder reject the minimum integer with divisor −1.
- A body is a sequence of `let`, `set`, `if`, `assert` and `return` instructions. For example, `{"op":"let","to":"net","value":["amount","-","discount"]}`. Use a comparison for a test, two lists for `then` and `else` and a `values` list for returns. All paths must return. Limits include depth 20 for expressions, depth 10 for branches, 128 statements, 1,536 expression nodes and 64 KiB of UTF-8 input.
- The grammar covers Rust `i32`, `let mut`, tail expressions and `assert!`, Bled `require(test,"assert")` and JavaScript `let` and `const`. Use portable ASCII identifiers starting with a lowercase letter. Arbitrary calls, loops, floats, ordinary JavaScript `/` and implicit coercion are outside this model. The checked model can differ from JavaScript Number arithmetic, wrapping Rust builds and wider Bled integers.
- `run` compares the plan interpreter with compiled Bled running on BTO1. Reading and emitting Rust, JavaScript or COBOL does not run a foreign runtime. A round trip, a successful build, execution and agreement with original output are distinct observations.

### Unsigned decimal records

~~~text
bledc bridge read cobol Example/shipcalc.cob --out Legacy.json
bledc bridge read integer-flow Example/flow.json --out FromFlow.json
bledc bridge pack Example/flow.json --inputs Example/decimal.json --compare Example/decimal.bin
bledc bridge unpack Example/flow.json --inputs Example/decimal.bin --compare Example/decimal.json
bledc bridge record Example/flow.json --inputs Example/decimal.json --reference Example/reference.txt --out Old.json
bledc bridge replay Legacy.json --against Old.json
~~~

The existing `convert` grammar handles a limited unsigned integer fragment. A `bled.integer-flow/1` layout supports up to 14 fields of 1–8 digits, addition, subtraction, comparisons and branches. Stores preserve the low decimal digits of the magnitude. `pack` and `unpack` take widths from that layout. They implement only unsigned packed records with a terminal F nibble and zero padding for even digit counts. Select output fields with `--outputs`. Signed records, scales, arbitrary copybooks and general COMP-3 declarations are outside this reader.

## 2. Record and compare observations

~~~text
bledc bridge record Fee.json --inputs Example/rows.json --captured Example/baseline.json --out Log.json
bledc bridge replay Fee.json --against Log.json --same
bledc bridge read rust Example/changed.rs --out Edit.json
bledc bridge replay Edit.json --against Log.json
bledc bridge diff Fee.json Edit.json --seed 7301 --cases 128 --out Difference.json
bledc bridge view Edit.json --against Log.json --lang en --out Difference.html
~~~

The final three commands detect differences and exit 1. `diff` uses literal neighbours from both subjects and deterministic pseudorandom probes to generate 1–512 rows. Up to 512 attempts reduce the first witness. Minimality and equivalence on other inputs are unproven. Use `--inputs` to supply fixed cases instead. Keep reports private when the input integers or return values are sensitive.

A supplied `--captured` record has the form `{"inputs":[[1]],"observations":[{"result":{"ok":true,"value":2},"stdout":"","stderr":"","effects":[]}]}`. An error result uses `{"ok":false,"error":"name"}`. An effect uses `{"kind":"audit","target":"notes","sha256":"…"}` with kind `write`, `mkdir` or `audit` and 64 lowercase hexadecimal digits. The collector must establish provenance. Without `--captured` or `--reference` the baseline comes from Bled.

~~~text
bledc bridge record Example/observe.bled --tool --inputs Example/observe-rows.json --out IO.json
bledc bridge replay Example/observe.bled --tool --against IO.json --same
bledc bridge compare-logs IO.json --against IO.json --same
~~~

Use `--tool` for a trusted single file with `fn main(args)`. It receives integer arguments as strings and a fresh virtual filesystem per row. Host files are unavailable. The ceiling is 50,000 instructions per row and 10,000,000 per collection. Arbitrary hostile programs are outside this isolation model. `compare-logs` executes neither subject. It requires identical inputs in order and compares values or errors, both streams and ordered effects. Unrecorded database state is unobservable.

Use `--same` to require the same subject digest. Use `--pin` with the archive's `sha256` from a separately trusted record. A digest stored with data provides no signature.

## 3. Check a contract and bind a build

~~~text
bledc bridge prove Fee.json --contract Example/contract.json --out Proof.json
bledc bridge verify Fee.json --contract Example/contract.json --proof Proof.json
bledc bridge prove Fee.json --contract Example/small.json --exact --budget 32 --out Finite.json
bledc bridge build Fee.json --against Log.json --contract Example/contract.json --proof Proof.json --out Bundle
bled-dev bridge-check Bundle NativeRun
~~~

Use direct children of the kit for `bridge-check`. It regenerates a host executable from the checked plan into a fresh directory and runs a normal and a malformed batch. Collect both native records and run `bledc bridge compare Bundle WinRun LinuxRun` to compare them.

A `bled.bridge-contract/1` specification has inclusive `ranges` for every parameter, preconditions in `requires` and postconditions in `ensures`. Return values are named `$0` and up. A conditional rule can express the shipping policy as `{"if":[["amount","-","discount"],"<",5000],"then":["$0","==",600],"else":["$0","==",0]}`.

- Interval reasoning checks for arithmetic errors, propagates known branch conditions on immutable inputs and splits boxes when needed. The checker follows both sides of every supplied split and checks all leaves and a feasible witness. `--exact` enumerates a finite box. Its checker reconstructs each input by ordinal. `--budget` counts interval nodes or enumerated points and defaults to 512 with a maximum of 4,096.
- Only `proved` succeeds. `counterexample`, `unknown`, `vacuous` and `unsupported` exit 1 for a concrete failure, exhausted budget, infeasible assumptions or unsupported obligation respectively. Try `Example/fails.json` or `Example/small.json --exact --budget 31`. Malformed requests, altered evidence and verification of unsuccessful claims exit 2.
- The record binds the plan, contract, generated Bled source and BTO1 digests. With both `--contract` and `--proof`, a build requires rechecking the certificate and matching every observation. Out-of-scope examples are counted separately. This claim concerns the checked integer model and assumes correct parsing, checking, compilation, VM and host behavior. No formal claim covers native instructions or the foreign language runtime.

## 4. Pause an AI proposal and resume with approval

~~~text
bledc bridge agent linux64 --out Gate
~~~

On Windows use `win64` and `.\bled-agent.exe`. Run these commands from `Gate` on Linux.

~~~sh
chmod +x bled-agent
./bled-agent check
./bled-agent exercise
./bled-agent init
./bled-agent pause operator.json offer.json
./bled-agent resume operator.json offer.json
./bled-agent approve operator.json approve-first.json
./bled-agent resume operator.json different-target.json
./bled-agent resume operator.json offer.json
./bled-agent approve operator.json approve-next.json
./bled-agent resume operator.json offer.json
./bled-agent audit
~~~

The first two attempts to resume exit 1 for missing approval and a changed target. An approved change succeeds once. The next read requires separate consent. Use `revoke operator.json` to invalidate an outstanding grant, `cancel operator.json` to stop the job or `status` to inspect progress.

- `check` uses real in-memory SQLite. `exercise` uses a fresh `trial.sqlite` and checks business rows, used receipts, events and saved progress after each action. Expect 44 operations, 19 commits, 24 denials, one deliberate rollback and 88 connection reopens. Use a new directory to repeat it.
- Normal commands use `approval.sqlite`, with 1–3 steps per job, at most 32 jobs and up to 64 grants. Only listing, reading, creating, renaming and removing synthetic notes are available. Typed values bind to fixed statements. Progress, receipt consumption, effects and successful audit entries commit atomically. A refusal rolls back and prints the reason. The caller retains refusal output.
- Documents and proposals carry no authority. A trusted operator must control identity, role, session, clock, authorization epoch, operation, target, arguments, budget, expiry, consent and storage. Files such as `operator.json` simulate this boundary. The trust assumption fails if a model or caller can replace the approval. SQLite comes from `winsqlite3.dll` on Windows and `libsqlite3.so.0` on Linux. These checks do not exercise real user authentication, an external model or model resistance to instructions in a document.

## 5. Alternate bootstrap and restricted JIT

Return to the kit root. Use `win64` and the corresponding `.exe` files on Windows.

~~~sh
./bin/bledc bridge cross linux64
./bin/bledc bridge seed linux64 --out Seed
cd Seed
chmod +x bled-seed
./bled-seed linux64 --out ../Stage
./bled-seed linux64 --compare ../Stage
cd ..
chmod +x Stage/bin/bledc
./Stage/bin/bledc bridge cross linux64 --root Stage
./bin/bledc bridge jit linux64 --out Kernel
chmod +x Kernel/bled-jit
./Kernel/bled-jit check
./Kernel/bled-jit Kernel/shipping.json Kernel/rows.json
~~~

- `Seed` contains Bled sources and a trusted release-specific executable. It can rebuild the compiler without an installed `bledc`. The seed checks the complete source digest and builds instructions in reverse before resolving labels. The normal bytecode emitter is absent from the linked seed. `cross` compares both bytecode paths and checks the rebuilt compiler against the installed binary byte for byte. Both share the parser, linker, x64 backend, value and OS layers. Establish trust in the initial seed separately.
- `bled-jit` accepts no raw machine code. It handles one result, checked addition, subtraction, multiplication, comparisons, assertions and forward branches, with up to 124 instructions, 96 slots, 512 rows and 65,536 fuel. It checks initialization across paths, write bounds, jump targets and a separate byte encoding. Memory transitions from writable to executable and is released. The checks cover 8 programs, 43 rows, 512 additional edge combinations and 16 refusals. Fuel below the instruction count times the row count is rejected before execution.
- `bledc bridge kernel Kernel/shipping.json --inputs Kernel/rows.json` compares reference evaluation, the instruction model and BTO1. Add `--against Run/logs/shipping.out` to check a JIT record. Run `bridge-demo` in a fresh directory to produce another native record. Ordinary Bled programs have no new executable-page capability.

Use `bled-dev test --out All.json` and `bled-dev run dev thresholds All.json` for the full suite. The examples are chosen by the implementer. They do not establish interoperability with arbitrary languages or proof systems or constitute an independent security review.

## Design references

The implementation is written in Bled. These are the revisions used as design references.

| Area | Idea |
| --- | --- |
| Translation | Editable shared representation in [nexus-blood](https://github.com/Shatoshinakamoto/nexus-blood/blob/e878ee898c453ae20311f46f545d74d79d58ae0f/README.md) and readable output with separate checks for each stage in [Tetanus](https://github.com/aaronhancock/tetanus/blob/9af91098bad41f704796805d59ac751b13790897/README.md) |
| Comparison | Recording, replay and differences in [Blood Anything](https://github.com/agnogad/blood-anything/blob/5660dc6c7e092e6a5d28c23e0c484f2708188d3d/README.md) |
| Contracts | Counterexamples and inconclusive results in [bprove](https://github.com/6xvl/blood/blob/bfdd386be35b5c3c93ef75ed0c043dc2874f3afd/README.md), rechecking evidence and stating assumptions in [Rattle](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md) |
| Authority | Explicit host operations and suspension in [PsychoScript](https://github.com/anomalyco/psychoscript/blob/1796b241abb4c45d58da9354e2e6fb247d018ed4/README.md) |
| Toolchain | Alternate bootstrap path in [blood-z](https://github.com/chicagobuss/blood-z/blob/f5da0cdb804c561195a3d44f861af76561a7d6e4/README.md) and runtime generation for a bounded instruction set in [jit-blood](https://github.com/timfewi/jit-blood/blob/7907482c872f4b3858ea03f83506b3dd0158cd95/README.md) |
