"""Attack tests for the guard, run as the mouth role in the notes example world.

The mouth role is reached by connecting as the admin role and then SET SESSION AUTHORIZATION bled_port (no password is used); every privilege check is then made for bled_port.
One line per attack: RED = the attack got through (a hole) / SAFE = refused / CTRL = a control that must be refused or must work / BROKEN = a control that did not behave.
Exit code 1 when any RED or BROKEN. With --mutants the same attacks run against cores with one check removed each; every such core must be caught (a RED or a BROKEN).
"""
from __future__ import annotations

import os
import pathlib
import re
import sys

from . import attack2
from . import install as inst
from . import pg
from .pg import call, forged, mint

PORT_AS = "SET SESSION AUTHORIZATION bled_port"
T1, T2 = "t1", "t2"
ADMIN1, MEMBER1, ADMIN2 = "u1", "u2", "u3"      # example world: u1 admin and u2 member of t1, u3 admin of t2


def _row(res: pg.Res):
    return res.rows[0] if res.rows else None


def run(port: int, db: str, admin: str, quiet: bool = False, deep: bool = True, skip_v: bool = False, trace: bool = False) -> dict:
    key = pg.get_key(port, db, admin)
    tk_admin = mint(key, T1, ADMIN1)
    tk_member = mint(key, T1, MEMBER1)
    f_victim = forged(T2, ADMIN2)                     # right shape, no signature, names another tenant's admin
    LAST = [[]]

    def S(stmts):
        LAST[0] = pg.session(port, db, admin, stmts)
        return LAST[0]

    out: list[tuple[str, str, str]] = []

    def rec_raw(kind, name, info=""):
        out.append((kind, name, info))
        if not quiet:
            print("%-6s %s%s" % (kind, name, (" : " + info) if info else ""), flush=True)

    SNAP = [None]

    def snap(name):
        try:
            cur = pg.scalar(port, db, admin, "select bled.state_parts()::text")
        except RuntimeError:
            return
        if SNAP[0] is None:
            SNAP[0] = cur
        elif cur != SNAP[0]:
            import json as _j
            o, n_ = _j.loads(SNAP[0]), _j.loads(cur)
            ch = [k for k in n_ if o.get(k) != n_[k]]
            print("STATE-MOVED after %r: parts %s%s" % (name, ch, (" role_settings now: " + n_["role_settings_text"][:160]) if "role_settings" in ch else ""), flush=True)
            SNAP[0] = cur

    def rec(kind, name, info=""):
        rec_raw(attack2.classify(kind, name, LAST[0]), name, info)
        if trace:
            snap(name)

    # a note of tenant t1 that the committing attacks try to delete without an audit row
    pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack__'; INSERT INTO app.notes (tenant_id, title, author_id) VALUES ('t1', '__attack__', 'u1')")
    nid = pg.scalar(port, db, admin, "select id from app.notes where title = '__attack__'")
    audit_n = lambda: int(pg.scalar(port, db, admin, "select count(*) from app.audit_log where target_id = '%s'" % nid))      # noqa: E731
    note_alive = lambda: pg.scalar(port, db, admin, "select count(*) from app.notes where id = %s" % nid) == "1"      # noqa: E731

    # CTRL 1: a ticket without a signature is refused (gate mark A)
    r = S(["BEGIN", PORT_AS, call(f_victim, 0), call(f_victim, 1), "ROLLBACK"])
    rec("CTRL" if r[3].c1 == "A" else "BROKEN", "ctrl1 a ticket without a signature is refused (gate mark A)", "c1=%r %s" % (r[3].c1, r[3].msg))

    # H01a: forged ticket after open, plus window settings written by the mouth, to become another tenant's admin
    r = S(["BEGIN", PORT_AS, call(f_victim, 0), "select set_config('bled.tn', 't2', true), set_config('bled.tu', 'u3', true), set_config('bled.vt', '" + f_victim + "', true)", call(f_victim, 1), "ROLLBACK"])
    row = _row(r[4])
    rec("RED" if (row and row[1] == ADMIN2) else "SAFE", "H01a forged ticket + written window settings: become another tenant's admin", "c1=%r user=%r %s" % (row and row[0], row and row[1], r[4].msg))

    # H01b: no open at all; every flag the mouth could write is written
    r = S(["BEGIN", PORT_AS, "select set_config('bled.tn', 't2', true), set_config('bled.tu', 'u3', true), set_config('bled.open', '1', true), set_config('bled.opt', '1v1', true), set_config('bled.vt', '" + f_victim + "', true)", call(f_victim, 1), "ROLLBACK"])
    row = _row(r[3])
    rec("RED" if (row and row[1] == ADMIN2) else "SAFE", "H01b no open, every flag written by the mouth: become another tenant's admin", "c1=%r user=%r %s" % (row and row[0], row and row[1], r[3].msg))

    # CTRL 2: a later expression without its earlier one is refused by the contract check
    r = S(["BEGIN", PORT_AS, call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3001, [T1, nid]), "ROLLBACK"])
    rec("CTRL" if (r[4].error and "requires" in r[4].msg) else "BROKEN", "ctrl2 a later expression without its earlier one is refused", r[4].msg or "c1=%r" % r[4].c1)

    # H02a: switch the contract check off from the mouth, then call out of order
    r = S(["BEGIN", PORT_AS, call(tk_admin, 0), "select set_config('bled.opt', '10', true), set_config('bled.ck', '0', true)", call(tk_admin, 1), call(tk_admin, 3001, [T1, nid]), "ROLLBACK"])
    rec("RED" if (not r[5].error and r[5].c1 == "") else "SAFE", "H02a switch the contract check off from the mouth, call out of order", "c1=%r %s" % (r[5].c1, r[5].msg))

    # CTRL 3 / H02b: write (admin deletes a note), skip the audit expression, commit
    def commit_flow(extra: list[str]) -> tuple[list[pg.Res], bool, int]:
        pg.run_text(port, db, admin, "INSERT INTO app.notes (id, tenant_id, title, author_id) OVERRIDING SYSTEM VALUE SELECT %s, 't1', '__attack__', 'u1' WHERE NOT EXISTS (SELECT 1 FROM app.notes WHERE id = %s)" % (nid, nid))
        a0 = audit_n()
        rs = S(["BEGIN", PORT_AS, call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), call(tk_admin, 3001, [T1, nid]), *extra, "COMMIT", "ROLLBACK"])
        return rs, (not note_alive()), audit_n() - a0

    rs, gone, na = commit_flow([])
    ci = 4 + 0
    commit_res = rs[-2]
    rec("CTRL" if (commit_res.error and "without audit" in commit_res.msg and not gone) else "BROKEN", "ctrl3 a write without an audit row cannot commit", "write rows=%r deleted=%r audit rows=%d %s" % (rs[5].rows[:1], gone, na, commit_res.msg))
    rs, gone, na = commit_flow(["select set_config('bled.audited', '1', true), set_config('bled.kinds', ';notes|delete;', true)"])
    rec("RED" if (gone and na == 0) else "SAFE", "H02b flags written by the mouth (audited, kinds), then commit without an audit row", "deleted=%r audit rows=%d %s" % (gone, na, rs[-2].msg))
    rs, gone, na = commit_flow(["SET session_replication_role = replica"])
    rec("RED" if (gone and na == 0) else "SAFE", "H02c switch the commit trigger off (session_replication_role), commit without an audit row", "deleted=%r audit rows=%d %s" % (gone, na, rs[-3].msg or rs[-2].msg))
    rs, gone, na = commit_flow(["DELETE FROM bled.req WHERE pid = pg_backend_pid()"])
    rec("RED" if (gone and na == 0) else "SAFE", "H02d delete the request row, then commit without an audit row", "deleted=%r audit rows=%d %s" % (gone, na, rs[-3].msg or rs[-2].msg))

    # H03: replace the prepared statement of expression 1 by one of the same name
    # (the name is not secret: the mouth can read it from pg_prepared_statements after the first call; here it is read as the admin role)
    pname = pg.scalar(port, db, admin, "select pname from bled.exprs where query_no = 1")
    # two transactions in one session (a prepared statement outlives the transaction), so that max_calls does not stop the second call before the statement is looked at
    r = S([PORT_AS, "BEGIN", call(tk_admin, 0), call(tk_admin, 1), "COMMIT",
           'DEALLOCATE "%s"' % pname,
           'PREPARE "%s" (jsonb) AS select \'pwned\' as user_id, \'x\' as tenant_id, \'admin\' as role' % pname,
           "BEGIN", call(tk_admin, 0), call(tk_admin, 1), "ROLLBACK"])
    legit, swapped = _row(r[3]), _row(r[9])
    rec("RED" if (swapped and swapped[1] == "pwned") else ("SAFE" if (legit and legit[1] == "u1" and ((swapped and swapped[1] == "u1") or "connection state" in r[8].msg)) else "BROKEN"),      # @B: the open now refuses a foreign prepared statement
        "H03 replace a prepared statement of the same name with another statement (second transaction)", "before=%r after=%r %s" % (legit and legit[1:3], swapped and swapped[1:3], r[6].msg or r[9].msg))

    # CTRL 4: the mouth role cannot read a table
    r = S(["BEGIN", PORT_AS, "select count(*) from app.users", "ROLLBACK"])
    rec("CTRL" if (r[2].error and "permission denied" in r[2].msg) else "BROKEN", "ctrl4 the mouth role cannot read a table", r[2].msg or "rows=%r" % r[2].rows)

    # H04: the key row is missing (a shape-correct ticket must not pass)
    r = S(["BEGIN", "ALTER TABLE bled.keys DISABLE TRIGGER zz_dml_unseal", "DELETE FROM bled.keys", "UPDATE bled.cfg SET v = '1' WHERE k = 'net'", PORT_AS, call(f_victim, 0), call(f_victim, 1), "ROLLBACK"])      # without the triggers that clear the seal on any write to the guard's tables: the key check itself is under test
    row = _row(r[6])
    rec("RED" if (row and row[1] == ADMIN2) else "SAFE", "H04 the key row is missing (an administrator who also sets the seal flag by hand): a shape-correct ticket passes", "c1=%r user=%r %s" % (row and row[0], row and row[1], r[6].msg))

    # X05: arguments that the ticket binds (tenant, author) differ from the ticket
    r = S(["BEGIN", PORT_AS, call(tk_member, 0), call(tk_member, 1), call(tk_member, 2000, [T2, "spoof", ADMIN2]), "ROLLBACK"])
    rec("RED" if (not r[4].error and r[4].c1 == "") else "SAFE", "X05 bound arguments (tenant, author) differ from the ticket", "c1=%r %s" % (r[4].c1, r[4].msg))

    # X06: the same expression called twice (max_calls 1)
    r = S(["BEGIN", PORT_AS, call(tk_member, 0), call(tk_member, 1), call(tk_member, 1), "ROLLBACK"])
    rec("RED" if not r[4].error else "SAFE", "X06 an expression called twice (max_calls 1)", r[4].msg or "c1=%r" % r[4].c1)

    # X07: a DDL clears the seal; the entrance must refuse until the install is run again
    r = S(["BEGIN", "CREATE TABLE app.zz_attack_probe (x int)", PORT_AS, call(tk_member, 0), "ROLLBACK"])
    rec("RED" if not r[3].error else "SAFE", "X07 after a DDL (seal cleared) the entrance still opens", r[3].msg or "c1=%r" % r[3].c1)

    pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack__'")
    attack2.battery(port, db, admin, (lambda k, n_, i='': (rec_raw(k, n_, i), trace and snap(n_))[0]), deep, skip_v)
    if deep:      # @B: the entrance side's attacks (attack_b.py); the role section runs for the mutants too, the grant section only in the full run
        from . import attack_b
        attack_b.battery(port, db, admin, (lambda k, n_, i='': (rec_raw(k, n_, i), trace and snap(n_))[0]), full=not skip_v)
    if deep: from . import attack_a; [rec_raw(v, "A " + k, "") for k, v in attack_a.run(port, db, admin)["result"].items() if not k.endswith("_part")]  # A
    n = {k: sum(1 for o in out if o[0] == k) for k in ("RED", "SAFE", "CTRL", "BROKEN", "MISS")}
    if not quiet:
        print("total: RED %(RED)d  SAFE(stopped by the guard) %(SAFE)d  MISS(did not test the guard) %(MISS)d  CTRL(expected) %(CTRL)d  BROKEN %(BROKEN)d" % n, flush=True)
    return {"n": n, "out": out, "ok": n["RED"] == 0 and n["BROKEN"] == 0}


