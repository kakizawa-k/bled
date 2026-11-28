# Reference: commands and settings

Run `python -m bled <command> --help` for the live text. This page is built from the command definitions by a script. Exit codes: `reference_errors`.

## Run from outside the tree

`python -m bled` finds the package through `PYTHONPATH` (the directory that contains `bled/` and `pyproject.toml`), or through `pip install .`. Set it once per shell:

```
# bash (Git Bash, WSL, macOS, Linux), run from the root of this repository (the directory that contains bled/)
export PYTHONPATH=$PWD
python -X utf8 -B -m bled --help

# PowerShell, same place
$env:PYTHONPATH = (Resolve-Path .).Path
python -X utf8 -B -m bled --help

# cmd.exe, same place
set PYTHONPATH=%CD%
python -X utf8 -B -m bled --help
```

Without it you get `No module named bled`. `-X utf8` keeps non-ASCII output readable on a Windows console; `-B` stops bytecode files from being written into the tree. Both are optional.

## Environment variables

<!-- ref:env_var -->
| variable | default | meaning |
|---|---|---|
| `PYTHONPATH` | - | directory that contains `bled/` |
| `BLED_LANG` | English | `ja` prints Japanese. The contract / flow / conform lines and the command help follow it; a few lines (`not sealed: ...` of `seal sign`, the reason of `cannot emit` for a condition) are Japanese either way |
| `BLED_RUN_ROOT` | `.bled_run` under the working directory | root of the run directory of `runtime` / `dev` (`bin/`, `run/`, pid files, logs) |
| `BLED_TEMPLATES` | set by the tool | templates directory used by `new` |
| `BLED_LIB`, `BLED_TESTRUN`, `BLED_MUT` | - | read by the machine-code runtime (library binary path; test run; mutation names) |
| `BLED_TRUST_DIR` | `trust` | trust directory of the seal |
| `BLED_DBNAME` | `bled` | database name the machine-code runtime connects to |

## Ports

The runtime and the fake database use only ports 8720-8724 (`ALLOWED_PORTS` in `bled/runtime/proc.py`). `dev up` takes `--port` (default 8720) and `--db-port` (default 8723); `runtime start --port` is required. A port outside the range stops with `port N is not in 8720-8724`. There is no option to widen the range: if another program uses these ports, change the range in `bled/runtime/proc.py` (one line, `ALLOWED_PORTS = range(8720, 8725)`) in your checkout. `selftest` item (h) uses 8720 and 8723 and cannot be pointed elsewhere. `bled run` (reference runtime, any OS) opens no port.

## All commands

Positional arguments are required unless the table says otherwise. `required` is taken from the command definition.

<!-- ref:cli_cmd -->
| command | what it does |
|---|---|
| `python -m bled selftest` | run every check on the bundled sample and test vectors |
| `python -m bled doctor` | check this machine: Python, OS, signing library, runtimes, PostgreSQL client, ports |
| `python -m bled new` | write a starting project (one contract, one flow, the four whole figures, a README) into a new directory |
| `python -m bled contract check` | check the shape and meaning of a contract file |
| `python -m bled flow check` | check a flow file against its contract |
| `python -m bled conform` | check a mouth binary against its contract and flow |
| `python -m bled emit` | build a mouth binary from a contract and a flow (minimal emitter). The contract check and the flow check run first; when they fail, their lines are printed, nothing is written and the exit code is 2 |
| `python -m bled run` | run one mouth once in the reference runtime (any OS; no database: expression results come from a fake-return file) |
| `python -m bled dev up` | check, seal, build and start a directory of contracts and flows (ports 8720-8724 only) |
| `python -m bled dev down` | stop what `dev up` started (by pid file and command line, never by name) |
| `python -m bled figures emit` | update the four figures from all project contracts and the world contract |
| `python -m bled figures check` | check the four figures against all top-level operation contracts in a project without modifying files |
| `python -m bled chain build` | check the mouths in <dir> (pair.contract.json etc.) and write the store |
| `python -m bled seal keygen` | make a key pair for sealing (keep the secret out of the repository) |
| `python -m bled seal sign` | re-run every check on the store and seal it only if all pass |
| `python -m bled seal verify` | verify a seal with the public key |
| `python -m bled runtime build` | build an executable that verifies the seal at start (refuses with 31/33/34/35 when the seal or bundle is wrong) |
| `python -m bled runtime start` | start the runtime built with the same --out (port 8720-8724 only) |
| `python -m bled runtime stop` | stop what start made (by the pid file and the command line, never by name) |
| `python -m bled lib build` | build the shared library binary and its names table |
| `python -m bled measure` | measurement tools: init / freeze / holdout / mutants / memwatch / selftest |
| `python -m bled guard` | the database-side guard: install / check / attack / selfmod / gen-checks |
| `python -m bled demo` | a five-minute walk through the whole path with a throw-away PostgreSQL (--no-db: without) |
| `python -m bled wasm` | the WebAssembly entry: selftest / translate / verify / to-python / to-javascript |
| `python -m bled scan` | scan for words that must not be published |

### Arguments

