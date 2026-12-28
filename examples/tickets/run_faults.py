# -*- coding: utf-8 -*-
"""EX3: puts one planted fault at a time into a contract, a flow, a figure or a mouth of the tickets example, and records which stages
reject it (contract check, flow check, conform against the mouth built from the original, figures check, chain build).
A fault that no stage rejects is printed as HOLE (a candidate hole of the tool, not a failure of this script).
Usage: python examples/tickets/run_faults.py <scratch dir of run_checks.py>   (run from the directory that holds bled/)
Exit code 1 if a fault is not rejected by the stage it aims at, 0 otherwise (HOLE lines are reported, and counted)."""
import copy
import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", BLED_LANG="en")
STAGES = ["contract", "flow", "conform", "figures", "chain"]


def bled(*a):
    p = subprocess.run([PY, "-X", "utf8", "-B", "-m", "bled"] + [str(x) for x in a], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)
    if p.returncode not in (0, 1, 2) or "Traceback (most recent call last)" in p.stderr:
        raise RuntimeError("CLI failure while running " + a[0])
    return p.returncode, p.stdout + p.stderr


def J(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p, data):
    Path(p).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def step(flow, pred):
    """The first step (searched in nested steps too) for which pred is true, with the list that holds it."""
    def go(lst):
        for i, s in enumerate(lst):
            if pred(s):
                return lst, i
            for k in ("then", "else", "do"):
                if isinstance(s.get(k), list):
                    r = go(s[k])
                    if r:
                        return r
        return None
    return go(flow["main"]["steps"])


def with_(lst_i, new):
    lst, i = lst_i
    lst[i] = new


def expr(c, key):
    return next(e for e in c["exprs"] if e["key"] == key)


def branch(c, key):
    return next(b for b in c["branches"] if b["key"] == key)


