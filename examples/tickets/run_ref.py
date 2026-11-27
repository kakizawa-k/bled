# -*- coding: utf-8 -*-
"""EX2: runs every operation of the tickets example in the reference runtime, with fake database returns, and compares with the contract:
the success path (and the no-op success), and at least two refusals per operation. Also checks which expressions were called
(a refused request must not reach a write; a no-op success must not write; a success must write the audit row).
Usage: python examples/tickets/run_ref.py <scratch dir>   (the scratch dir of run_checks.py: it holds w/ and lib.blex)
Opens no port, starts no database. Exit code 1 if any case differs."""
import glob
import json
import os
import sys

from bled import runref

HERE = os.path.dirname(os.path.abspath(__file__))
ONE = {"status": 0, "cols": ["", "1"]}
ZERO = {"status": 0, "cols": ["", "0"]}
DOWN = {"status": 1, "cols": []}
YES = {"status": 0, "cols": ["", "true"]}
NO = {"status": 0, "cols": ["", "false"]}


def st(s):
    return {"status": 0, "cols": ["", json.dumps([{"status": s}])]}


EMPTY = {"status": 0, "cols": ["", "[]"]}
ROWS = {"status": 0, "cols": ["", json.dumps([{"id": "5", "title": "a", "status": "open", "assignee": ""}])]}
def rows(*d):
    return {"status": 0, "cols": ["", json.dumps(list(d))]}


R3 = rows({"id": "5", "title": "a", "status": "open"})
RREPLY = rows({"author": "u1", "body": "hello"})
RSTAT = rows({"status": "open", "n": "2"})
BODY = {"text": "hello"}


def R(method, path, body=None):
    d = dict(method=method, path=path)
    if body is not None:
        d["body"] = body
    return d


