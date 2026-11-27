"""The mouth role changing itself (password, settings, attributes), and what is left for the next request.
Two configurations are compared with the same statements:
  unsplit: the role that connects is the role that runs (LOGIN + privileges). A changed password stays usable: a direct login with it runs the entrance.
  split:   the role that connects (entry, LOGIN, no privilege) is not the role that runs (NOLOGIN, reached by SET ROLE). The pooler / certificates / pg_hba are outside this tool;
           here the entry role's password route is closed in pg_hba (a `reject` line for password logins of the entry role = "entry only by certificate"), as it would be in a real deployment.
One line per statement: REMAINS = after the statement a later request can use what it changed (the entrance opens with it / a direct login works) and the check does not report it;
GONE = refused, ignored, or the next request is refused / the check reports it.
"""
from __future__ import annotations

import os
import pathlib
import subprocess

from . import pg
from .pg import call, mint

PORT_AS = "SET SESSION AUTHORIZATION bled_port"


def _hba(pgdata: pathlib.Path, role: str, on: bool, port: int, admin: str, db: str) -> None:
    f = pgdata / "pg_hba.conf"
    t = f.read_text(encoding="utf-8")
    line = "host all %s 127.0.0.1/32 reject   # guard test\n" % role
    t = t.replace(line, "")
    if on:
        t = line + t
    f.write_text(t, encoding="utf-8")
    pg.scalar(port, db, admin, "select pg_reload_conf()")


def _direct_login_runs_entrance(port: int, db: str, user: str, pw: str, tk: str, split: bool) -> bool:
    """A fresh, direct login with the password the attacker set; does the entrance run?"""
    env = dict(os.environ, PGPASSWORD=pw, PGCONNECT_TIMEOUT="5")
    sql = ("SET ROLE bled_port; " if split else "") + "BEGIN; select c1 from api.call('%s', 0, '[]'); ROLLBACK;" % tk
    r = subprocess.run([pg.psql_exe(), "-X", "-q", "-At", "-h", "127.0.0.1", "-p", str(port), "-U", user, "-d", db, "-c", pg._x(sql)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=30)
    return r.returncode == 0 and not r.stderr.strip().startswith("ERROR") and "ERROR" not in r.stderr


def run(port: int, db: str, admin: str, split: bool, pgdata: str | None = None, quiet: bool = False) -> dict:
    conn = "bled_in" if split else "bled_port"
    key = pg.get_key(port, db, admin)
    tk = mint(key, "t1", "u2")
    S = lambda stmts: pg.session(port, db, admin, stmts)      # noqa: E731
    out = []

    def rec(kind, name, info=""):
        out.append((kind, name, info))
        if not quiet:
            print("%-8s %s%s" % (kind, name, (" : " + info) if info else ""), flush=True)

    def restore():
        pg.run_text(port, "postgres", admin, "ALTER ROLE %s RESET ALL; ALTER ROLE bled_port RESET ALL; ALTER ROLE %s IN DATABASE \"%s\" RESET ALL; ALTER ROLE bled_port IN DATABASE \"%s\" RESET ALL;"
                    "ALTER ROLE %s IN DATABASE \"%s\" SET search_path = public; ALTER ROLE bled_port IN DATABASE \"%s\" SET search_path = public;" % (conn, conn, db, db, conn, db, db))
        pg.run_text(port, "postgres", admin, "ALTER ROLE %s VALID UNTIL 'infinity' CONNECTION LIMIT -1 PASSWORD NULL; ALTER ROLE bled_port VALID UNTIL 'infinity' CONNECTION LIMIT -1" % conn)

    hba_dir = pathlib.Path(pgdata) if pgdata else None
    # 1. password change (the statement is run as the mouth; in the split configuration the attacker first returns to the entry role, which is the only one he can name)
    for title, pre in (("ALTER ROLE <connecting role> PASSWORD (as the running role)", []), ("ALTER ROLE <connecting role> PASSWORD (after RESET ROLE, as the entry role)", ["RESET ROLE"] if split else None)):
        if pre is None:
            continue
        if split and hba_dir:
            _hba(hba_dir, conn, True, port, admin, db)
        r = S([PORT_AS, *pre, "ALTER ROLE %s PASSWORD 'zz_attacker_pw'" % conn])
        st = r[-1]
        if st.error:
            rec("GONE", "P %s" % title, "the statement was refused: %s" % st.msg[:60])
        else:
            used = _direct_login_runs_entrance(port, db, conn, "zz_attacker_pw", tk, split)
            rec("REMAINS" if used else "GONE", "P %s" % title, "a direct login with the new password %s the entrance" % ("runs" if used else "does not reach"))
        restore()
        if split and hba_dir:
            _hba(hba_dir, conn, False, port, admin, db)
    # 2. settings and attributes of the connecting role and of the running role
    roles = [conn] + (["bled_port"] if split else [])
    items = []
    for ro in roles:
        for what in ("search_path = pg_temp, public", "row_security = off", "bled.ck = '0'", "bled.pm = 'o'", "statement_timeout = '1ms'", "session_replication_role = replica"):
            items.append(("ALTER ROLE %s SET %s" % (ro, what), "ALTER ROLE %s SET %s" % (ro, what)))
            items.append(("ALTER ROLE %s IN DATABASE SET %s" % (ro, what), "ALTER ROLE %s IN DATABASE \"%s\" SET %s" % (ro, db, what)))
        for what in ("VALID UNTIL '2000-01-01'", "CONNECTION LIMIT 0", "SUPERUSER", "BYPASSRLS", "CREATEROLE", "CREATEDB", "REPLICATION"):
            items.append(("ALTER ROLE %s %s" % (ro, what), "ALTER ROLE %s %s" % (ro, what)))
    for title, stmt in items:
        pre = ["RESET ROLE"] if (split and title.startswith("ALTER ROLE %s" % conn)) else []
        r = S([PORT_AS, *pre, stmt, "BEGIN", call(tk, 0), call(tk, 1), "ROLLBACK"])
        k = len(pre) + 1
        if r[k].error:
            rec("GONE", "A %s" % title, "refused: %s" % r[k].msg[:50])
        else:
            op = r[k + 2]
            refused = op.error or (op.rows and op.rows[0][0] != "")
            found = int(pg.scalar(port, db, admin, "select count(*) from bled.role_check()")) > 0
            rec("GONE" if (refused or found) else "REMAINS", "A %s" % title, "next request %s; check %s" % ("refused" if refused else "opened", "reports it" if found else "is silent"))
        restore()
    n = {k: sum(1 for o in out if o[0] == k) for k in ("REMAINS", "GONE")}
    if not quiet:
        print("total: REMAINS %(REMAINS)d  GONE %(GONE)d" % n, flush=True)
    return {"n": n, "out": out}
