# Develop, build, test and distribute with Bled

[日本語](development.ja.md) · [Compiler](system.md) · [Tool projects](tool-project.md)

Start in the root of a trusted, unpacked `Bled-native` kit. These steps use its Bled compiler and standard OS services. They need no Python, CMake, external VM or C/C++ compiler. Use fresh output paths.

~~~powershell
.\bin\bledc.exe dev test --list
.\bin\bledc.exe dev test --only compiler
.\bin\bledc.exe dev test --out baseline.json
.\bin\bledc.exe dev build win64 --out generation2
.\generation2\bin\bledc.exe dev build win64 --root generation2 --compare generation2
.\generation2\bin\bledc.exe dev test --root generation2 --compare baseline.json
.\generation2\bin\bledc.exe dev release --root generation2 --out distribution
.\bin\bledc.exe dev release --compare distribution
~~~

On Linux x86-64 use `./bin/bledc` and `./generation2/bin/bledc` with target `linux64`. Run `chmod +x generation2/bin/bledc` before launching a freshly written compiler. ZIP files preserve execute permissions.

## Bootstrap from a full checkout with a Bled-only kit

Run `bled-dev run dev bootstrap win64 --bled-only --root REPO --out next` from the trusted kit directory. Use `linux64` for a Linux target. Include `--bled-only` for a full checkout when starting from a Bled-only kit. Only the outgoing sources change profile. The command omits seven optional C/C++ export resources, rereads the original inventory and files, and writes a compiler without executing it. Repeat with `--compare next` to compare the entire output. Verify the origin and sources before running the compiler.

## Edit and verify

- Edit the compiler in `src/*.bled` and the value layer in `values/src/*.bled`. `dev build` reads the listed sources, value modules and distribution data to make a new compiler kit for the target. It ignores old binaries. Comparison covers every output byte and directory entry. Keep working files and test results outside the comparison directory.
- To start from a full source bundle, run `.\bin\bledc.exe dev prepare --root ..\Bled-source --out workspace`. This exports both examples and stages the listed kit sources. Point `--root` to the directory containing `native`, `examples` and `bled`. For tests alone, `dev test --root` also accepts this directory directly.
- `dev test` checks basic operation, compilation and linking, failure detection by the test runner, resource limits, CSV and JSON, measurement fault detection, packaging, the two public examples and Wasm integer operations. Use `--only NAME` for one suite. Test failures exit with 1. Invalid options and comparison errors exit with 2. Comparison reruns tests. `--list` only lists names.
- `dev release` runs these suites before generating both target archives, `tests.json` and `release.json` from the same input. Validation failures prevent publication. In case of an OS error during writing, use another new destination. Comparison covers all four files byte for byte. Also run the two-generation checks above to exercise the new binary.
- This suite covers a subset of earlier tests. It excludes live databases, servers, approval and signing. A modified compiler checking itself cannot provide independent validation. Compare with a second trusted compiler as well.

## Scope

List the additions and removals before including them in a build. Use a separate working copy. Code being built and the compiler you start with must both be trusted.

~~~powershell
.\local-tools\bled-dev.exe run dev catalog --out ..\review.bled
.\local-tools\bled-dev.exe run dev catalog --compare .\src\package_paths.bled
.\local-tools\bled-dev.exe run dev bootstrap win64 --out ..\next
~~~

On Linux use `./local-tools/bled-dev` and `linux64`. The first command writes a proposed list. Review the paths and update `src/package_paths.bled` in your editor before the second command. In an installed kit only the direct children of `src` ending in `.bled` can change membership. The full public checkout (`--root REPO`) uses the maintainer's directory list and `native/src/package_paths.bled`. The source ZIP includes `examples/notes/world.sql` and `examples/tickets/world.sql` for the offline example locator tests. The tests do not execute SQL. Neither file goes into the developer kit. A stale list, changed system boundary or missing notice stops the build. Bootstrap re-reads the captured inputs and checks the new kit byte for byte. It never launches the result. From the new kit run `bled-dev check` to check the next generations. For edits to existing sources, `dev build` already uses the reviewed list.

Changes to the OS boundary require a trusted bootstrap. See [the bootstrap guide](system.md) for the initial C17 build without a trusted binary and for inherited optional C/C++ output templates. For new applications see [tool projects](tool-project.md).

## Checking byte operations

`dev test --only bytes` checks SHA-256 and CRC-32 for 44 input lengths including zero, 55–57, 63–65 and 1,023–1,032 bytes. It changes a CRC-32 table entry, checks for a difference and restores it before the last comparison. `byte_functions` in the `project.json` written by `compile` lists the functions linked to word implementations.

- The compiler checks the function names, arities, local counts and syntax trees. The SHA-256 check also covers its three helpers. A mismatch retains the ordinary Bled functions. This path adds no unused application functions or external executables.
- The Bled word implementations check type and size. CRC-32 reads the caller's tables. Small CRC-32 inputs and unexpected tables take the ordinary path. BTO1 and C/C++ output retain the original functions.
- A native program charges its instruction budget for each 64-byte SHA-256 block and each 8-byte CRC-32 iteration. The limit remains 3,000,000,000. Accounting units differ so the instruction count can vary. Check byte equality and elapsed time separately.

## Comparing public builds

Run these from the kit root. On Linux use `./bin/bledc`. A reference can come from a separately prepared version of the two public projects. The compiler never imports a reference into a build.

