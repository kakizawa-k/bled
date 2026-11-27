# -*- coding: utf-8 -*-
"""Writes the contracts, flows, expression numbers, figures, dev.db.json and world.sql of the tickets example.
Usage: python gen.py   (run from anywhere; writes next to this file). The generated files are committed; this script is the
readable source of the example, not part of the package."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
USER = ["l", "user"]
TEN = ["ga", USER, "tenant_id"]
UID = ["ga", USER, "user_id"]
ROLES = {"agent": ["agent", "admin"], "admin": ["admin"]}

AUDIT_ARGS = [{"name": n, "use": "value", "src": {"mouth": True}} for n in
              ("category", "action", "status", "target_type", "target_id", "metadata", "request_id", "ip")]


def expr(key, slot, rw, reads, writes, args, cols, types, sql, after, enforces=(), audit_need=(), audit_emit=(), scope="tenant",
         max_calls=1):
    return {"key": key, "slot": slot, "tx": 1, "rw": rw, "scope": scope, "guards": ["row"] if scope != "none" else [],
            "enforces": list(enforces), "reads": reads, "writes": writes, "args": args, "cols": cols, "col_types": types,
            "after": after, "after_any": [], "max_calls": max_calls, "max_rows": 100,
            "audit_need": list(audit_need), "audit_emit": list(audit_emit), "sql": [sql]}


def a_tenant():
    return {"name": "tenant", "use": "key", "src": {"ticket": "tenant"}}


def a_in(name, where, use="key"):
    return {"name": name, "use": use, "src": {"input": where}}


def a_user():
    return {"name": "author", "use": "value", "src": {"ticket": "user"}}


def audit_expr(key, slot, cat, act, after_key, emit):
    sql = ("insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) "
           "values (bled.tenant(), bled.ticket_user(), '%s', '%s', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now())" % (cat, act))
    return expr(key, slot, "a", [], ["app.audit_log"], [dict(a) for a in AUDIT_ARGS], ["n"], ["int"], sql,
                [{"expr": after_key, "rows": False}], audit_emit=[emit])


def authz(role):
    return expr("authz_facts", 1, "r", [], [], [], ["g2"], ["text"],
                "select bled.has_role(array[%s])::text as g2" % ", ".join("'%s'" % r for r in ROLES[role]),
                [{"expr": "c.ctx", "rows": True}], scope="none")


def fld(where, name, typ="str", required=True, **kw):
    d = {"in": where, "name": name, "type": typ, "required": required, "nullable": False}
    d.update(kw)
    return d


VIS = "tenant_id = bled.tenant() and (requester_id = bled.ticket_user() or bled.has_role(array['agent','admin']))"


def walk(steps, must, may, out, bdef):
    """Derives must / may of every branch from the flow itself (the order of the calls)."""
    for s in steps:
        o = s["op"]
        if o == "authz":
            must.append(s["expr"])
        elif o == "gate":
            out["gate_" + s["gate"]] = {"must": list(must) + ["c.audit_perm"], "may": []}
        elif o == "check":
            for b in s["branches"]:
                out[b] = {"must": list(must), "may": list(may)}
        elif o == "set" and s["v"][0] in ("rows", "write"):
            must.append(s["v"][1])
        elif o == "do":
            v = s["v"]
            must.append({"audit": v[1], "outbox": v[1], "enqueue": v[1]}[v[0]])
        elif o == "for":
            for t in s["do"]:
                if t["op"] == "set" and t["v"][0] in ("rows", "write"):
                    may.append(t["v"][1])
        elif o == "if":
            walk(s["then"], list(must), list(may), out, bdef)
            walk(s["else"], list(must), list(may), out, bdef)
        elif o in ("fail", "end"):
            out[s["branch"]] = {"must": list(must), "may": list(may)}


def build(op):
    n = op["n"]
    cid = "op_%010x" % (0xc00 + n)
    gates = [{"key": "g1", "kind": "login", "from": ["session"], "change": "same"}]
    if op.get("role"):
        gates.append({"key": "g2", "kind": "role", "roles": ROLES[op["role"]], "from": ["session"], "change": "same"})
    steps = [x for x in op["steps"] if not (x["op"] == "set" and x["to"] == "user")]
    steps = [{"op": "set", "to": "user", "v": ["ctx"]}] + steps
    if op.get("role"):
        steps = [{"op": "authz", "expr": "authz_facts", "gates": ["g2"]}, {"op": "gate", "gate": "g2"}] + steps
    got = {}
    walk(steps, ["c.ctx"], [], got, op["branches"])
    branches = [{"key": "gate_g1", "by": "gate", "gate": "g1", "audit": None, "must": ["c.ctx"], "may": ["c.audit_auth"], "built": True}]
    if op.get("role"):
        branches.append({"key": "gate_g2", "by": "gate", "gate": "g2", "audit": "c.permission_denied",
                         "must": got["gate_g2"]["must"], "may": [], "built": True})
    for key, b in op["branches"].items():
        d = {"key": key}
        d.update(b)
        d.update({"must": got[key]["must"], "may": got[key]["may"], "built": True})
        if b["by"] == "ok":
            d.setdefault("audit", None)
        else:
            d.setdefault("audit", None)
        branches.append(d)
    exprs = []
    if op.get("role"):
        exprs.append(authz(op["role"]))
    exprs += op["exprs"]
    for i, e in enumerate(exprs):
        e["slot"] = i + 1
        if e["rw"] == "w":          # a write expression must say which roles may call it: the gate's roles, or (no role gate) every role of this world
            e["roles"] = list(ROLES[op["role"]]) if op.get("role") else ["requester", "agent", "admin"]
    c = {"form": "bled-contract/2", "id": cid, "rev": 1, "kind": op["kind"], "title": "%s %s" % (op["method"], op["path"]),
         "block": "tickets", "expr_base": 10000,
         "trigger": {"type": "http", "method": op["method"], "path": op["path"]},
         "origin": {"relation": "copy", "ledger_id": "op:%s %s" % (op["method"], op["path"]), "ledger_digest": "0000000000000000",
                    "handler": None, "file": None, "line": None, "lines": None, "run_records": []},
         "input": {"dialect": "strict",
                   "body": ({"media": "json", "required": True, "extra": "ignore", "max_bytes": 4096}
                            if any(f["in"] == "body" for f in op["fields"]) else
                            {"media": "none", "required": False, "extra": "ignore", "max_bytes": 0}),
                   "fields": op["fields"]},
         "gates": gates, "texts": op.get("texts", {}), "audits": op.get("audits", {}), "exprs": exprs, "branches": branches,
         "outputs": {"ok": {"media": "json", "open": False, "fields": op["out"]}},
         "egress": [], "enqueues": [], "idempotency": op.get("idem", {"mode": "na"} if op["kind"] == "read" else {"mode": "none"}),
         "limits": {"time_ms": 4000, "mem_kb": 256, "req_bytes": 8192, "resp_bytes": 262144, "db_calls": 16},
         "parts": [], "filled": {"input": "machine", "gates": "machine", "exprs": "machine", "branches": "machine",
                                  "outputs": "machine", "effects": "machine", "limits": "default"},
         "unknown": [], "accept": []}
    flow = {"form": "bled-figure/1", "contract": cid, "contract_rev": 1, "frame": "http_tx1",
            "main": {"steps": steps}, "procs": [], "filled": "machine", "unknown": [], "differs": []}
    exprno = {e["key"]: 10000 + e["slot"] - 1 for e in exprs}
    # (no key renaming here any more: the database's role gate is generated per operation and gate, '<contract id>/<gate key>', so every operation may call its role gate g2)
    return cid, c, flow, exprno


def audit_do(key, target_type, target_expr, extra=()):
    return {"op": "do", "v": ["audit", key, [["c", "success"], ["c", target_type], target_expr,
                                              ["dict", [[["c", "rowcount"], ["ga", ["l", "r"], "rowcount"]]] + list(extra)]]]}


T_NF = {"t_not_found": {"s": "ticket not found", "n": 0}}
B_NF = {"by": "state", "status": 404, "code": "E_NOT_FOUND", "text": "t_not_found"}
B_CF = {"by": "state", "status": 409, "code": "E_CONFLICT", "text": "t_conflict"}
B_IN = lambda w: {"by": "input", "in": [w], "status": 422, "code": "E_VALIDATION", "text": "c.t_validation"}
B_OK = {"by": "ok", "status": 200, "code": None, "text": None, "out": "ok"}
OK_ROWCOUNT = [{"name": "rowcount", "type": "int", "nullable": False}]
PATH_ID = fld("path", "id")
IN_ID = {"op": "in", "field": "path.id", "to": "tid"}
ARG_ID = ["l", "tid"]
CHECK_PATH = {"op": "check", "branches": ["input_path"]}


def status_read(slot):
    return expr("get_status", slot, "r", ["app.tickets"], [], [a_tenant(), a_in("id", "path.id")], ["status"], ["text"],
                "select status from app.tickets where tenant_id = bled.tenant() and id::text = $1->>1",
                [{"expr": "c.ctx", "rows": True}], scope="tenant")


def status_read_g(slot):
    e = status_read(slot)
    e["after"] = [{"expr": "authz_facts", "rows": True}]
    e["enforces"] = ["g2"]
    e["sql"] = [e["sql"][0] + " and bled.gate_ok('g2')"]
    return e


def get_status_steps():
    return [{"op": "set", "to": "rows", "v": ["rows", "get_status", [TEN, ARG_ID], ["text"]]},
            {"op": "if", "cond": ["not", ["l", "rows"]], "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
            {"op": "set", "to": "st", "v": ["gi", ["gi", ["l", "rows"], ["c", 0]], ["c", "status"]]}]


def transition(n, path, role, name, frm_ok, already, to, act):
    """open -> in_progress -> closed with a no-op success when the ticket is already in the target state.
    frm_ok = the state(s) it may come from (one value, or a list tested in turn)."""
    wr_sql = ("update app.tickets set status = '%s', updated_at = now() where tenant_id = bled.tenant() and id::text = $1->>1 "
              "and bled.gate_ok('g2')" % to)
    exprs = [status_read_g(1),
             expr("set_" + name, 2, "w", ["app.tickets"], ["app.tickets"], [a_tenant(), a_in("id", "path.id")], ["n"], ["int"], wr_sql,
                  [{"expr": "get_status", "rows": True}], enforces=["g2"], audit_need=["t_" + name]),
             audit_expr("audit_" + name, 3, "tickets", act, "set_" + name, "t_" + name)]
    inner = [{"op": "set", "to": "r", "v": ["write", "set_" + name, [TEN, ARG_ID]]},
             audit_do("audit_" + name, "ticket", ARG_ID),
             {"op": "end", "branch": "ok", "v": ["l", "r"]}]
    body = [{"op": "if", "cond": ["cmp", "==", ["l", "st"], ["c", already]],
             "then": [{"op": "end", "branch": "ok_none", "v": ["dict", [[["c", "rowcount"], ["c", 0]]]]}], "else": []}]
    if frm_ok:
        body.append({"op": "if", "cond": ["cmp", "!=", ["l", "st"], ["c", frm_ok]],
                     "then": [{"op": "fail", "branch": "conflict", "msg": ["text"], "det": ["c", None]}], "else": []})
    steps = [IN_ID, CHECK_PATH] + get_status_steps() + body + inner
    return {"n": n, "kind": "write", "method": "POST", "path": path, "role": role, "fields": [PATH_ID],
            "texts": dict(T_NF, **({"t_conflict": {"s": "ticket is not in a state that allows this change", "n": 0}} if frm_ok else {})),
            "audits": {"t_" + name: {"category": "tickets", "action": act, "origin": "added"}},
            "exprs": exprs, "steps": steps, "out": OK_ROWCOUNT,
            "idem": {"mode": "natural", "repeat_branch": "ok_none"},
            "branches": dict({"input_path": B_IN("path"), "not_found": B_NF}, **({"conflict": B_CF} if frm_ok else {}),
                             ok_none=dict(B_OK, effect="none"), ok=dict(B_OK, audit="t_" + name))}


def ops():
    L = []
    # 1 my tickets
    L.append({"n": 1, "kind": "read", "method": "GET", "path": "/my/tickets", "fields": [],
              "exprs": [expr("list_mine", 1, "r", ["app.tickets"], [], [a_tenant()], ["id", "title", "status"], ["text"] * 3,
                             "select t.id::text as id, t.title, t.status from app.tickets t where t.tenant_id = bled.tenant() and t.requester_id = bled.ticket_user() order by t.id",
                             [{"expr": "c.ctx", "rows": True}])],
              "steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                        {"op": "set", "to": "rows", "v": ["rows", "list_mine", [TEN], ["text"] * 3]},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}], "branches": {"ok": B_OK}})
    # 2 all tickets of the tenant (agent, admin)
    e = expr("list_all", 2, "r", ["app.tickets"], [], [a_tenant()], ["id", "title", "status", "assignee"], ["text"] * 4,
             "select t.id::text as id, t.title, t.status, coalesce(t.assignee_id, '') as assignee from app.tickets t where t.tenant_id = bled.tenant() and bled.gate_ok('g2') order by t.id",
             [{"expr": "authz_facts", "rows": True}], enforces=["g2"])
    L.append({"n": 2, "kind": "read", "method": "GET", "path": "/tickets", "role": "agent", "fields": [], "exprs": [e],
              "steps": [{"op": "set", "to": "rows", "v": ["rows", "list_all", [TEN], ["text"] * 4]},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}], "branches": {"ok": B_OK}})
    # 3 create: query priority 1..3, body title 1..100 and text 1..2000; two tables (tickets + first message) + audit
    e1 = expr("insert_ticket", 1, "w", [], ["app.tickets"], [a_tenant(), a_in("priority", "query.priority", "value"), a_in("title", "query.title", "value"), a_user()],
              ["n"], ["int"],
              "insert into app.tickets (tenant_id, requester_id, title, priority, status, updated_at) values (bled.tenant(), bled.ticket_user(), $1->>2, ($1->>1)::int, 'open', now())"
              .replace("$1->>2", "$1->>2").replace("($1->>1)::int", "($1->>1)::int"),
              [{"expr": "c.ctx", "rows": True}], audit_need=["ticket_created"])
    e1["args"] = [a_tenant(), a_in("priority", "query.priority", "value"), a_in("title", "query.title", "value"), a_user()]
    e1["sql"] = ["insert into app.tickets (tenant_id, requester_id, title, priority, status, updated_at) values (bled.tenant(), bled.ticket_user(), $1->>2, ($1->>1)::int, 'open', now())"]
    e2 = expr("insert_first_message", 2, "w", ["app.tickets"], ["app.ticket_messages"], [a_tenant(), a_in("text", "body.text", "value")], ["n"], ["int"],
              "insert into app.ticket_messages (tenant_id, ticket_id, author_id, body) select bled.tenant(), max(t.id), bled.ticket_user(), $1->>1 from app.tickets t where t.tenant_id = bled.tenant() and t.requester_id = bled.ticket_user()",
              [{"expr": "insert_ticket", "rows": False}], audit_need=["ticket_created"])
    e3 = audit_expr("audit_ticket_create", 3, "tickets", "create", "insert_first_message", "ticket_created")
    L.append({"n": 3, "kind": "write", "method": "POST", "path": "/tickets",
              "fields": [fld("query", "priority", "int", min=1, max=3),
                         fld("query", "title", min_len=1, max_len=100), fld("body", "text")],
              "audits": {"ticket_created": {"category": "tickets", "action": "create", "origin": "added"}},
              "exprs": [e1, e2, e3],
              "steps": [{"op": "set", "to": "user", "v": ["ctx"]},
                        {"op": "in", "field": "query.priority", "to": "priority"},
                        {"op": "in", "field": "query.title", "to": "title"},
                        {"op": "body", "to": "body", "fields": ["text"]},
                        {"op": "check", "branches": ["input_query", "input_body"]},
                        {"op": "set", "to": "r", "v": ["write", "insert_ticket", [TEN, ["l", "priority"], ["l", "title"], UID]]},
                        {"op": "set", "to": "m", "v": ["write", "insert_first_message", [TEN, ["gi", ["l", "body"], ["c", "text"]]]]},
                        {"op": "do", "v": ["audit", "audit_ticket_create", [["c", "success"], ["c", "ticket"], ["l", "title"],
                                                                             ["dict", [[["c", "rowcount"], ["ga", ["l", "r"], "rowcount"]],
                                                                                       [["c", "messages"], ["ga", ["l", "m"], "rowcount"]]]]]]},
                        {"op": "end", "branch": "ok", "v": ["l", "r"]}],
              "out": OK_ROWCOUNT,
              "branches": {"input_query": B_IN("query"), "input_body": B_IN("body"), "ok": dict(B_OK, audit="ticket_created")}})
    # 4 read one ticket (a requester sees only their own); 404 when no row
    e = expr("get_ticket", 1, "r", ["app.tickets"], [], [a_tenant(), a_in("id", "path.id")], ["id", "title", "status", "assignee"], ["text"] * 4,
             "select t.id::text as id, t.title, t.status, coalesce(t.assignee_id, '') as assignee from app.tickets t where t.id::text = $1->>1 and t.tenant_id = bled.tenant() and t.requester_id = bled.ticket_user()",
             [{"expr": "c.ctx", "rows": True}])
    L.append({"n": 4, "kind": "read", "method": "GET", "path": "/my/tickets/{id}", "fields": [PATH_ID], "texts": T_NF, "exprs": [e],
              "steps": [{"op": "set", "to": "user", "v": ["ctx"]}, IN_ID, CHECK_PATH,
                        {"op": "set", "to": "rows", "v": ["rows", "get_ticket", [TEN, ARG_ID], ["text"] * 4]},
                        {"op": "if", "cond": ["not", ["l", "rows"]], "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}],
              "branches": {"input_path": B_IN("path"), "not_found": B_NF, "ok": B_OK}})
    # 5 assign (agent, admin): 404 when no row; assignee is a body field
    e1 = expr("set_assignee", 1, "w", ["app.tickets"], ["app.tickets"], [a_tenant(), a_in("id", "path.id"), a_in("assignee", "query.assignee", "value")],
              ["n"], ["int"],
              "update app.tickets set assignee_id = $1->>2, updated_at = now() where tenant_id = bled.tenant() and id::text = $1->>1 and bled.gate_ok('g2')",
              [{"expr": "authz_facts", "rows": True}], enforces=["g2"], audit_need=["ticket_assigned"])
    e2 = audit_expr("audit_ticket_assign", 2 + 1, "tickets", "assign", "set_assignee", "ticket_assigned")
    e2["slot"] = 3
    e1["slot"] = 2
    e2["slot"] = 3
    L.append({"n": 5, "kind": "write", "method": "POST", "path": "/tickets/{id}/assign", "role": "agent",
              "fields": [PATH_ID, fld("query", "assignee", min_len=1, max_len=40)], "texts": T_NF,
              "audits": {"ticket_assigned": {"category": "tickets", "action": "assign", "origin": "added"}},
              "exprs": [e1, e2],
              "steps": [IN_ID, {"op": "in", "field": "query.assignee", "to": "assignee"}, {"op": "check", "branches": ["input_path", "input_query"]},
                        {"op": "set", "to": "r", "v": ["write", "set_assignee", [TEN, ARG_ID, ["l", "assignee"]]]},
                        {"op": "if", "cond": ["cmp", "==", ["ga", ["l", "r"], "rowcount"], ["c", 0]],
                         "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
                        audit_do("audit_ticket_assign", "ticket", ARG_ID),
                        {"op": "end", "branch": "ok", "v": ["l", "r"]}],
              "out": OK_ROWCOUNT, "idem": {"mode": "natural", "repeat_branch": "ok"},
              "branches": {"input_path": B_IN("path"), "input_query": B_IN("query"), "not_found": B_NF, "ok": dict(B_OK, audit="ticket_assigned")}})
    # 6 start work: open -> in_progress (no-op when already in_progress); 7 close: in_progress -> closed (no-op when closed)
    L.append(transition(6, "/tickets/{id}/start", "agent", "start", "open", "in_progress", "in_progress", "start"))
    L.append(transition(7, "/tickets/{id}/close", "agent", "close", "in_progress", "closed", "closed", "close"))
    # 8 reopen (admin only): back from in_progress or closed to open; no-op when already open
    L.append(transition(8, "/tickets/{id}/reopen", "admin", "reopen", None, "open", "open", "reopen"))
    # 9 reply: two tables (message + ticket.updated_at); 404 / 409 when closed
    e0 = status_read(1)
    e0["sql"] = [e0["sql"][0] + " and requester_id = bled.ticket_user()"]
    e1 = expr("insert_reply", 2, "w", [], ["app.ticket_messages"], [a_tenant(), a_in("id", "path.id"), a_in("text", "body.text", "value"), a_user()], ["n"], ["int"],
              "insert into app.ticket_messages (tenant_id, ticket_id, author_id, body) select bled.tenant(), t.id, bled.ticket_user(), $1->>2 from app.tickets t where t.tenant_id = bled.tenant() and t.id::text = $1->>1 and t.requester_id = bled.ticket_user()",
              [{"expr": "get_status", "rows": True}], audit_need=["ticket_replied"])
    e2 = expr("touch_ticket", 3, "w", [], ["app.tickets"], [a_tenant(), a_in("id", "path.id")], ["n"], ["int"],
              "update app.tickets set updated_at = now() where tenant_id = bled.tenant() and id::text = $1->>1 and requester_id = bled.ticket_user()",
              [{"expr": "insert_reply", "rows": False}], audit_need=["ticket_replied"])
    e3 = audit_expr("audit_ticket_reply", 4, "tickets", "reply", "touch_ticket", "ticket_replied")
    L.append({"n": 9, "kind": "write", "method": "POST", "path": "/tickets/{id}/replies",
              "fields": [PATH_ID, fld("body", "text")],
              "texts": dict(T_NF, t_conflict={"s": "ticket is closed", "n": 0}),
              "audits": {"ticket_replied": {"category": "tickets", "action": "reply", "origin": "added"}},
              "exprs": [e0, e1, e2, e3],
              "steps": [IN_ID, {"op": "body", "to": "body", "fields": ["text"]}, {"op": "check", "branches": ["input_path", "input_body"]}] + get_status_steps() +
                       [{"op": "if", "cond": ["cmp", "==", ["l", "st"], ["c", "closed"]],
                         "then": [{"op": "fail", "branch": "conflict", "msg": ["text"], "det": ["c", None]}], "else": []},
                        {"op": "set", "to": "r", "v": ["write", "insert_reply", [TEN, ARG_ID, ["gi", ["l", "body"], ["c", "text"]], UID]]},
                        {"op": "set", "to": "u", "v": ["write", "touch_ticket", [TEN, ARG_ID]]},
                        audit_do("audit_ticket_reply", "ticket", ARG_ID, [[["c", "touched"], ["ga", ["l", "u"], "rowcount"]]]),
                        {"op": "end", "branch": "ok", "v": ["l", "r"]}],
              "out": OK_ROWCOUNT,
              "branches": {"input_path": B_IN("path"), "input_body": B_IN("body"), "not_found": B_NF, "conflict": B_CF, "ok": dict(B_OK, audit="ticket_replied")}})
    # 10 list the replies of one ticket
    e = expr("list_replies", 1, "r", ["app.ticket_messages", "app.tickets"], [], [a_tenant(), a_in("id", "path.id")], ["author", "body"], ["text"] * 2,
             "select m.author_id as author, m.body from app.ticket_messages m join app.tickets t on t.id = m.ticket_id where m.tenant_id = bled.tenant() and t.id::text = $1->>1 and t.requester_id = bled.ticket_user() order by m.id",
             [{"expr": "c.ctx", "rows": True}])
    L.append({"n": 10, "kind": "read", "method": "GET", "path": "/my/tickets/{id}/replies", "fields": [PATH_ID], "exprs": [e],
              "steps": [{"op": "set", "to": "user", "v": ["ctx"]}, IN_ID, CHECK_PATH,
                        {"op": "set", "to": "rows", "v": ["rows", "list_replies", [TEN, ARG_ID], ["text"] * 2]},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}], "branches": {"input_path": B_IN("path"), "ok": B_OK}})
    # 11 delete a closed ticket (admin only): messages first, then the ticket, then an audit row; 409 unless closed
    e0 = status_read_g(2)
    e0["slot"] = 2
    e1 = expr("delete_messages", 3, "w", [], ["app.ticket_messages"], [a_tenant(), a_in("id", "path.id")], ["n"], ["int"],
              "delete from app.ticket_messages where tenant_id = bled.tenant() and ticket_id::text = $1->>1 and bled.gate_ok('g2')",
              [{"expr": "get_status", "rows": True}], enforces=["g2"], audit_need=["ticket_deleted"])
    e2 = expr("delete_ticket", 4, "w", [], ["app.tickets"], [a_tenant(), a_in("id", "path.id")], ["n"], ["int"],
              "delete from app.tickets where tenant_id = bled.tenant() and id::text = $1->>1 and status = 'closed' and bled.gate_ok('g2')",
              [{"expr": "delete_messages", "rows": False}], enforces=["g2"], audit_need=["ticket_deleted"])
    e3 = audit_expr("audit_ticket_delete", 5, "tickets", "delete", "delete_ticket", "ticket_deleted")
    L.append({"n": 11, "kind": "write", "method": "DELETE", "path": "/tickets/{id}", "role": "admin", "fields": [PATH_ID],
              "texts": dict(T_NF, t_conflict={"s": "only a closed ticket can be deleted", "n": 0}),
              "audits": {"ticket_deleted": {"category": "tickets", "action": "delete", "origin": "added"}},
              "exprs": [e0, e1, e2, e3],
              "steps": [IN_ID, CHECK_PATH] + get_status_steps() +
                       [{"op": "if", "cond": ["cmp", "!=", ["l", "st"], ["c", "closed"]],
                         "then": [{"op": "fail", "branch": "conflict", "msg": ["text"], "det": ["c", None]}], "else": []},
                        {"op": "set", "to": "m", "v": ["write", "delete_messages", [TEN, ARG_ID]]},
                        {"op": "set", "to": "r", "v": ["write", "delete_ticket", [TEN, ARG_ID]]},
                        audit_do("audit_ticket_delete", "ticket", ARG_ID, [[["c", "messages"], ["ga", ["l", "m"], "rowcount"]]]),
                        {"op": "end", "branch": "ok", "v": ["l", "r"]}],
              "out": OK_ROWCOUNT, "idem": {"mode": "natural", "repeat_branch": "ok"},
              "branches": {"input_path": B_IN("path"), "not_found": B_NF, "conflict": B_CF, "ok": dict(B_OK, audit="ticket_deleted")}})
    # 12 counts by status (agent, admin)
    e = expr("count_by_status", 1 + 1, "r", ["app.tickets"], [], [a_tenant()], ["status", "n"], ["text"] * 2,
             "select t.status, count(*)::text as n from app.tickets t where t.tenant_id = bled.tenant() and bled.gate_ok('g2') group by t.status order by t.status",
             [{"expr": "authz_facts", "rows": True}], enforces=["g2"])
    L.append({"n": 12, "kind": "read", "method": "GET", "path": "/stats/tickets", "role": "agent", "fields": [], "exprs": [e],
              "steps": [{"op": "set", "to": "rows", "v": ["rows", "count_by_status", [TEN], ["text"] * 2]},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}], "branches": {"ok": B_OK}})
    # 13 / 14 the desk views of one ticket and of its replies (agent, admin): the role is a gate, not a condition inside the SQL
    e = expr("get_ticket_desk", 2, "r", ["app.tickets"], [], [a_tenant(), a_in("id", "path.id")], ["id", "title", "status", "assignee"], ["text"] * 4,
             "select t.id::text as id, t.title, t.status, coalesce(t.assignee_id, '') as assignee from app.tickets t where t.id::text = $1->>1 and t.tenant_id = bled.tenant() and bled.gate_ok('g2')",
             [{"expr": "authz_facts", "rows": True}], enforces=["g2"])
    L.append({"n": 13, "kind": "read", "method": "GET", "path": "/tickets/{id}", "role": "agent", "fields": [PATH_ID], "texts": T_NF, "exprs": [e],
              "steps": [IN_ID, CHECK_PATH,
                        {"op": "set", "to": "rows", "v": ["rows", "get_ticket_desk", [TEN, ARG_ID], ["text"] * 4]},
                        {"op": "if", "cond": ["not", ["l", "rows"]], "then": [{"op": "fail", "branch": "not_found", "msg": ["text"], "det": ["c", None]}], "else": []},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}],
              "branches": {"input_path": B_IN("path"), "not_found": B_NF, "ok": B_OK}})
    e = expr("list_replies_desk", 2, "r", ["app.ticket_messages"], [], [a_tenant(), a_in("id", "path.id")], ["author", "body"], ["text"] * 2,
             "select m.author_id as author, m.body from app.ticket_messages m where m.tenant_id = bled.tenant() and m.ticket_id::text = $1->>1 and bled.gate_ok('g2') order by m.id",
             [{"expr": "authz_facts", "rows": True}], enforces=["g2"])
    L.append({"n": 14, "kind": "read", "method": "GET", "path": "/tickets/{id}/replies", "role": "agent", "fields": [PATH_ID], "exprs": [e],
              "steps": [IN_ID, CHECK_PATH,
                        {"op": "set", "to": "rows", "v": ["rows", "list_replies_desk", [TEN, ARG_ID], ["text"] * 2]},
                        {"op": "end", "branch": "ok", "v": ["dict", [[["c", "items"], ["l", "rows"]]]]}],
              "out": [{"name": "items", "type": "list", "nullable": False}], "branches": {"input_path": B_IN("path"), "ok": B_OK}})
    return L


def dump(name, obj):
    with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def el(typ, id_, keys, fields):
    return {"type": typ, "id": id_, "keys": keys, "fields": fields}


def dec(v):
    return {"src": "declared", "v": v, "rule": "sample"}


def figures(L):
    blocks = [el("block", b, {"name": b}, {"owner": dec(o), "parent": ({"src": "empty", "v": None, "why": "nodata"} if p is None else dec(p)),
                                           "purpose": dec({"note": n})})
              for b, o, p, n in (("app", "platformteam", None, "the whole sample service"), ("tickets", "supportteam", "app", "tickets of a tenant"),
                                 ("platform", "platformteam", "app", "audit log and shared tables"))]
    ops_ = [el("op", "%s %s" % (o["method"], o["path"]), {"method": o["method"], "path": o["path"]}, {"block": dec("tickets")}) for o in L]
    org = {"form": "bled-whole/2", "figure": "org", "elements": blocks + ops_}
    rel = {"form": "bled-whole/2", "figure": "relation", "elements": [
        el("table", "tickets", {"name": "tickets"}, {"owner_block": dec("tickets")}),
        el("table", "ticket_messages", {"name": "ticket_messages"}, {"owner_block": dec("tickets")}),
        el("table", "audit_log", {"name": "audit_log"}, {"owner_block": dec("platform")}),
        el("link", "tickets->platform", {"from": "tickets", "to": "platform"},
           {"link_name": dec("tickets write the audit log"), "read_allowed": dec(False), "write_allowed": dec(True)})]}
    cor = {"form": "bled-whole/2", "figure": "correlation", "elements": [
        el("table", "tickets", {"name": "tickets"}, {"pii": dec(False)}),
        el("table", "ticket_messages", {"name": "ticket_messages"}, {"pii": dec(True)})]}
    dep = {"form": "bled-whole/2", "figure": "dependency", "elements": [
        el("limits", "limits", {"name": "limits"}, {"max_chain_len": dec(3), "no_cycle": dec(True)})]}
    return org, rel, cor, dep


def wrap(e):
    sql = e["sql"][0]
    if e["rw"] == "a" or e["rw"] == "w":
        return "with w as (%s returning 1) select count(*) as n from w" % sql.replace("$1->>5::jsonb", "($1->>5)::jsonb")
    if e["key"] == "authz_facts":       # in the database the gate is asked by its key (bled.gate_ok), not by a role list: see README, "What the tools could not take"
        return "select bled.gate_ok('%s')::text as %s" % (e["cols"][0], e["cols"][0])
    return "select coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)::text as items from (%s) q" % sql


def product_sql(L):
    return      # db/product.sql no longer holds the expressions of the operations: they are generated from the contracts (python -m bled.guard gen-checks); do not rewrite the file here
    head = open(os.path.join(HERE, "db", "product_head.sql"), encoding="utf-8").read()
    rows = []
    for n, o in enumerate(L, 1):
        cid, c, f, no = build(o)
        rows.append(" -- op %d: %s %s" % (n, o["method"], o["path"]))
        for e in c["exprs"]:
            rows.append(" (%d, '%s', $q$%s$q$, '%s')," % (n * 1000 + e["slot"] - 1, e["rw"] if e["rw"] != "a" else "a", wrap(e), e["key"]))
    rows[-1] = rows[-1].rstrip(",") + ";"
    body = "\n".join(rows)
    tail = open(os.path.join(HERE, "db", "product_tail.sql"), encoding="utf-8").read()
    with open(os.path.join(HERE, "db", "product.sql"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "INSERT INTO bled.exprs (query_no, kind, sql, descr) VALUES\n" + COMMON_EXPRS + body + "\n\n" + tail)


COMMON_EXPRS = """ (1,    'r', 'select a.user_id, a.tenant_id, a.role from bled.actor() a', 'c.ctx: who the ticket is'),
 (3,    'a', $q$with w as (insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, created_at) values (bled.tenant(), bled.ticket_user(), 'permission', 'denied', 'failure', 'ticket', $1->>0, now()) returning 1) select count(*) as n from w$q$, 'c.audit_perm'),
"""


def main():
    L = ops()
    db = {}
    for o in L:
        cid, c, f, no = build(o)
        dump(cid + ".contract.json", c)
        dump(cid + ".flow.json", f)
        dump(cid + ".exprno.json", no)
        print(cid, o["method"], o["path"])
    if os.path.isdir(os.path.join(HERE, "db")) and os.path.exists(os.path.join(HERE, "db", "product_head.sql")):
        product_sql(L)
    org, rel, cor, dep = figures(L)
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    for n, x in (("org", org), ("relation", rel), ("correlation", cor), ("dependency", dep)):
        dump("figures/%s.json" % n, x)


if __name__ == "__main__":
    main()
