# Bled native compiler

## Try the shipping and COBOL migration

Extract Bled-dev. Run `./bin/bled-dev bridge-demo Run` on Linux or `.\bin\bled-dev.exe bridge-demo Run` on Windows. If needed on Linux, first run `chmod +x bin/bledc bin/bled-dev`. Open `Run/report.en.html` for control flow, per-input comparisons, the checked contract and deliberate changes. Use a new directory on a host with OS SQLite and dynamic code enabled. The example uses synthetic data.

[Translation, replay, contracts, authorization and rebuilding](docs/bridge.md) · [日本語](docs/bridge.ja.md)

[Generate Desk from a model and select tests for a change](docs/bridge-changes.md)

## Open a local ticket desk

Extract the Linux developer kit. Run these commands from the directory containing `bin`. You need the system SQLite library and a browser. Python is unnecessary.

~~~sh
chmod +x bin/bledc bin/bled-dev
./bin/bled-dev run desk linux64 --out Desk
cd Desk
chmod +x bled-desk
./bled-desk
~~~

Open [the local desk](http://127.0.0.1:8787/) and choose **EN**. Stop with Ctrl+C. Run only the last command from the same directory to reopen saved tickets. Use synthetic data on a private machine. There is no authentication.

[Windows instructions, persistence and diagnostics](docs/desk.md) · [SQL and AI defense workshop](docs/desk.md#proof)

## Start with Bled-dev

If `bin` contains both `bled-dev` and `bledc`, this directory supports local development, builds, tests and releases in Bled. On Linux, start here.

~~~sh
./bin/bled-dev test --only compiler
./bin/bled-dev run new shop.bled --run
./bin/bled-dev run check shop.bled
./bin/bled-dev guide --lang en --os linux64
~~~

Use `.\bin\bled-dev.exe` and `--os win64` on Windows. The new service runs on mock data. Choose an unused name if `shop.bled` exists. Add `--topic test` to the guide command for the test examples.

[Build from a source ZIP and run tests](docs/development.md) · [Time and memory limits](docs/runner.md)

`Bled-project.zip` contains only source and supporting text. Start with a trusted, compatible Bled kit. Standard checks exclude production signing and external databases. Desk and the defense workshop use local SQLite.

## References and other distributions

**Bled-dev kit** · From the folder containing `bin`, run `.\bin\bled-dev.exe test --only compiler` on Windows or `./bin/bled-dev test --only compiler` on Linux. Use `verify test01` instead of `test --only compiler` for the full set of process checks, two compiler generations, tests and distribution archives. Use a fresh folder name. See the [driver](docs/runner.md) and [Bled development guide](docs/development.md). The kit requires no Python, CMake, C/C++ installation or external VM. It requires a trusted first compiler and the target OS.

[日本語](README.ja.md) · [Build and test with Bled](docs/development.md) · [Bounded compiler runs](docs/runner.md) · [Read and write CSV](docs/csv.md) · [Generate the tickets project](docs/ticket-generation.md) · [Exercise i32 operations](docs/wasm-exercises.md) · [Inspect native output](docs/native-check.md) · [Your first Bled tool](docs/first-tool.md) · [Build a tool project](docs/tool-project.md) · [Shipping costs](docs/shipping.md) · [Extract Wasm functions](docs/wasm-extract.md) · [Call converted code](docs/wasm-bindings.md) · [Text locations](docs/text-locations.md) · [Show an excerpt](docs/excerpt.md) · [Run the public checks](docs/selftest.md) · [Expressions and helpers](docs/expressions.md) · [Fold literal sums](docs/fold.md) · [Wrap source lines](docs/wrap.md) · [Translation matrix](docs/translation-matrix.md) · [Evidence for input and output pairs](docs/directions.md) · [Additional examples and historical syntax](docs/alternates.md) · [Conditional receipt comparison](docs/receipts.md) · [Write and check matrix tables](docs/table.md) · [Public profile tests](docs/reproduction.md) · [Edit source parts](docs/parts.md) · [Write tests in Bled](docs/tool-tests.md) · [Rule exercises](docs/rules.md) · [Check tool source](docs/lint.md) · [Migration review and figure comparison](docs/migration-review.md) · [Single native compiler](docs/system.md) · [Self-hosted core kit](docs/core.md) · [Native compiler and value objects](docs/words.md) · [Build and compare ZIPs](docs/package.md) · [Linker kit and objects](docs/linked.md) · [Single executable and C17 bootstrap](docs/single.md) · [Contract changes and 38 trials](docs/faults.md) · [Saved source units](docs/input-units.md) · [Command migration](docs/commands.md) · [Offline commands](docs/compatibility.md) · [Simulated rate limits](docs/rate.md) · [Design and scope](docs/design.md) · [Rebuild the Bled value library](docs/values.md) · [Inspect and edit operations](docs/review.md) · [Operation commands](docs/operations.md) · [Edit and test operations](docs/editing.md) · [Check runtime instructions](docs/runtime.md) · [Local review](docs/offline.md) · [Build and compare data](docs/store.md) · [Graph paths](docs/graph.md) · [Target translation](docs/translation.md) · [HTTP files and timing](docs/http.md) · [Direct Windows builds](docs/direct.md) · [Direct Linux builds](docs/linux.md) · [Public names](docs/names.md) · [x64 programs and objects](docs/objects.md) · [WebAssembly and browser output](docs/wasm-output.md) · [Runtime settings and logs](docs/supervisor.md) · [Unsigned records and public signatures](docs/public.md) · [Blood indexing tool](docs/blood_index.md) · [Changes and sources](NOTICE) · [Blood MIT terms](licenses/Blood-MIT.txt)

**Using a Bled-native kit?** Run `.\bin\bledc.exe selftest` on Windows or `./bin/bledc selftest` on Linux, then [build a service and regenerate the compiler](docs/system.md). The kit needs no separate Bled library or external compiler. [Run the 43 public example checks](docs/faults.md) with that same compiler.

**Using a Bled-core kit?** From its root run `bin/bledc-core selftest` on Linux or `.\bin\bledc-core.exe selftest` on Windows. [Rebuild the compiler or an app with Bled alone](docs/core.md). These steps use the included platform library and editable Bled modules.

This research edition builds BLEX 3 from contracts, flows, a world document and four figures. It runs synthetic requests locally. Building and running the compiler requires no Python. It coexists with the original Bled installation and never publishes to an approved store.

## Start with the native compiler

If your `bin` directory contains `bledc-words.exe` or `bledc-words`, start with [the native build guide](docs/words.md). The compiler emits machine code for itself and for Bled's values and operations. You can rebuild both from the kit.

## Start with the linker kit

If your `bin` directory contains `bledc-link.exe` or `bledc-link`, try [object generation and linking](docs/linked.md). You can generate x86-64 code for the compiler itself and for simulated services, then link it to the supplied static library.

## Start with a single executable

The [single executable guide](docs/single.md) covers independent use of `bledc-one` on Windows x64 and Linux x86-64 for editing, comparison and local execution. In an extracted single-file kit, try the following commands. On Linux, use `./bin/bledc-one` instead of `.\bin\bledc-one.exe`.

~~~powershell
.\bin\bledc-one.exe selftest
.\bin\bledc-one.exe new shop.bled --run
.\bin\bledc-one.exe standalone mock shop.bled --out shop-src
~~~

`shop-src` is a C17 project. Use CMake and a C17 compiler to compile the executable. You can also use the C17 bootstrap to build the compiler from the source distribution with `cmake -S native/single -B build-one`. Sections below referring to `bledc-direct`, `bledvm` or `bledc` use the corresponding distributions.

## Rebuild the compiler and a service on Linux x86-64

Review the [Linux instructions and limits](docs/linux.md). Use the root of the extracted distribution. Keep each executable next to its `libbledvalues1.so`.

```sh
./bin/bledc-direct direct linux64 tool --source-dir src --out next
chmod u+x next/bled-app
cmp bin/bledc-direct next/bled-app
./next/bled-app direct linux64 mock examples/notes.bled --out notes-app
chmod u+x notes-app/bled-app
./notes-app/bled-app --cases tests/notes.cases.json
```

## Compile the compiler and a mock application directly for Windows x64

```powershell
.\bin\bledc-direct.exe direct tool --source-dir src --out next
.\next\bled-app.exe direct tool --source-dir src --compare next
.\next\bled-app.exe direct mock examples\notes.bled --out notes-app
.\notes-app\bled-app.exe --cases tests\notes.cases.json
```

Bled generates the native functions and branches. Keep `BledValues-1.dll` beside the executable. The distribution can rebuild the compiler with no C++ compiler or VM. See the [direct build guide](docs/direct.md) for limits.

## Compile an integer calculation directly on Windows x64

```powershell
.\bin\bledc.exe program win64 tests\invoice.blib invoice --out bill
.\bin\bledc.exe program win64 tests\invoice.blib invoice --compare bill
.\bill\program.exe 120 3 10
```

This example returns a subtotal of 360, tax of 36 and total of 396. The backend supports 32-bit integer functions without external capabilities. Use a new output directory. See [formats and limits](docs/objects.md).

## Produce a Linux x86-64 arithmetic program

Run these commands on Windows. Copy `bill-linux` to Linux, set `chmod +x bill-linux/program` and run `./bill-linux/program 120 3 10`. The Linux machine needs no Bled installation to run it.

```powershell
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --out bill-linux
.\bin\bledc.exe program linux64 tests\invoice.blib invoice --compare bill-linux
```

[Arithmetic output and limits](docs/objects.md) · [Source encoding and line endings](docs/source-text.md)

## Compile a browser page

```powershell
.\bin\bledc.exe program wasm32 tests\invoice.blib invoice --example 120,3,10 --labels subtotal,tax,total --out bill-web
```

Open `bill-web\index.html` offline in a browser. The [WebAssembly guide](docs/wasm-output.md) also explains how to embed the module directly. Calculations wrap at 32 bits.

## Check the distribution

From the distribution directory run the following read-only checks.

```powershell
.\bin\bledc.exe help
.\bin\bledc.exe doctor --root .
.\bin\bledc.exe demo --no-db
.\bin\bledc.exe demo --no-db --example tickets
.\bin\bledc.exe explain F34
```

`doctor` checks the embedded text and mock execution. With `--root .` it also compares the distribution's text files and rebuilds the compiler image in memory to compare it with `bin/bledc.bto`. This checks internal consistency. It cannot authenticate a distribution or approve execution.

`demo` reads the public examples in `examples` and `tests` and checks BLEX, bundle and mock trace digests. From another directory specify `--root DIR`. `explain list` lists rule headings. Some rules cover several checks upstream, so consult the specific error detail too. The index includes rules outside this edition's scope. `doctor`, `demo`, `explain` and `scan` accept `--json`. These commands and help accept `--lang ja`. General diagnostic details remain in English.

[Build a standalone executable](docs/native.md) · [Inspect, link and evaluate Bled programs](docs/tool-image.md) · [Change one item at a time](docs/conform.md) · [Synthetic DB responses](docs/devdb.md) · [Database rules and runtime tables](docs/guard.md) · [Create and run sample projects](docs/samples.md) · [Publication checks and pattern tests](docs/scan.md) · [Test plans, records and comparisons](docs/measure.md)

## Start with one file

In the distribution directory, choose names that do not exist yet. The first command prints the result of a synthetic request.

```powershell
.\bin\bledc.exe new store.bled --resource products --run
.\bin\bledc.exe check store.bled
.\bin\bledc.exe compile store.bled --out store-out
.\bin\bledc.exe compare store.bled store-out
```

[Write a service and exchange JSON](docs/services.md) explains how to edit the source. `examples/notes.bled` and `examples/tickets.bled` are complete, compilable examples.

## Run a compiled service separately

```powershell
.\bin\bledc.exe compile examples\notes.bled --mock notes.bto
.\bin\bledc.exe compare examples\notes.bled --mock notes.bto
.\bin\bledvm.exe notes.bto --cases tests\notes.cases.json
```

[The standalone mock](docs/mock.md) needs only `bledvm.exe`, the `.bto` you built and explicit inputs. Supply synthetic database responses with `--db`. This command neither connects to a server nor signs a release.

## Try the distribution

Open PowerShell in the Windows x64 distribution directory. Choose unused names for `shop` and `shop-out`.

```powershell
.\bin\bledc.exe selftest
.\bin\bledc.exe new shop --run
.\bin\bledc.exe check shop
.\bin\bledc.exe compile shop --out shop-out
.\bin\bledc.exe compare shop shop-out
.\bin\bledc.exe paths shop
.\bin\bledc.exe run shop --method GET --path /items
```

The first run returns HTTP 200 and two items. Edit `shop/dev.db.json` to change mock replies. `new shop --resource products --run` generates a `/products` route. All operation images, the shared library, names, bundle and manifest in `shop-out` are unsigned. `compare` re-emits from source and checks every file name and byte.

```powershell
.\bin\bledc.exe figures check examples\notes
.\bin\bledc.exe replay examples\notes --cases tests\notes.cases.json
.\bin\bledc.exe replay examples\tickets --cases tests\tickets.cases.json
.\bin\bledc.exe licenses
```

`run` and `replay` always rebuild from the project. They use no live database, network or keys. Use `--trace` only with synthetic data because it includes argument bytes. `inspect` checks the structure of an image. `paths PROJECT FILE.blex` compares paths and then requires byte-for-byte re-emission. Neither command signs or authorizes code.

## Check the impact of a change

```powershell
.\bin\bledc.exe graph examples\notes
.\bin\bledc.exe graph --source-dir src
.\bin\bledc.exe lib plan
.\bin\bledc.exe ingest list
```

Use `graph --input FILE.json` on dependency lists such as `{"app":["lib"],"lib":[]}` for order and cycles. `impact OLD_PROJECT NEW_PROJECT` validates both projects and reports changes in operations, routes, tables, downstream reads, figures and bundle. Its analysis uses tables and expressions and cannot cover every effect in production.

- [Define, check and link a subset of shared procedures](docs/library.md)
- [Use the optional library of 16 byte functions](docs/bytes.md)
- [Check 31 text and integer functions and enumerate input ranges](docs/units.md)
- [Translate a WebAssembly integer function to Bled](docs/wasm.md)
- [Read fragments, write grammars and exchange readable flows](docs/grammars.md)

## Rebuild the compiler in Bled

`src/*.bled` uses a new implementation language extension. Application contracts and figures can use the existing JSON format or `service 1;`. These commands require only the distributed interpreter and compiler image. Use trusted sources only. BTO1 programs can read files and create new ones.

```powershell
.\bin\bledvm.exe bin\bledc.bto build-tool --source-dir src --out next.bto
.\bin\bledvm.exe --check next.bto
.\bin\bledvm.exe next.bto selftest
.\bin\bledvm.exe next.bto build-tool --source-dir src --out again.bto
(Get-FileHash next.bto).Hash -eq (Get-FileHash again.bto).Hash
```

Expect `True`. To use an edited compiler run `.\bin\bledvm.exe next.bto check shop`. The stand-alone `bledc.exe` is compiled ahead of time from the same sources via C++20. Bootstrapping this standard version, changing its host primitives and building its interpreter require C++20.

When editing grammars or library definitions, use a copy of the distribution and supply `--data-dir .`.

```powershell
.\bin\bledvm.exe bin\bledc.bto build-tool --source-dir src --data-dir . --out custom.bto
.\bin\bledvm.exe custom.bto ingest list
```

The `embed assets;` directive in `src/embedded.bled` invokes the [Bled resource compiler](src/resource.bled). It reads UTF-8 text in `library`, `schemas` and `licenses` and normalizes CRLF to LF. Each file is limited to 1 MiB and the total to 4 MiB. Without that option, the running compiler passes its embedded text on to the new generation. Preserve notices when rebuilding. Update the interpreter and the image together across research releases.

## Build from source

Run these commands from the Bled root with CMake 3.20 or later and C++20 and C17 compilers. The tested Windows build uses the Visual Studio 2022 C++ build tools.

```powershell
cmake -S native -B out -DCMAKE_BUILD_TYPE=Release
cmake --build out --config Release --parallel 2
ctest --test-dir out -C Release --output-on-failure
cmake --install out --config Release --prefix dist
```

`dist` is the distribution directory. The build tree references four existing JSON schema and data files, Bled's LICENSE and NOTICE, and public examples. No prebuilt BLEX image is used to build the compiler.

## Current scope

- A subset of HTTP reads and writes with login and role checks. Unsupported input is rejected. Files are limited to 32 MiB each. Symbolic loops use zero and one iterations. This gives no general proof of equivalence on unseen programs.
- Production database guards, signing, approval, servers, the complete set of importers and full CLI parity remain outside this edition. Keep the existing release path and independent checks. Do not use this edition as a production replacement.
- `bledc --help` lists the current commands. Errors generally exit with code 2. Abnormal mock-machine stops exit with code 3.
