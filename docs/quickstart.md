# Quickstart

Status: early. The commands of sections 0 (`demo --no-db`), 1 and 3 to 6 were run as written on the evening of 2026-11-27 (Windows 11, Python 3.12), from a scratch directory outside the tree, with `PYTHONPATH` pointing at the directory that holds `bled/` (see `docs/install.md`); the output lines shown are what they printed. The two commands that open ports (the full `demo` and `selftest`) were **not** run for this edit: their numbers are from the verified log. Nothing was run on a clean machine. Section 7 lists what was not run.

Write `python` for your Python 3.12. `-X utf8 -B` is optional (see `docs/install.md`).

## 0. Five minutes: one command

```
python -m bled demo
```

It builds a throw-away PostgreSQL 16 in a temporary directory and walks the whole path (see the README for what it printed on the verification machine: 43 seconds, 19 requests over HTTP, 0 times a row of another tenant was reached, 180 attacks and 0 got through, 50 got through with the guard net taken out). It needs `initdb`, `pg_ctl` and `psql` (`--pg-bin`). The guard numbers (0 rows of another tenant reached, the attacks) appear only with PostgreSQL; the demo keeps its temporary work directory (`--clean` removes it). `python -m bled demo --no-db` needs no database and ended like this (1 second):

```
bled demo summary (1s):
  sealed bundle: 6 operations admitted, store verified
  tampered bundle refused: yes
  fake-database requests: 18, differing: 0
  result: OK
```


## 1. See the commands

```
python -m bled --help
```

Commands: `selftest`, `doctor`, `new`, `contract check`, `flow check`, `conform`, `emit`, `run`, `dev up|down`, `figures check|emit`, `chain build`, `seal keygen|sign|verify`, `runtime build|start|stop`, `lib build`, `measure`, `guard` (the database side; `python -m bled guard ...` or `python -m bled.guard ...`), `demo`, `scan`. Exit code: 0 (matches), 1 (does not match) or 2 (unreadable or not usable, or `cannot emit`). All of them are listed with their arguments in `docs/reference_cli.md`; messages are in English (`BLED_LANG=ja` for Japanese).

## 2. Run the self-test

```
python -m bled selftest
```

Beyond that: it needs no network or GPU. One line per item (`PASS`, `FAIL` or `NOTRUN`), then a total. After the latest fixes it ended `PASS 15, FAIL 0`; before them `PASS 11, FAIL 0, NOTRUN 0` in about 30 seconds. It covers the sample operations (contract and flow checks, conformance, 88 seeded faults each rejected by the intended stage, 1,199 rewrites of the samples with 0 passing), Ed25519 against RFC 8032 test vector 1, the check bundle and seal, whole figures, the emitter, the shared library, the reference runtime and the machine-code runtime. The machine-code part starts a runtime and a fake database on ports 8720 and 8723 for a moment.

## 3. Check and build one operation of the sample

The sample is `examples/notes`: six operations of a small notes service. Set `N` to it and work in a scratch directory.

```
N=path/to/examples/notes
python -m bled contract check $N/op_0000000a03.contract.json
  contract ...op_0000000a03.contract.json: ok
python -m bled flow check $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json
  flow ...op_0000000a03.flow.json: ok
python -m bled emit $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json --out w
  wrote a 1525-byte mouth to w
python -m bled conform $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json \
    w/op_0000000a03.mouth.blex --names w/lib.names.json --exprno w/op_0000000a03.exprno.json
  OK op_0000000a03.mouth.blex  paths: mouth 3, contract+flow 3, procedures 1, ...
```

`emit` writes the mouth binary (`<id>.mouth.blex`), its expression numbers and the names table. `conform` compares every path of the binary with every path of the contract and flow; a path on one side only is a failure. A conformance pass is the second check; the first is that the binary is exactly the one `emit` makes again from the current contract and flow (the binaries of the six sample operations are 723, 1259, 1525, 2082, 1204 and 1336 bytes, each 32 bytes more than before the fingerprint was added).

## 4. Check the whole figures, build the shared library, admit, seal, verify

Repeat `emit` for the other five operations (`op_0000000a01` to `op_0000000a06`), then:

