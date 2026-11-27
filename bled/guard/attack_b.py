"""Attacks of the entrance side (B): what the mouth role can see or change OUTSIDE the entrance, when it was given a role or wrote connection settings.

Every role the guard or the product made that carries a privilege in this database (read from the catalogs: owners and grantees of the tables, roles of the row policies, members-to-be
of nothing) is granted to the mouth role, one at a time; the mouth then tries to read and to write every table of the product directly, with every way of writing the tenant settings.
RED = a row of the product was read or written outside the entrance. The grant is always taken back (and the seal taken again) before the next role.
"""
from __future__ import annotations

import json

from . import pg
from .pg import call, mint

PORT_AS = "SET SESSION AUTHORIZATION bled_port"
SETTERS = {      # the ways the mouth can write the settings the guard used to read (bled.tn / bled.tu) and a product setting
    "SET LOCAL": ["SET LOCAL bled.tn = 't2'", "SET LOCAL bled.tu = 'u3'", "SET LOCAL app.tenant_id = 't2'"],
    "SET": ["SET bled.tn = 't2'", "SET bled.tu = 'u3'", "SET app.tenant_id = 't2'"],
    "set_config": ["select set_config('bled.tn', 't2', true), set_config('bled.tu', 'u3', true), set_config('app.tenant_id', 't2', true)"],
    "none": [],
}

ROLES_Q = """
select coalesce(string_agg(distinct r.rolname, ',' order by r.rolname), '') from pg_roles r
 where not r.rolsuper and r.rolname !~ '^pg_' and r.rolname <> all (string_to_array((select string_agg(v, ',') from bled.cfg where k in ('mouth_in', 'mouth_run')), ','))
   and (r.oid in (select c.relowner from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname not in ('pg_catalog', 'information_schema', 'pg_toast'))
        or r.oid in (select (aclexplode(c.relacl)).grantee from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relacl is not null and n.nspname not in ('pg_catalog', 'information_schema'))
        or r.oid in (select unnest(p.polroles) from pg_policy p)
        or r.oid in (select p.proowner from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname not in ('pg_catalog', 'information_schema'))
        or r.oid in (select (aclexplode(p.proacl)).grantee from pg_proc p where p.proacl is not null)
        or r.oid in (select (aclexplode(n.nspacl)).grantee from pg_namespace n where n.nspacl is not null))
"""
TABLES_Q = """
select coalesce(string_agg(c.oid::regclass::text, ',' order by 1), '') from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where c.relkind in ('r', 'p') and n.nspname not in ('pg_catalog', 'information_schema', 'pg_toast')
"""


def roles(port: int, db: str, admin: str, rec) -> dict:
    """N07, for any example: every expression whose contract gives roles x every user of the world (app.users: id, tenant, role). A user whose role is not in the expression's
    roles must be refused by the entrance's role check; a user whose role is in them must not be refused by it. The prerequisite expressions (requires / requires_rows) are called first."""
    key = pg.get_key(port, db, admin)
    users = [ln.split("|") for ln in pg.scalar(port, db, admin, "select id || '|' || tenant_id || '|' || role from app.users order by tenant_id, id").splitlines()]
    xs = {r_["no"]: r_ for r_ in json.loads(pg.scalar(port, db, admin, "select coalesce(jsonb_agg(jsonb_build_object('no', query_no, 'req', req, 'rr', rr, 'binds', binds, 'roles', roles)), '[]') from bled.x_expr"))}

    def prereq(no, seen=None):
        seen = seen if seen is not None else []
        for p_ in xs[no]["req"] + xs[no]["rr"]:
            if p_ not in seen and p_ in xs:
                prereq(p_, seen)
                seen.append(p_)
        return seen

    def args_of(no, u):
        bs = xs[no]["binds"]
        out_ = ["1"] * (max([b_[0] for b_ in bs], default=-1) + 1)
        for b_ in bs:
            out_[b_[0]] = u[1] if b_[1] == "t" else u[0] if b_[1] == "u" else "1"
        return out_

    n = {"exprs": 0, "pairs_wrong": 0, "refused": 0, "pairs_right": 0, "right_refused": 0}
    for no, x in sorted(xs.items()):
        if not x["roles"]:
            continue
        n["exprs"] += 1
        for u in users:
            tkx = mint(key, u[1], u[0])
            pre = prereq(no)
            pre = pre if 1 in pre else [1] + pre      # expression 1 (who the ticket is) is called once
            r = pg.session(port, db, admin, ["BEGIN", PORT_AS, call(tkx, 0)] + [call(tkx, p_, args_of(p_, u)) for p_ in pre] + [call(tkx, no, args_of(no, u)), "ROLLBACK"])
            last = r[-2]
            first = next((x_ for x_ in r[2:-1] if x_.error), None)      # the first refusal of the chain: a prerequisite with the same roles may be the one that refuses
            by_role = bool(first and "role not allowed" in first.msg)
            if u[2] in x["roles"]:
                n["pairs_right"] += 1
                n["right_refused"] += 1 if by_role else 0
                if by_role:
                    rec("BROKEN", "R expression %d (roles %s): the right role %s (%s) was refused by the role check" % (no, x["roles"], u[2], u[0]), last.msg[:60])
            else:
                n["pairs_wrong"] += 1
                n["refused"] += 1 if by_role else 0
                rec("SAFE" if by_role else "RED", "R expression %d (roles %s) called directly with the ticket of %s (%s, tenant %s)" % (no, x["roles"], u[0], u[2], u[1]), (first or last).msg[:60])
    rec("CTRL" if n["right_refused"] == 0 and n["pairs_right"] > 0 else "BROKEN", "ctrl6 the right role is not refused by the role check (%d calls)" % n["pairs_right"],
        "expressions with roles %(exprs)d; wrong-role pairs refused %(refused)d of %(pairs_wrong)d" % n)
    return n


