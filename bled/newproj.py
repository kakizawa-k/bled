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

REQUEST = {"method": "GET", "path": "/items"}

README = """# Bled

Run from the same directory where you ran `python -m bled new`, with Python 3.12 or later.
Replace `shop` with the path to this project.

```
python -m bled run shop
```

The local trial checks the contracts, flows and four whole figures, builds a store,
signs it with a temporary key and verifies it before running the request. No database,
listener or persistent key is needed. Expect `status: 200` and two items.

- `request.json` is the request. Try a different path, then restore `/items`.
- `dev.db.json` supplies simulated expression results. Try changing `first`.
- `{op}.contract.json` defines the operation. `{op}.flow.json` gives its steps.
- `figures/world.json` and the four figures describe the system. After adding an
  operation, run `python -m bled figures emit shop` and review the changes.

To keep an unsigned store for separate approval, run `python -m bled build shop --out store`
with a new output directory. Keep signing keys outside the repository. See
`docs/tutorial.md` in the Bled checkout for a second operation and the signing commands.
"""

README_JA = """# Bled

`python -m bled new` を実行した場所から、Python 3.12 以降で実行します。
`shop` はこのプロジェクトへのパスに置き換えてください。

```
python -m bled run shop
```

契約、手順、全体の図 4 枚を検査して store を組み、試用の鍵で署名します。
署名を確かめてから要求を実行します。DB の起動、ポートの使用、秘密鍵の保存はありません。
`status: 200` と 2 件のデータが返ります。

- `request.json` が要求です。別のパスを試したら `/items` に戻してください。
- `dev.db.json` は式ごとに返す模擬データです。`first` を変えてみてください。
- `{op}.contract.json` が操作の契約、`{op}.flow.json` がその手順です。
- `figures/world.json` と全体の図 4 枚がシステム全体を表します。操作を追加したら
  `python -m bled figures emit shop` を実行して差分を確認してください。

別途承認するための未署名の store は、新しい出力先を指定して
`python -m bled build shop --out store` で作れます。秘密鍵はリポジトリの外に保管してください。
操作を増やす手順と署名の方法は Bled の `docs/tutorial.ja.md` にあります。
"""


def write(dest):
    """Write the starting project into `dest` (made if missing; must be empty). Returns the list of files."""
    d = Path(dest)
    if d.is_symlink() or d.is_junction() or (d.exists() and (not d.is_dir() or any(d.iterdir()))):
        raise ValueError(t("%s is not empty: choose a new or empty directory", "%s は空でない: 新しい dir か空の dir を選ぶ") % d)
    (d / "figures").mkdir(parents=True, exist_ok=False)
    files = {
        "%s.contract.json" % OP: contract(), "%s.flow.json" % OP: flow(), "dev.db.json": DB, "request.json": REQUEST,
    }
    for k, v in figures().items():
        files["figures/%s.json" % k] = v
    from bled.figures import pair                         # the world contract: the text side of what the figures say about the whole system (made from the figures here)
    files["figures/world.json"] = pair.world_from_figures(figures())
    for rel, obj in files.items():
        with (d / rel).open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(obj, stream, indent=1, ensure_ascii=False)
            stream.write("\n")
    with (d / "README.md").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(t(README, README_JA).format(op=OP))
    return sorted(list(files) + ["README.md"])