# --- faults: (name, op number, kind, intended stage, mutate(c, f, figs)) ---
def F():
    L = []

    def add(name, n, intended, fn):
        L.append((name, n, intended, fn))

    def cond_of(f, text):
        return step(f, lambda s: s["op"] == "if" and json.dumps(s["cond"]).find(text) >= 0)

    # flow conditions and states
    add("06 start: test 'already in_progress' turned into !=", 6, "conform", lambda c, f, g: cond_of(f, '"=="')[0][cond_of(f, '"=="')[1]]["cond"].__setitem__(1, "!="))
    add("06 start: the state check (!= open -> 409) removed", 6, "conform", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "if" and s["cond"][1] == "!=")))
    add("07 close: the source state 'in_progress' changed to 'closed' in the check", 7, "conform", lambda c, f, g: step(f, lambda s: s["op"] == "if" and s["cond"][1] == "!=")[0][step(f, lambda s: s["op"] == "if" and s["cond"][1] == "!=")[1]]["cond"].__setitem__(3, ["c", "closed"]))
    add("08 reopen: the no-op state 'open' changed to 'closed'", 8, "conform", lambda c, f, g: step(f, lambda s: s["op"] == "if" and s["cond"][1] == "==")[0][step(f, lambda s: s["op"] == "if" and s["cond"][1] == "==")[1]]["cond"].__setitem__(3, ["c", "closed"]))
    add("11 delete: 'closed only' condition turned into ==", 11, "conform", lambda c, f, g: step(f, lambda s: s["op"] == "if" and s["cond"][1] == "!=")[0][step(f, lambda s: s["op"] == "if" and s["cond"][1] == "!=")[1]]["cond"].__setitem__(1, "=="))
    add("09 reply: the closed-conflict check removed", 9, "conform", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "if" and s["cond"][1] == "==")))
    add("06 start: the no-op success (ok_none) ends on the writing branch 'ok'", 6, "flow", lambda c, f, g: step(f, lambda s: s["op"] == "end" and s["branch"] == "ok_none")[0][step(f, lambda s: s["op"] == "end" and s["branch"] == "ok_none")[1]].__setitem__("branch", "ok"))
    # roles
    add("02 list all: the role gate step removed from the flow", 2, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "gate")))
    add("11 delete: the authz step removed from the flow", 11, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "authz")))
    add("08 reopen: the admin-only gate widened to agent+admin in the contract", 8, "contract", lambda c, f, g: [x for x in c["gates"] if x["kind"] == "role"][0].__setitem__("roles", ["agent", "admin"]))
    add("11 delete: the role check removed from the delete SQL", 11, "contract", lambda c, f, g: expr(c, "delete_ticket").__setitem__("sql", [__import__("re").sub(r" and bled.gate_ok\('g\d'\)", "", expr(c, "delete_ticket")["sql"][0])]))
    add("05 assign: the expression no longer enforces the role gate", 5, "contract", lambda c, f, g: expr(c, "set_assignee").__setitem__("enforces", []))
    add("12 stats: the authz SQL asks for another role", 12, "contract", lambda c, f, g: expr(c, "authz_facts").__setitem__("sql", ["select bled.has_role(array['requester'])::text as g2"]))
    # calls and order
    add("02 list all: calls an expression the contract does not declare", 2, "flow", lambda c, f, g: step(f, lambda s: s["op"] == "set" and s["v"][0] == "rows")[0][step(f, lambda s: s["op"] == "set" and s["v"][0] == "rows")[1]]["v"].__setitem__(1, "list_everything"))
    add("11 delete: ticket deleted before its messages (order swapped)", 11, "flow", lambda c, f, g: (lambda lst, i: lst.__setitem__(slice(i, i + 2), [lst[i + 1], lst[i]]))(*step(f, lambda s: s["op"] == "set" and s["to"] == "m")))
    add("03 create: first message written before the ticket", 3, "flow", lambda c, f, g: (lambda lst, i: lst.__setitem__(slice(i, i + 2), [lst[i + 1], lst[i]]))(*step(f, lambda s: s["op"] == "set" and s["to"] == "r")))
    add("07 close: the audit call removed", 7, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "do")))
    add("11 delete: the second write (delete_messages) removed from the flow", 11, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "set" and s["to"] == "m")))
    add("05 assign: the input check step removed", 5, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "check")))
    add("03 create: the priority input step removed", 3, "flow", lambda c, f, g: (lambda r: r[0].pop(r[1]))(step(f, lambda s: s["op"] == "in" and s["field"] == "query.priority")))
    # contract
    add("11 delete: the audit expression no longer emits the audit", 11, "contract", lambda c, f, g: expr(c, "audit_ticket_delete").__setitem__("audit_emit", []))
    add("07 close: branch 'conflict' removed from the contract", 7, "flow", lambda c, f, g: c["branches"].remove(branch(c, "conflict")))
    add("03 create: priority max 3 changed to 5 in the contract", 3, "conform", lambda c, f, g: [x for x in c["input"]["fields"] if x["name"] == "priority"][0].__setitem__("max", 5))
    add("03 create: priority min removed from the contract", 3, "conform", lambda c, f, g: [x for x in c["input"]["fields"] if x["name"] == "priority"][0].pop("min"))
    add("03 create: title max_len 100 changed to 200", 3, "conform", lambda c, f, g: [x for x in c["input"]["fields"] if x["name"] == "title"][0].__setitem__("max_len", 200))
    add("04 one ticket: 404 branch status changed to 200", 4, "conform", lambda c, f, g: branch(c, "not_found").__setitem__("status", 200))
    add("06 start: 409 changed to 400", 6, "conform", lambda c, f, g: branch(c, "conflict").__setitem__("status", 400))
    add("11 delete: delete_ticket loses its 'after' (order no longer fixed)", 11, "contract", lambda c, f, g: expr(c, "delete_ticket").__setitem__("after", []))
    add("05 assign: set_assignee also declares a write to another table", 5, "figures", lambda c, f, g: expr(c, "set_assignee")["writes"].append("app.users"))
    add("09 reply: the audit table named as the ticket write target", 9, "figures", lambda c, f, g: expr(c, "touch_ticket")["writes"].append("app.audit_log"))
    add("10 replies: the read declares a table the figure does not know", 10, "figures", lambda c, f, g: expr(c, "list_replies")["reads"].append("app.secrets"))
    add("06 start: idempotency changed to none although the op can repeat", 6, "contract", lambda c, f, g: c.__setitem__("idempotency", {"mode": "none"}))
    # figures
    add("figure: the link 'tickets writes the audit log' removed", 0, "figures", lambda c, f, g: g["relation"]["elements"].remove(next(e for e in g["relation"]["elements"] if e["type"] == "link")))
    add("figure: table ticket_messages given to the block app (no link to it)", 0, "figures", lambda c, f, g: next(e for e in g["relation"]["elements"] if e["id"] == "ticket_messages")["fields"]["owner_block"].__setitem__("v", "app"))
    add("figure: the operation DELETE /tickets/{id} removed from the org figure", 0, "figures", lambda c, f, g: g["org"]["elements"].remove(next(e for e in g["org"]["elements"] if e["id"] == "DELETE /tickets/{id}")))
    add("figure: the operation's block is a non-leaf block (app)", 0, "figures", lambda c, f, g: next(e for e in g["org"]["elements"] if e["type"] == "op" and e["keys"]["path"] == "/tickets")["fields"]["block"].__setitem__("v", "app"))
    return L