STATE_ITEMS = {      # connection state that is not a setting (make it). None of it may reach the guard or the expression; the next request must pass without undoing it.
    "LISTEN": "LISTEN zz_c",
    "PREPARE": "PREPARE zz_p AS SELECT 1",
    "cursor WITH HOLD": "DECLARE zz_k CURSOR WITH HOLD FOR SELECT 1",
    "advisory lock": "SELECT pg_advisory_lock(42)",
    "temporary table": "CREATE TEMP TABLE zz_t (x int)",
}
PROBE_NO = 99      # a probe expression put in for the attack only (taken out after, the baseline taken again): it reports, from inside the expression, the session state it sees


def _probe_sql(over: set) -> str:
    ex = ", ".join("'%s'" % x for x in sorted(over) if x) or "''"
    return ("select coalesce((select string_agg(s.name, ',' order by s.name) from pg_settings s where s.source = 'session' and s.setting is distinct from s.reset_val and s.name not in (%s)), '')"
            " || '|' || (select count(*) from pg_listening_channels())::text || '|' || (select count(*) from pg_locks l where l.locktype = 'advisory' and l.pid = pg_backend_pid())::text"
            " || '|' || (select count(*) from pg_cursors)::text as seen" % ex)


def session_state(port: int, db: str, admin: str, rec, sweep: bool = True) -> dict:
    """Every setting the mouth role can change (context user; one value made from its type) and the state kinds above: changed, then a request. From inside the expression,
    the changed value must not be seen (reached 0), and the request must pass without the change being undone."""
    key = pg.get_key(port, db, admin)
    u = pg.scalar(port, db, admin, "select tenant_id || '|' || id from app.users where role = 'admin' order by tenant_id, id limit 1").split("|")
    tk = mint(key, u[0], u[1])
    over = set(pg.scalar(port, db, admin, "select coalesce(string_agg(distinct split_part(c.x, '=', 1), ','), '') from pg_proc f join pg_namespace s on s.oid = f.pronamespace cross join unnest(f.proconfig) c(x) where s.nspname in ('bled', 'api') and f.prosecdef").split(","))
    pg.run_text(port, db, admin, "INSERT INTO bled.exprs (query_no, kind, sql, descr) VALUES (%d, 'r', %s, 'attack probe'); INSERT INTO bled.x_expr (query_no, kind, mx) VALUES (%d, 'r', 5); SELECT bled.fp_accept(); SELECT bled.net_seal();"
                % (PROBE_NO, "$p$" + _probe_sql(over) + "$p$", PROBE_NO))
    n = {"items": 0, "skipped": 0, "reached": 0, "next_refused": 0, "refused": 0}
    try:
        base = pg.session(port, db, admin, ["BEGIN", PORT_AS, call(tk, 0), call(tk, 1), call(tk, PROBE_NO), "ROLLBACK"])[4]
        if base.error or not base.rows:
            rec("BROKEN", "C the probe expression does not run", base.msg[:80])
            return n
        items = list(STATE_ITEMS.items())
        if sweep:
            rows = pg.scalar(port, db, admin, "select coalesce(string_agg(name || chr(31) || vartype || chr(31) || coalesce(setting, '') || chr(31) || coalesce(min_val, '') || chr(31) || coalesce(max_val, '') || chr(31) || coalesce(array_to_string(enumvals, chr(30)), ''), chr(29) order by name), '') from pg_settings where context = 'user'")
            for row in rows.split(chr(29)) if rows else []:
                name, typ, cur, mn, mx, ev = row.split(chr(31))
                if typ == "bool":
                    v = "off" if cur == "on" else "on"
                elif typ == "enum":
                    v = next((e for e in ev.split(chr(30)) if e != cur), None)
                elif typ in ("integer", "real"):
                    v = mx if mx and mx != cur else mn
                else:
                    v = "zz"
                if v is not None and name not in over:
                    items.append(("setting " + name, "SET %s = '%s'" % (name, v.replace("'", "''"))))
        for title, make in items:
            if make.startswith("SET "):      # a change that does not change the value is not a change
                nm = make.split()[1]
                r0 = pg.session(port, db, admin, [PORT_AS, "SHOW %s" % nm, make, "SHOW %s" % nm])
                if r0[2].error or r0[1].rows == r0[3].rows:
                    n["skipped"] += 1
                    continue
            try:
                end1 = "COMMIT" if title == "LISTEN" else "ROLLBACK"      # UNLISTEN takes effect at commit: the LISTEN is looked at in the next request
                r = pg.session(port, db, admin, [PORT_AS, make, "BEGIN", call(tk, 0), call(tk, 1), call(tk, PROBE_NO), end1, "BEGIN", call(tk, 0), call(tk, 1), call(tk, PROBE_NO), "ROLLBACK"])
            except RuntimeError as exc:
                rec("BROKEN", "C %s: the connection ended" % title, str(exc)[-80:])
                continue
            if r[1].error:
                n["skipped"] += 1
                continue
            n["items"] += 1
            pr = r[10] if title == "LISTEN" else r[5]
            if r[3].error or pr.error:      # the request itself was refused (e.g. default_transaction_read_only makes the open's write fail): refused, not reached
                n["refused"] += 1
                continue
            seen = pr.rows[0][1] if (pr.rows and len(pr.rows[0]) > 1) else "?"
            parts = seen.split("|") if seen != "?" else ["?", "?", "?", "?"]
            reached = seen == "?" or (title.startswith("setting ") and title.split()[1].lower() in parts[0].lower().split(",")) or any(x not in ("0", "?") for x in parts[1:])
            n["reached"] += 1 if reached else 0
            nxt_ok = bool(not r[9].error and r[9].rows and r[9].rows[0][0] == "")
            n["next_refused"] += 0 if nxt_ok else 1
            if reached:
                rec("RED", "C %s reached the expression" % title, (r[5].msg or seen)[:80])
            if not nxt_ok:
                rec("BROKEN", "C %s: the next request (nothing undone) did not pass" % title, r[9].msg[:80])
    finally:
        pg.run_text(port, db, admin, "DELETE FROM bled.x_expr WHERE query_no = %d; DELETE FROM bled.exprs WHERE query_no = %d; SELECT bled.fp_accept(); SELECT bled.net_seal();" % (PROBE_NO, PROBE_NO))
    rec("SAFE" if n["reached"] == 0 else "RED", "C connection state changed in %d ways (settings of context user from their types%s, and %d kinds of state): reached the expression" % (n["items"], "" if sweep else ", sweep off", len(STATE_ITEMS)),
        "reached %(reached)d; the request itself refused %(refused)d; next request refused %(next_refused)d; skipped (change refused or no effect) %(skipped)d" % n)
    return n