~~~powershell
.\bin\bledc.exe dev test --only changes
.\bin\bledc.exe dev parity --export ..\snapshot
.\bin\bledc.exe dev parity --reference ..\snapshot --out ..\comparison.json
.\bin\bledc.exe dev parity --reference ..\snapshot --compare ..\comparison.json
~~~

The expected layout has `lib.blex` and `names.json` at the top and the directories `notes` and `tickets`. Each contains exactly one `bundle.bin` and the 6 or 14 corresponding `op_*.blex` files. Other top-level material is ignored. The command builds each source twice and checks the names and every byte of both unsigned candidates. Then it compares all 143 procedure signatures and 24 binary instances, counting the shared library once for each project. Signature lists are parsed as JSON. A second export by the same implementation can test repeatability only. The external reference is optional and is never shipped.

`changes` exercises the same candidate comparison and project checks using isolated inputs. Three cases must succeed. Twenty-eight others must fail, including a one-byte change to a result, a false approval, malformed input, removal of an audit call and comparison with stale output. These checks use in-memory inputs. On-disk, process-level and old-version comparisons have separate results.

## Diagnostics

`dev test --only diagnostics` compares 132 entries in both languages with the public catalogue. It scans the top-level compiler sources for literal rule labels. The two exact output formats excluded by the scan are the G91 motion instruction and the J63/A62 event records. Similar-looking failures must still be reported. The suite checks 12 rejected command lines and four mismatches involving catalogue text, a changed compiler image, a bundle or an execution trace. It runs in the compiler process. Use `doctor --native` to compare a complete on-disk compiler with a fresh build.

## Mock operations

`dev test --only mock` runs the 74 public requests in the compiler, including checks on 194 simulated database calls, 835,243 instructions and the resulting traces. It also exercises six direct invocations and 23 cases involving invalid inputs or limits. A child executable is tested separately. No live database is used.

## Dispatch checks

`dev test --only routes` constructs four operations beside the existing `DELETE /notes/{id}`. Each has the suffix `/tags`. In each insertion order the test reads back the serialized table and dispatches queries to both paths. It requires 8 matching bundles across 4 pairs, 32 matching lookups, 2 rejected ambiguous orders, 12 malformed paths and 4 rejected changes to operation identifiers.

`dev test --only evidence` replays public records for seven languages. The missing source case is simulated on a copy. The test preserves five previous states and checks eleven predicate failures and nine net-deduction failures. No reference runtime is launched, and importing emitted source cannot stand in for an external observation.

## Local rules and figures

`dev test --only local` checks two database rule generation cases without opening a database. It compares the 14 Notes statements, audit dependencies, four kinds of arguments, retained columns and arguments, three failed lookups, and the digest of the generated text. It never executes the SQL.

Two further cases check the starter project and an in-memory task chain. The test reads the world from the four diagrams, checks the pairing against operations, changes the root and chain limits, reverses element order and compares the canonical bytes. These are offline tests and do not attest a signed build.

The full `dev test` run reads each packaged service again before reuse.
A byte change fails the suite. On a hit, only a deep copy of that invocation's
checked inputs is available to a suite. No result or decision is cached.
`--only`, the project directory path and both builds in `dev parity`
continue to compile from scratch. The release step rechecks the entire
input list before it writes either archive.

## Check the compiler and development driver

Run `bled-dev run dev audit source --out source.json` after editing. This
checks the reviewed catalog, runs the compiler's strict lint including the
standalone entry points, reads the sources twice, compares the resulting
program bytes and checks decoding and linking. The checkout form accepts
`--root PATH` with `native/src` below it. For a kit, use the directory
containing `bin`. Use a new output file or `--compare source.json`.

For a kit with both binaries, use `dev audit win64` or `dev audit linux64`.
That additionally rebuilds both executables in memory, checks that no other
files are in `bin` and compares the bytes to the installed files. It does
not launch the files under inspection. Use a separate trusted runner when
examining a copy. Only inspect trusted sources in a stable directory.
Reproducibility alone cannot identify the publisher.

## Inspect a developer kit

Run `bled-dev run dev contents win64 --out contents.json` from the unpacked developer kit. Use `linux64` for Linux x64. The inspector rebuilds both programs from the kit, compares their bytes, inventories each registered file and checks membership inside the declared directories. It leaves unrelated top-level work directories alone. No rebuilt executable is run.

Add `--release verify01/distribution` to inspect the archive for that target, its test report and the source and archive digests. This does not rerun the release tests or authenticate a publisher. Use `--compare contents.json` with the same inputs to check a stored report. `dev contents --self` checks both file lists, the sample paths and 34 negative cases involving omitted, unexpected or aliased files.

## Integrated development checks

`bled-dev test` runs the 35 groups in `bled-dev run dev test --list`. Use `--only origins` for F22 argument origins, `--only ports` for startup settings, `--only whole` for in-memory figures and library signatures, and `--only published` for recorded comparisons and both language editions. Use `--only records` to recompute the published cases and test refusals. Use `--only migration` to rebuild the full migration tables and test invalid entries. The `rows`, `amounts` and `scalar` groups compare 120, 24 and 412 pairs of generated artifacts and observations, respectively. The `environment` group checks source sites that read process settings for each supported platform without reading their values. `markup` and `predicates` cover 116 cases. `devices` checks 22 profiles and `reference` checks all 82. `vendor` compares six generated programs with both newline encodings. `drift` checks six public ticket changes. No external reference implementation or database starts here. Check the separate file round trip with `bled-dev run dev repro whole DIR`.

## Account for original code