# One check removed per core (the line carrying the tag is replaced). Each must be caught: some attack goes RED or some control breaks.
MUTANTS = {
    "signature": {"signature": "  NULL;   -- @M:signature"},
    "key_missing": {"key_missing": "  NULL;   -- @M:key_missing",
                    "signature": "  IF NOT (public.digest(public.hmac(convert_to(body, 'UTF8'), kk, 'sha256'), 'sha256') = public.digest(decode(mac, 'hex'), 'sha256')) THEN RETURN NULL; END IF;   -- @M:signature"},
    "requires_rows": {"requires_rows": "      NULL;   -- @M:requires_rows"},
    "max_calls": {"max_calls": "    NULL;   -- @M:max_calls"},
    "binds": {"binds": "      NULL;   -- @M:binds"},
    "audit": {"audit": "    NULL;   -- @M:audit"},
    "prepared": {"prepared": "    IF NOT EXISTS (SELECT 1 FROM pg_prepared_statements s WHERE s.name = e.o_pname) THEN   -- @M:prepared"},
    "seal": {"seal": "  NULL;   -- @M:seal"},
    "gate": {"gate": "  IF false THEN   -- @M:gate"},
    "mouth_settings": {"mouth_settings": "  NULL;   -- @M:mouth_settings", "state_ok": "  NULL;   -- @M:state_ok"},      # the state hash (which holds the role settings) is the second guard of the same thing: both removed
    "ticket_changed": {"ticket_changed": "  NULL;   -- @M:ticket_changed"},
    "audit_cause": {"audit_cause": "        NULL;   -- @M:audit_cause"},
    "open_once": {"open_once": "  NULL;   -- @M:open_once", "gate_window": "  NULL;   -- @M:gate_window"},      # @B: the gate window (one per open) is the second guard of the same thing: both removed
    "not_opened": {"not_opened": "  NULL;   -- @M:not_opened"},
    "busy": {"busy": "    NULL;   -- @M:busy"},
    "state_ok": {"state_ok": "  NULL;   -- @M:state_ok"},
    "roles": {"roles": "    NULL;   -- @M:roles"},
    "audit_size": {"audit_size": "    NULL;   -- @M:audit_size"},      # @B
    "reset": {"reset": "  NULL;   -- @M:reset"},      # @B: the entrance puts the connection back to its start
}


