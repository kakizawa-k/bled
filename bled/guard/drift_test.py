"""Red -> green for the contract / database agreement: change one field of one expression of one contract at a time (machine enumerated) and see whether the guard notices.
'Before' = the rule fields the guard compared before (kind, req, rr, mx, binds, aud, akinds, emit) and nothing else; 'after' = all fields of install.FIELDS + the role lint (what guard check compares now).
A change is noticed when the rules generated from the changed contract differ from the ones the database holds (= the ones generated from the original), or when generation refuses."""
from __future__ import annotations

import copy
import json
import pathlib
import shutil
import tempfile

from . import gen_checks, install

OLD = ("kind", "req", "rr", "mx", "binds", "akinds", "emit", "aud")


def mutations(contracts):
    """Yield (name, mutated contracts list)."""
    for ci, (c, no) in enumerate(contracts):
        def mk(fn):
            cs = copy.deepcopy(contracts)
            fn(cs[ci][0])
            return cs
        for ei, e in enumerate(c["exprs"]):
            tag = "%s/%s" % (c["id"], e["key"])
            for j, a in enumerate(e.get("after") or []):
                yield "%s: drop after[%d] (%s)" % (tag, j, a.get("expr")), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["after"].pop(j))
                if "col" in a:
                    yield "%s: after[%d].eq changed" % (tag, j), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["after"][j].__setitem__("eq", str(x["exprs"][ei]["after"][j].get("eq", "")) + "_x"))
                else:
                    yield "%s: after[%d].rows %s" % (tag, j, a.get("rows")), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["after"][j].__setitem__("rows", not x["exprs"][ei]["after"][j].get("rows")))
            for j, a in enumerate(e.get("after_any") or []):
                yield "%s: drop after_any[%d] (%s)" % (tag, j, a.get("expr")), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["after_any"].pop(j))
            yield "%s: max_calls + 1" % tag, mk(lambda x, ei=ei: x["exprs"][ei].__setitem__("max_calls", int(x["exprs"][ei].get("max_calls", 1)) + 1))
            yield "%s: max_rows + 1" % tag, mk(lambda x, ei=ei: x["exprs"][ei].__setitem__("max_rows", int(x["exprs"][ei].get("max_rows", 0)) + 1))
            if e["rw"] in ("r", "w"):
                yield "%s: read <-> write" % tag, mk(lambda x, ei=ei: x["exprs"][ei].__setitem__("rw", "w" if x["exprs"][ei]["rw"] == "r" else "r"))
            for j, a in enumerate(e.get("audit_need") or []):
                yield "%s: drop audit_need %s" % (tag, a), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["audit_need"].pop(j))
            for j, a in enumerate(e.get("audit_emit") or []):
                yield "%s: drop audit_emit %s" % (tag, a), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["audit_emit"].pop(j))
            for j, a in enumerate(e.get("roles") or []):
                yield "%s: drop role %s" % (tag, a), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["roles"].pop(j))
            for j, a in enumerate(e.get("args") or []):
                src = a.get("src") or {}
                if src.get("ticket") or "const" in src or src.get("null") is True or "expr" in src:
                    yield "%s: argument %s bind loosened to input" % (tag, a.get("name")), mk(lambda x, ei=ei, j=j: x["exprs"][ei]["args"][j].__setitem__("src", {"input": "query.x"}))
        for gi, gt in enumerate(c.get("gates") or []):
            if gt.get("kind") == "role":
                yield "%s: role gate %s gets one more role" % (c["id"], gt["key"]), mk(lambda x, gi=gi: x["gates"][gi]["roles"].append("member"))
                yield "%s: role gate %s loses its roles" % (c["id"], gt["key"]), mk(lambda x, gi=gi: x["gates"][gi].__setitem__("roles", []))
        idem = (c.get("idempotency") or {}).get("mode")
        if idem and idem != "none":
            yield "%s: idempotency %s -> none" % (c["id"], idem), mk(lambda x: x["idempotency"].__setitem__("mode", "none"))


def signature(cs, fields, full=False):
    rows = gen_checks.build(cs)
    sig = {n: {f: json.loads(json.dumps(r[f])) for f in fields} for n, r in rows.items()}
    if full:      # the expression bodies and the role gate too
        sig = (sig, gen_checks.build_exprs(cs), gen_checks.gate_fn_sql(cs))
    return sig


