# Command line

[日本語](reference_cli.ja.md) · [Quick start](quickstart.md) · [Install](install.md) · [Exit codes and rules](reference_errors.md)

## Run from outside the tree

Run `python -m bled` from the checkout, or [install the package](install.md) to use `bled`
from any directory. `python -m bled <command> --help` shows command-specific examples.
The default exit codes are 0 for success, 1 for a failed check and 2 for a usage or input
error. A completed `run` returns 0 even for an HTTP refusal. Check the printed status.

## Projects and requests

```sh
python -m bled new ../shop --run
python -m bled run ../shop --calls
python -m bled build ../shop --out ../shop-store
```

- `new` requires a new or empty folder. `build` requires a new destination and writes an unsigned store. [Review and sign it separately](tutorial.md).
- `run PROJECT` reads `request.json` and `dev.db.json` from the project unless overridden. It checks and builds the source, signs in memory, verifies the temporary store and dispatches through its route table.
- `run STORE --pub KEY --input REQUEST --db REPLIES` uses an already approved store. Supply the trusted public key independently of the store. The input and simulated replies are local test data outside the seal. Without `--db`, the reference runtime uses its built-in defaults.
- `run FILE.mouth.blex --input REQUEST` is the low-level single-operation debugging path. It checks the binary format but does not establish whole-project approval. Only this mode accepts `--lib`.
- A request can be a file or inline JSON such as `{"method":"GET","path":"/items"}`. Use a file for shell portability. `--calls` prints expression numbers and argument counts. `--fuel` limits execution steps.

## Demo

`python -m bled demo --example tickets --no-db --clean` runs offline. `--example` accepts
`notes` (default) and `tickets`. Omit `--no-db` to use a temporary local PostgreSQL cluster
when the tools are available. `--pg-bin DIR` or `--pg-port N` requires the database path
to run. `--full` runs the extended database checks for notes. `--work DIR` creates a new
directory. `--clean` removes the directory created by this demo at shutdown.

## Environment variables

<!-- ref:env_var -->
| Variable | Use |
|---|---|
| `BLED_LANG` | `ja` for Japanese help and diagnostics. Some tools print English. |
| `BLED_EXAMPLES` | Trusted directory containing `notes/` and `tickets/`. Overrides the bundled examples. |
| `BLED_HOME` | Location for the incremental build cache key, normally `~/.bled`. `new --run` needs no cache. |
| `BLED_RUN_ROOT` | Runtime root, overridden by `--out`. |
| `BLED_TEMPLATES` | Override templates for `measure init`. |
| `BLED_WORK_FLAG` | Memory pressure flag for measurement tools. |
| `BLED_PSQL` | Path to `psql` for guard operations. The demo selects its own client. |

## Ports

`run` and `demo --no-db` open no ports. `dev up` uses distinct loopback ports 8720
(`--port` or `BLED_PORT`) and 8723 (`--db-port` or `BLED_DB_PORT`). `runtime start`
requires `--port` or `BLED_PORT`. Change the allowed range 8720–8724 with
`BLED_PORTS=8745-8749` (inclusive, 1024 to 65535, at most 100 ports). Also select ports
inside that range. `selftest` uses the first port in the range, the next one and the
fourth. `BLED_SELFTEST_PORT_BASE` overrides its starting port. The PostgreSQL demo
uses separate loopback ports, normally 5479–5499 for the database and 8730–8739 for HTTP.

## All commands

Use the same prefix `python -m bled` for each command. `demo`, `guard`, `wasm`,
`decompile` and `measure` have their own subcommands or options. See `--help` for each.