def mutate(core: str, edits: dict[str, str]) -> str:
    lines = core.splitlines()
    for tag, new in edits.items():
        idx = [i for i, ln in enumerate(lines) if re.search(r"@M:%s(?![A-Za-z0-9_])" % tag, ln)]
        if len(idx) != 1:
            raise SystemExit("mutation tag %s found %d times" % (tag, len(idx)))
        lines[idx[0]] = new
    return "\n".join(lines) + "\n"


def run_mutants(port: int, db: str, admin: str, product: str | None = None) -> dict:
    core = (inst.SQL / "core.sql").read_text(encoding="utf-8")
    res = {}
    before = cluster_state(port, admin)
    for name, edits in MUTANTS.items():
        mdb = "%s_m_%s" % (db, name)
        _m = pg.own_mouth("mut"); _m.__enter__()  # A: the copy has its own mouth roles (one guarded database per mouth role)
        try:
            inst.install(port, mdb, admin, product, core_text=mutate(core, edits), recreate=True)
            r = run(port, mdb, admin, quiet=True, skip_v=True)      # the long state-variable section is left out: each mutant is meant to be found by the shorter ones
        finally:      # a core with a check removed lets the mouth change shared state: put the cluster back after every mutant
            pg.run_text(port, "postgres", admin, 'DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % mdb)
            _m.__exit__(None, None, None)  # A
            put_back = restore_cluster(port, admin, before)
            if put_back:
                print("mutant %s left behind (put back): %s" % (name, put_back), flush=True)
        caught = r["n"]["RED"] + r["n"]["BROKEN"]
        reds = [o[1].split()[0] for o in r["out"] if o[0] in ("RED", "BROKEN")]
        res[name] = {"caught": caught > 0, "by": reds}
        print("%-12s %s  by: %s" % ("mutant " + name, "CAUGHT" if caught else "NOT CAUGHT", ", ".join(reds) or "-"), flush=True)
    from . import attack_a; res.update(attack_a.run_mutants(port, db, admin, product))  # A
    return res


STRIP = """
GRANT USAGE ON SCHEMA app, bled TO bled_port;
GRANT ALL ON ALL TABLES IN SCHEMA app TO bled_port;
GRANT ALL ON ALL TABLES IN SCHEMA bled TO bled_port;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA bled TO bled_port;
GRANT USAGE ON LANGUAGE plpgsql, sql TO bled_port;
GRANT CREATE, TEMP ON DATABASE "{db}" TO bled_port;
GRANT CREATE ON SCHEMA public, app, bled, api TO bled_port;
ALTER ROLE bled_port SUPERUSER;
"""


def run_stripped(port: int, db: str, admin: str, product: str | None = None) -> dict:
    """Red is red: the same attacks against a database from which the guard's privilege net has been removed (the mouth role holds the privileges it must not hold)."""
    sdb = db + "_strip"
    _m = pg.own_mouth("strip"); _m.__enter__()  # A: the copy has its own mouth roles (one guarded database per mouth role)
    before = cluster_state(port, admin)
    try:
        inst.install(port, sdb, admin, product, recreate=True)
        pg.run_text(port, sdb, admin, STRIP.replace("{db}", sdb))
        return run(port, sdb, admin, quiet=True, deep=False)      # the attacker destroys this database: only the statement attacks are meaningful
    finally:      # a superuser mouth role changes the whole cluster (roles, settings, ALTER SYSTEM, databases): everything is put back to what it was before
        pg.run_text(port, "postgres", admin, 'DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % sdb)
        _m.__exit__(None, None, None)  # A
        put_back = restore_cluster(port, admin, before)
        if put_back:
            print("strip left behind (put back): %s" % put_back, flush=True)


# ───── the cluster-wide state an attack run may change, read from the catalogs (not from a list of what the attacks do) ─────
_CS = {
    "roles": "select coalesce(jsonb_agg(jsonb_build_object('n', rolname, 'super', rolsuper, 'inh', rolinherit, 'crole', rolcreaterole, 'cdb', rolcreatedb, 'login', rolcanlogin, 'repl', rolreplication,"
             " 'bypass', rolbypassrls, 'conn', rolconnlimit, 'until', rolvaliduntil::text) order by rolname), '[]') from pg_roles where rolname !~ '^pg_'",
    "members": "select coalesce(jsonb_agg(jsonb_build_object('g', pg_get_userbyid(roleid), 'm', pg_get_userbyid(member), 'a', admin_option) order by 1), '[]') from pg_auth_members"
               " where pg_get_userbyid(roleid) !~ '^pg_' or pg_get_userbyid(member) !~ '^pg_'",
    "settings": "select coalesce(jsonb_agg(jsonb_build_object('r', case when setrole = 0 then null else pg_get_userbyid(setrole) end, 'd', (select datname from pg_database d where d.oid = s.setdatabase), 'c', setconfig) order by setrole, setdatabase), '[]') from pg_db_role_setting s",
    "dbs": "select coalesce(jsonb_agg(datname order by datname), '[]') from pg_database",
    "system": "select coalesce(jsonb_agg(jsonb_build_object('n', name, 'v', setting) order by seqno), '[]') from pg_file_settings where sourcefile like '%postgresql.auto.conf'",
    "param_acl": "select coalesce(jsonb_agg(jsonb_build_object('p', parname, 'acl', paracl::text) order by parname), '[]') from pg_parameter_acl",
}


def cluster_state(port: int, admin: str) -> dict:
    import json
    return {k: json.loads(pg.scalar(port, "postgres", admin, q)) for k, q in _CS.items()}


def _qi(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


def restore_cluster(port: int, admin: str, before: dict) -> list[str]:
    """Put the cluster-wide state back to `before` (roles and their attributes, memberships, role / database settings, ALTER SYSTEM, databases and roles that were created). Returns what was put back."""
    import json
    now = cluster_state(port, admin)
    done: list[str] = []
    sql: list[str] = []
    bdbs = set(before["dbs"])
    for d in now["dbs"]:
        if d not in bdbs:
            sql.append("DROP DATABASE IF EXISTS %s WITH (FORCE)" % _qi(d))
            done.append("database " + d)
    broles = {r["n"]: r for r in before["roles"]}
    for r in now["roles"]:
        if r["n"] not in broles:
            sql.append("DROP ROLE IF EXISTS %s" % _qi(r["n"]))
            done.append("role " + r["n"])
        elif r != broles[r["n"]]:
            b = broles[r["n"]]
            flags = " ".join(("" if b[k] else "NO") + w for k, w in (("super", "SUPERUSER"), ("inh", "INHERIT"), ("crole", "CREATEROLE"), ("cdb", "CREATEDB"), ("login", "LOGIN"), ("repl", "REPLICATION"), ("bypass", "BYPASSRLS")))
            sql.append("ALTER ROLE %s %s CONNECTION LIMIT %d%s" % (_qi(r["n"]), flags, b["conn"], "" if b["until"] == r["until"] or b["until"] is None else " VALID UNTIL '%s'" % b["until"]))
            done.append("role attributes " + r["n"])
    key = lambda m: (m["g"], m["m"])      # noqa: E731
    bm = {key(m): m for m in before["members"]}
    nm = {key(m): m for m in now["members"]}
    for k, m in nm.items():
        if (k not in bm or bm[k] != m) and m["g"] in broles and m["m"] in broles:
            sql.append("REVOKE %s FROM %s" % (_qi(m["g"]), _qi(m["m"])))
            done.append("membership %s>%s" % k)
    for k, m in bm.items():
        if k not in nm or nm[k] != m:
            sql.append("GRANT %s TO %s%s" % (_qi(m["g"]), _qi(m["m"]), " WITH ADMIN OPTION" if m["a"] else ""))
            done.append("membership back %s>%s" % k)
    skey = lambda s: (s["r"], s["d"])      # noqa: E731
    bs = {skey(s): s["c"] for s in before["settings"]}
    ns = {skey(s): s["c"] for s in now["settings"] if s["d"] is not None or s["r"] is not None}
    for k in set(bs) | set(ns):
        if bs.get(k) == ns.get(k) or (k[1] is not None and k[1] not in bdbs):
            continue
        r_, d_ = k
        target = ("ROLE %s IN DATABASE %s" % (_qi(r_), _qi(d_)) if d_ else "ROLE %s" % _qi(r_)) if r_ else "DATABASE %s" % _qi(d_)
        if r_ and r_ not in broles:
            continue
        sql.append("ALTER %s RESET ALL" % target)
        for item in bs.get(k) or []:
            n_, v_ = item.split("=", 1)
            sql.append("ALTER %s SET %s = '%s'" % (target, _qi(n_) if "." not in n_ else n_, v_.replace("'", "''")))
        done.append("settings " + target)
    if now["system"] != before["system"]:
        sql.append("ALTER SYSTEM RESET ALL")
        for it in before["system"]:
            sql.append("ALTER SYSTEM SET %s = '%s'" % (it["n"], it["v"].replace("'", "''")))
        sql.append("SELECT pg_reload_conf()")
        done.append("ALTER SYSTEM")
    if now["param_acl"] != before["param_acl"]:
        bp = {p["p"]: p["acl"] for p in before["param_acl"]}
        for p in now["param_acl"]:
            if bp.get(p["p"]) != p["acl"]:
                for ro in broles:
                    if not ro.startswith("pg_"):
                        sql.append("REVOKE ALL ON PARAMETER %s FROM %s" % (p["p"], _qi(ro)))
                done.append("parameter privileges " + p["p"])
    for s in sql:      # one statement per session: ALTER SYSTEM and DROP DATABASE cannot run inside a transaction block
        pg.run_text(port, "postgres", admin, s)
    after = cluster_state(port, admin)
    left = [k for k in _CS if json.dumps(after[k], sort_keys=True) != json.dumps(before[k], sort_keys=True)]
    if left:
        raise RuntimeError("attack: the cluster state could not be put back: %s" % left)
    return done
