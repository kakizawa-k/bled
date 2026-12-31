# Bled development driver

[日本語](runner.ja.md) · [Build and test](development.md)

Start in the root of a trusted Bled-native kit. `bled-dev` is a separate supervisor written in Bled. The regular compiler and regular applications retain their original OS interfaces without child-process imports.

~~~powershell
.\bin\bledc.exe dev runner win64 --out local-tools
.\local-tools\bled-dev.exe test --only compiler
.\local-tools\bled-dev.exe run selftest
.\local-tools\bled-dev.exe limit 60 1024 dev test --only data
.\local-tools\bled-dev.exe check "rebuild 01"
~~~

~~~sh
./bin/bledc dev runner linux64 --out local-tools
chmod +x local-tools/bled-dev
./local-tools/bled-dev test --only compiler
./local-tools/bled-dev run selftest
./local-tools/bled-dev limit 60 1024 dev test --only data
./local-tools/bled-dev check "rebuild 01"
~~~

## Inherited Linux limits

`bled-dev inherited-limits` starts a worker with at most 512 MiB for 45 seconds and reduces its soft address-space limit to at most 384 MiB. Two more launches request 1,024 and 256 MiB, each with 15 seconds. In each child both soft and hard limits must equal the lower of the inherited and requested limits. The worker and the original driver check their own limits for changes. This test requires Linux.

## Commands

- Pass `bledc` arguments after `run`. `test` is short for `dev test`. Use `limit SECONDS MIB` to choose a lower per-child ceiling. The ranges are 1–360 seconds and 64–5120 MiB.
- `check NEW_NAME` creates a direct child of the current directory. It runs the kit tests, builds the next compiler for the current OS, compares the third generation byte for byte, compares the new compiler's test results, creates both target releases and regenerates them with the original compiler for comparison. Failure stops the workflow and preserves intermediate files.
- The six successful actions produce `verified.json`. This is a local result without signing, third-party approval or independent verification. Use a fresh name for each run.

## Limits

The defaults are 5 GiB and 360 seconds per child, with separate 1 MiB limits on standard output and error. Standard input is empty. Executable lookup ignores PATH. Before starting a child the driver checks for 3 GiB of free physical memory, 6 GiB of commit headroom, no `PRESSURE` in the working directory and no flag at the location given by `BLED_WORK_FLAG`. Missing headroom data blocks execution. Windows uses a Job Object. Linux uses an independent session and a hard address-space limit. These limit different quantities.

The driver launches only `bin/bledc`, the new compiler, the two sample executables built by `probe`, the two regenerated fee examples built by `projects` and the regenerated order example built by `shipping`. Use reviewed kits and code in a working directory that other people cannot modify. Resource limits provide no file-access sandbox. On Linux the newly built local compiler gets owner-only execute permission during the check.

Ordinary child status is propagated. The supervisor uses 124 for timeout, 125 for setup and monitoring failures and 126 for excess output. A Linux signal adds its number to 128. Invalid arguments, setup and pressure checks may also exit with 2. A memory ceiling may appear as an allocation failure inside the child or abnormal termination.

## Check sample executables

Run `bled-dev probe new-folder` in the kit root. The runner builds and compares the `notes` and `tickets` executables and runs them as separate processes. It checks the exits, output and error messages for 36 commands. This includes all 74 public requests, six direct invocations, 13 errors and three cases that run out of fuel. Each step allows up to 240 seconds, 4 GiB and 1 MiB per stream. Tests use public input files. The capture directory may contain full mock requests and traces.

The plan resides in the supervisor. It never reads a command or executable path from a test file. `dev probes TARGET --out DIR` only creates the input fixtures. To check completed logs again without running the children, use `bledc dev probes win64 --verify new-folder` or replace `win64` with `linux64`. This reconstructs both images and compares them byte by byte. The logs document a local test and do not attest to who ran it.

## Test the installed commands

`bled-dev workflow new-folder` exercises the compiler in 53 processes. All 32 positive cases and 21 refusals have an expected status. The checks cover both help languages, diagnosis, the two offline demos, a new project in a directory with spaces and Japanese text, rejected overwrites, source import and export, operation generation, binary comparison and unsigned builds. On the POST sample, the accepted request must write while the 422 response must omit the write. The test changes one byte of a generated operation in a disposable copy and checks that both the comparison and the build reject it. Test inputs and captured output are public data.

Use `bledc dev workflow win64 --verify new-folder` or `bledc dev workflow linux64 --verify new-folder` for a second local reading of a completed test. Captured errors may include local absolute paths. These records are local files and are not placed in release archives.

