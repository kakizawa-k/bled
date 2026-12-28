"""install / check for the guard: core -> product (world + product.sql) -> generated rule table -> key -> seal."""
from __future__ import annotations

import json
import pathlib
import tempfile

from . import gen_checks, pg

SQL = pathlib.Path(__file__).resolve().parent / "sql"

ROLES = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_owner') THEN CREATE ROLE bled_owner NOLOGIN; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_exec') THEN CREATE ROLE bled_exec NOLOGIN; END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_call') THEN CREATE ROLE bled_call NOLOGIN; END IF;   -- owns api.call: the only role that runs the request-state functions
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_port') THEN CREATE ROLE bled_port LOGIN; END IF;   -- no password: set one (or use a certificate) in a real deployment
END $$;
-- the guard's roles: whatever they carried from an earlier life (superuser, create role, bypass row security ...) is taken away on every install
ALTER ROLE bled_owner NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE bled_exec NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE bled_call NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE bled_port NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_in') THEN ALTER ROLE bled_in NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS; END IF; END $$;
DO $$ DECLARE m record; BEGIN
  FOR m IN SELECT g.rolname AS grp, r.rolname AS mem FROM pg_auth_members a JOIN pg_roles g ON g.oid = a.roleid JOIN pg_roles r ON r.oid = a.member WHERE r.rolname IN ('bled_owner', 'bled_exec', 'bled_call', 'bled_port', 'bled_in') LOOP
    EXECUTE format('REVOKE %I FROM %I', m.grp, m.mem);      -- no memberships (a membership would hand the mouth the executing role's privileges)
  END LOOP;
END $$;
"""


def install(port: int, db: str, admin: str, product: str | None = None, core_text: str | None = None, recreate: bool = False, split: bool = False, seal_text: str | None = None) -> dict:
    prod = pathlib.Path(product) if product else gen_checks.default_product()
    psql_sql = lambda sql, d="postgres": pg.run_text(port, d, admin, sql)      # noqa: E731
    exists = pg.scalar(port, "postgres", admin, f"select count(*) from pg_database where datname = '{db}'") != "0"
    if exists and not recreate:
        raise RuntimeError(f"database {db!r} already exists; nothing was changed. Pass --recreate to rebuild a database this tool made (it is dropped and created again).")
    if exists:      # rebuild only a database that carries this tool's mark: the guard schema with its settings table and the per-installation tag
        marked = pg.scalar(port, db, admin, "select (to_regclass('bled.cfg') is not null and to_regclass('bled.exprs') is not null)::text") == "true" and             pg.scalar(port, db, admin, "select count(*) from bled.cfg where k = 'ptag'") == "1"
        if not marked:
            raise RuntimeError(f"database {db!r} exists and does not carry this tool's mark (guard schema + settings table); it is not dropped.")
        psql_sql(f'DROP DATABASE "{db}" WITH (FORCE)')
    # One guarded database per mouth role. The guard of a database can only see the shared catalogs of the others, not inside them: a mouth role that may connect to another
    # database could read there whatever that database leaves to PUBLIC, and this guard cannot tell whether a guard stands there. So a mouth role that already connects to
    # another database (an explicit CONNECT in its ACL) is refused here; give each guarded database its own mouth roles (--port-role, --entry-role).
    taken = pg.scalar(port, "postgres", admin, "select coalesce(string_agg(d.datname || ' (' || r.rolname || ')', ', ' order by d.datname), '') from pg_database d cross join lateral aclexplode(d.datacl) a"
                                               " join pg_roles r on r.oid = a.grantee where r.rolname in ('bled_port', 'bled_in') and a.privilege_type = 'CONNECT' and d.datname <> '%s'" % db)
    if taken:
        raise RuntimeError("the mouth roles of this install already connect to another database: %s. One cluster may hold several guarded databases, each with its own mouth roles"
                           " (--port-role / --entry-role, for example bled_port_%s): a mouth role that reaches another database could read there what that database gives to PUBLIC,"
                           " and the guard of this database cannot see inside the other one. Nothing was changed." % (taken, db))
    psql_sql(ROLES)
    if split:     # entry role: LOGIN, no privilege of its own; the mouth role only runs (NOLOGIN) and is reached by SET ROLE (the pooler does it when the connection starts)
        psql_sql("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_in') THEN CREATE ROLE bled_in LOGIN; END IF; END $$; ALTER ROLE bled_in LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS; ALTER ROLE bled_port NOLOGIN; GRANT bled_port TO bled_in")
    else:
        psql_sql("DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bled_in') THEN ALTER ROLE bled_in NOLOGIN; END IF; END $$; ALTER ROLE bled_port LOGIN")
    psql_sql(f'CREATE DATABASE "{db}"')
    psql_sql("CREATE EXTENSION IF NOT EXISTS pgcrypto SCHEMA public", db)
    core = SQL / "core.sql"
    tmp = None
    if core_text is not None:                      # a mutated core (attack --mutants)
        tmp = tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8")
        tmp.write(core_text)
        tmp.close()
        core = pathlib.Path(tmp.name)
    v = {"dbname": db}
    try:
        pg.run_file(port, db, admin, core, v)
    finally:
        if tmp:
            pathlib.Path(tmp.name).unlink()
    if split:
        pg.run_text(port, db, admin, "UPDATE bled.cfg SET v = 'bled_in' WHERE k = 'mouth_in'; GRANT CONNECT ON DATABASE :\"dbname\" TO bled_in", v)
    for f in (prod / "world.sql", prod / "db" / "product.sql"):
        if f.exists():
            pg.run_file(port, db, admin, f, v)
    pg.run_text(port, db, admin, gen_checks.generate(prod), v)
    pg.run_text(port, db, admin, "INSERT INTO bled.keys VALUES (1, gen_random_bytes(32)) ON CONFLICT (id) DO UPDATE SET k = EXCLUDED.k", v)
    if seal_text is None:
        pg.run_file(port, db, admin, SQL / "seal.sql", v)
    else:                                          # a mutated seal (attack --mutants)
        pg.run_text(port, db, admin, seal_text, v)
    pw_accept(port, db, admin)
    return check(port, db, admin, str(prod))


# The passwords of the guard's roles (pg_authid, superuser only: the guard's definer functions cannot read it, so the seal does not see a changed password; guard check does).
# One digest over the mouth roles and the three working roles; the installer takes it as the baseline (cfg key pw), guard check compares.
PW_SQL = ("select md5(coalesce(string_agg(a.rolname || ':' || coalesce(a.rolpassword, '-'), ',' order by a.rolname collate \"C\"), '')) from pg_authid a"
          " where a.rolname = any (bled.mouth_names() || array['bled_owner', 'bled_exec', 'bled_call'])")
CHECK_PASSWORD = True      # attack_a's mutant turns this off and must be found
CHECK_STATE_HASH = True    # the same for state_hash_differs
CLOSE_AGAIN = True         # the same for closing again what the mouth holds


def pw_accept(port: int, db: str, admin: str) -> None:
    pg.run_text(port, db, admin, "INSERT INTO bled.cfg VALUES ('pw', (%s)) ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v" % PW_SQL)


# The columns of bled.x_expr, for drift_test's offline comparison of two contract versions. guard check itself reads the columns from the catalog and reports a difference
# between them and this tuple (so the tuple cannot fall behind the table unnoticed).
FIELDS = ("kind", "req", "rr", "req_eq", "req_any", "mx", "binds", "akinds", "ac", "emit", "aud", "sac", "keep_a", "keep_c", "max_rows", "idem", "roles")
DRIFT_SKIP: set = set()      # attack_a's mutant leaves one column out and must be found (the fields themselves are the columns of bled.x_expr, read from the catalog)


def drift(port: int, db: str, admin: str, product: str | None = None) -> list[str]:
    """What the database holds, against what the contracts say. One line per difference: which expression, which field. [] = none."""
    import json
    cs = gen_checks.load(pathlib.Path(product) if product else gen_checks.default_product())
    want = gen_checks.build(cs)
    out = list(gen_checks.lint(cs))
    names = {n: e["descr"] for n, e in gen_checks.build_exprs(cs).items()}
    fields = [f for f in pg.scalar(port, db, admin, "select string_agg(a.attname, ',' order by a.attnum) from pg_attribute a where a.attrelid = 'bled.x_expr'::regclass"
                                                    " and a.attnum > 0 and not a.attisdropped and a.attname <> 'query_no'").split(",") if f and f not in DRIFT_SKIP]
    if set(fields) | DRIFT_SKIP != set(FIELDS):
        out.append("the columns of bled.x_expr (%s) differ from install.FIELDS (%s)" % (",".join(sorted(set(fields) | DRIFT_SKIP)), ",".join(sorted(FIELDS))))
    rows = json.loads(pg.scalar(port, db, admin, "select coalesce(jsonb_agg(to_jsonb(x) || jsonb_build_object('no', x.query_no)), '[]') from bled.x_expr x where x.query_no >= 1000"))
    have = {r["no"]: r for r in rows}
    for n in sorted(set(want) | set(have)):
        if n not in have:
            out.append("expression %d (%s): in the contract, not in the database" % (n, names.get(n, "?")))
        elif n not in want:
            out.append("expression %d: in the database, not in the contract" % n)
        else:
            for f in fields:      # every column of the rule table; a column the contracts do not give is a difference too
                if have[n].get(f) != json.loads(json.dumps(want[n].get(f))):
                    out.append("expression %d (%s) field %s: database %s, contract %s" % (n, names.get(n, "?"), f, json.dumps(have[n][f]), json.dumps(want[n][f])))
    ex = json.loads(pg.scalar(port, db, admin, "select coalesce(jsonb_agg(jsonb_build_object('no', query_no, 'kind', kind, 'sql', sql)), '[]') from bled.exprs where query_no >= 1000"))
    import re
    wexp = gen_checks.build_exprs(cs)
    have_e = {e["no"]: e for e in ex}
    for n in sorted(set(wexp) | set(have_e)):
        if n not in have_e:
            out.append("expression %d (%s): in the contract, not in the database" % (n, names.get(n, "?")))
        elif n not in wexp:
            out.append("expression %d: in the database, not in the contract" % n)
        else:
            if have_e[n]["kind"] != wexp[n]["kind"]:
                out.append("expression %d (%s) field kind (read / write / audit): database %s, contract %s" % (n, names.get(n, "?"), have_e[n]["kind"], wexp[n]["kind"]))
            if have_e[n]["sql"] != wexp[n]["sql"]:
                out.append("expression %d (%s) field body: the SQL in the database is not the one the contract gives" % (n, names.get(n, "?")))
    for e in ex:                                    # a role list inside a body is compared with the role gates of ITS operation
        n = e["no"]
        c = gen_checks.op_of(cs, n)
        if c is None:
            continue
        wantroles = sorted({x for gt in c.get("gates") or [] if gt.get("kind") == "role" for x in gt.get("roles") or []})
        for m in re.finditer(r"has_role\s*\(\s*array\s*\[([^\]]*)\]", e["sql"], re.I):
            got = sorted(x.strip().strip("'") for x in m.group(1).split(",") if x.strip())
            if got != wantroles:
                out.append("expression %d (%s): the SQL in the database names roles %s, the role gates of its operation say %s" % (n, names.get(n, "?"), got, wantroles))
    src = pg.scalar(port, db, admin, "select prosrc from pg_proc where proname = 'gate_ok' and pronamespace = 'bled'::regnamespace")
    exp = gen_checks.gate_fn_sql(cs)
    exp_body = exp[exp.index("$$") + 2:exp.rindex("$$")]
    if re.sub(r"\s+", " ", src).strip() != re.sub(r"\s+", " ", exp_body).strip():
        out.append("function bled.gate_ok: the database's role gate differs from the one the contracts give")
    return out


def statements_not_preparing(port: int, db: str, admin: str) -> list[str]:
    """Every expression the guard holds is prepared once (PREPARE ... (jsonb) AS <sql>, then DEALLOCATE): the database parses and plans it
    against the real tables without running it. The entrance prepares a statement only on its first call, so a statement that does not
    parse (a typo, a second statement, a column that does not exist) used to pass the install and the check and fail on first use."""
    rows = json.loads(pg.scalar(port, db, admin, "select coalesce(json_agg(json_build_object('n', query_no, 'sql', sql) order by query_no), '[]') from bled.exprs") or "[]")
    out = []
    for r in rows:      # one call each, sent as it is (`psql -c`): a psql script would treat a `;` inside an unclosed parenthesis as part of the statement and join the next lines to it
        try:
            pg.scalar(port, db, admin, "PREPARE bled_check_stmt (jsonb) AS %s; DEALLOCATE bled_check_stmt; SELECT 1" % r["sql"])
        except RuntimeError as exc:
            out.append("expression %d does not prepare: %s" % (r["n"], str(exc).strip()[:200]))
    return out


def check(port: int, db: str, admin: str, product: str | None = None) -> dict:
    """Sealed net, mouth-role check, and the places where the guard reads something the mouth can write. Returns the counts; all 0 (and sealed) = pass."""
    q = lambda s: int(pg.scalar(port, db, admin, s))      # noqa: E731
    res = {
        "sealed": pg.scalar(port, db, admin, "select coalesce((select v from bled.cfg where k = 'net'), '0')") == "1",
        "net_gaps": q("select count(*) from bled.net_check()"),
        "role_findings": q("select count(*) from bled.role_check()"),
        "mouth_writable_reads": q("select count(*) from bled.mouth_writable_reads()"),
        "mouth_exec_extra": q("select count(*) from bled.mouth_exec_check()"),
        "acl_catalogs_unknown": q("select count(*) from bled.acl_catalogs_unknown()"),      # a catalog column of privileges the guard does not read
        "tables_without_audit_trigger": q(
            "select count(*) from bled.guarded_tables() g where g.oid <> to_regclass((select v from bled.cfg where k = 'audit_table'))"
            " and g.oid not in (select to_regclass(btrim(x)) from bled.cfg k, unnest(string_to_array(k.v, ',')) x where k.k = 'audit_exempt' and to_regclass(btrim(x)) is not null)"
            " and not exists (select 1 from pg_trigger t where t.tgrelid = g.oid and t.tgname = 'zz_bled_audit')"),
        "state_drift": q("select count(*) from bled.state_drift()"),
        "state_hash_differs": q("select (not bled.state_ok())::int") if CHECK_STATE_HASH else 0,      # what the entrance reads in every open (roles, memberships, role settings, event triggers, database ACL)
        "expressions_without_rule": q("select count(*) from bled.exprs e where not exists (select 1 from bled.x_expr x where x.query_no = e.query_no)"),
    }
    res["password_changed"] = (0 if pg.scalar(port, db, admin, "select coalesce((select v from bled.cfg where k = 'pw'), '') = (%s)" % PW_SQL) == "t" else 1) if CHECK_PASSWORD else 0
    bad_sql = statements_not_preparing(port, db, admin)
    res["statements_not_preparing"] = len(bad_sql)
    res["statement_lines"] = bad_sql
    dr = drift(port, db, admin, product)
    res["drift_parts"] = [r.strip() for r in pg.scalar(port, db, admin, "select coalesce(string_agg(part, ','), '') from bled.state_drift()").split(",") if r.strip()]
    res["contract_drift"] = len(dr)
    res["drift_lines"] = dr
    res["ok"] = res["sealed"] and all(res[k] == 0 for k in ("net_gaps", "role_findings", "mouth_writable_reads", "mouth_exec_extra", "acl_catalogs_unknown", "state_drift", "state_hash_differs", "password_changed", "tables_without_audit_trigger", "expressions_without_rule", "contract_drift", "statements_not_preparing"))
    # the seal fell because the mouth holds something besides the entrance (an administrator's grant, perhaps with the privilege functions replaced): close it again now.
    # The result above is what was found (ok stays false); the administrator looks at the change and takes the baseline again.
    res["closed_again"] = int(pg.scalar(port, db, admin, "select bled.mouth_exec_close()")) if (CLOSE_AGAIN and res["mouth_exec_extra"] > 0) else 0
    return res
