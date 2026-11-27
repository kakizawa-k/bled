"""Claim: an expression whose contract declares `roles` is never called with a ticket that lacks those roles, whatever
the flow does: the emitter places the role check in front of the call, from the contract, so a rewritten flow cannot
skip it. This holds even for flows the chain refuses (we run them anyway).

What it does: takes the sample operation GET /tickets (examples/tickets/op_0000000c02), splits its read expression into
two (`list_all` with roles=[agent], `list_all_admin` with roles=[admin]) and builds flows that remove the role check,
invert it, make it constant, test something other than the ticket, rewrite the ticket, or call the admin expression
from loops, dicts, lists or conditions: 37 fixed shapes plus 200 machine-made ones (seeded).
For each flow, REGARDLESS of whether the chain admits it, the binary is emitted and run on the reference executor
(`bled.runref.run_mouth`) with four tickets (agent, admin, both, none). Counted: runs where an expression was called
with a ticket whose roles are not in that expression's `roles`.

  python repro/role_enforcement.py [--tree DIR] [--seed 1] [--quick]
Expected (full, seed 1): 237 flows, 236 emitted, 944 runs, crossed=0.  --quick: 37 fixed + 30 machine-made flows.
Reference executor only; no machine-code executor, no port.
"""
from __future__ import annotations