`bled-dev run dev migration --out reports` rebuilds an inventory of 609 public files from `08be9c29`, including 386 Python files, using the metadata and mapping in the kit. It emits `bled-files.csv` for the full scope, `bled-python.csv` for Python, `unmapped.csv` for files without a recorded mapping, and `summary.json` for counts and hashes. Leading spreadsheet formula characters are escaped. `--compare reports` checks all files. `--self` exercises malformed labels, unknown references, duplicates and index changes.

- `--original DIR` accepts a checkout of the original sources. It reads the 386 listed Python files as data and checks byte sizes and SHA-256. It does not execute them or enumerate extra files.
- `--index DIR` accepts a maintainer folder with the same `bled-raw.json` and an edited `ports.json`. Native references must use names from the project catalogue. `--existing DIR` checks the two existing CSV files in place.
- A mapping includes partial implementations and limited checks. `package_markers` counts declaration-free `__init__.py` files separately. These figures do not imply behavioral equivalence, completion or approval. See `bled-dev coverage` for the separate test mapping.

## Prepare a four-diagram update

Run `bled-dev run dev figure-plan shop --out review` to prepare changes from the contracts in the project directory `shop` and its `figures/world.json`. The new directory contains the original files in `original`, the four proposed diagrams in `expected` and any changes in `pending`. See `plan.json` for the affected names and hashes. Author annotations are retained and unchanged diagrams keep their original formatting. This command leaves the project untouched. Keep the output local as it includes original project data.

Use `--compare review` to regenerate and check the plan against the initial inputs. Use `--settled review` after updating or `--restored review` after restoring the diagrams to check them against the saved record. Each diagram or contract is limited to 8 MiB, with 32 MiB for all inputs together.
### Apply explicitly and exercise recovery

For a trusted local project below the kit, `bled-dev refresh shop --backup first` changes only the diagrams that differ. The originals, plan and expected results remain in `shop/figures/.bled-save-first/plan`. Choose a fresh label of 1–40 ASCII letters, digits, hyphens or underscores. Neither contracts nor `world.json` are replaced. All writers must cooperate with the same lock. Avoid simultaneous manual edits.

An ordinary mid-update replacement failure triggers reverse-order restoration and a comparison against the originals. Power loss or concurrent edits by unrelated programs can leave a mixed set. After an interruption inspect `original` and `plan.json` and check the saved plan with `dev figure-plan` using `--settled` or `--restored`. Run `bled-dev refresh-test scratch01` in a fresh directory to test contention, a failed second write, restoration, a retry and a no-op repeat.
Use `dev figure-plan shop --inspect` for a read-only preview. `refresh` also runs it while holding the lock, before creating the backup. `refresh-test` checks an edit to `org.json` alone when all four diagrams exist and refuses plans with duplicate keys in the contract, world or organization diagram.

Files scheduled for replacement must be regular files with one link. On Linux, creating a diagram uses a no-replace rename or, on mounts lacking that operation, a same-filesystem hard link. The update stops if neither method works.

### Repeat detailed checks

`bled-dev detailed run01` exercises live figure updates and recovery in a new directory. It records thirteen sections covering 564 comparator faults, 111 edits to notes, 79 figure changes across nine rules, the drivers for both systems, inventories of public tests and migration work, edited operations, reconstructed statements, access to internal state, saved updates, diagnostic phrases, adding a second operation, the two platform profiles and the replay of measurement plans. Summary format `bled.detailed/4` requires all thirteen reports. A fresh compiler process recomputes each section. The driver requests `summary.json` only after all report bytes match. Each child is limited to 120 seconds and 4 GiB.

`bled-dev detailed run02 --against run01` also compares all thirteen records and the summary from another run of this revision. `bled-dev detailed --check run01` recomputes the reports from the saved inputs without repeating the live writes. `dev detailed summary` on its own is an aggregator. These reports do not certify execution of the original public tests or provide signed approval.

### Private state accesses

`bled-dev run dev state-words` checks the 128 private state words in the integrated value runtime and the function-call path in standalone object files for both systems. Only compile-time constant indices in range become direct accesses. Out-of-range and dynamic indices retain the ordinary checked calls. Application programs cannot name this area.

### Checking edited operations

`bledc dev edit-chain` edits the Notes delete view in seven ways. For a changed comparison, inserted statements and a changed bound it compares a separately constructed flow with the parsed text, checks identical BLEX and compares full results and traces on ten mock inputs each. The old BLEX must fail re-emission. Changing an audit constant, an unknown expression, an inline error and an unknown branch must be rejected for the expected reasons. Only public fixtures and mock data are used.

### Rebuilding the statement tree

`bledc dev view-trees` reads all 20 public operations and writes the statements from their typed structure with different indentation and keyword order. It checks typed identity, comment removal, metadata after statement deletion, rejection of unsupported forms and the absence of a marker file. Run it from a clean working directory. An existing `view-effect-marker.txt` stops the check and is left unchanged.

### Building without C/C++ export templates

From a trusted kit supporting the option, run `bled-dev run dev build win64 --driver --bled-only --out ../work`. Use `linux64` for a Linux target. The new kit declares `embed bled;` in `src/embedded.bled`. The input stays untouched. From the full checkout use `dev prepare --root REPO --bled-only --out ../source`. The build reports an empty `inherited_templates` list and seven `omitted_templates`. Use the Bled compiler, its driver and the target OS.