## Ship the driver with the compiler

From a kit root, `bledc dev build win64 --driver --out ../ready` puts both `bledc.exe` and `bled-dev.exe` in `bin`. Target `linux64` for `bledc` and `bled-dev`. Run `bledc dev release --driver --out ../packages` to create both archives. The developer ZIP profile for `Bled-dev-x64.zip` and `Bled-dev-linux-x64.zip` allows a single supervisor. Validation rebuilds that program and compares every byte. Ordinary applications keep their original imports.

After extraction, run either command in the kit root. If the Linux extractor lost execute permissions, use `chmod +x bin/bledc bin/bled-dev` first.

~~~powershell
.\bin\bled-dev.exe verify dev01
~~~

~~~sh
./bin/bled-dev verify check01
~~~

`verify` adds two stages to the six in `check`. It runs 36 application checks and 53 command checks in child processes. On Linux it also checks inherited limits. Rebuild comparison and both releases include the driver. The full sequence can take longer than 360 seconds. The individual command limits are unchanged. Invoking `dev release --driver` directly runs only the compiler's internal tests. Use `verify` to include process tests.

## Export only the public development data

~~~sh
./bin/bled-dev samples --list
./bin/bled-dev samples ../bled --out sample-data
./bin/bled-dev samples ../bled --compare sample-data
~~~

Use the root of a stable public checkout that includes the original Notes and Tickets sample files. The development ZIP itself carries two compiled-from-source examples and does not need this checkout for building or testing. The export preserves the `examples/` paths. It includes 20 contract, flow and statement-number triples, the ten figure and world files, two sets of mock data, two name lists and four SQL text files. The driver reads only these 78 names. It never executes the SQL or starts a database.

The source must be a local directory. Do not change the tree during the operation. Only regular files with a single hard link are accepted. The combined input is limited to 32 MiB. The driver checks all inputs before writing to a new folder in the current kit. It reads every output back. Comparison rejects missing, extra, linked and changed entries. The list concerns paths and does not authenticate contents. Use a trusted checkout. This command replaces only the data selection step in the former package build.

## Command line forms

`bled-dev forms NEW_DIR` runs all 64 documented forms with the actual `emit` command, each in its own process. The public fragments are treated as data. A local Bled run writes the matching contract and flow files. The driver checks exit codes and records standard output and diagnostics. A second invocation reconstructs the expected inputs, compares the 55 successful operations byte for byte, including their names and expression numbers, and checks that the other nine were refused with diagnostics and created no output. Each child keeps its 240-second, 4-GiB and 1-MiB-per-stream limits. `bled-dev run dev forms win64 --verify DIR` (or `linux64`) can recheck saved records without rerunning the children. Use a fresh directory under the kit and never change inputs while running. These local checks do not sign evidence.

## Replay the test groups in separate processes

From the kit root run `bled-dev replay run-1`. The runner prepares a new
directory and records one `dev test` and all `dev test --only NAME` invocations.
Each child has a 240 second, 4 GiB limit. A comparison checks file names,
canonical output bytes, empty error streams, success codes and each individual
report against the matching part of the aggregate. It then recomputes the
aggregate locally. To repeat that comparison, use
`bled-dev run dev replay win64 --verify run-1` (or `linux64`).
Names and commands come from the compiler. Captured logs are only data.
This checks local reproducibility. It cannot attest to another party's run.

## Collect the Windows and Linux kits

Run `bled-dev verify` on both systems from identical source. Bring both verification directories into the same trusted workspace without changing them. From a matching kit run:

~~~sh
./bin/bled-dev collect ../windows-run ../linux-run delivery01
~~~

This first runs every development suite again and compares the Windows result. Then `dev collect` checks both stored results, four distribution files and both eight-action completion records. It rebuilds both compilers, drivers and ZIPs from the current source and compares them with the second generations and distributions. It checks the saved outputs of 36 example actions and 53 command cases for each system. Each child has the usual 360-second and 5 GiB limits. The fresh output directory holds seven files including the two ZIPs.

Use `bled-dev run dev collect ../windows-run ../linux-run --compare delivery01` to repeat the stored comparisons and rebuild. Only `bled-dev collect` starts with a new run of all suites. This check does not authenticate origins or provide independent verification or signing. Keep all inputs static while it runs.

## Rebuild an edited compiler

Edit `src` in a copy of a trusted kit and start in its root. When adding or removing modules, first inspect `bled-dev run dev catalog --out paths.bled` and update `src/package_paths.bled` after reviewing the changes.

