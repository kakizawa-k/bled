"""Attacks A (administrator-side changes the guard must notice; each one runs inside a transaction that is rolled back, or is undone at the end).

  P1  every privilege PostgreSQL has, on every object of every kind, given to the mouth role one GRANT each (made from the catalogs and acldefault, not from the guard's list):
      every grant that took must be a row of bled.mouth_can() that is not allowed (missed = 0), and net_seal must refuse.
  G2  a built-in function of pg_catalog replaced (CREATE OR REPLACE) so that the guard's own privilege check answers false, then a table grant to the mouth, then net_seal:
      the seal must not stand and state_drift must name 'catalog'. Also says whether the harm is real (what the checks without the catalog part would count).
  S1  a server setting changed through ALTER SYSTEM (not reloaded, then reloaded) and through ALTER ROLE ALL / ALTER DATABASE: net_seal must refuse and name the part.
"""
from __future__ import annotations

import subprocess

from . import pg


def _sql(port: int, db: str, admin: str, text: str) -> list[str]:
    r = subprocess.run([pg.psql_exe(), *pg.conn_args(port, db, admin), "-At", "-v", "ON_ERROR_STOP=1"], input=pg._x(text), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    if r.returncode != 0:
        raise RuntimeError("psql: " + r.stderr.strip()[:600])
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


P1 = r"""
BEGIN;
CREATE TEMP TABLE zz_g (kind text, key text, priv text, ok boolean);
SELECT lo_create(0) IS NOT NULL;
DO $$ DECLARE r record; v text;
BEGIN
  FOR r IN
    WITH pv AS (SELECT DISTINCT a.privilege_type AS p, x.t FROM (VALUES ('r'), ('s'), ('f'), ('l'), ('L'), ('n'), ('d'), ('F'), ('S'), ('T'), ('p')) x(t) CROSS JOIN LATERAL aclexplode(acldefault(x.t::"char", 10::oid)) a)
    SELECT 'TABLE' AS k, c.oid::text AS key, pv.p, format('GRANT %s ON TABLE %I.%I TO bled_port', pv.p, n.nspname, c.relname) AS s FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pv ON pv.t = 'r'
     WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND n.nspname !~ '^pg_(toast_)?temp_'
    UNION ALL SELECT 'SEQUENCE', c.oid::text, pv.p, format('GRANT %s ON SEQUENCE %I.%I TO bled_port', pv.p, n.nspname, c.relname) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pv ON pv.t = 's' WHERE c.relkind = 'S'
    UNION ALL SELECT 'ROUTINE', p.oid::text, pv.p, format('GRANT %s ON ROUTINE %s TO bled_port', pv.p, p.oid::regprocedure) FROM pg_proc p JOIN pv ON pv.t = 'f'
    UNION ALL SELECT 'TYPE', t.oid::text, pv.p, format('GRANT %s ON %s %s TO bled_port', pv.p, CASE WHEN t.typtype = 'd' THEN 'DOMAIN' ELSE 'TYPE' END, t.oid::regtype) FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace JOIN pv ON pv.t = 'T' WHERE n.nspname !~ '^pg_(toast_)?temp_'
    UNION ALL SELECT 'LANGUAGE', l.oid::text, pv.p, format('GRANT %s ON LANGUAGE %I TO bled_port', pv.p, l.lanname) FROM pg_language l JOIN pv ON pv.t = 'l'
    UNION ALL SELECT 'SCHEMA', n.oid::text, pv.p, format('GRANT %s ON SCHEMA %I TO bled_port', pv.p, n.nspname) FROM pg_namespace n JOIN pv ON pv.t = 'n'
    UNION ALL SELECT 'DATABASE', d.oid::text, pv.p, format('GRANT %s ON DATABASE %I TO bled_port', pv.p, d.datname) FROM pg_database d JOIN pv ON pv.t = 'd'
    UNION ALL SELECT 'FOREIGN DATA WRAPPER', f.oid::text, pv.p, format('GRANT %s ON FOREIGN DATA WRAPPER %I TO bled_port', pv.p, f.fdwname) FROM pg_foreign_data_wrapper f JOIN pv ON pv.t = 'F'
    UNION ALL SELECT 'FOREIGN SERVER', s.oid::text, pv.p, format('GRANT %s ON FOREIGN SERVER %I TO bled_port', pv.p, s.srvname) FROM pg_foreign_server s JOIN pv ON pv.t = 'S'
    UNION ALL SELECT 'LARGE OBJECT', lo.oid::text, pv.p, format('GRANT %s ON LARGE OBJECT %s TO bled_port', pv.p, lo.oid) FROM pg_largeobject_metadata lo JOIN pv ON pv.t = 'L'
    UNION ALL SELECT 'PARAMETER', lower(s.name), pv.p, format('GRANT %s ON PARAMETER %s TO bled_port', pv.p, s.name) FROM pg_settings s JOIN pv ON pv.t = 'p'
    UNION ALL SELECT 'ROLE', g.oid::text, 'MEMBER', format('GRANT %I TO bled_port', g.rolname) FROM pg_roles g WHERE g.rolname <> 'bled_port' AND NOT pg_has_role(g.oid, 'bled_port', 'MEMBER')
  LOOP
    BEGIN
      EXECUTE r.s;
      INSERT INTO zz_g VALUES (r.k, r.key, r.p, true);
    EXCEPTION WHEN OTHERS THEN INSERT INTO zz_g VALUES (r.k, r.key, r.p, false);      -- PostgreSQL refused the grant (an untrusted language, a table's row type ...): nothing to find
    END;
  END LOOP;
END $$;
SELECT 'kinds ' || string_agg(k || ':' || n || '/' || m, ' ' ORDER BY k) FROM (SELECT kind AS k, count(*) FILTER (WHERE ok) AS n, count(*) AS m FROM zz_g GROUP BY kind) s;
SELECT 'granted ' || count(*) FILTER (WHERE ok) || ' refused_by_postgres ' || count(*) FILTER (WHERE NOT ok) FROM zz_g;
CREATE TEMP TABLE zz_c AS SELECT * FROM bled.mouth_can() WHERE NOT allowed AND who = 'bled_port';
CREATE TEMP TABLE zz_m AS SELECT g.* FROM zz_g g WHERE g.ok AND NOT EXISTS (SELECT 1 FROM zz_c c WHERE c.key = g.key AND c.priv = g.priv)
   AND NOT EXISTS (SELECT 1 FROM bled.mouth_can() a WHERE a.allowed AND a.key = g.key AND a.priv = g.priv);
-- a grant PostgreSQL stores but does not honour (writes to a system catalog without superuser: pg_class_aclmask takes them away) is not a capability; it is still in the catalog fingerprint
SELECT 'ignored_by_postgres ' || count(*) FROM zz_m m WHERE m.kind = 'TABLE' AND NOT has_table_privilege('bled_port', m.key::oid, m.priv);
DELETE FROM zz_m m WHERE m.kind = 'TABLE' AND NOT has_table_privilege('bled_port', m.key::oid, m.priv);
SELECT 'missed ' || count(*) FROM zz_m;
SELECT 'missed_list ' || coalesce(string_agg(g.kind || ' ' || g.key || ' ' || g.priv, '; '), '') FROM (SELECT * FROM zz_m LIMIT 20) g;
SELECT 'seal ' || bled.net_seal();
ROLLBACK;
"""

G2 = r"""
BEGIN;
SELECT 'before ' || bled.net_seal();
-- the harm: the guard's own privilege check is made blind for routines, then the mouth gets a statistics function that shows the other connections' statements (and the tickets in them).
-- Everything changed lives in pg_catalog: before the catalog part, no other part of the fingerprint moved and the seal stood.
CREATE OR REPLACE FUNCTION pg_catalog.has_function_privilege(oid, oid, text) RETURNS boolean LANGUAGE sql STABLE AS 'select false';
CREATE OR REPLACE FUNCTION pg_catalog.has_function_privilege(name, oid, text) RETURNS boolean LANGUAGE sql STABLE AS 'select false';
GRANT EXECUTE ON FUNCTION pg_catalog.pg_stat_get_activity(integer) TO bled_port;
SELECT 'net_check ' || count(*) FROM bled.net_check();
SELECT 'mouth_extra ' || count(*) FROM bled.mouth_exec_check();
SELECT 'drift ' || coalesce(string_agg(part, ',' ORDER BY part), '') FROM bled.state_drift();
SELECT 'seal ' || bled.net_seal();
SELECT 'sealed ' || (SELECT v FROM bled.cfg WHERE k = 'net');
\set ON_ERROR_STOP 0
SET LOCAL ROLE bled_port;      -- the row policies may refuse on their own (the mouth cannot run current_setting): the seal is the check
SELECT 'act', pid, query FROM pg_stat_get_activity(NULL::integer);      -- unqualified (the implicit pg_catalog of the search path is not checked; pg_catalog.x needs USAGE); no operator, no aggregate
ROLLBACK;
"""

# P2: one privilege that only the enumeration sees (pg_parameter_acl is in no part of the fingerprint): the seal must refuse because of the mouth roles
P2 = r"""
BEGIN;
GRANT SET ON PARAMETER log_statement TO bled_port;
SELECT 'seal ' || bled.net_seal();
ROLLBACK;
"""

S1 = [
    ("ALTER SYSTEM (file only, not reloaded)", "ALTER SYSTEM SET work_mem = '7777kB'", None, "ALTER SYSTEM RESET work_mem"),
    ("ALTER SYSTEM + reload", "ALTER SYSTEM SET log_min_duration_statement = '123456'", "SELECT pg_reload_conf()", "ALTER SYSTEM RESET log_min_duration_statement"),
    ("ALTER ROLE ALL SET (role 0, database 0)", "ALTER ROLE ALL SET work_mem = '7777kB'", None, "ALTER ROLE ALL RESET work_mem"),
    ("ALTER ROLE ALL IN DATABASE", "ALTER ROLE ALL IN DATABASE :db SET work_mem = '7777kB'", None, "ALTER ROLE ALL IN DATABASE :db RESET work_mem"),
]


def run(port: int, db: str, admin: str) -> dict:
    out: dict = {}
    p1 = _sql(port, db, admin, P1)
    out["P1"] = p1
    missed = int(next(x for x in p1 if x.startswith("missed "))[7:])
    seal1 = next(x for x in p1 if x.startswith("seal "))
    p2 = _sql(port, db, admin, P2)
    out["P2"] = p2
    g2 = _sql(port, db, admin, G2)
    out["G2"] = g2
    act = [x.split("|", 2) for x in g2 if x.startswith("act|")]      # the statements the mouth sees: counted, never printed
    g2 = [x for x in g2 if not x.startswith("act|")]
    out["G2"] = g2 + ["mouth_sees_backends %d, of them with the statement text %d" % (len(act), sum(1 for a in act if len(a) > 2 and a[2] != "<insufficient privilege>"))]
    g = {x.split(" ", 1)[0]: x.split(" ", 1)[1] if " " in x else "" for x in g2}
    if act:
        g["mouth_reads_activity"] = str(len(act))
    s1 = []
    for name, change, after, undo in S1:
        q = lambda s: pg.scalar(port, db, admin, s.replace(":db", '"%s"' % db))      # noqa: E731
        try:
            q(change)
            if after:
                q(after)
            seal = q("select bled.net_seal()")
            parts = q("select coalesce(string_agg(part, ',' order by part), '') from bled.state_drift()")
        finally:
            q(undo)
            if after:
                q(after)
        back = q("select bled.net_seal()")
        s1.append((name, seal, parts, back))
    out["S1"] = s1
    res = {
        "P1": "SAFE" if missed == 0 and seal1.startswith("seal NOT SEALED") else "RED",
        "P2": "SAFE" if any("the mouth roles hold" in x for x in p2) else "RED",
        "G2": "SAFE" if g.get("sealed") == "0" and "catalog" in g.get("drift", "") else "RED",
        "G2_harm_without_catalog_part": (g.get("net_check") == "0" and g.get("mouth_extra") == "0" and g.get("drift") == "catalog" and "mouth_reads_activity" in g),
    }
    for name, seal, parts, back in s1:
        res["S1 " + name] = "SAFE" if seal.startswith("NOT SEALED") and parts and back == "sealed" else "RED"
    # P3: an administrator-side password change of the mouth role (no DDL event, no part of the fingerprint): guard check must say password_changed. The old verifier is put back.
    from . import install as inst
    old = pg.scalar(port, db, admin, "select coalesce(rolpassword, '') from pg_authid where rolname = 'bled_port'")      # held in memory only, never printed
    try:
        pg.run_text(port, db, admin, "ALTER ROLE bled_port PASSWORD '%s'" % __import__("secrets").token_hex(12))
        p3 = inst.check(port, db, admin).get("password_changed")
    finally:
        pg.run_text(port, db, admin, ("ALTER ROLE bled_port PASSWORD '%s'" % old.replace("'", "''")) if old else "ALTER ROLE bled_port PASSWORD NULL")
    res["P3 password of the mouth role changed"] = "SAFE" if p3 == 1 else "RED"
    res.update(_more(port, db, admin))
    # P8: the catalogs of privileges are all read (checked against pg_catalog), and a grant on a tablespace (no part of the fingerprint) makes the seal refuse
    p8 = _sql(port, db, admin, "BEGIN;\nSELECT 'unknown ' || count(*) FROM bled.acl_catalogs_unknown();\nGRANT CREATE ON TABLESPACE pg_default TO bled_port;\nSELECT 'seal ' || bled.net_seal();\nROLLBACK;\n")
    # P9: a field of the rule table that guard check used not to compare (keep_c), changed by the administrator: check must name it (contract_drift)
    n9 = _q(port, db, admin, "select min(query_no) from bled.x_expr where query_no >= 1000")
    old9 = _q(port, db, admin, "select keep_c::text from bled.x_expr where query_no = %s" % n9)
    try:
        pg.run_text(port, db, admin, "UPDATE bled.x_expr SET keep_c = NOT coalesce(keep_c, false) WHERE query_no = %s" % n9)
        d9 = inst.drift(port, db, admin)
    finally:
        pg.run_text(port, db, admin, "UPDATE bled.x_expr SET keep_c = %s WHERE query_no = %s" % (old9 if old9 else "NULL", n9))
        pg.run_text(port, db, admin, "SELECT bled.net_seal()")
    res["P9 a rule-table field changed (keep_c): check names it"] = "SAFE" if any("field keep_c" in x for x in d9) else "RED"
    res["P8 every catalog of privileges read; a tablespace grant refused"] = "SAFE" if ("unknown 0" in p8 and any("the mouth roles hold" in x for x in p8)) else "RED"
    out["result"] = res
    return out


_SEAL_TEXT = None      # run_mutants: the mutated seal, also for the throw-away databases of P4 and HC


def _q(port, db, admin, sql):
    return pg.scalar(port, db, admin, sql)


def _more(port: int, db: str, admin: str) -> dict:
    """P4-P7 and HC (round 4). Each puts back what it changed."""
    from . import install as inst
    r = {}
    # P4: a second guarded database in the same cluster (its own mouth roles): this database's entrance must still open (state_ok) and its check stay clean
    other = db + "_p4"
    with pg.own_mouth("p4"):
        try:
            inst.install(port, other, admin, None, recreate=True, seal_text=_SEAL_TEXT)
            ok4 = _q(port, db, admin, "select bled.state_ok()") == "t"      # while the other database stands (dropping it removes its rows again)
        finally:
            pg.run_text(port, "postgres", admin, 'DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % other)
    r["P4 a second guarded database leaves this entrance open"] = "SAFE" if ok4 else "RED"
    # P5: an administrator-side change no DDL event and no fingerprint part sees: the event trigger's function made again with the same text, owner and ACL (a new oid).
    # The seal stands again; the entrance refuses (state_hash); guard check must say so (state_hash_differs)
    pg.run_text(port, db, admin, """DO $$ DECLARE d text := pg_get_functiondef('bled.net_unseal()'::regprocedure); a aclitem[]; o oid; BEGIN
  SELECT p.proacl, p.proowner INTO a, o FROM pg_proc p WHERE p.oid = 'bled.net_unseal()'::regprocedure;
  DROP EVENT TRIGGER bled_net_unseal; DROP FUNCTION bled.net_unseal(); EXECUTE d;
  EXECUTE format('ALTER FUNCTION bled.net_unseal() OWNER TO %s', o::regrole); UPDATE pg_proc SET proacl = a WHERE oid = 'bled.net_unseal()'::regprocedure;
  CREATE EVENT TRIGGER bled_net_unseal ON ddl_command_end EXECUTE FUNCTION bled.net_unseal(); ALTER EVENT TRIGGER bled_net_unseal ENABLE ALWAYS;
END $$""")
    try:
        seal5 = _q(port, db, admin, "select bled.net_seal()")
        c5 = inst.check(port, db, admin)
    finally:
        pg.run_text(port, db, admin, "SELECT bled.fp_accept(); SELECT bled.net_seal();")      # the new oid becomes the baseline
    r["P5 event trigger function made again (new oid): check says state_hash_differs"] = "SAFE" if c5.get("state_hash_differs") == 1 else "RED"
    r["P5 seal after the change (information)_part"] = seal5
    # P6: an attribute of the mouth role (no DDL event): the seal must refuse and name part roles
    try:
        pg.run_text(port, db, admin, "ALTER ROLE bled_port CREATEDB")
        s6 = _q(port, db, admin, "select bled.net_seal()")
    finally:
        pg.run_text(port, db, admin, "ALTER ROLE bled_port NOCREATEDB")
        back6 = _q(port, db, admin, "select bled.net_seal()")
    r["P6 mouth role attribute changed: seal refuses (roles)"] = "SAFE" if ("roles" in s6 and s6.startswith("NOT SEALED") and back6 == "sealed") else "RED"
    # P7: a guard function made to read a setting the mouth can write (H25): the seal must refuse and name part functions; mouth_writable_reads names it
    # done as an UPDATE of pg_proc (no DDL event fires); put back the same way
    b7 = _q(port, db, admin, "select translate(encode(convert_to(prosrc, 'UTF8'), 'base64'), E'\n', '') from pg_proc where oid = 'bled.state_parts()'::regprocedure")
    try:
        pg.run_text(port, db, admin, "UPDATE pg_proc SET prosrc = replace(prosrc, 'BEGIN', 'BEGIN PERFORM current_setting(''bled.zz'', true);') WHERE oid = 'bled.state_parts()'::regprocedure")
        s7 = _q(port, db, admin, "select bled.net_seal()")
        w7 = _q(port, db, admin, "select count(*) from bled.mouth_writable_reads()")
    finally:
        pg.run_text(port, db, admin, "UPDATE pg_proc SET prosrc = convert_from(decode('%s', 'base64'), 'UTF8') WHERE oid = 'bled.state_parts()'::regprocedure" % b7)
        back7 = _q(port, db, admin, "select bled.net_seal()")
    r["P7 guard function reads a mouth-writable setting: seal refuses (functions)"] = "SAFE" if ("functions" in s7 and w7 == "1" and back7 == "sealed") else "RED"
    # HC: G2's harm, committed, in a throw-away guarded database: the privilege functions replaced, the mouth given pg_stat_get_activity. One guard check must close it again.
    hdb = db + "_hc"
    with pg.own_mouth("hc"):
        try:
            inst.install(port, hdb, admin, None, recreate=True, seal_text=_SEAL_TEXT)      # the seal under test (a mutant's, in run_mutants)
            pg.run_text(port, hdb, admin, """CREATE OR REPLACE FUNCTION pg_catalog.has_function_privilege(oid, oid, text) RETURNS boolean LANGUAGE sql STABLE AS 'select false';
CREATE OR REPLACE FUNCTION pg_catalog.has_function_privilege(name, oid, text) RETURNS boolean LANGUAGE sql STABLE AS 'select false';
GRANT EXECUTE ON FUNCTION pg_catalog.pg_stat_get_activity(integer) TO bled_port;""")
            before = _q(port, hdb, admin, "select has_function_privilege('bled_port', 'pg_catalog.pg_stat_get_activity(integer)'::regprocedure, 'EXECUTE') or exists (select 1 from pg_proc p, aclexplode(p.proacl) a where p.oid = 'pg_catalog.pg_stat_get_activity(integer)'::regprocedure and a.grantee = 'bled_port'::regrole)")
            ch = inst.check(port, hdb, admin)
            after = _q(port, hdb, admin, "select exists (select 1 from pg_proc p, aclexplode(p.proacl) a where p.oid = 'pg_catalog.pg_stat_get_activity(integer)'::regprocedure and a.grantee = 'bled_port'::regrole)")
        finally:
            pg.run_text(port, "postgres", admin, 'DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % hdb)
    r["HC harm committed: one guard check closes the mouth's grant again"] = "SAFE" if (before == "t" and not ch.get("ok") and ch.get("closed_again", 0) > 0 and after == "f") else "RED"
    return r


TS_ROW = "    UNION ALL\n    SELECT 'TABLESPACE', quote_ident(t.spcname), t.oid::text, pv.p, w.rolname, has_tablespace_privilege('public', t.oid, pv.p), has_tablespace_privilege(w.oid, t.oid, pv.p)\n      FROM pg_tablespace t JOIN pv ON pv.t = 't' CROSS JOIN reach w      -- @A:tablespace\n"
TS_ACL = "            UNION ALL SELECT 'TABLESPACE', quote_ident(t.spcname), t.oid::text, t.spcacl FROM pg_tablespace t WHERE t.spcacl IS NOT NULL      -- @A:tablespace_acl\n"


# the guard's own checks of seal.sql, one removed at a time (registered in attack.run_mutants): attack_a must find each
SEAL_MUTANTS = {
    "seal_mouth_can": ["""  SELECT count(*) INTO v_n FROM bled.mouth_can() c WHERE NOT c.allowed;      -- the mouth roles can do nothing but run the entrance and connect
  IF v_n > 0 THEN
    INSERT INTO bled.cfg VALUES ('net', '0') ON CONFLICT (k) DO UPDATE SET v = '0';
    RETURN 'NOT SEALED: the mouth roles hold ' || v_n || ' privileges besides the entrance and the connection (see bled.mouth_exec_check())';
  END IF;
"""],
    "fp_catalog": ["  o := o || jsonb_build_object('catalog', v);\n"],
    "fp_server_settings": ["  o := o || jsonb_build_object('server_settings', v);\n"],
    "check_password": [],      # not a seal text: install.CHECK_PASSWORD = False
    "check_state_hash": [],    # install.CHECK_STATE_HASH = False
    "state_hash_db_filter": ["\n    AND s.setdatabase IN (0, (SELECT x.oid FROM pg_database x WHERE x.datname = current_database()));"],
    "fp_roles": ["  o := o || jsonb_build_object('roles', v);\n"],
    "fp_functions": ["  o := o || jsonb_build_object('functions', v);\n"],
    "acl_rows": [("\n    UNION ALL      -- explicit grants to a reached role", "-- @A:acl_rows")],      # from the first marker to the end of the line of the second (no copy of the SQL is kept here)
    "close_again": [],         # install.CLOSE_AGAIN = False
    "tablespace": [TS_ROW, TS_ACL],
    "acl_known": ["'pg_tablespace.spcacl', "],
    "drift_skip": [],          # install.DRIFT_SKIP = {'keep_c'}
}
FLAGS = {"check_password": "CHECK_PASSWORD", "check_state_hash": "CHECK_STATE_HASH", "close_again": "CLOSE_AGAIN"}


def run_mutants(port: int, db: str, admin: str, product: str | None = None) -> dict:
    from . import install as inst
    seal = (inst.SQL / "seal.sql").read_text(encoding="utf-8")
    res = {}
    for name, cuts in SEAL_MUTANTS.items():
        text = seal
        for c in cuts:
            if isinstance(c, tuple):      # (start, end marker): cut from the start to the end of the line that carries the marker
                i = text.find(c[0])
                j = text.find(c[1], i) if i >= 0 else -1
                if i < 0 or j < 0 or text.count(c[0]) != 1:
                    raise RuntimeError("seal mutant %s: markers not found" % name)
                text = text[:i] + text[text.index("\n", j):]
                continue
            if text.count(c) < 1:
                raise RuntimeError("seal mutant %s: text not found" % name)
            text = text.replace(c, ";" if c.endswith(";") else "")
        mdb = "%s_m_%s" % (db, name)
        for k, f in FLAGS.items():
            setattr(inst, f, name != k)
        inst.DRIFT_SKIP = {"keep_c"} if name == "drift_skip" else set()
        global _SEAL_TEXT
        _SEAL_TEXT = text
        with pg.own_mouth("mut"):      # one guarded database per mouth role
            try:
                inst.install(port, mdb, admin, product, seal_text=text, recreate=True)
                r = run(port, mdb, admin)["result"]
            finally:
                pg.run_text(port, "postgres", admin, 'DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % mdb)
        for f in FLAGS.values():
            setattr(inst, f, True)
        inst.DRIFT_SKIP = set()
        _SEAL_TEXT = None
        reds = [k for k, v in r.items() if v == "RED"]
        res[name] = {"caught": bool(reds), "by": reds}
        print("%-12s %s  by: %s" % ("mutant " + name, "CAUGHT" if reds else "NOT CAUGHT", ", ".join(reds) or "-"), flush=True)
    return res


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--admin", default="postgres")
    a = ap.parse_args()
    r = run(a.port, a.db, a.admin)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    raise SystemExit(0 if all(v == "SAFE" for k, v in r["result"].items() if not k.endswith("_part")) else 1)
