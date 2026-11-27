# Tutorial: add an operation to a project

You start a new project, add a second operation to it, and take both through every check up to a signed bundle and, on Windows, a running server. Allow about 15 minutes.

Status: early. Every command below was run as written on 2026-11-27 (Windows 11, Python 3.12) from a scratch directory, with `PYTHONPATH` pointing at the directory that holds `bled/` (see `docs/install.md`). The output lines are what they printed (paths shortened with `...`, times left out). The server step (section 9) opened ports 8721 and 8724 and was run once; section 10 was not run on another OS.

Write `python` for your Python 3.12. Work in an empty scratch directory.

## 1. Check the machine

```
python -m bled doctor
```

One line per item: Python, OS, signing library, the two runtimes, the PostgreSQL client, ports 8720 and 8723. `MISSING` means a required item is absent (exit code 1). `WARN` means an optional part is unavailable, for example the machine-code runtime outside Windows x64; everything up to section 8 still works.

## 2. Start a project

```
python -m bled new shop
  wrote a starting project to shop (8 files): follow shop\README.md
```

`shop` holds one operation, `GET /items`: its contract (`op_0000000001.contract.json`), its flow (`op_0000000001.flow.json`), the four whole figures and the world contract (`figures/`, with `world.json`), `dev.db.json` (what each expression returns on the fake database) and a README. No key is made. `new` refuses a directory that is not empty (exit code 2).

The contract says what the operation may do: who may call it (a login gate), which table it reads (`app.items`), the exact SQL statement (the mouth never writes SQL; it calls the expression by number) and what it answers. The flow says in which order it does it. Both are JSON; read them once.

## 3. Write the second operation

The second operation is `GET /items/recent`: the five newest items. It differs from the first in five places: its id, its path, the expression key and statement, and the expression it calls in the flow. Save this as `add_op.py` (standard library only) and run it:

```
import json
import sys
from pathlib import Path

d = Path(sys.argv[1])
old, new = "op_0000000001", "op_0000000002"

c = json.loads((d / (old + ".contract.json")).read_text(encoding="utf-8"))
c["id"], c["title"] = new, "GET /items/recent"
c["trigger"]["path"] = "/items/recent"
c["origin"]["ledger_id"] = "op:GET /items/recent"
e = c["exprs"][0]
e["key"], e["max_rows"] = "recent_items", 5
e["sql"] = ["select n.id::text as id, n.title from app.items n where n.tenant_id = bled.tenant() order by n.id desc limit 5"]
for b in c["branches"]:
    b["must"] = ["recent_items" if x == "list_items" else x for x in b["must"]]
(d / (new + ".contract.json")).write_text(json.dumps(c, indent=1) + "\n", encoding="utf-8")

f = json.loads((d / (old + ".flow.json")).read_text(encoding="utf-8"))
f["contract"] = new
f["main"]["steps"][1]["v"][1] = "recent_items"
(d / (new + ".flow.json")).write_text(json.dumps(f, indent=1) + "\n", encoding="utf-8")

db = json.loads((d / "dev.db.json").read_text(encoding="utf-8"))
db["recent_items"] = {"status": 0, "cols": ["", "[{\"id\":\"2\",\"title\":\"second\"}]"]}
(d / "dev.db.json").write_text(json.dumps(db, indent=1) + "\n", encoding="utf-8")
print("wrote %s.contract.json and %s.flow.json; added recent_items to dev.db.json" % (new, new))
```

```
python add_op.py shop
  wrote op_0000000002.contract.json and op_0000000002.flow.json; added recent_items to dev.db.json
```

(An editor works as well: copy both files, change the five places by hand.)

## 4. Check the contract and the flow

```
python -m bled contract check shop/op_0000000002.contract.json
  contract shop/op_0000000002.contract.json: ok
python -m bled flow check shop/op_0000000002.contract.json shop/op_0000000002.flow.json
  flow shop/op_0000000002.flow.json: ok
```

Now see what a refusal looks like. Make a copy of the flow with a typo in the expression name, and check it:

```
sed 's/"recent_items"/"recent_item"/' shop/op_0000000002.flow.json > bad.flow.json
python -m bled flow check shop/op_0000000002.contract.json bad.flow.json
  NG F20 main[1]: the flow calls expression recent_item, which is not in the contract  [fix: call only expressions listed in the contract, with the right kind]
  NG F34 main[2]: branch ok: this path does not always call expression recent_items, which the branch must call  [fix: list the expression in `must` or `may` of the branch]
  NG F34 main[2]: branch ok: the path calls expression recent_item, which is in neither must nor may of the branch  [fix: list the expression in `must` or `may` of the branch]
  NG F26 /exprs/recent_items: the flow never calls contract expression recent_items  [fix: call the contract's expression in the flow, or remove it from the contract]
  flow bad.flow.json: 4 problem(s)
```