<!-- ref:cli_cmd -->
| Command | Purpose |
|---|---|
| `selftest` | run every check on the bundled sample and the test vectors |
| `doctor` | check this machine: Python, OS, signing library, runtimes, PostgreSQL client, ports |
| `new` | write an editable project and optionally run its first request locally |
| `build` | check every contract, flow and whole figure and write an unsigned store |
| `contract check` | check the shape and the meaning of one contract file |
| `flow check` | check a flow file against its contract |
| `conform` | compare every path of a mouth binary with its contract and flow |
| `emit` | build a mouth binary from a contract and a flow |
| `run` | run a project, a sealed store with --pub, or a single binary with --input in the reference runtime |
| `dev up` | check, seal, build and start a directory of contracts and flows on this machine (Windows x64 or Linux x86-64) |
| `dev down` | stop what dev up started, by pid file and command line (never by name) |
| `figures emit` | update the four figures using every project contract and figures/world.json |
| `figures check` | check the four figures against all project contracts, or pass --figures DIR and explicit contract paths |
| `chain build` | run the check bundle over a directory of mouths and write the store of admitted ones |
| `seal keygen` | make a key pair for sealing (the secret stays out of the repository) |
| `seal sign` | re-run every check on the store and seal it only if all pass |
| `seal verify` | verify the seal, the manifest and every sealed file with the public key |
| `runtime build` | build an executable that verifies the seal when it starts (Windows x64 or Linux x86-64) |
| `runtime start` | start the runtime built with the same --out |
| `runtime stop` | stop what runtime start made, by pid file and command line |
| `lib build` | build the shared library of mouths and its names table from source |
| `measure` | measurement tools: init, freeze, holdout, mutants, memwatch, selftest |
| `guard` | the database-side guard: install, check, attack, gen-checks |
| `demo` | check, seal and run an example with simulated replies or a disposable PostgreSQL cluster |
| `ingest export` | emit a target-language fragment from a supported Bled observation |
| `ingest read` | read source into a structured layer-one unit |
| `ingest verify` | compare a saved layer-one unit with its source |
| `ingest observe` | run one layer-two observation on JSON input |
| `wasm` | the WebAssembly entry: selftest, translate, verify, to-python, to-javascript |
| `decompile` | turn a flow into readable Python and back: to-python, to-flow, run |
| `scan` | scan a directory for words that must not be published |

### Arguments