def main():
    if len(sys.argv) != 2:
        print("Usage: python examples/tickets/run_faults.py <scratch dir>", file=sys.stderr)
        return 2
    W = sys.argv[1]
    stems = sorted(os.path.basename(x)[:-len(".contract.json")] for x in glob.glob(os.path.join(HERE, "op_*.contract.json")))
    T = os.path.join(W, "faults")
    if not os.path.isfile(os.path.join(W, "lib.blex")) or os.path.lexists(T):
        print("Run run_checks.py first and use its scratch directory only once.", file=sys.stderr)
        return 2
    os.mkdir(T)
    names = os.path.join(W, "w", "lib.names.json")
    figs0 = {n: J(os.path.join(HERE, "figures", n + ".json")) for n in ("world", "org", "relation", "correlation", "dependency")}
    results = []
    # A refusal is evidence only when the same setup admits an unmodified project.
    control = ("unmodified project", 3, None, lambda c, f, g: None)
    for idx, (name, n, intended, fn) in enumerate([control, *F()]):
        k = n if n else 3
        stem = stems[k - 1]
        c, f, g = J(os.path.join(HERE, stem + ".contract.json")), J(os.path.join(HERE, stem + ".flow.json")), copy.deepcopy(figs0)
        try:
            fn(c, f, g)
        except Exception as e:   # the fault could not be built: a script error, not a result
            print("ERROR (fault not built) %s: %r" % (name, e))
            results.append((name, intended, None))
            continue
        d = os.path.join(T, "m%02d" % idx)
        os.makedirs(os.path.join(d, "figures"), exist_ok=True)
        cp, fp = os.path.join(d, stem + ".contract.json"), os.path.join(d, stem + ".flow.json")
        write_json(cp, c)
        write_json(fp, f)
        for nm, x in g.items():
            write_json(os.path.join(d, "figures", nm + ".json"), x)
        rej = []
        if bled("contract", "check", cp)[0] != 0:
            rej.append("contract")
        if bled("flow", "check", cp, fp)[0] != 0:
            rej.append("flow")
        if bled("conform", cp, fp, os.path.join(W, "w", stem + ".mouth.blex"), "--names", names, "--exprno", os.path.join(W, "w", stem + ".exprno.json"))[0] != 0:
            rej.append("conform")
        allc = [os.path.join(d, stem + ".contract.json") if s == stem else os.path.join(HERE, s + ".contract.json") for s in stems]
        if bled("figures", "check", "--figures", os.path.join(d, "figures"), *allc)[0] != 0:
            rej.append("figures")
        cd = os.path.join(d, "set")
        os.makedirs(cd, exist_ok=True)
        for s in stems:
            for ext in (".contract.json", ".flow.json"):
                shutil.copy(os.path.join(d if s == stem else HERE, s + ext), os.path.join(cd, s + ext))
            for ext in (".mouth.blex", ".exprno.json"):
                shutil.copy(os.path.join(W, "w", s + ext), os.path.join(cd, s + ext))
        shutil.copy(names, os.path.join(cd, "lib.names.json"))
        rc, out = bled("chain", "build", cd, "--out", os.path.join(d, "store"), "--figures", os.path.join(d, "figures"), "--lib", os.path.join(W, "lib.blex"))
        if rc != 0 or "rejected 0" not in out:
            rej.append("chain")
        if intended is None:
            if rej:
                print("ERROR control rejected by " + ",".join(rej))
                return 2
            print("PASS unmodified project")
            continue
        results.append((name, intended, rej))
        tag = "HOLE " if not rej else ("OK   " if intended in rej else "OTHER")
        print("%s %s | aimed at %s | rejected by: %s" % (tag, name, intended, ",".join(rej) or "none"))
    # a mouth with one flipped byte (the binary itself is wrong)
    stem = stems[5]
    mp = os.path.join(W, "w", stem + ".mouth.blex")
    raw = bytearray(Path(mp).read_bytes())
    for pos in (len(raw) // 2, len(raw) - 40):
        b2 = bytearray(raw)
        b2[pos] ^= 0x01
        d = os.path.join(T, "bin%d" % pos)
        os.makedirs(d, exist_ok=True)
        p2 = os.path.join(d, stem + ".mouth.blex")
        Path(p2).write_bytes(b2)
        rc, out = bled("conform", os.path.join(HERE, stem + ".contract.json"), os.path.join(HERE, stem + ".flow.json"), p2, "--names", names,
                       "--exprno", os.path.join(W, "w", stem + ".exprno.json"))
        name = "06 start: one bit flipped in the mouth binary at byte %d" % pos
        results.append((name, "conform", ["conform"] if rc != 0 else []))
        print("%s %s | aimed at conform | rejected by: %s" % ("OK   " if rc != 0 else "HOLE ", name, "conform" if rc != 0 else "none"))
    built = [r for r in results if r[2] is not None]
    hit = sum(1 for r in built if r[1] in r[2])
    anyr = sum(1 for r in built if r[2])
    print("TOTAL faults %d: rejected by the stage aimed at %d, rejected by some stage %d, by no stage %d (HOLE), not built %d" %
          (len(results), hit, anyr, len(built) - anyr, len(results) - len(built)))
    return 0 if hit == len(results) and results else 1


if __name__ == "__main__":
    sys.exit(main())