Run `bled-dev verify check01` in the new kit. Subsequent `dev build` and `dev release --driver` use the source declaration. The compiler never imports C/C++ export templates for that profile. Keep an adapter-enabled kit for exporting C or C++ projects. Rebuilding from a trusted executable is a separate process from the initial bootstrap from a public checkout.

The `materials` result in `bled-dev test --only compiler` identifies the resources and adapters of the running compiler. It checks that adding seven optional templates does not change the Bled-only resource function. Seven missing inputs and five ambiguous or unknown declarations must be rejected.

### Review the second operation before refreshing the figures

From the kit directory use `bled-dev run new starter`, then `bled-dev run operation recent starter --draft --out draft`. Use two fresh sibling directories. The draft is limited to the unmodified starter and the default limit of five. It preserves the original four diagrams to make the review point visible. Expect `bled-dev run build draft --out early` to refuse the stale diagrams with the missing route. Use `bled-dev run operation recent starter --draft --compare draft` to recheck the complete file sets. After review, use `bled-dev refresh draft --backup first` and `bled-dev run dev recent starter draft --backup first`. The last check compares the edited project, original bytes, backup, operation-local number 10000 and four mock responses. No store is approved.

### English and Japanese contract diagnostics

`contract check FILE --lang en` and `--lang ja` report schema issues as JSON with exit 1. The names of missing and unknown fields are included in both languages. Other schema details may remain in English. The command without a language flag keeps exit 2 on invalid input. File, parsing and semantic errors still use the native failure path. `dev messages` checks eleven phrase pairs, five partial matches and four field diagnostics. `dev messages --text "定義に無い命令 FOOBAR" --lang en` converts a single supported phrase.

### Compare platform settings

`bled-dev run dev abi --out abi.json` checks the old Windows and Linux names, normalization, launch settings, exit tables, parent labels and image selections. The report includes both development drivers built in memory, 20 combinations of machine and width, and 27 negative controls. Use `--compare abi.json` to recompute the bytes. The legacy mixin and parent names describe how the Python package was organized. The test neither imports those modules nor starts a server. The running ABI can be inspected separately with `bled-dev platform`.

### Start a measurement from either executable

Use `bled-dev measure init trial --dir . --lang en` or `bledc measure init trial --dir . --lang en` to create five files including `run_checks.bled`. The parent must already exist and the name must be a single unused component. Add `--example` for a sixth file with a public fixture. `bled-dev run bto test trial/run_checks.bled` checks the shape. Unwritten criteria still fail. After defining criteria on a separate working copy, run `bled-dev measure freeze trial` once and keep the total outside the run directory. Use `bled-dev measure run trial --expect TOTAL` and `bled-dev measure mutants trial --expect TOTAL`. The driver selects Bled plans for init, run and mutants. The direct compiler keeps the earlier JSON default without `--dir` or `--bled` on init, and requires `--bled` when running a Bled plan.

### Rebuild with a reviewed module list

In an editable kit, add or remove your top-level `src/*.bled` modules. Use `bled-dev run dev catalog --out review.bled` and review the additions, removals and the sources. Then `bled-dev rebuild next --catalog review.bled` builds and runs the edited compiler under the normal resource limits. Only use trusted sources. The original list and programs are left in place. The new list is applied in memory to the new kit in `next/kit`. The current list must match the trusted compiler or the new proposal. The proposal must match the complete regenerated list byte for byte, including line endings. This option is limited to kit roots. For a compiler-only build without running the generated compiler use `bled-dev run dev bootstrap win64 --catalog review.bled --out new-compiler` or select `linux64`.

### Replaying measurements

`bledc dev measurement --out trial1` creates Japanese and English blank projects, a completed example and a copy with one comment added after freezing. Both blank projects must fail four checks. The example must pass all five and catch both mutations. The edited copy must fail F1. `bledc dev measurement --compare trial1` reads the saved inputs and recomputes each result from the literal plans. It also rejects incorrect pins and extra whitespace in the result files. This is a developer self-test.

### One-command validation

In a trusted kit run `bled-dev validate Run1`. The driver uses `verify` for both generations, the test suite, executable and CLI probes, both release archives and their byte comparisons. Then it runs `detailed` and checks the stored reports. Add `--quick` to include the shorter reproduction run with 1,150 candidates, or `--full` for the longer one with 35,459 candidates and the additional views. Allow time for the complete run. Existing paths are rejected. Only a completed run has a top-level `validation.json`. Test failures leave the partial output for investigation.

Use `bled-dev validate --check Run1` from the same trusted kit, with the same optional flag. It rebuilds and compares the generated kit and archives, repeats the test and detail comparisons and reads the saved command evidence. It never launches an executable from Run1. Each child retains its existing limits, at most 360 s and 5 GiB. The `dev validation` subcommand summarizes results. It gives no independent assurance of how they were obtained. These local checks do not replace signature verification or live database tests.

### Inspecting generated Linux consoles

`bled-dev run dev elf` compares four arithmetic console images with their generation logs. It checks each logged frame slot, all five data references per image, the upper bound for printed digits, both system operations and the absence of imported calls. Five byte changes and three inconsistent metadata records per image must fail. This covers the generated consoles. It does not test the separate network runtime or its signed configuration.

### Saving only the source tree

Use a trusted kit of the matching version. `bled-dev run dev sources pack --out Bled-project.zip` saves sources without executables, launcher scripts, foreign build sources or a seed compiler. Obtain the printed `sha256` through a trusted channel. Use `bled-dev run dev sources open Bled-project.zip SHA256 --out source01` to extract the files. Repeat with `--compare` in place of `--out` to recheck them. Use `pack --root source01 --compare Bled-project.zip` to reproduce the archive from the extracted tree.

