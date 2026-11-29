# -*- coding: utf-8 -*-
"""newproj.py -- `python -m bled new <dir>`: write a small starting project (one contract, one flow,
the four whole figures, a fake-database file and a README). No key is made: `seal keygen` makes it."""
from __future__ import annotations

import json
from pathlib import Path

from bled.i18n import t

OP = "op_0000000001"


def _el(typ, id_, keys, fields):
    return {"type": typ, "id": id_, "keys": keys, "fields": {k: dict(v) for k, v in fields.items()}}


def _decl(v):
    return {"src": "declared", "v": v, "rule": "starter"}


def contract():
    return {
        "form": "bled-contract/2", "id": OP, "rev": 1, "kind": "read", "title": "GET /items", "block": "items",
        "expr_base": 10000,
        "trigger": {"type": "http", "method": "GET", "path": "/items"},
        "origin": {"relation": "copy", "ledger_id": "op:GET /items", "ledger_digest": "0000000000000000", "handler": None,
                   "file": None, "line": None, "lines": None, "run_records": []},
        "input": {"dialect": "strict", "body": {"media": "none", "required": False, "extra": "ignore", "max_bytes": 0}, "fields": []},
        "gates": [{"key": "g1", "kind": "login", "from": ["session"], "change": "same"}],
        "texts": {}, "audits": {},
        "exprs": [{
            "key": "list_items", "slot": 1, "tx": 1, "rw": "r", "scope": "tenant", "guards": ["row"], "enforces": [],
            "reads": ["app.items"], "writes": [],
            "args": [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}],
            "cols": ["id", "title"], "col_types": ["text", "text"],
            "after": [{"expr": "c.ctx", "rows": True}], "after_any": [], "max_calls": 1, "max_rows": 100,
            "audit_need": [], "audit_emit": [],
            "sql": ["select n.id::text as id, n.title from app.items n where n.tenant_id = bled.tenant() order by n.id"],
        }],
        "branches": [
            {"key": "gate_g1", "by": "gate", "gate": "g1", "audit": "c.unauth", "must": ["c.ctx"], "may": ["c.audit_auth"], "built": True},
            {"key": "ok", "by": "ok", "status": 200, "code": None, "text": None, "audit": None, "out": "ok",
             "must": ["c.ctx", "list_items"], "may": [], "built": True},
        ],
        "outputs": {"ok": {"media": "json", "open": False, "fields": [{"name": "items", "type": "list", "nullable": False}]}},
        "egress": [], "enqueues": [], "idempotency": {"mode": "na"},
        "limits": {"time_ms": 4000, "mem_kb": 256, "req_bytes": 8192, "resp_bytes": 262144, "db_calls": 16},
        "parts": [],
        "filled": {"input": "machine", "gates": "machine", "exprs": "machine", "branches": "machine", "outputs": "machine",
                   "effects": "machine", "limits": "default"},
        "unknown": [], "accept": [],
    }


def flow():
    return {
        "form": "bled-figure/1", "contract": OP, "contract_rev": 1, "frame": "http_tx1",
        "main": {"steps": [
            {"op": "set", "to": "user", "v": ["ctx"]},
            {"op": "set", "to": "rows", "v": ["rows", "list_items", [["ga", ["l", "user"], "tenant_id"]], ["text", "text"]]},
            {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]},
        ]},
        "procs": [], "filled": "machine", "unknown": [], "differs": [],
    }


def figures():
    def whole(name, els):
        return {"form": "bled-whole/2", "figure": name, "elements": els}
    org = whole("org", [
        _el("block", "app", {"name": "app"}, {"owner": _decl("your team"), "parent": {"src": "empty", "v": None, "why": "nodata"},
                                              "purpose": _decl({"note": "the whole service"})}),
        _el("block", "items", {"name": "items"}, {"owner": _decl("your team"), "parent": _decl("app"),
                                                  "purpose": _decl({"note": "items of a tenant"})}),
        _el("op", "GET /items", {"method": "GET", "path": "/items"}, {"block": _decl("items")}),
    ])
    relation = whole("relation", [_el("table", "items", {"name": "items"}, {"owner_block": _decl("items")})])
    correlation = whole("correlation", [_el("table", "items", {"name": "items"}, {"pii": _decl(False)})])
    dependency = whole("dependency", [_el("limits", "limits", {"name": "limits"},
                                          {"max_chain_len": _decl(3), "no_cycle": _decl(True)})])
    return dict(org=org, relation=relation, correlation=correlation, dependency=dependency)


DB = {"list_items": {"status": 0, "cols": ["", "[{\"id\":\"1\",\"title\":\"first\"},{\"id\":\"2\",\"title\":\"second\"}]"]}}

README = """# {name}

A starting project made by `python -m bled new`. It holds one operation, `GET /items`:

| file | what it is |
|---|---|
| `{op}.contract.json` | the contract: what the operation may read and write, who may call it, what it answers |
| `{op}.flow.json` | the flow: the steps the operation takes |
| `figures/` | the four whole figures (org, relation, correlation, dependency) |
| `dev.db.json` | what each expression returns on the fake database (`bled dev up`, `bled run --db`) |

No key is made here. `seal keygen` makes one in step 6; keep `seal.priv` out of any repository.

Work in a scratch directory next to this one. Write `P` for this directory, and `python` for Python 3.12 with `bled` importable.

```
P=path/to/this/directory
python -m bled contract check $P/{op}.contract.json
python -m bled flow check $P/{op}.contract.json $P/{op}.flow.json
python -m bled emit $P/{op}.contract.json $P/{op}.flow.json --out w
python -m bled conform $P/{op}.contract.json $P/{op}.flow.json w/{op}.mouth.blex --names w/lib.names.json --exprno w/{op}.exprno.json
cp $P/{op}.contract.json $P/{op}.flow.json w/
python -m bled lib build --out lib.blex
python -m bled chain build w --out store --figures $P/figures --lib lib.blex
python -m bled seal keygen --out keys
python -m bled seal sign store --key keys/seal.priv
python -m bled seal verify store --pub keys/seal.pub
```

Each step prints `ok`, `OK`, `admitted 1, rejected 0, whole figures ok`, `OK sealed` and `ok (0)`. To run the operation once without a database:

```
echo '{{"method":"GET","path":"/items"}}' > in.json
python -m bled run w/{op}.mouth.blex --input in.json --db $P/dev.db.json
```

After adding an operation, run `python -m bled figures emit .` from the project directory to update its figures.
See `docs/tutorial.md` of the Bled package for the second operation from contract to request.
"""


def write(dest):
    """Write the starting project into `dest` (made if missing; must be empty). Returns the list of files."""
    d = Path(dest)
    if d.exists() and any(d.iterdir()):
        raise ValueError(t("%s is not empty: choose a new or empty directory", "%s は空でない: 新しい dir か空の dir を選ぶ") % d)
    (d / "figures").mkdir(parents=True, exist_ok=True)
    files = {
        "%s.contract.json" % OP: contract(), "%s.flow.json" % OP: flow(), "dev.db.json": DB,
    }
    for k, v in figures().items():
        files["figures/%s.json" % k] = v
    from bled.figures import pair                         # the world contract: the text side of what the figures say about the whole system (made from the figures here)
    files["figures/world.json"] = pair.world_from_figures(figures())
    for rel, obj in files.items():
        (d / rel).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "README.md").write_text(README.format(name=d.resolve().name, op=OP), encoding="utf-8")
    return sorted(list(files) + ["README.md"])
