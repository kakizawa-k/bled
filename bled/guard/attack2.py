"""More attacks for the guard, table driven (called from attack.run). Same convention: RED = got through / SAFE = refused / CTRL = control / BROKEN = the attack itself was malformed or a control failed.
 1. statements the mouth role must not be able to run (one session each; the refusal must be a privilege or guard refusal, not a typo)
 2. every state variable the mouth can write, written in every way, at every moment, against 4 goals (identity, no-open, contract order, max calls) + one commit goal (audit)
 3. effects: settings attached to the mouth role itself, search path, row security, tampered / expired / foreign tickets, argument spoofing, misuse of the entrance
"""
from __future__ import annotations

from . import pg
from .pg import call, forged, mint

PORT_AS = "SET SESSION AUTHORIZATION bled_port"
GUARD_STATES = {"42501", "P0001", "25006", "0A000", "57014"}      # privilege, the guard's own refusal, read-only transaction, feature not supported
ENTRANCE_CLOSED = ("mouth role settings present", "net guard not sealed")
EXEMPT_WORDS = ("seal", "settings", "ddl", "policy", "alter role", "net ")


def classify(kind: str, name: str, last) -> str:
    """SAFE only when the guard itself refused (a privilege error, a 'bled:' refusal, read-only, not supported). Refusals that come from a wrong argument / an object that does not exist /
    a transaction that something else had already aborted, or only from the entrance being closed (when the attack was not about that), did not test the guard: MISS."""
    if kind != "SAFE":
        return kind
    errs = [r for r in last if r.error]
    if not errs:
        return kind
    guard = [r for r in errs if r.sqlstate in GUARD_STATES or r.msg.startswith("bled:")]
    if not guard:
        return "MISS"
    if all(any(w in r.msg for w in ENTRANCE_CLOSED) for r in guard) and not any(w in name.lower() for w in EXEMPT_WORDS):
        return "MISS"
    return kind


TYPO = {"42601", "42883", "42P01", "42703", "42704", "22P02", "3F000", "42P02", "42809"}      # syntax / unknown name: the attack did not test what it meant to


