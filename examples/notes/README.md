# notes: a small sample world

Six operations of a tiny notes service, written from scratch (not derived from any product):

| operation | file stem | what it shows |
|---|---|---|
| `GET /notes` | `op_0000000a01` | login gate, one read expression |
| `POST /notes?title=...` | `op_0000000a02` | input field with range checks, one write, one audit |
| `DELETE /notes/{id}` | `op_0000000a03` | path variable, `role` gate (admin), 404 when no row was deleted, one write, one audit |
| `PATCH /notes/{id}` | `op_0000000a04` | JSON body with two fields, idempotency key (`mode: key`, header), 409 on a reused key, 404 when no row was updated, one audit |
| `POST /outbox/{id}` | `op_0000000a05` | an outside party (mail gateway, via the outbox) and one queued job |
| `POST /notes/purge` | `op_0000000a06` | a loop over the ids in the body (at most 50 writes), and a success branch that writes nothing (`effect: none`) when the list is empty |

The world has two tenants and two users per tenant with different roles (`admin`, `member`): see `world.sql`
(a SQL shape only; nothing in `python -m bled` starts a database). The four whole figures are in `figures/`.
Everything below was run as written (from any directory, with `bled` importable); each step prints the line shown.

Set `N` to this directory and work in a scratch directory:

```
N=path/to/examples/notes
mkdir work && cd work
```

## 1. Check the contract and the flow (per operation)

```
python -m bled contract check $N/op_0000000a03.contract.json
  contract ...op_0000000a03.contract.json: ok
python -m bled flow check $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json
  flow ...op_0000000a03.flow.json: ok
```

## 2. Build the mouth (the binary) and check it against the contract and flow

```
python -m bled emit $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json --out w
  wrote a 1493-byte mouth to w
python -m bled conform $N/op_0000000a03.contract.json $N/op_0000000a03.flow.json \
    w/op_0000000a03.mouth.blex --names w/lib.names.json --exprno w/op_0000000a03.exprno.json
  OK  op_0000000a03.mouth.blex  paths: mouth 3, contract+flow 3, procedures 1, ...
```

Repeat 1 and 2 for the other five operations (mouth sizes: 691, 1227, 2050, 1172 and 1304 bytes for `01`, `02`, `04`, `05`, `06`).
The mouth is built for the real shared library (section 5): its entry reads the request, checks the path (`set_path`), calls the operation and ends with `out_ok`, so the runtime verifier accepts it.
`conform` compares every path of the binary with every path of the contract and flow; a path on only one side is a failure (exit code 1).

## 3. Check the whole figures

```
python -m bled figures check --figures $N/figures $N/op_0000000a01.contract.json \
    $N/op_0000000a02.contract.json $N/op_0000000a03.contract.json
  OK op_0000000a01
  OK op_0000000a02
  OK op_0000000a03
  (and OK for op_0000000a04 and op_0000000a05 when they are listed)
```

The four figures (org, relation, correlation, dependency) give the rules: each contract's block is a leaf of the org figure,
tables are touched only by their owner block (or through an allowed link), outside parties (`d.mail_gateway`) are listed, job chains (`job_00000000b1`) have no loop.

The directory `figures/` also holds the world contract `world.json`: the text side of what the figures say about the whole service (blocks, tables, outside parties, limits). The contracts and the figures are checked as one pair; without `world.json` the check stops with `ERROR the world contract is missing ...`.

## 4. Admit, seal, verify

Emit the mouths of all six operations into `w`, then copy the contracts and flows next to them so that one directory holds a complete set.
Build the shared library from source first (it is the library the mouths are built for; section 5 shows the output):

```
cp $N/*.contract.json $N/*.flow.json w/
python -m bled lib build --out lib.blex
  built the shared library: 31177 bytes, 120 procedures -> lib.blex (+ .names.json)
python -m bled chain build w --out store --figures $N/figures --lib lib.blex
  admitted 6, rejected 0, whole figures ok
python -m bled seal keygen --out keys
python -m bled seal sign store --key keys/seal.priv
  OK sealed
python -m bled seal verify store --pub keys/seal.pub
  ok (0)
```

Without `--figures` the same `chain build` prints `whole figures absent`: a missing figure is reported, never passed silently.
Without `--lib` the store holds a stub that has only the names table of the shared parts (enough for the checks, not for the runtime).
`keys/seal.priv` is a secret; keep it out of any repository.

## 5. Build the shared library from source, and run the runtime (Windows x64)

