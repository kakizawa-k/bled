# -*- coding: utf-8 -*-
"""TK3: the database-side guard against contract faults. A database made by `python -m bled demo --example tickets --work W` (guard installed from
the tickets contracts and db/product.sql) is asked, with `bled.guard.install.check`, whether it still matches contracts into which one fault was put.
The fault is in the contract only (the database was built from the good ones), so any difference is found by the guard's drift check.
Usage: PGPASSWORD=<admin password of that database> python examples/tickets/run_guard.py PORT DB ADMIN
It only reads the database (the check does not write). Exit code 1 if a fault is not found."""
import copy
import glob
import json
import os
import shutil
import sys
import tempfile

from bled.guard import install

HERE = os.path.dirname(os.path.abspath(__file__))


def J(p):
    return json.load(open(p, encoding="utf-8"))


def op(c, stem):
    return [x for x in c if x["id"].endswith(stem)][0]


def x(c, key):
    return [e for e in c["exprs"] if e["key"] == key][0]


FAULTS = [
    ("none (the good contracts)", None, None),
    ("12 stats: the authz SQL names another role than the gate", "c0c", lambda c: x(c, "authz_facts").__setitem__("sql", ["select bled.has_role(array['requester'])::text as g2"])),
    ("08 reopen: the admin-only gate widened to agent+admin in the contract", "c08", lambda c: [g for g in c["gates"] if g["kind"] == "role"][0].__setitem__("roles", ["agent", "admin"])),
    ("11 delete: delete_ticket loses its after", "c0b", lambda c: x(c, "delete_ticket").__setitem__("after", [])),
    ("06 start: idempotency changed to none", "c06", lambda c: c.__setitem__("idempotency", {"mode": "none"})),
    ("05 assign: the expression no longer enforces the role gate", "c05", lambda c: x(c, "set_assignee").__setitem__("enforces", [])),
    ("03 create: the audit expression loses its audit kind", "c03", lambda c: x(c, "audit_ticket_create").__setitem__("audit_emit", [])),
]


def main():
    port, db, admin = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    bad = 0
    for name, stem, fn in FAULTS:
        d = tempfile.mkdtemp(prefix="tk_guard_")
        try:
            for f in glob.glob(os.path.join(HERE, "op_*.contract.json")) + glob.glob(os.path.join(HERE, "op_*.exprno.json")):
                shutil.copy(f, d)
            shutil.copy(os.path.join(HERE, "world.sql"), d)
            os.makedirs(os.path.join(d, "db"))
            shutil.copy(os.path.join(HERE, "db", "product.sql"), os.path.join(d, "db"))
            if fn:
                p = os.path.join(d, "op_0000000%s.contract.json" % stem)
                c = J(p)
                fn(c)
                json.dump(c, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            try:
                lines = install.drift(port, db, admin, d)
            except Exception as e:      # the guard refuses to build the rules from the contracts at all
                lines = ["REFUSED while reading the contracts: %s" % str(e)[:160]]
            found = bool(lines)
            ok = (not found) if fn is None else found
            bad += not ok
            print("%s %s -> guard %s %s" % ("PASS" if ok else "FAIL", name, "reports %d difference(s)" % len(lines) if found else "reports none", "| " + lines[0][:150] if lines else ""))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print("TOTAL faults %d, not found by the guard %d" % (len(FAULTS) - 1, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