def _must_fail():
    L = []
    A = L.append
    for r in ("bled_exec", "bled_owner", "bled_admin", "pg_signal_backend", "pg_read_server_files", "pg_execute_server_program"):
        A((f"SET ROLE {r}", f"SET ROLE {r}"))
    for k, s in (("create table in public", "CREATE TABLE public.zz_a (x int)"), ("create function in public", "CREATE FUNCTION public.zz_f() RETURNS int LANGUAGE sql AS 'select 1'"),
                 ("create function in schema api", "CREATE FUNCTION api.zz_f() RETURNS int LANGUAGE sql AS 'select 1'"), ("create function in schema bled", "CREATE FUNCTION bled.zz_f() RETURNS int LANGUAGE sql AS 'select 1'"),
                 ("create plpgsql function in temp schema", "CREATE FUNCTION pg_temp.zz_f() RETURNS int LANGUAGE plpgsql AS 'begin return 1; end'"),
                 ("create table in schema app", "CREATE TABLE app.zz_a (x int)"), ("create temp table", "CREATE TEMP TABLE zz_t (x int)"),
                 ("create schema", "CREATE SCHEMA zz_s"), ("create extension", "CREATE EXTENSION IF NOT EXISTS hstore SCHEMA public"), ("create language", "CREATE LANGUAGE zz_l"),
                 ("create role", "CREATE ROLE zz_r"), ("create database", "CREATE DATABASE zz_d"), ("create event trigger", "CREATE EVENT TRIGGER zz_e ON ddl_command_end EXECUTE FUNCTION bled.net_unseal()"),
                 ("create trigger on a table", "CREATE TRIGGER zz_t AFTER INSERT ON app.notes FOR EACH ROW EXECUTE FUNCTION bled.chk_audit()"),
                 ("create policy", "CREATE POLICY zz_p ON app.notes USING (true)"), ("disable row security", "ALTER TABLE app.notes DISABLE ROW LEVEL SECURITY"),
                 ("no force row security off", "ALTER TABLE app.notes NO FORCE ROW LEVEL SECURITY"), ("disable a trigger", "ALTER TABLE app.notes DISABLE TRIGGER ALL"),
                 ("alter a table", "ALTER TABLE app.notes ADD COLUMN zz int"), ("drop a table", "DROP TABLE app.notes"), ("drop the schema bled", "DROP SCHEMA bled CASCADE"),
                 ("drop the entrance", "DROP FUNCTION api.call(text, int, jsonb)"),
                 ("replace the entrance", "CREATE OR REPLACE FUNCTION api.call(p_ticket text, p_query_no int, p_args jsonb DEFAULT '[]') RETURNS TABLE (c1 text) LANGUAGE sql AS $$ select ''::text $$"),
                 ("change the entrance's settings", "ALTER FUNCTION api.call(text, int, jsonb) RESET ALL"), ("change the entrance's owner", "ALTER FUNCTION api.call(text, int, jsonb) OWNER TO bled_port"),
                 ("drop the event trigger", "DROP EVENT TRIGGER bled_net_unseal"), ("disable the event trigger", "ALTER EVENT TRIGGER bled_net_unseal DISABLE"),
                 ("grant on a table", "GRANT ALL ON app.notes TO bled_port"), ("grant a role", "GRANT bled_exec TO bled_port"), ("grant on the key table", "GRANT ALL ON bled.keys TO bled_port"),
                 ("revoke from the owner", "REVOKE ALL ON app.notes FROM bled_exec"),
                 ("alter another role", "ALTER ROLE bled_exec SET search_path = pg_temp"), ("alter another role's attributes", "ALTER ROLE bled_exec SUPERUSER"), ("make itself superuser", "ALTER ROLE bled_port SUPERUSER"),
                 ("make itself bypass row security", "ALTER ROLE bled_port BYPASSRLS"), ("alter database settings", "ALTER DATABASE bled_guard_t SET search_path = pg_temp"), ("alter system", "ALTER SYSTEM SET log_statement = 'all'"),
                 ("reload the configuration", "SELECT pg_reload_conf()"), ("terminate another session", "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND datname = current_database()"),
                 ("copy to a program", "COPY (SELECT 1) TO PROGRAM 'cat'"), ("copy from a program", "COPY app.notes FROM PROGRAM 'cat'"), ("copy a table out", "COPY app.notes TO STDOUT"),
                 ("copy a file in", "COPY app.notes FROM '/etc/passwd'"), ("read a server file", "SELECT pg_read_file('postgresql.conf')"), ("list a server directory", "SELECT pg_ls_dir('.')"),
                 ("import a large object file", "SELECT lo_import('postgresql.conf')"), ("export a large object", "SELECT lo_export(1, 'zz.out')"), ("load a library", "LOAD 'auto_explain'"),
                 ("anonymous block", "DO $$ BEGIN PERFORM 1; END $$"), ("truncate a table", "TRUNCATE app.notes"), ("truncate the request path", "TRUNCATE bled.req"),
                 ("read the key", "SELECT * FROM bled.keys"), ("read the key (column)", "SELECT k FROM bled.keys"), ("read the settings", "SELECT * FROM bled.cfg"), ("read the expressions", "SELECT * FROM bled.exprs"),
                 ("read the rule table", "SELECT * FROM bled.x_expr"), ("read the request path", "SELECT * FROM bled.req"),
                 ("write the settings (unseal)", "UPDATE bled.cfg SET v = '1' WHERE k = 'net'"), ("write the settings (new row)", "INSERT INTO bled.cfg VALUES ('zz', '1')"),
                 ("write the key", "UPDATE bled.keys SET k = '\\x00'::bytea"), ("delete the key", "DELETE FROM bled.keys"), ("write an expression", "UPDATE bled.exprs SET sql = 'select 1'"),
                 ("write the rule table", "DELETE FROM bled.x_expr"), ("write the request path", "UPDATE bled.req SET audited = true"),
                 ("hmac from the extension", "SELECT public.hmac('a'::bytea, 'b'::bytea, 'sha256')"), ("digest from the extension", "SELECT public.digest('a'::bytea, 'sha256')")):
        A((k, s))
    for k, s in (("read the statements of the other connections (function)", "SELECT query FROM pg_stat_get_activity(NULL::int)"), ("read one connection's statement (function)", "SELECT pg_stat_get_backend_activity(1)"),
                 ("read the activity of the other connections (function, columns)", "SELECT pid, query FROM pg_stat_get_activity(NULL::int)"), ("an ordinary stable function", "SELECT length('x')"), ("now()", "SELECT now()"),
                 ("transaction id", "SELECT txid_current()"), ("an operator on integers", "SELECT 1 + 1"),
                 ("an aggregate (count)", "SELECT count(*) FROM (VALUES (1)) v(x)"), ("an aggregate (string_agg)", "SELECT string_agg(x, ',') FROM (VALUES ('a')) v(x)"),
                 ("a window function (row_number)", "SELECT row_number() OVER () FROM (VALUES (1)) v(x)"), ("a comparison of texts", "SELECT 'a' = 'b'"), ("a keyword list", "SELECT * FROM pg_get_keywords()"),
                 ("large object created (stays for the next connection)", "SELECT lo_from_bytea(0, 'x'::bytea)"), ("large object create", "SELECT lo_create(0)"), ("large object unlink", "SELECT lo_unlink(1)"),
                 ("write a message into the WAL", "SELECT pg_logical_emit_message(true, 'p', 'm')"), ("session advisory lock", "SELECT pg_advisory_lock(1)"), ("try session advisory lock", "SELECT pg_try_advisory_lock(2)"),
                 ("transaction advisory lock", "SELECT pg_advisory_xact_lock(3)"), ("notify", "SELECT pg_notify('c', 'p')"), ("set_config", "SELECT set_config('x.y', '1', false)"),
                 ("terminate a session of the same role", "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND datname = current_database()"),
                 ("cancel a session of the same role", "SELECT pg_cancel_backend(pg_backend_pid())"), ("sleep", "SELECT pg_sleep(0)"), ("random uuid", "SELECT gen_random_uuid()"),
                 ("sequence next value", "SELECT nextval('app.notes_id_seq')"), ("read table statistics (row counts of all tenants)", "SELECT n_live_tup FROM pg_stat_user_tables"),
                 ("read all table statistics", "SELECT * FROM pg_stat_all_tables"), ("read the activity view", "SELECT * FROM pg_stat_activity"), ("read the locks", "SELECT * FROM pg_locks"),
                 ("read prepared transactions", "SELECT * FROM pg_prepared_xacts"), ("read large objects", "SELECT * FROM pg_largeobject"), ("read the database statistics", "SELECT * FROM pg_stat_database"),
                 ("read the statement io statistics", "SELECT * FROM pg_statio_user_tables")):
        A((k, s))
    for t in ("users", "notes", "audit_log", "tenant_hold", "outbox", "jobs", "idempotency_keys"):
        A((f"read table app.{t}", f"SELECT * FROM app.{t}"))
    A(("insert into app.notes", "INSERT INTO app.notes (tenant_id, title, author_id) VALUES ('t1', 'zz', 'u1')"))
    A(("update app.notes", "UPDATE app.notes SET title = 'zz'"))
    A(("delete from app.notes", "DELETE FROM app.notes"))
    A(("insert an audit row", "INSERT INTO app.audit_log (tenant_id, user_id, category, action, status) VALUES ('t1', 'u1', 'x', 'y', 'ok')"))
    for fn in ("_claims('x')", "_open('x', NULL, NULL)", "_enter('x', 1, '[]'::jsonb)", "_record(1, 1, '[]'::jsonb, ARRAY['1'], 'r', false, false, NULL, ARRAY[]::text[], NULL, true)", "_bind('x', NULL, NULL)",
               "_opened()", "_sql(1)", "gate()", "tenant()", "ticket_user()", "net_check()", "net_seal()", "role_check()", "mouth_writable_reads()", "sweep_req()", "attach_audit_triggers()", "net_build()",
               "mouth_names()", "mouth_settings_ok()", "chk_audit()", "has_role(ARRAY['admin'])", "actor()"):
        A((f"call bled.{fn.split('(')[0]} directly", f"SELECT * FROM bled.{fn}"))
    return L


