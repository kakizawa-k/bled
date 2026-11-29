# -*- coding: utf-8 -*-
"""sample.py -- 見本の世界 (tenant 2 つ・利用者・メモの表 1 つ) の契約と流れ。製品から起こした物ではなく、contract/schema.json と
flow/figure.schema.json を読んで自分で書いた物。selftest と examples/notes/ が、これを使う。"""
from __future__ import annotations

def base(op_id, kind, title, method, path):
    return {
        "form": "bled-contract/2", "id": op_id, "rev": 1, "kind": kind, "title": title, "block": "notes", "expr_base": 10000,
        "trigger": {"type": "http", "method": method, "path": path},
        "origin": {"relation": "copy", "ledger_id": "op:%s %s" % (method, path), "ledger_digest": "0" * 16, "handler": None, "file": None, "line": None, "lines": None, "run_records": []},
        "input": {"dialect": "strict", "body": {"media": "none", "required": False, "extra": "ignore", "max_bytes": 0}, "fields": []},
        "gates": [{"key": "g1", "kind": "login", "from": ["session"], "change": "same"}],
        "texts": {}, "audits": {}, "exprs": [],
        "branches": [{"key": "gate_g1", "by": "gate", "gate": "g1", "audit": "c.unauth", "must": ["c.ctx"], "may": ["c.audit_auth"], "built": True}],
        "outputs": {}, "egress": [], "enqueues": [], "idempotency": {"mode": "na"},
        "limits": {"time_ms": 4000, "mem_kb": 256, "req_bytes": 8192, "resp_bytes": 262144, "db_calls": 16},
        "parts": [], "filled": {"input": "machine", "gates": "machine", "exprs": "machine", "branches": "machine", "outputs": "machine", "effects": "machine", "limits": "default"},
        "unknown": [], "accept": [],
    }


def expr(key, slot, rw, reads, writes, args, cols, col_types, sql, **kw):
    e = {"key": key, "slot": slot, "tx": 1, "rw": rw, "scope": "tenant", "guards": ["row"], "enforces": [], "reads": reads, "writes": writes, "args": args,
         "cols": cols, "col_types": col_types, "after": [{"expr": "c.ctx", "rows": True}], "after_any": [], "max_calls": 1, "max_rows": 100, "audit_need": [], "audit_emit": [], "sql": sql}
    e.update(kw)
    return e


def ok_branch(status=200, out="ok", must=None, may=None):
    return {"key": "ok", "by": "ok", "status": status, "code": None, "text": None, "audit": None, "out": out, "must": must or ["c.ctx"], "may": may or [], "built": True}


def audit_args():
    consts = {"category": None, "action": None}
    out = []
    for n in ("category", "action", "status", "target_type", "target_id", "metadata", "request_id", "ip"):
        out.append({"name": n, "use": "value", "src": {"mouth": True}})
    return out


