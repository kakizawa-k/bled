# Migrating from the Python CLI

[日本語](commands.ja.md) · [Migration review and figure comparison](migration-review.md) · [Offline commands](compatibility.md)

Scope covers all 31 command rows and 77 argument rows from `docs/reference_cli.md` at Bled `08be9c29`. Counts exclude environment variables and separate subcommand options outside those tables. `-o, --output` is one row. Use `bledc-one`, `bledc-direct` or `bledc` for the indicated commands.

Same form refers to the argument syntax. Output, exit status and acceptance of all inputs may differ. Limited means extra requirements or narrower behavior. Related only means another check is available but the original command is unavailable. These tools do not sign or authorize data.

| Status | Commands | Arguments |
|---|---:|---:|
| Same form | 8 | 33 |
| Limited | 15 | 14 |
| Related only | 6 | 0 |
| Unavailable | 2 | 30 |

## Commands

| Original | Status | Usage and limits | Implementation |
|---|---|---|---|
| `selftest` | Limited | Checks a built-in contract, BLEX, the library and mock HTTP. Excludes the old service startup tests. | [driver.bled](../src/driver.bled) |
| `doctor` | Limited | Checks assets and a mock run. With the standard kit, `--root` also checks the bundled source and image. No PostgreSQL, key or port probe. | [doctor.bled](../src/doctor.bled) |
| `new` | Limited | Creates a new or empty directory. `--run` performs an unsigned mock run. Use `.bled` for a single file. | [new.bled](../src/new.bled) |
| `build` | Limited | Writes 11 unsigned files for comparison. Does not issue `STORE.json` for admission. | [store.bled](../src/store.bled) |
| `contract check` | Same form | Checks structure and semantics. Use `--against` to compare a valid previous contract. | [operations.bled](../src/operations.bled) |
| `flow check` | Same form | Validates a contract and flow together. | [operations.bled](../src/operations.bled) |
| `conform` | Limited | Checks paths and exact re-emission. `--verbose` adds path totals and image details on success. | [operations.bled](../src/operations.bled) |
| `emit` | Limited | Emits a single pair or a complete directory. Rejects missing pairs. The destination must be new and defaults to `mouth_out`. | [operations.bled](../src/operations.bled) |
| `run` | Limited | Mock project runner. Binary comparison requires `--project`. `--lib` checks a shared binary. Fuel ranges from 1 to 30,000,000 and a stop returns 3. No sealed store execution. | [run_checked.bled](../src/run_checked.bled) |
| `dev up` | Related only | `dev trial` and `http replay` check responses offline. No listeners or database connections. | [dev_trial.bled](../src/dev_trial.bled) |
| `dev down` | Unavailable | There is no managed process to stop. | — |
| `figures emit` | Limited | Add `--out NEW_DIR` to preserve the original diagrams. | [figures.bled](../src/figures.bled) |
| `figures check` | Same form | Pass a directory or a contract list with `--figures`. Checks `world.json` and four diagrams. | [figures.bled](../src/figures.bled) |
| `chain build` | Limited | Use `--emitted` for a separate set of outputs. All figures are required. `--since` compares data and rechecks all operations. `--verbose` lists accepted operations, path counts and hashes. | [operations.bled](../src/operations.bled) |
| `seal keygen` | Unavailable | Private key generation is unavailable. | — |
| `seal sign` | Related only | `seal payload` emits unsigned comparison data. No signature is created. | [public_payload.bled](../src/public_payload.bled) |
| `seal verify` | Related only | `seal review` checks an external public key, a record and specified sources. It does not admit a store. | [public_review.bled](../src/public_review.bled) |
| `runtime build` | Related only | `runtime check` compares instruction tables and rebuilt data. It does not produce a server executable. | [runtime_isa.bled](../src/runtime_isa.bled) |
| `runtime start` | Related only | `runtime plan` checks launch settings without starting a process. | [supervisor_plan.bled](../src/supervisor_plan.bled) |
| `runtime stop` | Related only | `runtime events` and `runtime log` let you review exit records without stopping a process. | [supervisor_plan.bled](../src/supervisor_plan.bled) |
| `lib build` | Same form | Creates a new pair, `--out FILE` and `FILE.names.json`. | [library.bled](../src/library.bled) |
| `measure` | Limited | `init`, `freeze`, `mutants` and `selftest` work on Bled data. `split` and `memory` cover partitioning and individual observations. | [measure.bled](../src/measure.bled) |
| `guard` | Limited | `gen-checks`, planning and comparisons operate offline. No live DB provisioning, operation or attack routines. | [guard.bled](../src/guard.bled) |
| `demo` | Limited | Use `--no-db` with `--example notes` or `--example tickets`. | [doctor.bled](../src/doctor.bled) |
| `ingest export` | Same form | Rechecks the parsed unit and its scalar types before writing a supported target to a new file. | [ingest_unit.bled](../src/ingest_unit.bled) |
| `ingest read` | Same form | Choose `-o` or `--output`. Omitting the destination writes to the console. | [fragments.bled](../src/fragments.bled) |
| `ingest verify` | Same form | Reparses the source and compares it with the saved unit. Returns 0 for equality and 1 for a mismatch. | [fragments.bled](../src/fragments.bled) |
| `ingest observe` | Same form | Prints a JSON result for one input within the defined observation subset. | [ingest_unit.bled](../src/ingest_unit.bled) |
| `wasm` | Limited | `translate`, `verify`, `to-python`, `to-javascript` and `selftest` are limited to the implemented features, including integer arithmetic. | [wasm.bled](../src/wasm.bled) |
| `decompile` | Limited | `to-python`, `to-flow` and `run` parse an editable text representation as data. `run` executes checked BLEX. | [decompile.bled](../src/decompile.bled) |
| `scan` | Limited | Searches for default or custom words. Regular expressions are limited to the supported Bled subset. | [scan.bled](../src/scan.bled) |

