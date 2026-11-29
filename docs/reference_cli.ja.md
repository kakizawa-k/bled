# 参照: 命令と設定

`python -m bled <命令> --help` が本物の説明です。この頁は、命令の定義から脚本で作りました。終了 code は `reference_errors`。

## 木の外から動かす

`python -m bled` は、`PYTHONPATH` (`bled/` と `pyproject.toml` の在る dir) か、`pip install .` で package を見つけます。shell ごとに 1 回設定します:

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

設定しないと `No module named bled` になります。`-X utf8` は Windows の console で日本語を読めるように、`-B` は tree に bytecode を書かない為。どちらも省略できます。

## 環境変数

<!-- ref:env_var -->
| 変数 | 既定 | 意味 |
|---|---|---|
| `PYTHONPATH` | - | `bled/` を含む dir |
| `BLED_LANG` | English | `ja` で日本語。契約・流れ・conform の行と命令の説明が従う。一部の行 (`seal sign` の `not sealed: ...`・条件の `cannot emit` の理由) は、どちらでも日本語 |
| `BLED_RUN_ROOT` | `.bled_run` under the working directory | `runtime` / `dev` の置き場の root (`bin/`・`run/`・pid の file・log) |
| `BLED_TEMPLATES` | set by the tool | `new` が使う雛形の dir (道具が設定する) |
| `BLED_LIB`, `BLED_TESTRUN`, `BLED_MUT` | - | 機械語の実行系が読む (lib の binary の path・試験の流し・変異の名前) |
| `BLED_TRUST_DIR` | `trust` | 判の信頼の dir |
| `BLED_DBNAME` | `bled` | 機械語の実行系がつなぐ DB の名前 |

## port

実行系と偽の DB が使うのは 8720-8724 だけです (`bled/runtime/proc.py` の `ALLOWED_PORTS`)。`dev up` は `--port` (既定 8720) と `--db-port` (既定 8723)、`runtime start --port` は必須です。範囲の外は `port N is not in 8720-8724` で止まります。範囲を広げる option は無く、ほかの program が使っているなら、checkout の `bled/runtime/proc.py` の 1 行 (`ALLOWED_PORTS = range(8720, 8725)`) を直します。`selftest` の (h) は 8720 と 8723 を使い、変えられません。`bled run` (参照の実行系・どの OS でも) は port を開けません。

## 全部の命令

位置の引数は、表に別の事が無ければ必須です。`必須` は命令の定義から取りました。

<!-- ref:cli_cmd -->
| 命令 | 何をするか |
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
| `python -m bled figures emit` | 全操作の契約と世界の契約から図を作成・更新する |
| `python -m bled figures check` | プロジェクト直下の全契約と4つの図を読み取り専用で検査する |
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

### 引数

<!-- ref:cli_arg -->
| 命令 | 引数 | 必須 | 既定 | 意味 (--help から) |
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
| `figures emit` | `project` | yes | - | 操作の契約と figures/world.json のあるディレクトリ |
| `figures check` | `PROJECT` / `CONTRACT ...` | yes | - | プロジェクトのディレクトリ1つ、または `--figures DIR` と契約ファイルの一覧 |
| `figures check` | `--figures` | 契約ファイルを明示するとき | - | 4つの図と world.json のディレクトリ |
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

port を開ける・長い命令 (`selftest`・`dev up`・`runtime build / start`) は `docs/install.md` と `docs/quickstart.md` にあり、この頁の為には流していません。