```
python -m bled figures check --figures $N/figures $N/op_0000000a01.contract.json \
    $N/op_0000000a02.contract.json $N/op_0000000a03.contract.json \
    $N/op_0000000a04.contract.json $N/op_0000000a05.contract.json $N/op_0000000a06.contract.json
  OK op_0000000a01
  OK op_0000000a02
  OK op_0000000a03
  OK op_0000000a04
  OK op_0000000a05
  OK op_0000000a06
cp $N/*.contract.json $N/*.flow.json w/
python -m bled lib build --out lib.blex
  built the shared library: 36843 bytes, 138 procedures -> lib.blex (+ .names.json)
python -m bled chain build w --out store --figures $N/figures --lib lib.blex
  admitted 6, rejected 0, whole figures ok
python -m bled seal keygen --out keys
  wrote seal.priv (secret, keep it out of the repository) and seal.pub to keys
python -m bled seal sign store --key keys/seal.priv
  OK sealed
python -m bled seal verify store --pub keys/seal.pub
  ok (0)
```

- `chain build` runs the check bundle over the mouths in `w` and writes the admitted ones to `store`. A mouth enters only if it is byte for byte the binary that `emit` makes again from its current contract and flow (the emitter puts a 32-byte fingerprint of contract, flow and expression numbers into every binary), and the path-by-path comparison (`conform`) passes too. Without `--figures` it says `whole figures absent`, and such a store cannot be sealed. The figure check runs in both directions: a contract whose operation is not in the org figure fails (`R1_op_listed`), and so does a figure element no contract uses (`reference_figures.md`).
- `chain build --lib` accepts only a shared library that equals, to the byte, the one `lib build` makes from the current package; an old or changed library ends with `NG (lib.blex): lib=ng the shared library (lib.blex) differs from the one built from this package's source ...`.
- `seal sign` re-runs every check from the store's contents and signs only if all pass, and covers every file of the store: a file changed, added or removed after sealing ends with code 36 in `bled.seal.seal.verify_store`. A store built without `--figures` cannot be sealed (`not sealed: ... figure missing`). `seal verify` checks the seal with the public key. `seal keygen` never overwrites an existing key (`seal.priv already exists`, exit 2). `seal.priv` is a secret: keep it out of any repository.
- The figures directory holds the four figures and the world contract `world.json` (the text side of what the figures say about the whole service). The contracts and the figures are checked as one pair: without `world.json`, `figures check` and `chain build` print `ERROR the world contract is missing ...` and `chain build` ends with `whole figures error`. The samples and `bled new` have the file; for figures of your own see `tutorial`, section 5.
- After one mouth changes, `chain build ... --since store --out store2` re-checks only what changed. On the unchanged sample it printed `since store: reused 6, re-checked 0 (the whole-figure check always runs)`. `--timing` prints the time of each stage (about 7 ms per mouth for these six). (Each mouth is also checked for byte equality with the binary the emitter makes again from the current contract and flow, so a check of one mouth takes 1.07 to 1.17 times as long as before†.)

## 5. Scan a directory for words that must not be published

```
python -m bled scan $N
  scanned 27 file(s), 0 hit(s)
```

`--words <file>` takes your own word table (JSON with two lists, `words` and `regex`).

## 6. Measurement tools

`python -m bled measure --help` lists them (`init`, `freeze`, `holdout`, `mutants`, `memwatch`, `selftest`). How to use them: `docs/playbook.md` and `docs/for_agents.md`. Run on 2026-11-27 and ended with exit code 0: `python -m bled.measure selftest` (`SUMMARY PASS=10 FAIL=0 FINDING=5`, 39 s; the 5 findings are faults put into the toy check script itself that its other lines still flag, as the output says), `init`, `holdout`, `freeze` and `freeze --check`, and `memwatch --once`.

## 6b. Read a flow as Python

```
python -m bled.decompile to-python $N/op_0000000a01.flow.json -o a01.py
python -m bled.decompile to-flow a01.py --like $N/op_0000000a01.flow.json -o a01.flow.json
```

`a01.py` holds `def main():` with the three statements `user = flow.ctx()`, `rows = db.rows('list_notes', [user.tenant_id], ['text', 'text'])` and `flow.end(branch='ok', v={'items': rows})`; `a01.flow.json` equals the original flow. See `docs/decompile.md`.

## 7. Not run for this page

- `run` (reference runtime, any system), `dev up|down` and `runtime build|start|stop` (machine-code runtime, Windows x64): these open ports, or were left out so as not to clash with other work. They are described, with their output as the sample's own notes recorded it, in `examples/notes/README.md`.
- `bled guard install|check|attack`: needs PostgreSQL 16 and opens a port of your database; `bled demo` (without `--no-db`) builds a throw-away PostgreSQL. Only `bled demo --no-db` was run for this page (see the first section).
- `pip install`: not run (see `docs/install.md`).

For the chain these commands belong to see `docs/guarantee.md`; for the line-by-line state see `docs/status.md`.