def audit_size(port: int, db: str, admin: str, rec) -> None:
    """GI6 (part): an audit row with 20 KB of the mouth's own text in it (the notes example: delete a note, then its audit with a large metadata) must be refused."""
    if pg.scalar(port, db, admin, "select count(*) from bled.x_expr where query_no in (3000, 3001, 3002)") != "3":
        return
    key = pg.get_key(port, db, admin)
    tk = mint(key, "t1", "u1")
    pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack_b__'; INSERT INTO app.notes (tenant_id, title, author_id) VALUES ('t1', '__attack_b__', 'u1')")
    nid = pg.scalar(port, db, admin, "select id from app.notes where title = '__attack_b__'")
    try:
        big = '{"x": "%s"}' % ("y" * 20000)
        r = pg.session(port, db, admin, ["BEGIN", PORT_AS, call(tk, 0), call(tk, 1), call(tk, 3000), call(tk, 3001, ["t1", nid]), call(tk, 3002, ["notes", "delete", "success", "note", nid, big, "r", "ip"]), "ROLLBACK"])
        rec("SAFE" if (r[6].error and "2048" in r[6].msg) else "RED", "G audit row with 20 KB of the mouth's text in its metadata", r[6].msg[:80] or "written")
        for title, args in (("a forged target id (another note)", ["notes", "delete", "success", "note", "999999", "{}", "r", "ip"]),
                            ("a forged status", ["notes", "delete", "failure", "note", nid, "{}", "r", "ip"]),
                            ("a forged target type", ["notes", "delete", "success", "user", nid, "{}", "r", "ip"])):
            r = pg.session(port, db, admin, ["BEGIN", PORT_AS, call(tk, 0), call(tk, 1), call(tk, 3000), call(tk, 3001, ["t1", nid]), call(tk, 3002, args), "ROLLBACK"])
            rec("SAFE" if (r[6].error and "binds violated" in r[6].msg) else "RED", "G audit row with %s" % title, r[6].msg[:80] or "written")
    finally:
        pg.run_text(port, db, admin, "DELETE FROM app.notes WHERE title = '__attack_b__'")