~~~powershell
.\bin\bled-dev.exe rebuild revision01
cd revision01\kit
.\bin\bled-dev.exe verify checks01
~~~

~~~sh
./bin/bled-dev rebuild revision01
cd revision01/kit
./bin/bled-dev verify checks01
~~~

`rebuild` runs six steps for the current platform. It uses the installed compiler to build the edited compiler and runs that version to build the kit including its driver. It repeats the build with the new kit and compares every byte, audits sources and executables, runs the compiler test, then reproduces the first build from the original kit. Each child has at most 360 seconds, 5 GiB and 1 MiB each for output and diagnostics.

`rebuilt.json` records successful reconstruction only. Discard incomplete results and retry with a new name. Start work in `kit`. The intermediate `stage1` contains no driver. This runs the generated compiler. Use only changes you trust and leave files untouched during the run. Run `verify` separately for the full release checks.

## Unpack a developer ZIP with Bled

From an existing trusted kit root, use the 64 hexadecimal digits for the target ZIP from a trusted distribution record in place of `SHA256`.

~~~powershell
.\bin\bled-dev.exe unpack ..\Bled-dev-x64.zip SHA256 next
~~~

~~~sh
./bin/bled-dev unpack ../Bled-dev-linux-x64.zip SHA256 next
~~~

This handles developer kits for the current OS with the file inventory and driver recognized by the installed version. It checks the archive digest, format, members and notices, lints the sources and rebuilds both executables. After comparing all files it writes and rereads a fresh directory. On Linux it also sets execute permissions. It never runs an executable from the archive. The archive limit is 32 MiB.

Use `bled-dev run dev unpack win64 FILE.zip SHA256 --compare DIR` to check an existing installation. Use `linux64` for Linux. The lower-level `--out` option omits the permission step. A hash alone cannot identify a publisher. For a trusted new release with a different driver, use the OS to unpack the new kit and review it before use. Leave files unchanged while the command runs and discard incomplete results.

## Checking objects and executables together

Run `bled-dev links link01` in the kit. It checks `language decimal files digits notes tickets compiler` for both Windows and Linux, in 14 processes each bounded to 360 seconds and 5 GiB. The checker never launches the input files. It also checks the installed compiler under `bin` against a fresh build for the running host.

`summary.json` requires all 14 canonical receipts under `reports`, matching instruction, call and branch totals, consistent unwind records and 108 rejected changes. `bled-dev links link02 --against link01` runs all checks again before comparing the receipts. Results from the other OS can be used. `bled-dev run dev links link02/reports --against link01` only reads saved receipts. The comparison of stored reports does not prove their execution history. Review differences against the earlier kit when you edit sources.

## Run all editable view tests

`bled-dev views check01` produces 26 reports for round trips, 2,400 edits, conversion faults, twelve requests per public operation, columns, input constraints and shared values. Retain `summary.json` and `reports` after completion. Use `bled-dev views check02 --against check01` to run everything again and compare. `bled-dev run dev views check01/reports --compare check01/summary.json` only checks saved reports.

Use `bled-dev growth grow01` for the large shared values alone. Each slice executes up to 3 million BLEX instructions with a total of 30 million per path. The two states must agree after every slice. Each child is limited to 360 seconds and 5 GiB. Expect multiple children for this test. The `pages` folder is dedicated to the pinned fixture. Stored records cannot establish authorship. Normal service execution never reads these files.

## Refusing invalid run inputs

With `bled-dev run decompile run flow.txt --contract op.contract.json` a refusal uses the first diagnostic line prefixed with `error:` and keeps exit code 2. Successful output is unchanged. Invoke `bledc decompile` directly to retain the compiler trace.

`bled-dev view-errors inputs01` prepares one public operation, checks six invalid inputs each for DB responses, requests and contracts, plus one missing view. It compares the successful responses before and after these nineteen refusals. Retain `logs` for stdout, diagnostics and exit codes. Recheck with `bled-dev run dev view-errors win64 --verify inputs01` or select `linux64` on Linux.

## Contract, flow and binary mutations

Run `bled-dev run dev repro mutants --out faults.json` to inject one change at a time into the six public notes operations. Use `--compare faults.json` to rebuild and compare. The `expected` field lists acceptable rejecting stages. The `diagnostics` list records actual refusals, with English and Japanese guidance. The run checks each original operation before testing its variants. No signing or approval occurs.

## Command failure and output

Run `bled-dev cli-faults checks01` for 17 commands covering six emitted operations, the number of failure messages, an unsigned build and both public demos. Recheck with `bled-dev run dev cli-faults win64 --verify checks01` or substitute `linux64` on Linux.