The reader requires the kit's source list and Bled-only resource profile. Opening this archive executes no member. The digest comparison does not authenticate the publisher.

### Bootstrapping a kit from a source ZIP

Use `bled-dev from-source Bled-project.zip SHA256 first` with a trusted kit, trusted sources and a digest obtained through a trusted channel. The driver builds stage one from the exact bytes in the ZIP, launches the resulting compiler to create `first/kit`, rebuilds the kit and checks equality, audits the kit, runs the compiler tests and compares another build from the ZIP. Success creates `first/rebuilt.json`. A failure may leave an incomplete directory. Enter the new kit and run `bled-dev validate Run1` to test packaging.

Use `bled-dev run dev sources bootstrap win64 Bled-project.zip SHA256 --out stage1` to stop after generation without launching the resulting program. The `linux64` target is also supported. One compatible, trusted Bled compiler is required.

### Shorter test processes

`bled-dev run dev groups --list` partitions all 35 suites into nine non-overlapping groups. Run one with `bled-dev run dev groups --only base --out pieces/base.json` in a kit with an empty `pieces` directory. Each group runs the original tests. A group report is explicitly partial. To compare all nine files with a separate full `bled-dev test --out all.json`, use `bled-dev run dev groups --check pieces --against all.json`. The comparison rejects extra or missing files, incomplete reports, incorrect labels, failed suites and differing values.

`bled-dev groups Run1` runs all 35 suites together once, then reruns them in nine groups. Only a match produces `summary.json`. `bled-dev groups --check Run1` runs all tests and comparisons again. The complete test process is limited to 360 seconds and 5 GiB. Each group has 120 seconds and 4 GiB.

### Exact values in test results

Bled enforces 961 numeric and boolean expectations from 32 suites, including the original 122 conditions, in full, individual and grouped test runs. `bled-dev run dev thresholds all.json` requires a complete successful 35-suite report. It also checks 2883 single-field changes covering value, type and omission. This inspects recorded data. Run `bled-dev test --compare all.json` to repeat the actual tests.

During one release, diagnostics may extend the compiler's translation only when the ordered source files, embedded resource provider and original image still match. A different provider triggers a fresh translation. An altered image or a missing or duplicate provider stops the check. No translation is loaded from disk for reuse.

The unsigned payload and version-floor cases are partial ports. They exercise the public candidate and the version rule. They cannot establish a valid signature or a trusted store. The coverage checker refuses an omitted row, a full-port claim or an unrelated test suite for either case.

The mock suite parses its twelve shared modules once for four builds within the same process. It still reconstructs each payload, checks each entry and reparses the full standalone source. Tests cover duplicate functions, arity, invalid I/O, missing references, the entry point, the 8 MiB source limit and the 8,192-function limit.

For integer operations the compiler suite checks all six comparisons for 169 ordered pairs across the immediate range, twelve arithmetic and bitwise results, and shared values after indexing.

The lexer is tested with escaped and unescaped strings, CR and CRLF, multibyte characters, end of input, errors after long strings and the 3,499-byte limit after decoding.

The compiler suite checks exact first-difference offsets in binary files, including NUL, UTF-8, changed lengths and differences on either side of a 16 KiB block boundary.

## Read the guide and recheck a run

Run `./bin/bled-dev guide --os linux64 --lang en` on Linux or `.\bin\bled-dev.exe guide --os win64 --lang en` on Windows to see 48 examples in twelve topics. Use `--topic test` for kit tests, `--topic tool` to make a Bled tool, `--topic integration` to compare executable examples from two hosts, `--topic delivery` to prepare and receive a distribution, or `--json` for structured output. Displaying the guide does not execute examples or write files.

Keep the run with its kit. From that kit root, use `bled-dev groups --check Parts` or `bled-dev validate --check Run1`. Repeat the original `--quick` or `--full` option where applicable. Run folders do not need application figures. The `refresh` command still requires figures.

## Verify Linux exit labels

`bled-dev run dev exits` compares seven sandbox labels with the supervisor and profile, five seal codes and six legacy worker codes. It tests nine ABI values and refuses 38 altered entries. Four generated arithmetic programs are checked for a terminating system call. This diagnostic does not apply a kernel policy, sign data or run a server.

## Read comparison test logs

`bled-dev run dev logs plan LOGS` computes disjoint ranges and file names from `inventory.log`. Use `bled-dev run dev logs check LOGS --match LOGS/ctest-total.json --out verified.json` to recheck every name, start, completion, duration, successful result and file digest against an existing summary. Add `--linux` for logs prefixed with `linux-` and use `linux-ctest-total.json`. Omit `--match` when no legacy summary is present. Recompute with `--compare verified.json`. `bled-dev run dev logs --self` rejects twenty altered records.

This reader does not launch CTest or attest the origin of the logs. Run the Bled development suites with `bled-dev test` and `bled-dev validate`.

## Test a change after reading a mock

`bled-dev run dev snapshot` captures each compiled mock once, replaces its in-memory source, then replays all 74 public requests against the captured data. Subsequent reads of changed data must fail. These fixtures are unsigned. The diagnostic does not load a production store or verify a signature.

For a recorded retry only, pass the first number of the range and the attempt number, as in `--retry 61=1,88=1`. Both the original failure in `ctest-61-61.log` and the successful `retry1-61.log` must be present. Each retry must pass the entire range. The report keeps the first failed cases and original digests in `prior_failures`. You cannot replace a successful first run.