`python -m bled lib build --out lib.blex` (section 4) writes the library and its names table. The emitter's names table and the built library agree (0 differences);
the library has a procedure `req_header` (reads the idempotency-key header) and the entry procedures `begin`, `rv_init`, `rv_ctx_build`, `route`, `set_path`, `out_ok` that every mouth calls.
The built library, the mouths, the seal and the runtime are all built on your machine; no binary is kept in the repository.

```
python -m bled runtime build store --out rt --pub keys/seal.pub --floor 1 --tag t
  built <out>\bin\bled_rt_t.exe
python -m bled runtime start --out rt --port 8720 --tag t
  started parent pid=... port=8720 tag=t
python -m bled runtime stop --out rt --tag t
  t: stopped (parent pid=..., worker pid=..., worker pid=...)
```

(Ports 8720-8724 only. `runtime build` as shown has no database behind it: `GET /nowhere` answers `404`, and every request that reaches a mouth answers
`500` with `E_INTERNAL`, because the first thing every mouth does is ask the database for the caller's context. Section 7 starts the runtime with a fake database;
section 6 shows the contract's answers without the runtime.)

## 6. Run one mouth in the reference runtime (any OS, no database)

`python -m bled run <mouth> --input <request JSON> [--db <fake expression results JSON>] [--calls]` runs a mouth once in the reference runtime (`bled/refvm`)
on the shared library built from source. The database is not started: what each expression returns comes from the `--db` file.
`--db` maps an expression (its key in the contract, a number, or `ctx` for the caller's context, which defaults to one logged-in admin) to `{"status": 0, "cols": [...]}`:
column 0 is the gate flag (empty = pass), column 1 on are the result (a JSON array text for a read, the number of changed rows for a write).

```
echo '{"method":"POST","path":"/notes?title=hello"}' > in.json
echo '{"insert_note":{"status":0,"cols":["","1"]},"audit_note_create":{"status":0,"cols":["","1"]}}' > db.json
python -m bled run w/op_0000000a02.mouth.blex --input in.json --db db.json --calls
  status: 200
  {"rowcount":1}
  call: 10 []
  call: 10000 ['t1', 'hello', 'u1']
  call: 10001 ['notes', 'create', 'success', 'note', 'hello', '{"rowcount":1}', 'req-00000001', '127.0.0.1']
echo '{"method":"POST","path":"/notes"}' > in2.json
python -m bled run w/op_0000000a02.mouth.blex --input in2.json
  status: 422
  {"error":{"code":"E_VALIDATION","message":"request validation failed", ... "details":{"fields":[{"loc":"query.title","type":"missing"}]}, ...}}
```

The input that is refused (no title) never reaches the write expression (`call: 10000` is absent). Exit code: 0 = the mouth ran (any HTTP status), 2 = the verifier refuses the mouth or the run stopped.
`python -m bled selftest` (i) runs 18 inputs like these over the six operations: the success path (2xx) of each, the refusals (404, 405, 422 x4, 403, 409, 404) and the database-down answers (500).

## 7. Start the sample on your machine: fake database + machine-code runtime (Windows)

`python -m bled dev up <dir> --out <run root>` checks the contracts and flows in `<dir>`, builds the mouths, admits them, seals the store with a fresh key, builds the
runtime (the fake database's port is built in), starts the fake database (`bled.devdb`, 127.0.0.1 only) and the runtime. Ports 8720-8724 only (runtime 8720, fake database 8723 by default).
What each expression returns comes from `<dir>/dev.db.json` (this directory has one): keys are the expression keys of the contracts, values `{"status": 0, "cols": [...]}` as in section 6.
`python -m bled dev down --out <run root>` stops both by their pid files (it checks the command line first; it never stops anything by name).
On other OSes `dev up` prints `INFO` and points to `bled run` (section 6).

```
python -m bled dev up $N --out dev
  up: runtime pid=... on http://127.0.0.1:8720 , fake database pid=... on 127.0.0.1:8723 , 6 operation(s)
python - <<'EOF'
import urllib.request, json
def call(method, path, body=None, headers=None):
    h = {"X-Bled-Ticket": "t"}
    h.update(headers or {})
    data = json.dumps(body).encode() if body is not None else None
    if data:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request("http://127.0.0.1:8720" + path, data=data, method=method, headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=5)
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()
print(call("GET", "/notes"))
print(call("POST", "/notes"))
print(call("PATCH", "/notes/5", {"title": "x", "pinned": True}, {"X-Bled-Idem": "k1"}))
EOF
  (200, '{"items":[{"id":"1","title":"hello"},{"id":"2","title":"second"}]}')
  (422, '{"error":{"code":"E_VALIDATION","message":"request validation failed", ... "details":{"fields":[{"loc":"query.title","type":"missing"}]}, ...}')
  (200, '{"rowcount":1}')
python -m bled dev down --out dev
  down: dev: stopped (parent pid=..., worker pid=...); devdb pid=...
```

By default the runtime reads the caller's ticket from the header `X-Bled-Ticket` and the idempotency key from `X-Bled-Idem`. The names are set when the runtime is built
(they are part of the build's manifest): `python -m bled runtime build ... --header-ticket x-ticket --header-idem idempotency-key` (lowercase letters, digits and `-`, up to 24 bytes;
`dev up` uses the defaults).
`python -m bled selftest` (h) does the same on ports 8720 and 8723, with the header names `x-ticket` and `idempotency-key`, and compares the 18 inputs of section 6 between the machine-code runtime
and the reference runtime: **status, error code and whole body are the same for all 18**. That includes a path no operation has (`404`) and a method the path does not allow (`405`):
the bundle's route table sends such requests to a mouth (the first one for a path nobody serves, the first one of the same path for another method), and the mouth answers with the contract's JSON error, as in the reference runtime.

## 8. How long do all the checks take?

`python -m bled chain build <dir> --out store --figures $N/figures --lib lib.blex --timing` prints the time of each stage (contract, flow, inherit, conform, audit_flow, audit_mouth, gates, allow, route, facts, and the whole-figure check) and per mouth.
`python -m bled seal sign store --key keys/seal.priv --timing` does the same for the sealing (it re-runs every check, then bundles and signs).

```
python -m bled chain build w --out store --figures $N/figures --lib lib.blex --timing
  timing (chain build, 6 mouth(s)) on Windows-11-10.0.26300-SP0, 32 logical CPUs, Python 3.12.10
    contract 0.009 s, inherit 0.009, conform 0.007, whole figures 0.007, flow 0.006, audit_mouth 0.003, audit_flow 0.001, route 0.001, allow 0.001
    all stages 0.044 s = 7.4 ms per mouth
```

Measured on one machine (the line above: Windows 11, 32 logical CPUs, Python 3.12, no other load). The six operations copied under new ids to N mouths
(with a timing script that is not part of this repository; whole figures included, all N admitted and sealed):

| mouths | chain build (checks + writing the store) | seal sign (read store + re-run every check + bundle + sign) | both | `chain build --since`, one mouth changed |
|---|---|---|---|---|
| 6 | 0.05 s | 0.08 s | 0.13 s | 0.02 s |
| 500 | 3.2 s | 3.0 s | 6.2 s | 0.14 s |
| 1,500 | 9.6 s | 9.2 s | 18.8 s | 0.46 s |

The checks cost about 6 ms per mouth and grow in a straight line. The store is written as one file (`store.pack.json`) instead of five small files per mouth: reading five small files per mouth
back took 18 s at 1,500 mouths on this machine (the first read of freshly written files); the single file takes 0.1 s.

**Re-check only what changed**: `python -m bled chain build w --out store2 --lib lib.blex --figures $N/figures --since store` compares each mouth's unit (contract, flow, binary, expression numbers, names of the shared parts)
with the previous bundle `store` and re-runs the checks only for the mouths whose unit changed or that are new; it prints `since store: reused N, re-checked M`.
The whole-figure check runs every time (it takes milliseconds even for 1,500 mouths), so the figure rules between mouths are always applied. If the checker itself (its source, the common tables)
differs from the one that wrote the previous bundle, nothing is reused. `seal sign` always re-runs every check on the whole bundle before it signs, whatever `--since` said (it does not trust the build's report).
With 1,500 mouths and one changed, `--since` takes 0.46 s (the full build 9.6 s). `python -m bled selftest` (j) checks that the result of `--since` is the same as a full re-check for 100 changed mouths
and that a deliberately wrong rule ("the same" although the contract, the flow, the binary, the expression numbers or the names changed) lets a broken mouth through and is found by the test.

## Everything at once

`python -m bled selftest` runs all of the above on the in-package copy of this sample, plus 38 broken variants of the
contracts, flows and mouths (88 in all) and 8 broken figure cases, and checks Ed25519 against the RFC 8032 test vector.