## Arguments

| Original | Same form | Limited | Unavailable |
|---|---|---|---|
| `new` | `dir` | `--run` | — |
| `build` | `dir` | `--out` | — |
| `contract check` | `file` | — | — |
| `flow check` | `contract` · `file` | — | — |
| `conform` | `contract` · `flow` · `mouth` · `--names` · `--exprno` | `--verbose` | — |
| `emit` | `contract` · `flow` | `--all` · `--out` | — |
| `run` | `--input` · `--db` · `--calls` | `target` · `--lib` · `--fuel` | `--pub` |
| `dev up` | — | — | `dir` · `--out` · `--port` · `--db-port` · `--db` · `--workers` |
| `dev down` | — | — | `--out` |
| `figures emit` | — | `project` | — |
| `figures check` | `contracts` · `--figures` | — | — |
| `chain build` | `dir` · `--lib` | `--out` · `--figures` · `--since` · `--verbose` | `--timing` |
| `seal keygen` | — | — | `--out` |
| `seal sign` | — | — | `store` · `--key` · `--version` · `--floor` · `--timing` |
| `seal verify` | — | — | `store` · `--pub` |
| `runtime build` | — | — | `store` · `--out` · `--pub` · `--floor` · `--tag` · `--header-ticket` · `--header-idem` |
| `runtime start` | — | — | `--out` · `--port` · `--workers` · `--tag` |
| `runtime stop` | — | — | `--out` · `--tag` |
| `lib build` | `--out` | — | — |
| `ingest export` | `unit` · `--to` · `-o, --output` | — | — |
| `ingest read` | `language` · `source` · `-o, --output` | — | — |
| `ingest verify` | `language` · `source` · `unit` | — | — |
| `ingest observe` | `language` · `source` · `input` | — | — |
| `scan` | `dir` | `--words` | — |

`chain build --timing` is unavailable. `--since` always reports zero reused decisions because every operation is checked again. Retain the original verification workflow for signed stores.

## Look up an earlier command

~~~text
bledc help previous
bledc help previous contract check
bledc help previous --json
~~~

Each topic describes the earlier command, its example arguments, exit codes, and the scope of the current implementation. This is reference data. The lookup launches no older commands or services. Two-word paths such as `contract check --help` also open the topic. Unavailable commands have a null `native_help` field. Related commands link to help for the current top-level operation. The lookup does not sign data or start any service.