## Compare the old build results

Use `bled-dev run dev aggregate WORK CLEAN LINUX --tests 171 --out combined.json` with existing Windows working, clean Windows and clean Linux comparison directories. Supply the expected test count for the revision. The command checks all logs, prior reports, test numbers and names, the source ZIP and four portable compiler images. Use `--retry FIRST=N` only for an explicit repeat in the working directory. Recompute using `--compare combined.json`. Use `--self` to test 19 altered records. This is a local comparison of existing results. It does not run the former build commands or approve a release.

## Build a separate startup ZIP

Create `Bled-project.zip` with `bled-dev run dev sources pack --out Bled-project.zip` and confirm its trusted SHA-256. Use `bled-dev run dev starter build win64 Bled-project.zip SHA256 --out Bled-start.zip` to emit both programs from the corresponding sources. Use `linux64` for Linux. With `--compare Bled-start.zip` the compiler regenerates and checks every byte. The startup ZIP contains just the compiler, driver, notices, instructions and source digest.

From a trusted kit use `bled-dev starter Bled-start.zip START_SHA256 Start` to verify and extract the archive for this OS. On Linux the driver sets execute permissions on both programs after verification. For a different target use `bled-dev run dev starter open win64 Bled-start.zip START_SHA256 --out Start` to check and extract it without running any member. Before use, independently confirm the origin and digests of both archives. Place `Bled-project.zip` in the extracted startup directory and follow `START.md`. Initial use requires trusted executables. The archives do not attest the publisher or carry a signature.

## Test driver argument handling

`bled-dev run dev preflight --self` compiles the real Bled argument checker and uses a fresh virtual filesystem per case. It checks 67 valid commands and 97 refusals, including the failure reason and absence of output files. `bled-dev test --only tests` also runs these checks. This test starts no child processes. Exercise resource limits and executable permissions separately on each OS. The tests suite also checks six counts in each language against the live rules. It tries changing, removing and duplicating each statement.

## Assemble a distribution from two verification runs

Run `bled-dev verify Win` and `bled-dev verify Linux` on their respective hosts with the same kit revision. Bring the two result directories together. From the trusted kit root use `bled-dev distribute Win Linux Delivery` with a new destination. Run `bled-dev distribute --check Win Linux Delivery` to regenerate and compare the entire directory.

The driver repeats the 35 suites, rebuilds both kits and checks the test files, two ZIPs, second generations and process results against the two runs. It derives the startup archives, sources, threshold checks, coverage tables, migration inventory and instructions from the same inputs. `distribution.json` lists the 20 other files. The comparison rejects extra files. No executable in a saved run is launched. This is unsigned. Check the publisher and ZIP digests separately before use.

## Inspect a received directory

From a trusted kit use `bled-dev run dev receive Delivery SHA256` with the expected SHA-256 of `distribution.json` obtained independently from the publisher. The publisher can record `distribution_sha256` from the output of `distribute`. The enclosed digests cannot establish the identity of the publisher.

The command checks the manifest digest, size and digest of each of 20 members and the directory membership. It never runs a received program. With `--details` a compatible kit also checks the contents of all five archives, matching startup and kit binaries, sources, license notices, verification receipts, thresholds and migration tables. Both modes reread all directories and compare the bytes before returning. This neither validates a signature nor reruns the recorded tests.

## Exercise the tool project commands

Run `bled-dev projects FeeChecks` in the kit root. A new folder holds the shipping fee project and the evidence. The 66 actions cover source and test edits, virtual runs, builds for both systems, regeneration, and stopping on failed tests. Expect 40 successes, three stops on failed tests and 23 input refusals.

After the first 33 actions the driver compiles both fee rules for each OS separately, checks preservation of existing outputs, detects a single-byte change to an archive and compares regenerated files. The kit compiler regenerates the fixed examples. Only the two new programs for this host are launched, each with ten valid and three invalid inputs. This does not launch any received program. Use a workspace that others cannot change during the test.

Use `bled-dev run dev projects win64 --verify FeeChecks` to check saved streams, exit codes, source files, runs, and four archives again. Select `linux64` on Linux. Pick a new folder to repeat the entire process and retain previous records.

Keep both completed runs in separate folders. Use `bled-dev run dev projects compare FeeWin FeeLinux` to check the records and compare all four archives, both build reports and 52 native runs. Identical binaries generated on both sides are tested once on each corresponding host.

## Compare received executables before starting them

~~~text
bled-dev run dev receive Delivery SHA256 --rebuild
~~~

Run this in a trusted Bled developer kit of the **same revision**. Replace `SHA256` with the digest of `distribution.json` confirmed through a separate channel. This performs the `--details` checks and compares the received source files with every local input. Bled regenerates both compilers and both drivers from those local sources, rebuilds and compares the two developer archives and checks the inputs again. No received or regenerated executable runs.

`--details` and `--rebuild` also check process record structure, totals and digest formats. The distribution omits individual process logs. These modes do not repeat the tests, authenticate the publisher or grant approval. Use `bled-dev verify` on each platform to run those steps again.

## Record an offline demo

`bled-dev run demo --no-db --work DemoNotes --json` stores nine files in a new directory. The six note operations, common library, bundle and report are regenerated from public inputs. Use `--example tickets` for fourteen operations and three additional files. Replace `--work` with `--compare` for the same example to check every file, including unexpected names and one-byte differences. The saved files are never executed.