<!-- ref:cli_arg -->
| command | argument | required | default | meaning (from --help) |
|---|---|---|---|---|
| `new` | `dir` | yes | - | - |
| `contract check` | `file` | yes | - | - |
| `flow check` | `contract` | yes | - | - |
| `flow check` | `file` | yes | - | - |
| `conform` | `contract` | yes | - | - |
| `conform` | `flow` | yes | - | - |
| `conform` | `mouth` | yes | - | - |
| `conform` | `--names` | yes | - | names table of the shared parts (JSON) |
| `conform` | `--exprno` | yes | - | expression-number table (JSON) |
| `conform` | `--verbose` | no | - | also print the raw paths of a refusal |
| `emit` | `contract` | no | - | - |
| `emit` | `flow` | no | - | - |
| `emit` | `--all` | no | - | emit every <id>.contract.json of DIR that has an <id>.flow.json next to it |
| `emit` | `--out` | no | mouth_out | - |
| `run` | `mouth` | yes | - | mouth binary (<id>.mouth.blex; <id>.exprno.json next to it names the expressions) |
| `run` | `--input` | yes | - | request as JSON (a file or the JSON itself): method, path, headers, body, ticket |
| `run` | `--db` | no | - | fake expression results (JSON file): {expression: {status, cols}} |
| `run` | `--lib` | no | - | shared library binary (default: built from source) |
| `run` | `--calls` | no | - | also print the expressions that were called |
| `run` | `--fuel` | no | 30000000 | - |
| `dev up` | `dir` | yes | - | directory with <id>.contract.json and <id>.flow.json (optional: figures/, dev.db.json) |
| `dev up` | `--out` | yes | - | run root directory |
| `dev up` | `--port` | no | 8720 | runtime port on 127.0.0.1 (default 8720; env BLED_PORT) |
| `dev up` | `--db-port` | no | 8723 | fake database port on 127.0.0.1 (default 8723; env BLED_DB_PORT) |
| `dev up` | `--db` | no | - | fake expression results (JSON, keys = expression keys); default: <dir>/dev.db.json |
| `dev up` | `--workers` | no | 1 | - |
| `dev down` | `--out` | yes | - | - |
| `figures emit` | `project` | yes | - | directory containing *.contract.json and figures/world.json |
| `figures check` | `PROJECT` / `CONTRACT ...` | yes | - | one project directory, or explicit contract files with `--figures DIR` |
| `figures check` | `--figures` | with explicit files | - | directory containing the four figures and world.json |
| `chain build` | `dir` | yes | - | - |
| `chain build` | `--out` | no | store | - |
| `chain build` | `--figures` | no | - | directory with the 4 whole figures (without it the result says: no figures) |
| `chain build` | `--lib` | no | - | binary of the shared parts |
| `chain build` | `--since` | no | - | previous bundle (a store directory): re-check only the mouths whose contract, flow, binary or tables changed |
| `chain build` | `--timing` | no | - | print the time of each stage (contract, flow, conform, ..., whole figures) and per mouth |
| `chain build` | `--verbose` | no | - | also print the raw paths of a refusal |
| `seal keygen` | `--out` | yes | - | - |
| `seal sign` | `store` | yes | - | - |
| `seal sign` | `--key` | yes | - | secret seed (a 32-byte file) |
| `seal sign` | `--version` | no | 1 | - |
| `seal sign` | `--floor` | no | 1 | - |
| `seal sign` | `--timing` | no | - | print the time of the re-run checks, the bundle and the signature |
| `seal verify` | `store` | yes | - | - |
| `seal verify` | `--pub` | yes | - | public key (a 32-byte file) |
| `runtime build` | `store` | yes | - | bundle directory (SEAL.bin, BUNDLE.bin, BUNDLE.json, lib.blex) |
| `runtime build` | `--out` | yes | - | run root directory (bin/ and run/ are made in it) |
| `runtime build` | `--pub` | yes | - | public key file (32 bytes) |
| `runtime build` | `--floor` | no | 1 | oldest allowed seal version |
| `runtime build` | `--tag` | no | run | - |
| `runtime build` | `--header-ticket` | no | - | name of the request header that carries the caller's ticket (default x-bled-ticket) |
| `runtime build` | `--header-idem` | no | - | name of the request header that carries the idempotency key (default x-bled-idem; e.g. idempotency-key) |
| `runtime start` | `--out` | yes | - | - |
| `runtime start` | `--port` | no | - | port on 127.0.0.1 (required unless env BLED_PORT is set) |
| `runtime start` | `--workers` | no | 2 | - |
| `runtime start` | `--tag` | no | run | - |
| `runtime stop` | `--out` | yes | - | - |
| `runtime stop` | `--tag` | no | run | - |
| `lib build` | `--out` | yes | - | output file (names go to <file>.names.json) |
| `measure` | `rest` | yes | - | command and its arguments, see `bled measure --help` |
| `guard` | `rest` | yes | - | command and its arguments, see `bled guard --help` |
| `demo` | `rest` | yes | - | options, see `bled demo --help` |
| `wasm` | `rest` | yes | - | command and its arguments, see `bled wasm --help` |
| `scan` | `dir` | yes | - | - |
| `scan` | `--words` | no | - | word table (JSON with two lists: words and regex) |

Commands that open ports or run long (`selftest`, `dev up`, `runtime build / start`) are described in `docs/install.md` and `docs/quickstart.md`; they were not run for this page.