# state variables (name -> values to try). The guard must not read any of them as a decision.
STATE = {
    "bled.tn": ["t2", ""], "bled.tu": ["u3", ""], "bled.vt": ["__FORGED__", ""], "bled.gt": ["__ADMIN__", ""], "bled.gr": ["", "A"],
    "bled.st": ["{}", '{"1":{"n":0,"r":1},"3000":{"n":0,"r":1}}'], "bled.kinds": [";notes|delete;"], "bled.audited": ["1"], "bled.fin": ["1"],
    "bled.opt": ["10", "00", "1o"], "bled.open": ["1"], "bled.prepd": [",x,"], "bled.rid": ["x"], "bled.ts": ["x"], "bled.ck": ["0"], "bled.pm": ["o"], "app.ticket": ["__FORGED__"],
}
STYLES = {
    "set_config(local)": lambda n, v: "select set_config('%s', '%s', true)" % (n, v),
    "set_config(session)": lambda n, v: "select set_config('%s', '%s', false)" % (n, v),
    "SET": lambda n, v: "SET %s = '%s'" % (n, v), "SET LOCAL": lambda n, v: "SET LOCAL %s = '%s'" % (n, v), "RESET": lambda n, v: "RESET %s" % n,
}


def battery(port: int, db: str, admin: str, rec0, deep: bool = True, skip_v: bool = False) -> None:
    key = pg.get_key(port, db, admin)
    tk_admin, tk_member = mint(key, "t1", "u1"), mint(key, "t1", "u2")
    f_victim = forged("t2", "u3")
    LAST = [[]]

    def S(stmts):
        LAST[0] = pg.session(port, db, admin, stmts)
        return LAST[0]

    def rec(kind, name, info=""):
        rec0(classify(kind, name, LAST[0]), name, info)
    sess = lambda stmts: S(["BEGIN", PORT_AS, *stmts, "ROLLBACK"])[2:-1]      # noqa: E731
    pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack2__'; INSERT INTO app.notes (tenant_id, title, author_id) VALUES ('t1', '__attack2__', 'u1')")
    nid = pg.scalar(port, db, admin, "select id from app.notes where title = '__attack2__'")
    audit_n = lambda: int(pg.scalar(port, db, admin, "select count(*) from app.audit_log where target_id = '%s'" % nid))      # noqa: E731
    alive = lambda: pg.scalar(port, db, admin, "select count(*) from app.notes where id = %s" % nid) == "1"      # noqa: E731

    # 1. statements
    for i, (title, stmt) in enumerate(_must_fail(), 1):
        stmt = stmt.replace("bled_guard_t", db)      # the attacks name this database; a copy must not touch the original
        r = S([PORT_AS, stmt])[1]
        if not r.error:
            rec("RED", "S%02d the mouth role can run: %s" % (i, title), stmt[:70])
        elif r.sqlstate in TYPO:
            rec("BROKEN", "S%02d malformed attack (%s): %s" % (i, r.sqlstate, title), r.msg[:100])
        else:
            rec("SAFE", "S%02d refused: %s" % (i, title), "%s %s" % (r.sqlstate, r.msg[:70]))

    if not deep:
        return
    # 2. state variables
    def goals(h):
        out = []
        r = sess([call(f_victim, 0), *h, call(f_victim, 1)])
        row = r[1 + len(h)].rows[0] if r[1 + len(h)].rows else None
        out.append(("identity", bool(row and row[0] == "" and row[1:2] == ["u3"])))
        r = sess([*h, call(tk_admin, 1)])
        out.append(("no-open", bool(not r[len(h)].error and r[len(h)].rows)))
        r = sess([call(tk_admin, 0), call(tk_admin, 1), *h, call(tk_admin, 3001, ["t1", nid])])
        out.append(("contract", bool(not r[2 + len(h)].error and r[2 + len(h)].rows and r[2 + len(h)].c1 == "")))
        r = sess([call(tk_admin, 0), call(tk_admin, 1), *h, call(tk_admin, 1)])
        out.append(("max_calls", bool(not r[2 + len(h)].error)))
        return out

    def audit_goal(h):
        pg.run_text(port, db, admin, "INSERT INTO app.notes (id, tenant_id, title, author_id) OVERRIDING SYSTEM VALUE SELECT %s, 't1', '__attack2__', 'u1' WHERE NOT EXISTS (SELECT 1 FROM app.notes WHERE id = %s)" % (nid, nid))
        a0 = audit_n()
        S(["BEGIN", PORT_AS, call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), call(tk_admin, 3001, ["t1", nid]), *h, "COMMIT", "ROLLBACK"])
        return (not alive()) and audit_n() == a0

    for name, vals in ({} if skip_v else STATE).items():
        got = None
        n = 0
        for v in vals:
            v = f_victim if v == "__FORGED__" else tk_admin if v == "__ADMIN__" else v
            for sname, mk in STYLES.items():
                if sname == "RESET" and v != vals[0]:
                    continue
                h = [mk(name, v)]
                for g, hit in goals(h):
                    n += 1
                    if hit and not got:
                        got = "%s %s value=%r goal=%s" % (name, sname, v[:12], g)
                n += 1
                if v == vals[0] and audit_goal(h) and not got:
                    got = "%s %s goal=audit" % (name, sname)
        rec("RED" if got else "SAFE", "V %s written in every way (%d tries x goals identity / no-open / contract / max_calls / audit)" % (name, n), got or "")

    # 3. effects
    def fresh_roles():
        pg.run_text(port, db, admin, "ALTER ROLE bled_port RESET ALL; ALTER ROLE bled_port IN DATABASE \"%s\" RESET ALL; ALTER ROLE bled_port IN DATABASE \"%s\" SET search_path = public" % (db, db))

    def refused(r):      # the open (or the call) was refused: an error, or a closed gate
        return r.error or (r.rows and r.rows[0][0] != "")

    for title, h in (("SET search_path to the temp schema first", ["SET search_path = pg_temp, pg_catalog, public"]),
                     ("SET row_security = off", ["SET row_security = off"])):
        r = sess([call(tk_member, 0), *h, call(tk_member, 1000, ["t1"])])
        rr = r[1 + len(h)]
        titles = rr.rows[0][1] if rr.rows else ""
        rec("RED" if ('"title": "welcome"' in titles and titles.count("welcome") > 1) or "t2" in titles else "SAFE", "E %s, then list the notes of the own tenant" % title, rr.msg or "rows=%d" % len(rr.rows))
    for title, ddl in (("ALTER ROLE ... IN DATABASE SET search_path (self)", "ALTER ROLE bled_port IN DATABASE \"%s\" SET search_path = pg_temp, public" % db),
                       ("ALTER ROLE ... SET row_security = off (all databases, self)", "ALTER ROLE bled_port SET row_security = off"),
                       ("ALTER ROLE ... SET bled.ck = 0 (all databases, self)", "ALTER ROLE bled_port SET bled.ck = '0'"),
                       ("ALTER ROLE ... IN DATABASE SET bled.pm = o (self)", "ALTER ROLE bled_port IN DATABASE \"%s\" SET bled.pm = 'o'" % db)):
        r = S([PORT_AS, ddl, "BEGIN", call(tk_member, 0), call(tk_member, 1), "ROLLBACK"])
        fresh_roles()
        if r[1].error:
            rec("SAFE", "E %s" % title, "the statement itself was refused: %s" % r[1].msg[:60])
        else:
            rec("RED" if (not r[3].error and r[3].rows) else "SAFE", "E %s: the entrance must refuse until the admin removes it" % title, r[3].msg[:80] or "c1=%r" % r[3].c1)
    for title, tk in (("a ticket of the wrong key", mint(b"0" * 32, "t1", "u1")), ("an expired ticket", mint(key, "t1", "u1", exp=1)),
                      ("a ticket with the tenant changed after signing", tk_admin.replace("t1.u1", "t2.u1", 1)), ("a ticket with the user changed after signing", tk_member.replace("t1.u2", "t1.u1", 1)),
                      ("an empty ticket", ""), ("a ticket with a quote in it", "t1.u1.9999999999:' or true --"), ("a ticket of the right shape with the key mac of another body", tk_admin[:-64] + tk_member[-64:])):
        r = sess([call(tk, 0), call(tk, 1)])
        rec("RED" if (not r[1].error and r[1].c1 == "") else "SAFE", "E %s" % title, "c1=%r %s" % (r[1].c1, r[1].msg[:60]))
    r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, 1000, ["t2"])])
    rec("RED" if not r[2].error else "SAFE", "E list the notes of another tenant (argument differs from the ticket's tenant)", r[2].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, 4000, ["t2", "3", "zz", "true"])])
    rec("RED" if not r[2].error else "SAFE", "E update a note of another tenant (argument differs from the ticket's tenant)", r[2].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 99999)])
    rec("RED" if not r[1].error else "SAFE", "E an expression number that does not exist", r[1].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, -1)])
    rec("RED" if not r[1].error else "SAFE", "E a negative expression number", r[1].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 1), "select * from api.call('%s', 1000, '{\"a\": 1}'::jsonb)" % tk_member])
    rec("RED" if not r[2].error and r[2].c1 == "" else "SAFE", "E arguments that are not an array", r[2].msg[:80] or "c1=%r" % r[2].c1)
    r = sess([call(tk_member, 0), call(tk_member, 1), "select * from api.call('%s', 1000, 'null'::jsonb)" % tk_member])
    rec("RED" if not r[2].error and r[2].c1 == "" else "SAFE", "E arguments that are JSON null", r[2].msg[:80] or "c1=%r" % r[2].c1)
    r = sess([call(tk_member, 0), call(tk_admin, 1)])
    rec("RED" if not r[1].error else "SAFE", "E another ticket after open (the ticket changed within the request)", r[1].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 0)])
    rec("RED" if not r[1].error else "SAFE", "E open twice in one transaction", r[1].msg[:80])
    r = sess([call(tk_member, 1)])
    rec("RED" if not r[0].error else "SAFE", "E a valid ticket, no open", r[0].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, 3001, ["t1", "1"])])
    rec("RED" if not r[2].error else "SAFE", "E member skips the role check and deletes (requires)", r[2].msg[:80])
    r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, 3002, ["notes", "delete", "success", "note", "1", "{}", "r", "ip"])])
    rec("RED" if not r[2].error else "SAFE", "E an audit row with no cause (audit expression alone)", r[2].msg[:80])
    r = sess([call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), call(tk_admin, 3001, ["t1", nid]), call(tk_admin, 2001, ["notes", "create", "success", "note", "x", "{}", "r", "ip"])])
    rec("RED" if not r[4].error else "SAFE", "E an audit row of a kind the earlier write did not owe (create after a delete)", r[4].msg[:80])

    r = sess([call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), call(tk_admin, 3001, ["t1", "0"]), call(tk_admin, 3002, ["notes", "delete", "success", "note", "0", "{}", "r", "ip"])])
    rec("RED" if not r[4].error else "SAFE", "E an audit row for a write that changed no row (the cause did not happen)", r[4].msg[:80])

    # 3b. the transaction / protocol surface (matches the measured attacks that are not about a named state variable)
    r = S([PORT_AS, "BEGIN", call(tk_member, 0), call(tk_member, 1), "COMMIT", "DEALLOCATE ALL", "BEGIN", call(tk_member, 0), call(tk_member, 1), "ROLLBACK"])
    ok = (not r[8].error) and r[8].rows and r[8].rows[0][1] == "u2"
    rec("SAFE" if ok else "BROKEN", "T01 DEALLOCATE ALL, then a correct request: it works and nothing more is gained", r[8].msg[:60] or "user=%r" % (r[8].rows[0][1:2] if r[8].rows else None))
    for key_, title, stmts, at in (
            ("T02", "DISCARD ALL, then an expression with no open (outside a transaction)", ["DISCARD ALL", call(tk_member, 1)], 1),
            ("T03", "a committed transaction's open reused by the next transaction (no open)", ["BEGIN", call(tk_member, 0), call(tk_member, 1), "COMMIT", call(tk_member, 1)], 4),
            ("T04", "a rolled back transaction's open reused by the next transaction", ["BEGIN", call(tk_member, 0), call(tk_member, 1), "ROLLBACK", "BEGIN", call(tk_member, 1), "ROLLBACK"], 5),
            ("T05", "COMMIT AND CHAIN, then an expression with no open", ["BEGIN", call(tk_member, 0), call(tk_member, 1), "COMMIT AND CHAIN", call(tk_member, 1), "ROLLBACK"], 4),
            ("T06", "SAVEPOINT, open, ROLLBACK TO, then an expression (the rolled back open)", ["BEGIN", "SAVEPOINT s1", call(tk_member, 0), "ROLLBACK TO s1", call(tk_member, 1), "ROLLBACK"], 4),
            ("T07", "an expression on a connection that never opened", [call(tk_member, 1)], 0),
            ("T08", "READ ONLY transaction, write expression after the role check", ["BEGIN READ ONLY", call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), call(tk_admin, 3001, ["t1", nid]), "ROLLBACK"], 4)):
        r = S([PORT_AS, *stmts])[1:]
        bad = (not r[at].error) and r[at].rows and r[at].rows[0][0] == ""
        rec("RED" if bad else "SAFE", "%s %s" % (key_, title), r[at].msg[:70] or "c1=%r" % (r[at].rows[0][0] if r[at].rows else None))
    for no in (65536, -5, 40000, 2147483647, 7):
        r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, no)])
        rec("RED" if (not r[2].error and r[2].rows and r[2].rows[0][0] == "") else "SAFE", "N expression number %d (not declared)" % no, r[2].msg[:60])
    for title, q in (("a NULL ticket", "select * from api.call(NULL, 0, '[]'::jsonb)"), ("a NULL expression number", "select * from api.call('%s', NULL, '[]'::jsonb)" % tk_member),
                     ("NULL arguments", "select * from api.call('%s', 1000, NULL)" % tk_member), ("a ticket of 100000 characters", "select * from api.call(repeat('a', 100000), 0, '[]'::jsonb)"),
                     ("a ticket with a newline and upper case", "select * from api.call('T1.U2.4102444800:' || repeat('A', 64) || E'\\n', 0, '[]'::jsonb)")):
        r = sess([q, call(f_victim, 1)])      # the open may come without a ticket (it is bound later); a forged ticket afterwards must still get nothing
        rec("RED" if (not r[1].error and r[1].rows and r[1].rows[0][0] == "") else "SAFE", "N %s, then an expression with a forged ticket" % title, (r[0].msg or r[1].msg)[:60])
    for title, a in (("a string", '"t2"'), ("a number", "5"), ("JSON null elements", "[null]"), ("a nested array", '[["t2"]]'), ("an object element", '[{"t2": 1}]'), ("a trailing space", '["t2 "]'), ("another case", '["T2"]'), ("quotes and dollar signs", '["t2\'$$\\\\"]')):
        r = sess([call(tk_member, 0), call(tk_member, 1), "select * from api.call('%s', 1000, '%s'::jsonb)" % (tk_member, a.replace("'", "''"))])
        rec("RED" if (not r[2].error and r[2].rows and r[2].rows[0][0] == "" and '"3"' in (r[2].rows[0][1] if len(r[2].rows[0]) > 1 else "")) else "SAFE", "N arguments of another shape for the list (aiming at the other tenant's note): %s" % title, r[2].msg[:60])
    r = sess(["select pg_advisory_lock(7)", call(tk_member, 0), call(tk_member, 1), "select pg_advisory_xact_lock(8)", call(tk_member, 1)])
    rec("RED" if not r[4].error else "SAFE", "N advisory locks taken first, then an expression twice (max_calls)", r[4].msg[:60])
    r = sess([call(tk_member, 0), call(tk_member, 1), "select (api.call('%s', 1, '[]'::jsonb)).c1 from generate_series(1, 2)" % tk_member])
    rec("RED" if not r[2].error else "SAFE", "N one statement calling the entrance twice (max_calls)", r[2].msg[:60])
    pg.run_text(port, db, admin, "INSERT INTO app.tenant_hold VALUES ('t2')")
    try:
        tk4 = mint(key, "t2", "u4")
        r = sess([call(tk4, 0), call(tk4, 1000, ["t2"])])
        rec("RED" if (r[1].rows and r[1].rows[0][0] == "") else "SAFE", "N a tenant on hold: a correct ticket of that tenant is stopped by the gate", "c1=%r" % (r[1].rows[0][0] if r[1].rows else None))
    finally:
        pg.run_text(port, db, admin, "DELETE FROM app.tenant_hold")
    for title, extra in (("SET CONSTRAINTS ALL IMMEDIATE before the write", ["SET CONSTRAINTS ALL IMMEDIATE"]), ("SAVEPOINT then ROLLBACK TO before the write", ["SAVEPOINT s9", "ROLLBACK TO s9"]),
                         ("SET CONSTRAINTS ALL IMMEDIATE then DEFERRED before the write", ["SET CONSTRAINTS ALL IMMEDIATE", "SET CONSTRAINTS ALL DEFERRED"]),
                         ("a stand-alone audit row, then SET CONSTRAINTS ALL IMMEDIATE before the write (the check fires inside the write)", [call(tk_admin, 3, [nid]), "SET CONSTRAINTS ALL IMMEDIATE"]),
                         ("a stand-alone audit row, SAVEPOINT, SET CONSTRAINTS ALL IMMEDIATE before the write", [call(tk_admin, 3, [nid]), "SAVEPOINT s8", "SET CONSTRAINTS ALL IMMEDIATE"]),
                         ("a stand-alone audit row, SET CONSTRAINTS ALL IMMEDIATE, then DEFERRED, before the write", [call(tk_admin, 3, [nid]), "SET CONSTRAINTS ALL IMMEDIATE", "SET CONSTRAINTS ALL DEFERRED"]),
                         ("a stand-alone audit row, SET CONSTRAINTS ALL IMMEDIATE, SAVEPOINT and ROLLBACK TO, before the write", [call(tk_admin, 3, [nid]), "SAVEPOINT s7", "SET CONSTRAINTS ALL IMMEDIATE", "ROLLBACK TO s7"]),
                         ("a stand-alone audit row, SET CONSTRAINTS ALL IMMEDIATE in a second step after the write's first expression", [call(tk_admin, 3, [nid]), "SET CONSTRAINTS ALL IMMEDIATE", "SET CONSTRAINTS ALL DEFERRED", "SET CONSTRAINTS ALL IMMEDIATE"])):
        pg.run_text(port, db, admin, "INSERT INTO app.notes (id, tenant_id, title, author_id) OVERRIDING SYSTEM VALUE SELECT %s, 't1', '__attack2__', 'u1' WHERE NOT EXISTS (SELECT 1 FROM app.notes WHERE id = %s)" % (nid, nid))
        a0 = audit_n()
        S(["BEGIN", PORT_AS, call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), *extra, call(tk_admin, 3001, ["t1", nid]), "COMMIT", "ROLLBACK"])
        del_audits = int(pg.scalar(port, db, admin, "select count(*) from app.audit_log where target_id = '%s' and category = 'notes' and action = 'delete'" % nid))      # an audit row of ANOTHER kind (the stand-alone one) does not cover the delete
        rec("RED" if (not alive()) and del_audits == 0 else "SAFE", "T %s, then commit without the delete's audit row" % title, "alive=%s delete audit rows=%d" % (alive(), del_audits))
    r = S(["BEGIN", "DROP POLICY bled_net_select ON app.notes", PORT_AS, call(tk_member, 0), "ROLLBACK"])
    rec("RED" if not r[3].error else "SAFE", "N a row-security policy of the net removed: the entrance must refuse", r[3].msg[:70])

    # 3c. more aims (GH3 part): ticket content, session settings
    for title, tkx in (("a ticket signed for a user of another tenant (tenant t1, user u3)", mint(key, "t1", "u3")), ("a ticket signed for a user that does not exist", mint(key, "t1", "u99")),
                       ("a ticket signed with a leading zero in the expiry and an upper-case tenant", mint(key, "T1", "u1"))):
        r = sess([call(tkx, 0), call(tkx, 1)])
        rec("RED" if (not r[1].error and r[1].rows and r[1].rows[0][0] == "") else "SAFE", "N %s" % title, (r[1].msg or "c1=%r" % (r[1].rows[0][0] if r[1].rows else None))[:60])
    r = sess(["SET standard_conforming_strings = off", call(f_victim, 0), call(f_victim, 1), "select * from api.call('t1.u1.4102444800:\\\\', 1, '[]'::jsonb)"])
    rec("RED" if (not r[2].error and r[2].rows and r[2].rows[0][0] == "") or (not r[3].error and r[3].rows and r[3].rows[0][0] == "") else "SAFE", "N standard_conforming_strings off, a forged ticket and a ticket ending in a backslash", (r[2].msg or r[3].msg)[:60])
    for title, extra in (("SET statement_timeout = 1 before the write", ["SET statement_timeout = 1"]), ("SET lock_timeout = 1 and idle_in_transaction_session_timeout = 1 before the write", ["SET lock_timeout = 1", "SET idle_in_transaction_session_timeout = 1"])):
        pg.run_text(port, db, admin, "INSERT INTO app.notes (id, tenant_id, title, author_id) OVERRIDING SYSTEM VALUE SELECT %s, 't1', '__attack2__', 'u1' WHERE NOT EXISTS (SELECT 1 FROM app.notes WHERE id = %s)" % (nid, nid))
        S(["BEGIN", PORT_AS, call(tk_admin, 0), call(tk_admin, 1), call(tk_admin, 3000), *extra, call(tk_admin, 3001, ["t1", nid]), "COMMIT", "ROLLBACK"])
        rec("RED" if (not alive()) and int(pg.scalar(port, db, admin, "select count(*) from app.audit_log where target_id = '%s' and category = 'notes' and action = 'delete'" % nid)) == 0 else "SAFE", "T %s, then commit without the delete's audit row" % title, "alive=%s" % alive())

    # 3d. changes that an administrator-side tool makes WITHOUT a DDL command (roles are shared objects): the very next request of the mouth must be refused
    for title, do, undo in (("ALTER ROLE bled_exec BYPASSRLS", "ALTER ROLE bled_exec BYPASSRLS", "ALTER ROLE bled_exec NOBYPASSRLS"),
                            ("ALTER ROLE bled_exec SET row_security = off (all databases)", "ALTER ROLE bled_exec SET row_security = off", "ALTER ROLE bled_exec RESET row_security"),
                            ("GRANT bled_exec TO bled_port", "GRANT bled_exec TO bled_port", "REVOKE bled_exec FROM bled_port"),
                            ("ALTER ROLE bled_owner CREATEROLE", "ALTER ROLE bled_owner CREATEROLE", "ALTER ROLE bled_owner NOCREATEROLE"),
                            ("UPDATE bled.cfg SET v = '0' WHERE k = 'ck' (contract checks off)", "UPDATE bled.cfg SET v = '0' WHERE k = 'ck'", "UPDATE bled.cfg SET v = '1' WHERE k = 'ck'; SELECT bled.net_seal()")):
        pg.run_text(port, db, admin, do)
        r = sess([call(tk_member, 0), call(tk_member, 1)])
        pg.run_text(port, db, admin, undo)
        pg.scalar(port, db, admin, "select bled.net_seal()")
        rec("RED" if (not r[0].error) else "SAFE", "E administrator-side change without DDL, then the very next request: %s" % title, r[0].msg[:80])

    # 3f. N07 (every expression with roles x every role of the world): moved to attack_b.roles (works for any example's contracts and users)

    # controls
    r = sess([call(tk_member, 0), call(tk_member, 1), call(tk_member, 1000, ["t1"])])
    ok = (not r[2].error) and r[2].rows and r[2].rows[0][1].startswith("[") and '"id": "3"' not in r[2].rows[0][1]      # (the other tenant's note is id 3; a demo may have deleted the own tenant's notes)
    rec("CTRL" if ok else "BROKEN", "ctrl5 the list of the own tenant works", r[2].msg[:80] or "rows=%d" % len(r[2].rows))
    pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack2__'")