<!-- ref:cli_arg -->
| Command | Argument | Required | Default | Description |
|---|---|---|---|---|
| `new` | `dir` | yes | – | – |
| `new` | `--run` | – | False | check, seal and run the first request locally |
| `build` | `dir` | yes | – | – |
| `build` | `--out` | yes | – | new directory for the store |
| `contract check` | `file` | yes | – | – |
| `flow check` | `contract` | yes | – | – |
| `flow check` | `file` | yes | – | – |
| `conform` | `contract` | yes | – | – |
| `conform` | `flow` | yes | – | – |
| `conform` | `mouth` | yes | – | – |
| `conform` | `--names` | yes | – | names table of the shared parts (JSON) |
| `conform` | `--exprno` | yes | – | expression-number table (JSON) |
| `conform` | `--verbose` | – | False | also print the raw paths of a refusal |
| `emit` | `contract` | – | – | – |
| `emit` | `flow` | – | – | – |
| `emit` | `--all` | – | – | emit every &lt;id&gt;.contract.json of DIR that has an &lt;id&gt;.flow.json next to it |
| `emit` | `--out` | – | mouth_out | – |
| `run` | `target` | yes | – | project, store with --pub, or a .mouth.blex file |
| `run` | `--pub` | – | – | trusted public key for a sealed store |
| `run` | `--input` | – | – | request JSON or file (project default: request.json) |
| `run` | `--db` | – | – | fake expression results (JSON file): {expression: {status, cols}} |
| `run` | `--lib` | – | – | shared library binary (default: built from source) |
| `run` | `--calls` | – | False | also print the expressions that were called |
| `run` | `--fuel` | – | 30000000 | – |
| `dev up` | `dir` | yes | – | project with contracts, flows, figures/ and dev.db.json |
| `dev up` | `--out` | yes | – | run root directory |
| `dev up` | `--port` | – | 8720 | runtime port on 127.0.0.1 (default 8720; env BLED_PORT) |
| `dev up` | `--db-port` | – | 8723 | fake database port on 127.0.0.1 (default 8723; env BLED_DB_PORT) |
| `dev up` | `--db` | – | – | fake expression results (JSON, keys = expression keys); default: &lt;dir&gt;/dev.db.json |
| `dev up` | `--workers` | – | 1 | – |
| `dev down` | `--out` | yes | – | – |
| `figures emit` | `project` | yes | – | directory with *.contract.json and figures/world.json |
| `figures check` | `contracts` | yes | – | project directory, or contract files with --figures |
| `figures check` | `--figures` | – | – | directory with org.json, relation.json, correlation.json, dependency.json |
| `chain build` | `dir` | yes | – | – |
| `chain build` | `--out` | – | store | – |
| `chain build` | `--figures` | – | – | directory with the 4 whole figures (without it the result says: no figures) |
| `chain build` | `--lib` | – | – | binary of the shared parts |
| `chain build` | `--since` | – | – | previous bundle (a store directory): re-check only the mouths whose contract, flow, binary or tables changed |
| `chain build` | `--timing` | – | False | print the time of each stage (contract, flow, conform, ..., whole figures) and per mouth |
| `chain build` | `--verbose` | – | False | also print the raw paths of a refusal |
| `seal keygen` | `--out` | yes | – | – |
| `seal sign` | `store` | yes | – | – |
| `seal sign` | `--key` | yes | – | secret seed (a 32-byte file) |
| `seal sign` | `--version` | – | 1 | – |
| `seal sign` | `--floor` | – | 1 | – |
| `seal sign` | `--timing` | – | False | print the time of the re-run checks, the bundle and the signature |
| `seal verify` | `store` | yes | – | – |
| `seal verify` | `--pub` | yes | – | public key (a 32-byte file) |
| `runtime build` | `store` | yes | – | bundle directory (SEAL.bin, BUNDLE.bin, BUNDLE.json, lib.blex) |
| `runtime build` | `--out` | yes | – | run root directory (bin/ and run/ are made in it) |
| `runtime build` | `--pub` | yes | – | public key file (32 bytes) |
| `runtime build` | `--floor` | – | 1 | oldest allowed seal version |
| `runtime build` | `--tag` | – | run | – |
| `runtime build` | `--header-ticket` | – | – | name of the request header that carries the caller's ticket (default x-bled-ticket) |
| `runtime build` | `--header-idem` | – | – | name of the request header that carries the idempotency key (default x-bled-idem; e.g. idempotency-key) |
| `runtime start` | `--out` | yes | – | – |
| `runtime start` | `--port` | – | – | port on 127.0.0.1 (required unless env BLED_PORT is set) |
| `runtime start` | `--workers` | – | 2 | – |
| `runtime start` | `--tag` | – | run | – |
| `runtime stop` | `--out` | yes | – | – |
| `runtime stop` | `--tag` | – | run | – |
| `lib build` | `--out` | yes | – | output file (names go to &lt;file&gt;.names.json) |
| `ingest export` | `unit` | yes | – | – |
| `ingest export` | `--to` | yes | – | – |
| `ingest export` | `-o, --output` | yes | – | – |
| `ingest read` | `language` | yes | – | – |
| `ingest read` | `source` | yes | – | – |
| `ingest read` | `-o, --output` | yes | – | – |
| `ingest verify` | `language` | yes | – | – |
| `ingest verify` | `source` | yes | – | – |
| `ingest verify` | `unit` | yes | – | – |
| `ingest observe` | `language` | yes | – | – |
| `ingest observe` | `source` | yes | – | – |
| `ingest observe` | `input` | yes | – | JSON file containing one observation input |
| `scan` | `dir` | yes | – | – |
| `scan` | `--words` | – | – | word table (JSON with two lists: words and regex) |