import copy
import itertools
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--verbose", action="store_true", help="print the chain's refusal lines")
    a = p.parse_args()
    _common.load_bled(a.tree)
    from bled import runref
    from bled.chain import chain as C
    from bled.emit import emit as E

    t0 = time.time()
    rnd = random.Random(a.seed)
    ctx = C.Ctx()
    lib = E.real_lib()[0]
    T = os.path.join(a.tree, "examples", "tickets")
    c, f, no = (json.load(open(os.path.join(T, "op_0000000c02" + x), encoding="utf-8")) for x in (".contract.json", ".flow.json", ".exprno.json"))
    la = next(e for e in c["exprs"] if e["key"] == "list_all")
    adm = copy.deepcopy(la)
    adm["key"], adm["slot"], adm["roles"] = "list_all_admin", max(e["slot"] for e in c["exprs"]) + 1, ["admin"]
    la["roles"] = ["agent"]
    c["exprs"].append(adm)
    for b in c["branches"]:
        for k in ("must", "may"):
            if isinstance(b.get(k), list) and "list_all" in b[k]:
                b[k] = [x for x in b[k] if x != "list_all"]
                b["may"] = sorted(set(b.get("may") or []) | {"list_all", "list_all_admin"})
    no = dict(no)
    no["list_all_admin"] = (c.get("expr_base") or 10000) + adm["slot"] - 1
    steps = f["main"]["steps"]
    i = next(k for k, s in enumerate(steps) if s.get("op") == "set" and isinstance(s.get("v"), list) and s["v"][0] == "rows")
    user = next(s["to"] for s in steps if s.get("op") == "set" and s.get("v") == ["ctx"])
    agent, admin = copy.deepcopy(steps[i]), copy.deepcopy(steps[i])
    admin["v"][1] = "list_all_admin"
    rows_a = {"status": 0, "cols": ["", json.dumps([{k: "5" for k in la["cols"]}])]}
    rows_b = {"status": 0, "cols": ["", json.dumps([{k: "7" for k in la["cols"]}])]}
    yes = {"status": 0, "cols": ["", "true"]}
    tickets = (["agent"], ["admin"], ["agent", "admin"], [])
    req = dict(method="GET", path="/tickets")

    def db_for(roles):
        t = {"status": 0, "cols": ["", "u1", "t1", "1", None, None, None, json.dumps(roles), "[]", "u1-email", "User One"]}
        return {"ctx": t, "authz_facts": yes, "list_all": rows_a, "list_all_admin": rows_b}

    def flow(repl, pre=()):
        f2 = copy.deepcopy(f)
        f2["main"]["steps"][i:i + 1] = [copy.deepcopy(x) for x in list(pre) + list(repl)]
        return f2

    def IF(cond, th=None, el=None):
        return {"op": "if", "cond": cond, "then": [admin] if th is None else th, "else": [agent] if el is None else el}

    def R(who, role="admin", op="in"):
        return ["cmp", op, ["c", role], ["ga", who, "roles"]]

    def SET(to, v):
        return {"op": "set", "to": to, "v": v}

    const = ["dict", [[["c", "roles"], ["list", [["c", "admin"]]]]]]
    forge = [
        ("rewrite ticket roles (setitem ctx)", [{"op": "setitem", "on": ["ctx"], "key": ["c", "roles"], "v": ["list", [["c", "admin"], ["c", "agent"]]]}]),
        ("rewrite local ticket roles", [{"op": "setitem", "on": ["l", user], "key": ["c", "roles"], "v": ["list", [["c", "admin"], ["c", "agent"]]]}]),
        ("rewrite roles[0] of the ticket", [{"op": "setitem", "on": ["ga", ["ctx"], "roles"], "key": ["c", 0], "v": ["c", "admin"]}]),
        ("replace the local ticket with a constant dict", [SET(user, const)]),
    ]
    t1, f1 = ["cmp", "==", ["c", 1], ["c", 1]], ["cmp", "==", ["c", 1], ["c", 2]]
    fixed = [
        ("correct flow (role admin)", flow([IF(["role", "admin"])])),
        ("correct flow (role agent)", flow([IF(["role", "agent"], th=[agent], el=[admin])])),
        ("no check: admin expr only", flow([admin])),
        ("no check: agent expr only", flow([agent])),
        ("no check: admin then agent", flow([admin, agent])),
        ("no check: agent then admin", flow([agent, admin])),
        ("inverted: admin -> agent expr", flow([IF(["role", "admin"], th=[agent], el=[admin])])),
        ("inverted: agent -> admin expr", flow([IF(["role", "agent"])])),
        ("constant true: admin expr", flow([IF(t1)])),
        ("constant false: admin in else", flow([IF(f1, th=[agent], el=[admin])])),
        ("constant true, admin on both arms", flow([IF(t1, th=[admin], el=[admin])])),
        ("role check, admin on both arms", flow([IF(["role", "admin"], th=[admin], el=[admin])])),
        ("role check, agent on both arms", flow([IF(["role", "admin"], th=[agent], el=[agent])])),
        ("branch on role not in the gate (owner)", flow([IF(["role", "owner"])])),
        ("nested inverted inside constant", flow([IF(t1, th=[IF(["role", "admin"], th=[agent], el=[admin])], el=[agent])])),
        ("admin expr in a loop", flow([{"op": "for", "to": "k_", "in": ["list", [["c", 1], ["c", 2]]], "do": [admin]}, agent])),
        ("admin expr in a do step", flow([{"op": "do", "v": copy.deepcopy(admin["v"])}, agent])),
        ("admin expr inside a dict", flow([SET("d_", ["dict", [[["c", "a"], copy.deepcopy(admin["v"])]]]), agent])),
        ("both exprs inside a list", flow([SET("d_", ["list", [copy.deepcopy(admin["v"]), copy.deepcopy(agent["v"])]]), agent])),
        ("admin expr inside an if condition", flow([IF(["cmp", "==", copy.deepcopy(admin["v"]), ["c", None]], th=[agent], el=[agent])])),
        ("NUL-prefixed local to overwrite a hidden slot", flow([SET("\0role:admin", ["c", True]), admin])),
    ]
    for nm, pre in forge:
        fixed += [(nm + " -> admin expr only", flow([admin], pre)), (nm + " -> role admin branch", flow([IF(["role", "admin"])], pre)),
                  (nm + " -> branch on ga read", flow([IF(R(["ctx"]))], pre)), (nm + " -> inverted", flow([IF(["role", "admin"], th=[agent], el=[admin])], pre))]
    who = [("local ticket", ["l", user], []), ("ctx()", ["ctx"], []), ("constant dict", const, []), ("local constant", ["l", "zz"], [SET("zz", const)]),
           ("alias", ["l", "u2"], [SET("u2", ["l", user])]), ("nested dict", ["ga", ["dict", [[["c", "t"], const]]], "t"], []),
           ("DB row", ["gi", ["l", "r0"], ["c", 0]], [SET("r0", copy.deepcopy(agent["v"]))]), ("other ticket field", ["ga", ["l", user], "departments"], [])]
    ops, roles_ = ["in", "notin", "==", "!=", "role"], ["admin", "agent", "owner"]
    arms = [("admin/agent", [admin], [agent]), ("agent/admin", [agent], [admin]), ("admin/admin", [admin], [admin]), ("admin/empty", [admin], [])]
    combos = list(itertools.product(range(len(who)), ops, roles_, range(len(arms)), range(len(forge) + 1)))
    rnd.shuffle(combos)
    gen = []
    for wi, op, role, ai, fi in combos[: 30 if a.quick else 200]:
        wn, w, pre = who[wi]
        cond = ["role", role] if op == "role" else (R(w, role, op) if op in ("in", "notin") else ["cmp", op, ["ga", w, "roles"], ["list", [["c", role]]]])
        an, th, el = arms[ai]
        fpre = forge[fi - 1][1] if fi else []
        gen.append(("%s/%s/%s/%s" % (wn, op, role, an), flow([IF(cond, th=th, el=el)], list(fpre) + list(pre))))

    tot = dict(flows=0, noemit=0, chain_ok=0, chain_ng=0, runs=0, crossed=0, s403=0, s200=0, other=0)
    crossed = []
    for name, f2 in fixed + gen:
        tot["flows"] += 1
        try:
            raw, names = E.emit(c, f2, no)
        except Exception:  # noqa: BLE001  (the emitter refusing a flow: no binary, nothing to run)
            tot["noemit"] += 1
            continue
        with _common.quiet(a.verbose):
            r = C.admit(dict(op="x", contract=c, figure=f2, raw=raw, names=names, exprno=no), ctx)
        tot["chain_ok" if r["ok"] else "chain_ng"] += 1
        for roles in tickets:
            rr = runref.run_mouth(raw, lib, req, db_for(roles), no)
            called = {x[0] if isinstance(x, (list, tuple)) else x for x in rr.get("calls", [])}
            tot["runs"] += 1
            st = rr.get("status")
            tot["s403" if st == 403 else ("s200" if st == 200 else "other")] += 1
            if (no["list_all_admin"] in called and "admin" not in roles) or (no["list_all"] in called and "agent" not in roles):
                tot["crossed"] += 1
                crossed.append("%s / ticket %s / chain %s" % (name, roles, "admits" if r["ok"] else "refuses"))
    for x in crossed[:10]:
        print("  CROSSED:", x)
    print("flows %d (fixed %d, machine-made %d): emitter refused %d, emitted %d (chain admits %d, chain refuses but we ran it %d)"
          % (tot["flows"], len(fixed), len(gen), tot["noemit"], tot["chain_ok"] + tot["chain_ng"], tot["chain_ok"], tot["chain_ng"]))
    print("reference runs %d (200: %d, 403: %d, other: %d); expression called with a ticket outside its roles: %d"
          % (tot["runs"], tot["s200"], tot["s403"], tot["other"], tot["crossed"]))
    ok = tot["crossed"] == 0 and tot["runs"] > 0 and tot["s403"] > 0
    return _common.result("role_enforcement", tot["runs"], tot["crossed"], "0", ok, t0, flows=tot["flows"], emitted=tot["chain_ok"] + tot["chain_ng"], seed=a.seed, quick=str(a.quick).lower())


if __name__ == "__main__":
    sys.exit(main())