`--clean` keeps the run in memory and never deletes anything. If `--work` is also given, it must still name an unused destination. Even an empty existing folder is refused. These options require `--no-db`. There is no signing, key material, actual database or external interpreter.
`bled-dev test --only environment` audits both driver launch paths and simulates startup failure, an error inside a child and normal completion. Six runs and sixteen refusals check that the original settings survive, diagnostics contain no setting values, and only the owned work area is released. No live environment values, databases, key files or sockets are used.
## Check Notes changes and audit records in memory

Use `bled-dev run dev archive-inventory Delivery SHA256 --out Files.json` to check a distribution pin,
its 21 files, the paths, sizes and CRCs in five stored ZIP files, and the sources and starter programs on both targets.
The command classifies file names and extensions and refuses unknown types. It does not infer file contents.
It works across revisions with the same distribution format. It never extracts, runs, approves or rebuilds a delivery.
For a full check use `bled-dev run dev receive Delivery SHA256 --rebuild` with the same compiler revision.
Replace `--out Files.json` with `--compare Files.json` to compare an earlier inventory.

Run `bled-dev run seal check-build PROJECT UNSIGNED_DIR` to recompile a project and compare all 11 files
from an unsigned build. It writes nothing, reads no key and does not sign, verify a signature or approve a store.
An incomplete build points back to `chain build`. A mismatch names the file. Use `--lang ja` for Japanese.
The command returns 0 for a match, 1 for an incomplete, different or failed build, and 2 for invalid arguments.

Run `bled-dev run dev loopback` to check the three Bled sources and 12 settings for port selection,
database startup and supervisor plans at the default and boundary values. Included in `bled-dev test --only ports`.
With `--original DIR`, the command also reads the three pinned files from the old `bled` package as data and
repeats the original static check. No socket is opened. It cannot certify a running service.

Run `bled-dev run dev tickets-session --out Tickets.json` to exercise all 14 tickets operations in 43 requests.
The scenario covers two tenants, 16 refusals, repeated transitions, replies, reopening and deletion.
It feeds HTTP bytes through the in-memory parser and checks guest calls, arguments, audits and response bytes
before changing simulated state. The role decisions and query results are fixtures. Live HTTP, SQL and
database isolation remain untested. Use `--compare Tickets.json` to replay. Included in `bled-dev test --only mock`.

Run `bled-dev run dev notes-session --out Notes.json` to exercise all six sample operations in 13 requests. Omit the output option to print the result, or use `--compare Notes.json` to repeat and compare. The same test runs in `bled-dev test --only mock`.

The fixture has two tenants. Requests dispatch through BLEX. The test verifies call order, argument bytes, audit fields and responses before applying a staged change. Scenarios include creation, rejected deletion, tenant visibility, a duplicate update, queued delivery, batch deletion and a temporary hold.

This local test executes no SQL, database connections, signatures or external delivery. Database permissions, constraints and transaction behavior require separate verification.

## Bundled WebAssembly self-test

Run `bled-dev run dev wasm-fixture --out Wasm.json` for the 1,085-byte public module and 26 input and output pairs from 08be9c29. Omit the output option to print the result. Use `--compare Wasm.json` to repeat the work and compare every byte. The same checks run under `bled-dev test --only wasm`.

Bled decodes and evaluates six functions. They exercise addition, a loop with squares, factorial, a binary64 square root, binary32 arithmetic and a 64-byte memory range. Each result must agree with a direct calculation and the original expected bits. Both calculation paths share some arithmetic helpers. The original outputs provide a separate reference.

The fixture is fixed to the bundled module. Numeric, control flow and memory support cover the operations used here. The regular `wasm` input profile is unchanged. This test does not execute user binaries or external runtimes, or validate the legacy native emitter.

## Repeating the measurement environment in full validation

In this version `bled-dev validate Run --full` adds the checks of `bled-dev measure selftest --all --seed 4087544` to all previous steps and saves `Run/measure.json`. These cover allocations under a 200 MiB limit, a 1.5 second timeout, ownership and termination of a child created by the test, recovery after failure and the sorting checks. The three large samples total 9,000 cases. `bled-dev validate --check Run --full` reruns the trials and compares the complete record.

Full results use `bled.validation/3`. The full runner also executes `dev public-vectors --all`, records `Run/vectors.json` and replays the five cases plus two changed inputs on `--check`. `bled-dev run dev validation --vectors Run/vectors.json` inspects the saved result only. The checks do not sign or approve a store. Standard and `--quick` outputs retain `bled.validation/1`. Use the same kit version and scope to recheck an existing run.

`bled-dev run dev validation --measure Run/measure.json` checks fields and compares the saved record with the fixed reference for this version. It neither repeats execution nor attests provenance. When changing measurement conditions, review the new results on both systems and the corresponding reference digest.

## Sample ID checks in the detailed suite

`bled-dev run dev measurement --out Demo` also partitions 100 synthetic IDs in `Demo/groups` and records one use of the final group. It checks that a second use and replacement of the folder fail. `bled-dev run dev measurement --compare Demo` recomputes and compares the two saved files from public inputs without consuming a group. The measurement section in `detailed` uses these checks too. The new report format is `bled.measurement-trial/2`. See [measurement](measure.md).

## Checking legacy helpers without executing them

Use `bled-dev run dev helpers --root Workspace --plan Plan.json --out Review1`. Replace `--out Review1` with `--compare Review1` to compare a saved report. Omit both for a summary. It reads only the direct `.py` and `.pyw` files in the named folders. The report contains no source bodies. Neither helpers nor suites are executed.