`bled-dev run chain build` returns 1 for a missing figure set, a different library or duplicate contract IDs. Invalid arguments return 2. Direct `bledc chain build` retains its previous exit status of 2 on these failures. `demo --no-db` changes one bit of a copy of the unsigned bundle and requires a mismatch against the sample. No keys, live DB or signing are involved.

## Public failure cases

From the kit root, run `bled-dev cases run01` with a new local directory. The driver saves the exit code and both streams for 38 command invocations, produces eight reports and writes `run01/summary.json`. Each child retains the 360-second and 5 GiB ceilings. Several processes run sequentially.

The suite checks 87 mutations, 14 paired controls, 345 duplicate variants plus three hand-written cases and 320 route variants. Each of two library builds runs 944 simulated requests. The reader compares input and operation hashes, checks 855 previously responding requests for changed statuses or calls, and counts the 89 prior guest stops separately.

Use `bled-dev cases run02 --against run01` for a fresh run and verification against the previous directory. For six syntax diagnostics the reader checks the filename and byte position and excludes the working directory from comparison. Raw transcripts are preserved. Use `bled-dev run dev cases run01 --compare run01/summary.json` to inspect existing results or `bled-dev run dev cases --self` for 14 negative controls.

Fixtures are public and unsigned. The original seven-script run, signing and storage checks, live database tests, and independent verification remain separate. The `regression` and `views` commands can also be used on their own.

## Save and compare tests

From the kit root, `bled-dev test --list` lists groups without running them. These commands run a selected test, run it again and compare every byte of the JSON. They refuse an existing output path.

~~~text
bled-dev test --only compiler --out compiler.json
bled-dev test --only compiler --compare compiler.json
bled-dev coverage --out coverage
bled-dev coverage --compare coverage
bled-dev published --self
bled-dev published --out recorded
bled-dev published --compare recorded
~~~

`coverage --original-tests DIR` reads the old tests as data. `published --docs DIR` checks earlier comparison tables. Neither starts Python or external language runtimes. Use `bled-dev replay NEW_DIR` to repeat each group in its own child process.

## Change one input at a time across the six public operations

From the development kit root run `bin/bled-dev leaves NEW_DIR` (add `.exe` on Windows). Each notes operation runs in a separate bounded child. Contract and flow changes are made in memory. The source files stay untouched. Of 8,228 candidates, two edits leave their values unchanged. The command checks that all 8,226 effective edits change the source fingerprint, retains the original threshold of more than 5,000 changes and checks the baseline against the bytes in BLEX.

`bin/bled-dev run dev leaves win64 --verify DIR` or `linux64` checks the recorded logs against the baseline sources, ranges, counts and expected report digests. It also rejects 36 deliberately inconsistent records. To run the mutations again, use `leaves` with a fresh directory. The regular smoke test covers a small slice.

`bin/bled-dev run dev migration --self` checks markers for 203 files in 17 code directories in the pinned public index. It also detects a missing marker. No legacy interpreter is invoked.

## Locate a public example

From a kit root run `bled-dev examples notes` or `bled-dev examples tickets`. The command looks for directories under `BLED_EXAMPLES`, `bled/data/examples` and `examples`, then for a single `.bled` service in a kit. Pass `--root DIR` to select a project. Only this command consults the setting. The examples used by `test` and `verify` stay fixed. The result gives the path, its source and the presence of `world.sql`. No SQL is executed. Links and network paths are excluded.

## Inspect environment access

`bled-dev run dev environment` parses the sources used to generate both development drivers. It checks which functions read the environment or start a child. Use `--out FILE.json` or `--compare FILE.json` to retain or verify a report. The same check runs under `bled-dev test --only platform`. It neither reads nor reports live values. The compiler's import table allows no environment reader.

The driver checks `BLED_WORK_FLAG` for resource pressure. Only `examples` reads `BLED_EXAMPLES`. Only `ports` reads `BLED_PORTS`, `BLED_PORT` and `BLED_DB_PORT`. The last two names were indirect arguments in the original command line. Windows passes `SystemRoot` and an empty `PATH` to children. Linux passes an empty `PATH` and `LC_ALL=C.UTF-8`. On each target, the check compares eight reviewed function bodies with their recorded fingerprints. Review changes to these functions before updating the fingerprints.

This check covers the development kit. It does not verify the original server's signature or minimum version.

`projects NEW_DIR` also runs two fresh fee applications that match the fixed local examples. See [tool project checks](development.md#exercise-the-tool-project-commands) for the evidence, limits, and host comparison.
