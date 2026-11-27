"""python -m bled.guard <install|check|attack|selfmod|gen-checks|drift-test> --port N --db NAME [--admin ROLE] [--product DIR]

  install     create the roles and the database (recreated), load core -> product -> generated rules -> key -> seal, then check
  check       sealed net, mouth role findings, places where the guard reads state the mouth can write (all must be 0)
  attack      attacks as the mouth role in the example world (exit 1 on any RED); --mutants also runs cores with one check removed each (all must be caught)
  gen-checks  print the rule table made from the contracts
The admin role needs to be able to create databases and roles (a superuser). Credentials come from the usual libpq places (PGPASSWORD, PGPASSFILE)."""
from __future__ import annotations

import argparse
import sys

from . import attack, gen_checks, install, pg


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "drift-test":
        from . import drift_test
        r = drift_test.run()
        return 0 if not r["passed_after"] else 1
    if argv and argv[0] == "gen-checks":
        return gen_checks.main(argv[1:])
    ap = argparse.ArgumentParser(prog="python -m bled.guard", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["install", "check", "attack", "selfmod"])
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--admin", default="postgres")
    ap.add_argument("--product", default=None, help="directory with contracts, world.sql and db/product.sql (default: examples/notes)")
    ap.add_argument("--strip", action="store_true", help="attack: also run the same attacks against a database with the privilege net removed (must find RED = the attacks are not empty)")
    ap.add_argument("--trace", action="store_true", help="attack: after every attack, say which part of the guard's state moved (finds attacks that leave something behind)")
    ap.add_argument("--mutants", action="store_true", help="attack: also run cores with one check removed each")
    ap.add_argument("--recreate", action="store_true", help="install: if the database exists and carries this tool's mark, drop it and build it again (never without the mark)")
    ap.add_argument("--split", action="store_true", help="split configuration: the role that connects (--entry-role, LOGIN, no privilege) is not the role that runs (--port-role, NOLOGIN, reached by SET ROLE)")
    ap.add_argument("--pgdata", default=None, help="selfmod, split: data directory of the test cluster (a reject line for the entry role is added to pg_hba.conf during the test and removed after)")
    ap.add_argument("--owner-role", default="bled_owner")
    ap.add_argument("--exec-role", default="bled_exec")
    ap.add_argument("--port-role", default="bled_port")
    ap.add_argument("--entry-role", default="bled_in")
    ap.add_argument("--guard-schema", default="bled", help="schema of the guard's tables and functions")
    ap.add_argument("--api-schema", default="api", help="schema of the entrance function")
    a = ap.parse_args(argv)
    pg.set_names(a.owner_role, a.exec_role, a.port_role, a.entry_role, a.split, a.guard_schema, a.api_schema)
    if a.cmd == "install":
        r = install.install(a.port, a.db, a.admin, a.product, split=a.split, recreate=a.recreate)
        print("installed %s; check: %s" % (a.db, r))
        return 0 if r["ok"] else 1
    if a.cmd == "check":
        r = install.check(a.port, a.db, a.admin, a.product)
        print("check: %s" % {k: v for k, v in r.items() if k != "drift_lines"})
        for ln in r.get("drift_lines", [])[:30]:
            print("  drift: " + ln)
        return 0 if r["ok"] else 1
    if a.cmd == "selfmod":
        from . import attack3
        r = attack3.run(a.port, a.db, a.admin, a.split, a.pgdata)
        return 0 if (r["n"]["REMAINS"] == 0) == a.split or not a.split else 1
    r = attack.run(a.port, a.db, a.admin, trace=a.trace)
    rc = 0 if r["ok"] else 1
    if a.strip:
        s = attack.run_stripped(a.port, a.db, a.admin, a.product)
        print("stripped net: RED %d  SAFE %d  CTRL %d  BROKEN %d  (RED > 0 expected)" % (s["n"]["RED"], s["n"]["SAFE"], s["n"]["CTRL"], s["n"]["BROKEN"]))
        rc = rc or (0 if s["n"]["RED"] > 0 else 1)
    if a.mutants:
        m = attack.run_mutants(a.port, a.db + "_mut", a.admin, a.product)
        missed = [k for k, v in m.items() if not v["caught"]]
        print("mutants: %d of %d caught%s" % (len(m) - len(missed), len(m), ("; NOT caught: " + ", ".join(missed)) if missed else ""))
        rc = rc or (1 if missed else 0)
    return rc


if __name__ == "__main__":
    sys.exit(main())