Every line says what is wrong, where (`main[1]` is step 1 of the flow's main; `/exprs/recent_items` is a path into the contract) and a way to fix it. The exit code is 1. Delete `bad.flow.json`.

## 5. Keep the whole figures in step

The org figure lists every operation under its block. Add the new one to `shop/figures/org.json`, in `elements`, next to `GET /items`:

```
{"type": "op", "id": "GET /items/recent", "keys": {"method": "GET", "path": "/items/recent"},
 "fields": {"block": {"src": "declared", "v": "items", "rule": "starter"}}}
```

```
python -m bled figures check --figures shop/figures shop/op_0000000001.contract.json shop/op_0000000002.contract.json
  OK op_0000000001
  OK op_0000000002
```

If the operation is missing from the org figure the check fails: with all the contracts given, `figures check` prints `NG ... R1_op_listed ...` with a `[fix: ...]` text and exits 1, and `chain build` rejects the set. Add the entry as shown above.

The figures directory also holds the world contract, `figures/world.json`: the text side of what the figures say about the whole service (blocks, tables, outside parties, limits). `bled new` writes it. The contracts (the operation contracts and the world contract) and the figures are checked as one pair, so with the operation missing from the org figure you also see a line `NG org:op GET /items/recent D1_pair ...`. Adding an operation that uses the tables the service already has does not change the world contract.

A figures directory without `world.json` stops: `figures check` prints `ERROR the world contract is missing: put world.json next to the four figures ...` and exits 2; `chain build` prints the same line and `whole figures error`, and exits 1. If you copied only the four figures somewhere, make the world contract from them. There is no command for this yet; this line does it:

```
python -c "from bled.figures import pair, whole; figs, err = whole.load_figures('shop/figures'); open('shop/figures/world.json', 'wb').write(pair.world_bytes(pair.world_from_figures(figs)))"
```

What is compared, and what a difference looks like: `reference_figures`, section "The contracts and the figures are one pair".

## 6. Build the mouths and check them against the contract and flow

```
python -m bled emit shop/op_0000000001.contract.json shop/op_0000000001.flow.json --out w
  wrote a 723-byte mouth to w
python -m bled emit shop/op_0000000002.contract.json shop/op_0000000002.flow.json --out w
  wrote a 731-byte mouth to w
python -m bled conform shop/op_0000000002.contract.json shop/op_0000000002.flow.json w/op_0000000002.mouth.blex --names w/lib.names.json --exprno w/op_0000000002.exprno.json
  OK op_0000000002.mouth.blex  paths: mouth 1, contract+flow 1, procedures 1, ...
```

Run `conform` for `op_0000000001` the same way. `conform` compares every path of the binary with every path of the contract and flow; a path on one side only is a failure.

## 7. Admit both into one bundle, seal it, verify the seal

```
cp shop/*.contract.json shop/*.flow.json w/
python -m bled lib build --out lib.blex
  built the shared library: 36843 bytes, 138 procedures -> lib.blex (+ .names.json)
python -m bled chain build w --out store --figures shop/figures --lib lib.blex
  admitted 2, rejected 0, whole figures ok
python -m bled seal keygen --out keys
  wrote seal.priv (secret, keep it out of the repository) and seal.pub to keys
python -m bled seal sign store --key keys/seal.priv
  OK sealed
python -m bled seal verify store --pub keys/seal.pub
  ok (0)
```

`seal sign` re-runs every check from the store's contents and signs only if all pass. On Windows without `cp`, use `copy`.

## 8. Run the new operation once, on any OS

```
echo '{"method":"GET","path":"/items/recent"}' > in.json
echo '{"recent_items":{"status":0,"cols":["","[{\"id\":\"2\",\"title\":\"second\"}]"]}}' > db.json
python -m bled run w/op_0000000002.mouth.blex --input in.json --db db.json
  status: 200
  {"items":[{"id":"2","title":"second"}]}
```

`run` uses the reference runtime and no database; `--db` says what each expression returns. Keys that the mouth's contract does not have are refused, which is why this file lists only `recent_items`.

## 9. Start both operations on your machine (Windows x64)

```
python -m bled dev up shop --out dev --port 8721 --db-port 8724
  up: runtime pid=... on http://127.0.0.1:8721 , fake database pid=... on 127.0.0.1:8724 , 2 operation(s)
```

Send any value as the header `X-Bled-Ticket`. Output of three requests (Python's `urllib`, or `curl -H "X-Bled-Ticket: t" http://127.0.0.1:8721/items`):

```
/items         200 {"items":[{"id":"1","title":"first"},{"id":"2","title":"second"}]}
/items/recent  200 {"items":[{"id":"2","title":"second"}]}
/nowhere       404 {"error":{"code":"E_HTTP","message":"Not Found", ...}}
```

The answers come from `dev.db.json`: there is no database behind this, only a fake that returns what the file says. Stop it:

```
python -m bled dev down --out dev
  down: dev: stopped (parent pid=..., worker pid=...); devdb pid=...
```

`dev up` uses ports 8720 to 8724 only. Its defaults are 8720 and 8723; this page used 8721 and 8724 so that it could run next to the self-test.

## 10. Other systems

`doctor`, `new`, the checks, `emit`, `conform`, `chain`, `seal` and `run` are plain Python. `dev up` and `runtime` need Windows x64; on other systems they say so and exit with code 2.

## What you did not do

No SQL database was involved: the guard that makes the database enforce the contract is `bled guard` (see `docs/guarantee.md`). The signed bundle is checked by the runtime when it starts, not by this tutorial.