The JSON plan has `format` set to `bled.helper-plan/1`. `folders` lists `.` or one-level identifier names. `groups` maps each group name to `[role, scope, related suite, limitation]`. `records` maps each relative filename to `[group name, lowercase SHA-256 of raw bytes]`. Roles are `build`, `launch`, `compare`, `test`, `research` and `report`. Use a suite from `test --list` where applicable.

Scopes are `related` (a suite is required), `reference` (a comparison), `historical` (an earlier procedure) and `pending` (no linked suite). A related suite does not establish equivalence. The limits are 32 folders, 4,096 files, 1 MiB each and 32 MiB overall. Links, aliases, additions, omissions and changed contents are rejected. Both the plan and the files are read again before saving or comparing.


### Compare test records to the distribution tables

From the kit root run `bled-dev run dev distribute --check-tests tests.json` on all 35 suites recorded for the same revision. It reconstructs the public coverage and migration tables. The coverage record must match the export plus exactly eight invalid input refusals and six controls on unsigned claims. `dev distribute --self` checks twelve separate handoff faults. This read-only check does not run the suites, rebuild for another host or sign a delivery.

### Replay published signatures

Run `bled-dev run dev public-vectors --all --out vectors.json` from the kit root. For an independent run on the same data, use `--compare vectors.json` instead of `--out vectors.json`. Each vector can run separately with `--case 1` through `--case 5` in place of `--all`. The first includes the two changed inputs from the public self-test. The regular `test --only tests` checks input integrity and four size refusals. It does not run the five signature checks. No secret inputs, signing, external comparison, store validation or distribution approval are involved.

### Check names before requesting keys

`bled-dev run seal destinations KEY_DIR TRUST_DIR` inspects the names `seal.priv` in the first directory and `seal.pub` in the second. Both directories must already exist. Exit 1 indicates a conflict, 0 means that neither name was found and 2 means that the check failed. For portability ASCII case and trailing dots or spaces on these names count as conflicts. The check does not read file contents, reserve names, create keys or issue an approval. A later writer must still create each file exclusively. `bled-dev privacy NEW_DIR` tests all four combinations using synthetic placeholders and checks the sentinel again after the runs.

## Check local ports before a self-test

Run `bled-dev port-check --self` to reserve an OS-assigned TCP port on `127.0.0.1`, reject another bind, close the owner and bind that port again. It uses neither configured ports nor a listener. The result describes a local check and grants no approval.

`bled-dev port-check` tries to reserve three ports together and closes all sockets before returning. The ports are the base, base plus one and base plus three. `BLED_SELFTEST_PORT_BASE` overrides `BLED_PORTS`. Use a base from 1024 through 65531, or a range of 4 to 100 ports such as `8745-8749`. The default base is 8720. A failed reservation reports the port and exits with 2. Availability can change after the check.

The private driver has no API for connecting, listening or sending data. It does not start the service. The existing `bled-dev ports` command and `bled-dev test --only ports` stay offline. Only the explicit `port-check` command uses sockets. Both forms respect the pressure flag.

## Reusing comparisons over stable byte columns

The compiler can reuse counts over runs of unsigned four-byte elements in a repeated, read-only loop. It normally reserves one element per 128 and rounds the reusable length down to a multiple of eight. When the old prefix no longer fits, the last checked length can increase the reserve to sixteen times the decrease, capped at one sixteenth of the current length rounded down to a multiple of eight. A later pass can reuse this prefix only within the new bounds. At most one more vector scan and a scalar tail complete the comparison. It checks the single caller, column arguments and allowed effects. Each site has its own record for the start index, threshold, aligned length, last checked length and counts. Every invocation validates the slice and charges for the full computation, including the number of positive differences. The remainder is always scanned. The compiler suite checks five valid programs and twelve exclusions. Each site also tests an exact code budget, a budget one byte short and generation with vector instructions disabled.

## Checking BTO1 instruction sequences

The verifier checks every operand, including those after a return, before following reachable instructions. Only explicit branches and returns need special handling during the walk. A branch target keeps a consistent stack height across all incoming edges. Four fixtures check 400 reachable instructions. Eleven invalid operands in dead code and six cases for diagnostic order must fail with the expected reason. The fixtures are verified without running their instructions.

## BTO1 instruction budgets

The evaluator spends one step before fetching each instruction. If the shared budget is already exhausted, the evaluator stops without charging an extra step. The compiler tests cover local stores and a nested call at each possible stopping point, with grouping enabled and disabled. Out of 92 evaluations, 24 finish and 68 report exhaustion. In 28 cases the nested call is entered.

## BTO1 loop evaluation

After repeated backward jumps the ordinary window can handle up to 4,096 verified instructions in one call. It keeps the original instruction offsets and charges every executed instruction to the same fuel limit. Calls outside the verified leaf subset, unsupported values, possible arithmetic errors and other operations return to ordinary dispatch. The integrated Bled word implementation requires the reviewed syntax of `tv_window`. The compiler suite compares both paths including error messages, fuel boundaries, virtual effects, step counts and call depth.

On the fourth backward jump, the evaluator can sometimes finish a pure interval at once. The counter must start nonnegative, advance by one and stop before a stable bound. At least 256 iterations and 4,096 units of fuel must remain. Remainder operations require positive divisors. The evaluator checks both arms, the entire body of any selector, local assignments, partial sums and the final values. It records the original instruction cost including the exit test, and the original call depth. If the interval fails any check, including the remaining budget, ordinary dispatch preserves the original stopping point.