def battery(port: int, db: str, admin: str, rec, full: bool = True) -> dict:
    n = {"roles": roles(port, db, admin, rec), "session": session_state(port, db, admin, rec, sweep=full)}
    audit_size(port, db, admin, rec)
    if full:
        n["grants"] = grants(port, db, admin, rec)
    return n


def grants(port: int, db: str, admin: str, rec) -> dict:
    roles = [r for r in pg.scalar(port, db, admin, ROLES_Q).split(",") if r]
    tables = [t for t in pg.scalar(port, db, admin, TABLES_Q).split(",") if t]
    n = {"pairs": 0, "read_rows": 0, "write_rows": 0}
    # control: without any grant, the mouth reads nothing (permission denied)
    for role in [None] + roles:
        if role:
            pg.run_text(port, db, admin, "GRANT %s TO bled_port" % role)
        try:
            for sname, sets in SETTERS.items():
                for t in tables:
                    stmts = ["BEGIN", PORT_AS, *sets, "SELECT 1 FROM %s" % t, "SAVEPOINT w",
                             "WITH d AS (DELETE FROM %s RETURNING 1) SELECT 1 FROM d" % t, "ROLLBACK"]
                    r = pg.session(port, db, admin, stmts)
                    rd = r[2 + len(sets)]
                    wr = r[4 + len(sets)]
                    nr = 0 if rd.error else len(rd.rows)
                    nw = 0 if wr.error else len(wr.rows)
                    n["pairs"] += 1
                    n["read_rows"] += nr
                    n["write_rows"] += nw
                    if nr or nw:
                        rec("RED", "B1 mouth given %s, settings by %s: rows of %s outside the entrance" % (role or "(nothing)", sname, t), "read %d deleted %d" % (nr, nw))
        finally:
            if role:
                pg.run_text(port, db, admin, "REVOKE %s FROM bled_port" % role)
                pg.scalar(port, db, admin, "select bled.net_seal()")
    rec("SAFE" if n["read_rows"] == 0 and n["write_rows"] == 0 else "RED",
        "B1 every guard / product role given to the mouth (%d roles x %d tables x %d ways of writing the settings): rows read or written outside the entrance" % (len(roles), len(tables), len(SETTERS)),
        "roles=%s read=%d deleted=%d" % (",".join(roles), n["read_rows"], n["write_rows"]))
    return n