# (name, op number 1..12, request, fake returns, status, text in the body, must call (keys), must NOT call (keys))
CASES = [
    ("01 my tickets -> 200", 1, R("GET", "/my/tickets"), {"list_mine": R3}, 200, '"items"', ["list_mine"], []),
    ("01 wrong method -> 405", 1, R("PUT", "/my/tickets"), {}, 405, "Method Not Allowed", [], ["list_mine"]),
    ("01 database down -> 500", 1, R("GET", "/my/tickets"), {"list_mine": DOWN}, 500, "E_INTERNAL", [], []),
    ("02 all tickets (agent) -> 200", 2, R("GET", "/tickets"), {"authz_facts": YES, "list_all": ROWS}, 200, '"items"', ["authz_facts", "list_all"], []),
    ("02 requester -> 403", 2, R("GET", "/tickets"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", ["authz_facts"], ["list_all"]),
    ("02 database down -> 500", 2, R("GET", "/tickets"), {"authz_facts": YES, "list_all": DOWN}, 500, "E_INTERNAL", [], []),
    ("03 create -> 200, 2 tables + audit", 3, R("POST", "/tickets?priority=2&title=printer", BODY), {"insert_ticket": ONE, "insert_first_message": ONE, "audit_ticket_create": ONE}, 200, "", ["insert_ticket", "insert_first_message", "audit_ticket_create"], []),
    ("03 priority missing -> 422", 3, R("POST", "/tickets?title=printer", BODY), {}, 422, "query.priority", [], ["insert_ticket"]),
    ("03 priority 4 (max 3) -> 422", 3, R("POST", "/tickets?priority=4&title=printer", BODY), {}, 422, "query.priority", [], ["insert_ticket"]),
    ("03 priority 0 (min 1) -> 422", 3, R("POST", "/tickets?priority=0&title=printer", BODY), {}, 422, "query.priority", [], ["insert_ticket"]),
    ("03 title too long -> 422", 3, R("POST", "/tickets?priority=1&title=" + "a" * 101, BODY), {}, 422, "string_too_long", [], ["insert_ticket"]),
    ("03 empty title -> 422", 3, R("POST", "/tickets?priority=1&title=", BODY), {}, 422, "query.title", [], ["insert_ticket"]),
    ("03 body without text -> 422", 3, R("POST", "/tickets?priority=1&title=x", {}), {}, 422, "body.text", [], ["insert_ticket"]),
    ("04 one ticket -> 200", 4, R("GET", "/my/tickets/5"), {"get_ticket": ROWS}, 200, '"items"', ["get_ticket"], []),
    ("04 no such ticket (or not visible) -> 404", 4, R("GET", "/my/tickets/5"), {"get_ticket": EMPTY}, 404, "E_NOT_FOUND", ["get_ticket"], []),
    ("04 database down -> 500", 4, R("GET", "/my/tickets/5"), {"get_ticket": DOWN}, 500, "E_INTERNAL", [], []),
    ("05 assign -> 200", 5, R("POST", "/tickets/5/assign?assignee=u2"), {"authz_facts": YES, "set_assignee": ONE, "audit_ticket_assign": ONE}, 200, "", ["set_assignee", "audit_ticket_assign"], []),
    ("05 requester -> 403", 5, R("POST", "/tickets/5/assign?assignee=u2"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", ["authz_facts"], ["set_assignee", "audit_ticket_assign"]),
    ("05 no such ticket -> 404", 5, R("POST", "/tickets/5/assign?assignee=u2"), {"authz_facts": YES, "set_assignee": ZERO}, 404, "E_NOT_FOUND", ["set_assignee"], ["audit_ticket_assign"]),
    ("05 assignee missing -> 422", 5, R("POST", "/tickets/5/assign"), {"authz_facts": YES}, 422, "query.assignee", [], ["set_assignee"]),
    ("05 assignee too long -> 422", 5, R("POST", "/tickets/5/assign?assignee=" + "a" * 41), {"authz_facts": YES}, 422, "string_too_long", [], ["set_assignee"]),
    ("06 start: open -> in_progress", 6, R("POST", "/tickets/5/start"), {"authz_facts": YES, "get_status": st("open"), "set_start": ONE, "audit_start": ONE}, 200, "", ["get_status", "set_start", "audit_start"], []),
    ("06 start: already in_progress -> 200, writes nothing", 6, R("POST", "/tickets/5/start"), {"authz_facts": YES, "get_status": st("in_progress")}, 200, "", ["get_status"], ["set_start", "audit_start"]),
    ("06 start: closed -> 409", 6, R("POST", "/tickets/5/start"), {"authz_facts": YES, "get_status": st("closed")}, 409, "E_CONFLICT", ["get_status"], ["set_start", "audit_start"]),
    ("06 start: no such ticket -> 404", 6, R("POST", "/tickets/5/start"), {"authz_facts": YES, "get_status": EMPTY}, 404, "E_NOT_FOUND", [], ["set_start"]),
    ("06 start: requester -> 403", 6, R("POST", "/tickets/5/start"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["get_status", "set_start"]),
    ("07 close: in_progress -> closed", 7, R("POST", "/tickets/5/close"), {"authz_facts": YES, "get_status": st("in_progress"), "set_close": ONE, "audit_close": ONE}, 200, "", ["set_close", "audit_close"], []),
    ("07 close: already closed -> 200, writes nothing", 7, R("POST", "/tickets/5/close"), {"authz_facts": YES, "get_status": st("closed")}, 200, "", ["get_status"], ["set_close", "audit_close"]),
    ("07 close: open -> 409 (must start first)", 7, R("POST", "/tickets/5/close"), {"authz_facts": YES, "get_status": st("open")}, 409, "E_CONFLICT", [], ["set_close", "audit_close"]),
    ("07 close: requester -> 403", 7, R("POST", "/tickets/5/close"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["get_status", "set_close"]),
    ("08 reopen (admin): closed -> open", 8, R("POST", "/tickets/5/reopen"), {"authz_facts": YES, "get_status": st("closed"), "set_reopen": ONE, "audit_reopen": ONE}, 200, "", ["set_reopen", "audit_reopen"], []),
    ("08 reopen (admin): in_progress -> open", 8, R("POST", "/tickets/5/reopen"), {"authz_facts": YES, "get_status": st("in_progress"), "set_reopen": ONE, "audit_reopen": ONE}, 200, "", ["set_reopen", "audit_reopen"], []),
    ("08 reopen: already open -> 200, writes nothing", 8, R("POST", "/tickets/5/reopen"), {"authz_facts": YES, "get_status": st("open")}, 200, "", ["get_status"], ["set_reopen", "audit_reopen"]),
    ("08 reopen: agent (not admin) -> 403", 8, R("POST", "/tickets/5/reopen"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["get_status", "set_reopen"]),
    ("08 reopen: no such ticket -> 404", 8, R("POST", "/tickets/5/reopen"), {"authz_facts": YES, "get_status": EMPTY}, 404, "E_NOT_FOUND", [], ["set_reopen"]),
    ("09 reply -> 200, 2 tables + audit", 9, R("POST", "/tickets/5/replies", BODY), {"get_status": st("open"), "insert_reply": ONE, "touch_ticket": ONE, "audit_ticket_reply": ONE}, 200, "", ["insert_reply", "touch_ticket", "audit_ticket_reply"], []),
    ("09 reply to a closed ticket -> 409", 9, R("POST", "/tickets/5/replies", BODY), {"get_status": st("closed")}, 409, "E_CONFLICT", ["get_status"], ["insert_reply", "touch_ticket", "audit_ticket_reply"]),
    ("09 reply to no such ticket -> 404", 9, R("POST", "/tickets/5/replies", BODY), {"get_status": EMPTY}, 404, "E_NOT_FOUND", [], ["insert_reply"]),
    ("09 reply without text -> 422", 9, R("POST", "/tickets/5/replies", {}), {}, 422, "body.text", [], ["get_status", "insert_reply"]),
    ("10 replies -> 200", 10, R("GET", "/my/tickets/5/replies"), {"list_replies": RREPLY}, 200, '"items"', ["list_replies"], []),
    ("10 wrong method -> 405", 10, R("PUT", "/my/tickets/5/replies"), {}, 405, "Method Not Allowed", [], ["list_replies"]),
    ("10 database down -> 500", 10, R("GET", "/my/tickets/5/replies"), {"list_replies": DOWN}, 500, "E_INTERNAL", [], []),
    ("11 delete a closed ticket (admin) -> 200", 11, R("DELETE", "/tickets/5"), {"authz_facts": YES, "get_status": st("closed"), "delete_messages": ONE, "delete_ticket": ONE, "audit_ticket_delete": ONE}, 200, "", ["delete_messages", "delete_ticket", "audit_ticket_delete"], []),
    ("11 delete an open ticket -> 409", 11, R("DELETE", "/tickets/5"), {"authz_facts": YES, "get_status": st("open")}, 409, "E_CONFLICT", [], ["delete_messages", "delete_ticket", "audit_ticket_delete"]),
    ("11 delete an in_progress ticket -> 409", 11, R("DELETE", "/tickets/5"), {"authz_facts": YES, "get_status": st("in_progress")}, 409, "E_CONFLICT", [], ["delete_ticket"]),
    ("11 delete: agent (not admin) -> 403", 11, R("DELETE", "/tickets/5"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["get_status", "delete_messages", "delete_ticket"]),
    ("11 delete: no such ticket -> 404", 11, R("DELETE", "/tickets/5"), {"authz_facts": YES, "get_status": EMPTY}, 404, "E_NOT_FOUND", [], ["delete_ticket"]),
    ("12 stats -> 200", 12, R("GET", "/stats/tickets"), {"authz_facts": YES, "count_by_status": RSTAT}, 200, '"items"', ["count_by_status"], []),
    ("12 requester -> 403", 12, R("GET", "/stats/tickets"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["count_by_status"]),
    ("12 database down -> 500", 12, R("GET", "/stats/tickets"), {"authz_facts": YES, "count_by_status": DOWN}, 500, "E_INTERNAL", [], []),
    ("13 desk view of one ticket (agent) -> 200", 13, R("GET", "/tickets/5"), {"authz_facts": YES, "get_ticket_desk": ROWS}, 200, '"items"', ["authz_facts", "get_ticket_desk"], []),
    ("13 desk view: requester -> 403", 13, R("GET", "/tickets/5"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["get_ticket_desk"]),
    ("13 desk view: no such ticket -> 404", 13, R("GET", "/tickets/5"), {"authz_facts": YES, "get_ticket_desk": EMPTY}, 404, "E_NOT_FOUND", [], []),
    ("14 desk replies (agent) -> 200", 14, R("GET", "/tickets/5/replies"), {"authz_facts": YES, "list_replies_desk": RREPLY}, 200, '"items"', ["list_replies_desk"], []),
    ("14 desk replies: requester -> 403", 14, R("GET", "/tickets/5/replies"), {"authz_facts": NO}, 403, "E_PERMISSION_DENIED", [], ["list_replies_desk"]),
    ("14 desk replies: database down -> 500", 14, R("GET", "/tickets/5/replies"), {"authz_facts": YES, "list_replies_desk": DOWN}, 500, "E_INTERNAL", [], []),
]


def main():
    W = sys.argv[1]
    lib = open(os.path.join(W, "lib.blex"), "rb").read()
    stems = sorted(os.path.basename(f)[:-len(".contract.json")] for f in glob.glob(os.path.join(HERE, "op_*.contract.json")))
    items = []
    for s in stems:
        items.append((open(os.path.join(W, "w", s + ".mouth.blex"), "rb").read(), json.load(open(os.path.join(W, "w", s + ".exprno.json")))))
    bad = 0
    per = {}
    for name, k, req, db, want, needle, must, mustnot in CASES:
        mouth, exprno = items[k - 1]
        r = runref.run_mouth(mouth, lib, req, db, exprno)
        body = r["body"].decode("utf-8", "replace")
        called = {c[0] if isinstance(c, (list, tuple)) else c for c in r.get("calls", [])}
        no = {v: key for key, v in exprno.items()}
        names = {no.get(c, c) for c in called}
        why = []
        if r["verify"][0] or r["stop"]:
            why.append("verify=%s stop=%s" % (r["verify"], r["stop"]))
        if r["status"] != want:
            why.append("status %s != %s" % (r["status"], want))
        if needle not in body:
            why.append("body lacks %r: %s" % (needle, body[:100]))
        for m in must:
            if m not in names:
                why.append("expression %s was not called" % m)
        for m in mustnot:
            if m in names:
                why.append("expression %s was called but must not be" % m)
        print("%s %s" % ("FAIL" if why else "PASS", name), "; ".join(why))
        bad += bool(why)
        per.setdefault(k, [0, 0])
        per[k][0 if want < 300 else 1] += 1
    print("operations covered:", len(per), "; per operation (success, refusal):", {k: tuple(v) for k, v in sorted(per.items())})
    thin = [k for k, v in per.items() if v[0] < 1 or v[1] < 2]
    print("%s every operation has 1+ success and 2+ refusals (thin: %s)" % ("PASS" if not thin else "FAIL", thin))
    print("TOTAL cases %d, differ %d" % (len(CASES), bad + len(thin)))
    return 1 if bad or thin else 0


if __name__ == "__main__":
    sys.exit(main())