def body_mutants(port: int, db: str, admin: str, product: str | None = None) -> dict:
    """Change the body of one expression in the DATABASE at a time (every expression of the contracts x every mutator that changes the text); guard check must see each.
    The original body is put back after each try."""
    from . import pg
    cs = gen_checks.load(pathlib.Path(product) if product else gen_checks.default_product())
    mutators = (lambda s: s + " ", lambda s: s.replace("bled.tenant()", "'t1'", 1), lambda s: s.replace("$1->>1", "$1->>2", 1), lambda s: s.replace("now()", "now() + interval '1 second'", 1),
                lambda s: s.replace("returning 1", "returning 2", 1), lambda s: s.replace("select", "select 0 as z0, ", 1) if s.startswith("select") else s.replace("select", "select 1 as z0, ", 1))
    n = missed = 0
    miss = []
    for no, e in sorted(gen_checks.build_exprs(cs).items()):
        for mi, m in enumerate(mutators):
            new = m(e["sql"])
            if new == e["sql"]:
                continue
            n += 1
            pg.run_text(port, db, admin, "UPDATE bled.exprs SET sql = $b$%s$b$ WHERE query_no = %d" % (new, no))
            try:
                found = install.check(port, db, admin, product)["contract_drift"] > 0
            finally:
                pg.run_text(port, db, admin, "UPDATE bled.exprs SET sql = $b$%s$b$ WHERE query_no = %d" % (e["sql"], no))
            if not found:
                missed += 1
                miss.append("%d/m%d" % (no, mi))
    return dict(total=n, missed=missed, which=miss)


def run(product: str | None = None, quiet: bool = False) -> dict:
    base_cs = gen_checks.load(pathlib.Path(product) if product else gen_checks.default_product())
    base_new = signature(base_cs, install.FIELDS, True)
    base_old = signature(base_cs, OLD)
    n = old_ok = new_ok = 0
    missed_new = []
    for name, cs in mutations(base_cs):
        n += 1
        try:
            s_old, s_new, bad = signature(cs, OLD), signature(cs, install.FIELDS, True), gen_checks.lint(cs)
        except Exception:      # noqa: BLE001  (generation refuses = noticed)
            old_ok += 1
            new_ok += 1
            continue
        o, nn = s_old != base_old, (s_new != base_new) or bool(bad)
        old_ok += o
        new_ok += nn
        if not nn:
            missed_new.append(name)
    r = dict(total=n, passed_before=n - old_ok, passed_after=n - new_ok, missed=missed_new)
    if not quiet:
        print("contract changes tried: %d; not noticed before: %d; not noticed now: %d" % (n, n - old_ok, n - new_ok))
        for m in missed_new[:20]:
            print("  not noticed: " + m)
    return r


def against_database(port: int, db: str, admin: str, product: str | None = None) -> list[tuple[str, int]]:
    """Three changes from the report, checked against the installed database: copy the contracts, change one, run guard check with the copy."""
    src = pathlib.Path(product) if product else gen_checks.default_product()
    cases = []
    for name, mut in (("role gate: admin -> admin + member", lambda c: [g["roles"].append("member") for g in c["gates"] if g.get("kind") == "role"]),
                      ("an expression's `after` dropped", lambda c: [e["after"].clear() for e in c["exprs"] if e["rw"] == "w" and e.get("after")]),
                      ("idempotency key -> none", lambda c: c["idempotency"].__setitem__("mode", "none") if c["idempotency"]["mode"] == "key" else None)):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="bled-drift-"))
        try:
            for f in src.glob("*.json"):
                shutil.copy(f, tmp / f.name)
            for f in tmp.glob("*.contract.json"):
                c = json.loads(f.read_text(encoding="utf-8"))
                mut(c)
                f.write_text(json.dumps(c), encoding="utf-8")
            try:
                r = install.check(port, db, admin, str(tmp))
                cases.append((name, r["contract_drift"]))
            except ValueError:
                cases.append((name, -1))      # generation refuses (the lint)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return cases