def contracts(with_loop=None):
    """見本の契約 6 つ。6 つ目 (まとめて消す) は、0 件の時の「書かない成功」の枝 (effect: none) を持つ。"""
    # 1. 一覧を読む
    c1 = base("op_0000000a01", "read", "GET /notes", "GET", "/notes")
    c1["exprs"] = [expr("list_notes", 1, "r", ["app.notes"], [], [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}], ["id", "title"], ["text", "text"],
                        ["select n.id::text as id, n.title from app.notes n where n.tenant_id = bled.tenant() order by n.id"])]
    c1["branches"].append(ok_branch(must=["c.ctx", "list_notes"]))
    c1["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "items", "type": "list", "nullable": False}]}}
    # 2. 1 件書く (入力の欄・監査つき)
    c2 = base("op_0000000a02", "write", "POST /notes", "POST", "/notes")
    c2["audits"] = {"note_created": {"category": "notes", "action": "create", "origin": "added"}}
    c2["input"]["fields"] = [{"in": "query", "name": "title", "type": "str", "required": True, "nullable": False, "min_len": 1, "max_len": 100}]
    c2["exprs"] = [
        expr("insert_note", 1, "w", [], ["app.notes"],
             [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "title", "use": "value", "src": {"input": "query.title"}}, {"name": "author", "use": "value", "src": {"ticket": "user"}}],
             ["n"], ["int"], ["insert into app.notes (tenant_id, title, author_id) values (bled.tenant(), $1->>1, bled.ticket_user())"],
             audit_need=["note_created"]),
        expr("audit_note_create", 2, "a", [], ["app.audit_log"], audit_args(), ["n"], ["int"],
             ["insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) values (bled.tenant(), bled.ticket_user(), 'notes', 'create', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now())"],
             audit_emit=["note_created"], after=[{"expr": "insert_note", "rows": False}]),
    ]
    c2["branches"] += [
        {"key": "input_query", "by": "input", "in": ["query"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx"], "may": [], "built": True},
        dict(ok_branch(must=["c.ctx", "insert_note", "audit_note_create"]), audit="note_created")]
    c2["idempotency"] = {"mode": "none"}
    c2["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "rowcount", "type": "int", "nullable": False}]}}
    # 3. 1 件消す (経路の {id}・role の門・監査つき)
    c3 = base("op_0000000a03", "write", "DELETE /notes/{id}", "DELETE", "/notes/{id}")
    c3["gates"].append({"key": "g2", "kind": "role", "roles": ["admin"], "from": ["session"], "change": "same"})
    c3["texts"] = {"t_not_found": {"s": "note not found", "n": 0}}
    c3["audits"] = {"note_deleted": {"category": "notes", "action": "delete", "origin": "added"}}
    c3["input"]["fields"] = [{"in": "path", "name": "id", "type": "str", "required": True, "nullable": False}]
    c3["exprs"] = [
        expr("authz_facts", 1, "r", [], [], [], ["g2"], ["text"], ["select bled.has_role(array['admin'])::text as g2"], scope="none", guards=[]),
        expr("delete_note", 2, "w", [], ["app.notes"],
             [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "id", "use": "key", "src": {"input": "path.id"}}],
             ["n"], ["int"], ["delete from app.notes where tenant_id = bled.tenant() and id::text = $1->>1 and bled.gate_ok('g2')"],
             enforces=["g2"], audit_need=["note_deleted"], after=[{"expr": "authz_facts", "rows": True}]),
        expr("audit_note_delete", 3, "a", [], ["app.audit_log"], audit_args(), ["n"], ["int"],
             ["insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) values (bled.tenant(), bled.ticket_user(), 'notes', 'delete', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now())"],
             audit_emit=["note_deleted"], after=[{"expr": "delete_note", "rows": False}]),
    ]
    c3["branches"] += [
        {"key": "gate_g2", "by": "gate", "gate": "g2", "audit": "c.permission_denied", "must": ["c.ctx", "authz_facts", "c.audit_perm"], "may": [], "built": True},
        {"key": "not_found", "by": "state", "status": 404, "code": "E_NOT_FOUND", "text": "t_not_found", "audit": None, "must": ["c.ctx", "authz_facts", "delete_note"], "may": [], "built": True},
        {"key": "input_path", "by": "input", "in": ["path"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx", "authz_facts"], "may": [], "built": True},
        dict(ok_branch(must=["c.ctx", "authz_facts", "delete_note", "audit_note_delete"]), audit="note_deleted")]
    c3["idempotency"] = {"mode": "natural", "repeat_branch": "ok"}
    c3["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "rowcount", "type": "int", "nullable": False}]}}
    # 4. 1 件直す (本文の欄 2 つ・冪等の鍵 (header)・行が無ければ 404・監査つき)
    c4 = base("op_0000000a04", "write", "PATCH /notes/{id}", "PATCH", "/notes/{id}")
    c4["texts"] = {"t_not_found": {"s": "note not found", "n": 0}, "t_conflict": {"s": "idempotency key reused with a different request", "n": 0}}
    c4["audits"] = {"note_updated": {"category": "notes", "action": "update", "origin": "added"}}
    c4["input"]["body"] = {"media": "json", "required": True, "extra": "ignore", "max_bytes": 4096}
    c4["input"]["fields"] = [
        {"in": "path", "name": "id", "type": "str", "required": True, "nullable": False},
        {"in": "header", "name": "idempotency-key", "type": "str", "required": True, "nullable": False},
        {"in": "body", "name": "title", "type": "str", "required": True, "nullable": False},
        {"in": "body", "name": "pinned", "type": "bool", "required": True, "nullable": False},
    ]
    c4["exprs"] = [
        expr("claim_key", 3, "w", [], ["app.idempotency_keys"],
             [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "key", "use": "key", "src": {"input": "header.idempotency-key"}}],
             ["n"], ["int"], ["insert into app.idempotency_keys (tenant_id, key) select bled.tenant(), $1->>1 where not exists (select 1 from app.idempotency_keys k where k.tenant_id = bled.tenant() and k.key = $1->>1)"]),
        expr("update_note", 1, "w", [], ["app.notes"],
             [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "id", "use": "key", "src": {"input": "path.id"}},
              {"name": "title", "use": "value", "src": {"input": "body.title"}}, {"name": "pinned", "use": "value", "src": {"input": "body.pinned"}}],
             ["n"], ["int"], ["update app.notes set title = $1->>2, pinned = ($1->>3)::boolean where tenant_id = bled.tenant() and id::text = $1->>1"],
             audit_need=["note_updated"]),
        expr("audit_note_update", 2, "a", [], ["app.audit_log"], audit_args(), ["n"], ["int"],
             ["insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) values (bled.tenant(), bled.ticket_user(), 'notes', 'update', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now())"],
             audit_emit=["note_updated"], after=[{"expr": "update_note", "rows": False}]),
    ]
    c4["branches"] += [
        {"key": "not_found", "by": "state", "status": 404, "code": "E_NOT_FOUND", "text": "t_not_found", "audit": None, "must": ["c.ctx", "claim_key", "update_note"], "may": [], "built": True},
        {"key": "conflict", "by": "state", "status": 409, "code": "E_CONFLICT", "text": "t_conflict", "audit": None, "must": ["c.ctx", "claim_key"], "may": [], "built": True},
        {"key": "input_path", "by": "input", "in": ["path"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx"], "may": [], "built": True},
        {"key": "input_header", "by": "input", "in": ["header"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx"], "may": [], "built": True},
        {"key": "input_body", "by": "input", "in": ["body"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx"], "may": [], "built": True},
        dict(ok_branch(must=["c.ctx", "claim_key", "update_note", "audit_note_update"]), audit="note_updated")]
    c4["idempotency"] = {"mode": "key", "key": "header.idempotency-key", "ttl_s": 86400, "repeat_branch": "ok", "conflict_branch": "conflict"}
    c4["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "rowcount", "type": "int", "nullable": False}]}}
    # 5. 外の相手へ送る (出箱に積む・仕事を 1 つ積む)
    c5 = base("op_0000000a05", "write", "POST /outbox/{id}", "POST", "/outbox/{id}")
    c5["input"]["fields"] = [{"in": "path", "name": "id", "type": "str", "required": True, "nullable": False}]
    key_args = [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "id", "use": "key", "src": {"input": "path.id"}}]
    c5["exprs"] = [
        expr("queue_mail", 1, "w", [], ["app.outbox"], key_args, ["n"], ["int"],
             ["insert into app.outbox (tenant_id, dest, payload) values (bled.tenant(), 'd.mail_gateway', jsonb_build_object('note_id', $1->>1))"]),
        expr("enqueue_send", 2, "w", [], ["app.jobs"], key_args, ["n"], ["int"],
             ["insert into app.jobs (tenant_id, job, arg) values (bled.tenant(), 'job_00000000b1', $1->>1)"]),
    ]
    c5["egress"] = [{"key": "mail", "dest": "d.mail_gateway", "data": ["title"], "class": "mail", "via": "outbox", "expr": "queue_mail", "after_tx": None, "send": "json", "recv": "none",
                     "timeout_ms": 5000, "max_req_bytes": 4096, "max_resp_bytes": 0}]
    c5["enqueues"] = [{"job": "job_00000000b1", "expr": "enqueue_send", "max": 1}]
    c5["branches"] += [
        {"key": "input_path", "by": "input", "in": ["path"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx"], "may": [], "built": True},
        ok_branch(must=["c.ctx", "queue_mail", "enqueue_send"])]
    c5["idempotency"] = {"mode": "none"}
    c5["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "queued", "type": "bool", "nullable": False}]}}
    # 6. まとめて消す (本文の id の並びを、上限つきで回す)
    c6 = base("op_0000000a06", "write", "POST /notes/purge", "POST", "/notes/purge")
    c6["gates"].append({"key": "g2", "kind": "role", "roles": ["admin"], "from": ["session"], "change": "same"})
    c6["audits"] = {"notes_purged": {"category": "notes", "action": "purge", "origin": "added"}}
    c6["input"]["body"] = {"media": "json", "required": True, "extra": "ignore", "max_bytes": 4096}
    c6["input"]["fields"] = [{"in": "body", "name": "ids", "type": "list", "items": "str", "required": True, "nullable": False}]
    c6["exprs"] = [
        expr("authz_facts", 1, "r", [], [], [], ["g2"], ["text"], ["select bled.has_role(array['admin'])::text as g2"], scope="none", guards=[]),
        expr("delete_one", 2, "w", [], ["app.notes"],
             [{"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}, {"name": "id", "use": "value", "src": {"mouth": True}}],
             ["n"], ["int"], ["delete from app.notes where tenant_id = bled.tenant() and id::text = $1->>1 and bled.gate_ok('g2')"],
             enforces=["g2"], audit_need=["notes_purged"], after=[{"expr": "authz_facts", "rows": True}], max_calls=50),
        expr("audit_notes_purge", 3, "a", [], ["app.audit_log"], audit_args(), ["n"], ["int"],
             ["insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) values (bled.tenant(), bled.ticket_user(), 'notes', 'purge', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now())"],
             audit_emit=["notes_purged"], after=[{"expr": "authz_facts", "rows": False}]),
    ]
    c6["branches"] += [
        {"key": "gate_g2", "by": "gate", "gate": "g2", "audit": "c.permission_denied", "must": ["c.ctx", "authz_facts", "c.audit_perm"], "may": [], "built": True},
        {"key": "input_body", "by": "input", "in": ["body"], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation", "audit": None, "must": ["c.ctx", "authz_facts"], "may": [], "built": True},
        dict(ok_branch(must=["c.ctx", "authz_facts"]), key="ok_none", effect="none"),
        dict(ok_branch(must=["c.ctx", "authz_facts", "audit_notes_purge"], may=["delete_one"]), audit="notes_purged")]
    c6["idempotency"] = {"mode": "natural", "repeat_branch": "ok"}
    c6["outputs"] = {"ok": {"media": "json", "open": False, "fields": [{"name": "purged", "type": "bool", "nullable": False}]}}
    for c in (c1, c2, c3, c4, c5, c6):          # 書く式は、呼んでよい役を必ず書く: 役の門が在る操作は門の役・無い操作は、この見本の世界の役の全部 (admin・member)
        allowed = next((g["roles"] for g in c["gates"] if g["kind"] == "role"), ["admin", "member"])
        for e in c["exprs"]:
            if e["rw"] == "w":
                e["roles"] = list(allowed)
    return [c1, c2, c3, c4, c5, c6]


def figures(with_loop=None):
    f1 = {"form": "bled-figure/1", "contract": "op_0000000a01", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "set", "to": "rows", "v": ["rows", "list_notes", [["ga", ["l", "user"], "tenant_id"]], ["text", "text"]]},
                             {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    f2 = {"form": "bled-figure/1", "contract": "op_0000000a02", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "in", "field": "query.title", "to": "title"},
                             {"op": "check", "branches": ["input_query"]},
                             {"op": "set", "to": "r", "v": ["write", "insert_note", [["ga", ["l", "user"], "tenant_id"], ["l", "title"], ["ga", ["l", "user"], "user_id"]]]},
                             {"op": "do", "v": ["audit", "audit_note_create", [["c", "success"], ["c", "note"], ["l", "title"], ["dict", [[["c", "rowcount"], ["ga", ["l", "r"], "rowcount"]]]]]]},
                             {"op": "end", "branch": "ok", "v": ["l", "r"]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    f3 = {"form": "bled-figure/1", "contract": "op_0000000a03", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "authz", "expr": "authz_facts", "gates": ["g2"]},
                             {"op": "gate", "gate": "g2"},
                             {"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "in", "field": "path.id", "to": "note_id"},
                             {"op": "check", "branches": ["input_path"]},
                             {"op": "set", "to": "r", "v": ["write", "delete_note", [["ga", ["l", "user"], "tenant_id"], ["l", "note_id"]]]},
                             {"op": "if", "cond": ["cmp", "==", ["ga", ["l", "r"], "rowcount"], ["c", 0]], "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
                             {"op": "do", "v": ["audit", "audit_note_delete", [["c", "success"], ["c", "note"], ["l", "note_id"], ["dict", [[["c", "rowcount"], ["ga", ["l", "r"], "rowcount"]]]]]]},
                             {"op": "end", "branch": "ok", "v": ["l", "r"]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    f4 = {"form": "bled-figure/1", "contract": "op_0000000a04", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "in", "field": "path.id", "to": "note_id"},
                             {"op": "in", "field": "header.idempotency-key", "to": "idem"},
                             {"op": "body", "to": "body", "fields": ["title", "pinned"]},
                             {"op": "check", "branches": ["input_path", "input_header", "input_body"]},
                             {"op": "set", "to": "k", "v": ["write", "claim_key", [["ga", ["l", "user"], "tenant_id"], ["l", "idem"]]]},
                             {"op": "if", "cond": ["cmp", "==", ["ga", ["l", "k"], "rowcount"], ["c", 0]], "then": [{"op": "fail", "branch": "conflict", "msg": ["text"], "det": ["c", None]}], "else": []},
                             {"op": "set", "to": "r", "v": ["write", "update_note", [["ga", ["l", "user"], "tenant_id"], ["l", "note_id"], ["gi", ["l", "body"], ["c", "title"]], ["gi", ["l", "body"], ["c", "pinned"]]]]},
                             {"op": "if", "cond": ["cmp", "==", ["ga", ["l", "r"], "rowcount"], ["c", 0]], "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
                             {"op": "do", "v": ["audit", "audit_note_update", [["c", "success"], ["c", "note"], ["l", "note_id"], ["dict", [[["c", "rowcount"], ["ga", ["l", "r"], "rowcount"]]]]]]},
                             {"op": "end", "branch": "ok", "v": ["l", "r"]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    f5 = {"form": "bled-figure/1", "contract": "op_0000000a05", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "in", "field": "path.id", "to": "note_id"},
                             {"op": "check", "branches": ["input_path"]},
                             {"op": "do", "v": ["outbox", "mail", [["ga", ["l", "user"], "tenant_id"], ["l", "note_id"]]]},
                             {"op": "do", "v": ["enqueue", "job_00000000b1", [["ga", ["l", "user"], "tenant_id"], ["l", "note_id"]]]},
                             {"op": "end", "branch": "ok", "v": ["dict", [[["c", "queued"], ["c", True]]]]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    f6 = {"form": "bled-figure/1", "contract": "op_0000000a06", "contract_rev": 1, "frame": "http_tx1",
          "main": {"steps": [{"op": "authz", "expr": "authz_facts", "gates": ["g2"]},
                             {"op": "gate", "gate": "g2"},
                             {"op": "set", "to": "user", "v": ["ctx"]},
                             {"op": "body", "to": "body", "fields": ["ids"]},
                             {"op": "check", "branches": ["input_body"]},
                             {"op": "set", "to": "tally", "v": ["dict", []]},
                             {"op": "if", "cond": ["not", ["gi", ["l", "body"], ["c", "ids"]]],
                              "then": [{"op": "end", "branch": "ok_none", "v": ["dict", [[["c", "purged"], ["c", False]]]]}],
                              "else": [
                                  {"op": "for", "to": "one", "in": ["gi", ["l", "body"], ["c", "ids"]],
                                   "do": [{"op": "set", "to": "r", "v": ["write", "delete_one", [["ga", ["l", "user"], "tenant_id"], ["l", "one"]]]},
                                          {"op": "setitem", "on": ["l", "tally"], "key": ["c", "last"], "v": ["ga", ["l", "r"], "rowcount"]}]},
                                  {"op": "do", "v": ["audit", "audit_notes_purge", [["c", "success"], ["c", "note"], ["c", None], ["l", "tally"]]]},
                                  {"op": "end", "branch": "ok", "v": ["dict", [[["c", "purged"], ["c", True]]]]}]}]},
          "procs": [], "filled": "machine", "unknown": [], "differs": []}
    return [f1, f2, f3, f4, f5, f6]


def _f(v, rule="sample"):
    return {"src": "declared", "v": v, "rule": rule}


def _empty():
    return {"src": "empty", "v": None, "why": "nodata"}


def whole_figures():
    """見本の全体の図 4 つ (組織図・関係図・相関図・依存関係図)。形は figures/whole_form.json。"""
    def fig(name, els):
        return {"form": "bled-whole/2", "figure": name, "elements": els}

    def el(t, eid, keys, **fields):
        return {"type": t, "id": eid, "keys": keys, "fields": fields}
    org = fig("org", [
        el("block", "app", {"name": "app"}, owner=_f("platform team"), parent=_empty(), purpose=_f({"note": "the whole sample service"})),
        el("block", "notes", {"name": "notes"}, owner=_f("notes team"), parent=_f("app"), purpose=_f({"note": "notes of a tenant"})),
        el("block", "platform", {"name": "platform"}, owner=_f("platform team"), parent=_f("app"), purpose=_f({"note": "audit log and shared tables"})),
        el("op", "GET /notes", {"method": "GET", "path": "/notes"}, block=_f("notes")),
        el("op", "POST /notes", {"method": "POST", "path": "/notes"}, block=_f("notes")),
        el("op", "DELETE /notes/{id}", {"method": "DELETE", "path": "/notes/{id}"}, block=_f("notes")),
        el("op", "PATCH /notes/{id}", {"method": "PATCH", "path": "/notes/{id}"}, block=_f("notes")),
        el("op", "POST /outbox/{id}", {"method": "POST", "path": "/outbox/{id}"}, block=_f("notes")),
        el("op", "POST /notes/purge", {"method": "POST", "path": "/notes/purge"}, block=_f("notes")),
    ])
    relation = fig("relation", [
        el("table", "notes", {"name": "notes"}, owner_block=_f("notes")),
        el("table", "audit_log", {"name": "audit_log"}, owner_block=_f("platform")),
        el("table", "idempotency_keys", {"name": "idempotency_keys"}, owner_block=_f("notes")),
        el("table", "outbox", {"name": "outbox"}, owner_block=_f("notes")),
        el("table", "jobs", {"name": "jobs"}, owner_block=_f("notes")),
        el("link", "notes->platform", {"from": "notes", "to": "platform"}, link_name=_f("notes write the audit log"), read_allowed=_f(False), write_allowed=_f(True)),
    ])
    correlation = fig("correlation", [
        el("party", "d.mail_gateway", {"name": "d.mail_gateway"}, allowed_data=_f(["title"])),
        el("table", "notes", {"name": "notes"}, pii=_f(False)),
    ])
    dependency = fig("dependency", [
        el("task", "job_00000000b1", {"name": "job_00000000b1"}, calls=_f([])),
        el("limits", "limits", {"name": "limits"}, max_chain_len=_f(3), no_cycle=_f(True)),
    ])
    return {"org": org, "relation": relation, "correlation": correlation, "dependency": dependency}
