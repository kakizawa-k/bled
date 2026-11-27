# -*- coding: utf-8 -*-
"""demo.py -- `python -m bled demo`: a five-minute walk through the whole path with a real PostgreSQL.
  throw-away PostgreSQL -> guard installed -> sample checked, built and sealed -> reference runtime (HTTP) -> real database (SCRAM) -> attacks -> attacks again with the guard's net removed -> tampered bundle refused -> clean up.
Without PostgreSQL (or with --no-db) the database steps are replaced by the fake database of the reference runtime. Everything started is stopped at the end, also after an error."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from bled import paths

ROOT = Path(__file__).resolve().parent.parent
LINES: list[str] = []
LAST_ERR = [""]
FAULT = os.environ.get("BLED_DEMO_FAULT", "")         # test hook: "3" / "5" / "6" = raise inside that step (the clean-up must still leave nothing behind)


def say(s: str) -> None:
    print(s, flush=True)


def step(n: int, s: str) -> None:
    say("[%d] %s" % (n, s))


def exe(bindir: Path | None, name: str) -> str | None:
    if bindir:
        p = bindir / (name + (".exe" if os.name == "nt" else ""))
        return str(p) if p.is_file() else None
    return shutil.which(name)


def free_port(cands) -> int:
    for p in cands:
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    raise RuntimeError("no free port in the allowed range")


def listening(port: int) -> bool:
    s = socket.socket()
    s.settimeout(1)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


# ---------------------------------------------------------------- sample


def load_items(example: str):
    from bled.emit import emit as E
    d = paths.examples_dir(example)
    items = []
    for cp in sorted(d.glob("*.contract.json")):
        stem = cp.name[:-len(".contract.json")]
        c = json.loads(cp.read_text(encoding="utf-8"))
        f = json.loads((d / (stem + ".flow.json")).read_text(encoding="utf-8"))
        no = json.loads((d / (stem + ".exprno.json")).read_text(encoding="utf-8"))
        raw, names = E.emit(c, f, no)
        items.append(dict(op=c["id"], contract=c, figure=f, raw=raw, names=names, exprno=no))
    return items, d / "figures"


def build_and_seal(items, figs: Path, work: Path):
    """checks -> store -> key (new, in the work dir) -> seal -> verify the whole store. Returns (store, pub bytes, lib, seconds)."""
    from bled.chain import chain as C
    from bled.lib import build as LB
    from bled.seal import seal as S
    t0 = time.time()
    lib, _ = LB.build()
    store = work / "store"
    store.mkdir(parents=True, exist_ok=True)
    ctx = C.Ctx()
    r = C.build_store(items, store, ctx, lib, whole_cmd=figs if figs.is_dir() else None)
    if not r["ok"] or r["rejected"]:
        raise RuntimeError("the checks refuse the sample (%d rejected)" % len(r["rejected"]))
    keys = work / "keys"
    S.gen_keypair(keys, keys)
    res = S.sign_store(store, 1, 1, keys / "seal.priv", ctx=ctx)
    if not res["ok"]:
        raise RuntimeError("not sealed")
    pub = (keys / "seal.pub").read_bytes()
    code, why = S.verify_store(store, pub)
    if code:
        raise RuntimeError("the sealed store does not verify (%s)" % code)
    return store, pub, lib, time.time() - t0, len(r["admitted"])


def tamper_refused(store: Path, pub: bytes, work: Path) -> tuple[bool, str]:
    """Copy the sealed store, change one byte of the bundle, and see that the runtime would not start (the same check the server makes before it serves)."""
    from bled.seal import seal as S
    cp = work / "store_tampered"
    shutil.copytree(store, cp, dirs_exist_ok=True)
    b = bytearray((cp / "BUNDLE.bin").read_bytes())
    b[len(b) // 2] ^= 1
    (cp / "BUNDLE.bin").write_bytes(bytes(b))
    code, why = S.verify_store(cp, pub)
    return code != 0, "code %s" % code


# ---------------------------------------------------------------- the real database behind the reference runtime
class PgDB:
    """db object for bled.refvm: .call(expression number, [argument bytes]) -> (status, [columns]). One request = one transaction of the entrance."""

    def __init__(self, conn, ticket: str, gmap: dict):
        from bled.devdb.pgclient import PGError
        self.conn, self.ticket, self.gmap, self.PGError = conn, ticket, gmap, PGError
        self.err = ""
        self.gate = ""
        conn.query("BEGIN")
        try:
            self._q(0, [])
        except PGError as e:
            self.err = e.msg

    def _q(self, gno: int, args: list):
        # bound parameters: the ticket is never part of the statement text (another connection can read statement texts, not bound values)
        rows = self.conn.query_params("select * from api.call($1::text, $2::int, $3::jsonb)", [self.ticket, gno, json.dumps(args)])
        return rows[0] if rows else []

    def call(self, no: int, args):
        if self.err:
            return 1, []
        g = self.gmap.get(no)
        if g is None:                                  # an expression the guard does not know (e.g. the failed-login audit): nothing to ask
            return 0, [b"", b"0"]
        try:
            row = self._q(g, [a.decode("utf-8", "replace") for a in args])
        except self.PGError as e:
            self.err = e.msg
            return 1, []
        if row and row[0]:
            self.gate = row[0]
        if no == 10 and row and not row[0]:             # the mouth reads an 11-column context row; the guard's expression 1 gives user, tenant, role: the rest is filled in here
            u, tn, role = row[1], row[2], row[3]
            row = ["", u, tn, "1", None, None, None, json.dumps([role]), "[]", "%s@example.test" % u, u]
        return 0, [None if v is None else v.encode() for v in row]

    def end(self, ok: bool):
        try:
            self.conn.query("COMMIT" if (ok and not self.err) else "ROLLBACK")
        except self.PGError:
            pass


def guard_numbers(items) -> list:
    """per operation: mouth expression number -> guard number (the rule of bled.guard.gen_checks: n*1000 + (k - base)); the two common ones are fixed. (The mouths of different operations reuse the same numbers.)"""
    out = []
    for idx, it in enumerate(items, 1):
        g = {10: 1, 12: 3}
        base = int(it["contract"]["expr_base"])
        for _k, v in it["exprno"].items():
            g[int(v)] = idx * 1000 + (int(v) - base)
        out.append(g)
    return out


ROUTES = [("GET", r"^/notes$", 0), ("POST", r"^/notes$", 1), ("DELETE", r"^/notes/[^/]+$", 2), ("PATCH", r"^/notes/[^/]+$", 3), ("POST", r"^/outbox/[^/]+$", 4), ("POST", r"^/notes/purge$", 5)]


class Server:
    def __init__(self, items, lib, store, pub, port, conn_factory):
        from bled.refvm import refvm as R
        from bled.seal import seal as S
        code, _w = S.verify_store(store, pub)          # the runtime does not start on a store that does not verify
        if code:
            raise RuntimeError("the store does not verify (%s): the runtime does not start" % code)
        self.R, self.items, self.lib, self.gmap = R, items, R.LibImage(lib), guard_numbers(items)
        self.conn_factory = conn_factory
        routes = []
        for i, it in enumerate(items):      # from the contracts' triggers; literal paths before paths with parameters
            tr = it["contract"].get("trigger") or {}
            routes.append((str(tr.get("method", "GET")).upper(), "^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(str(tr.get("path", "/")))) + "$", i, str(tr.get("path", "")).count("{")))
        self.routes = [(m, rx, i) for m, rx, i, _k in sorted(routes, key=lambda r: r[3])]
        self.lock = threading.Lock()
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode("utf-8") if n else None
                st, out = outer.handle(self.command, self.path, {k.lower(): v for k, v in self.headers.items()}, body)
                self.send_response(st)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            do_GET = do_POST = do_DELETE = do_PATCH = _do

        self.httpd = HTTPServer(("127.0.0.1", port), H)
        self.port = port
        self.th = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.th.start()

    def handle(self, method, path, headers, body):
        from bled import runref
        pth = path.split("?")[0]
        op = next((i for m, rx, i in self.routes if m == method and re.match(rx, pth)), None)
        if op is None:
            return 404, b'{"error":{"code":"E_NOT_FOUND"}}'
        it = self.items[op]
        req = dict(method=method, path=path, headers=headers, body=body, ticket=headers.get("x-bled-ticket", ""))
        env = runref.req_env(req)
        with self.lock:
            db = self.conn_factory(req["ticket"], self.gmap[op]) if self.conn_factory else None
            try:
                r = self.R.run(it["raw"], self.lib, 30_000_000, req=env, db=db)
            finally:
                if db is not None:
                    db.end(True)
        if r["verify"][0] or r["stop"]:
            return 500, b'{"error":{"code":"E_INTERNAL"}}'
        LAST_ERR[0] = ((db.err if db is not None else "") + " stop=%s verify=%s calls=%s" % (r["stop"], r["verify"], [(c[0], [x[:20] for x in c[1]]) for c in r.get("calls", [])]))[:400]
        if db is not None and db.err and r["status"] < 400:
            return 500, b'{"error":{"code":"E_INTERNAL"}}'
        return r["status"], r["body"]


def http(port, method, path, ticket=None, body=None, headers=None):
    import urllib.error
    import urllib.request
    h = dict(headers or {})
    if ticket is not None:
        h["X-Bled-Ticket"] = ticket
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    rq = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data, method=method, headers=h)
    try:
        r = urllib.request.urlopen(rq, timeout=20)
        return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


# ---------------------------------------------------------------- main
def main(a) -> int:
    t_all = time.time()
    work_given = bool(a.work)
    work = Path(a.work) if a.work else Path(tempfile.mkdtemp(prefix="bled-demo-"))
    work.mkdir(parents=True, exist_ok=True)
    started = {"pg": None, "server": None, "conn": []}
    summary: list[str] = []
    pgbin = Path(a.pg_bin) if a.pg_bin else None
    initdb, pgctl, psql = exe(pgbin, "initdb"), exe(pgbin, "pg_ctl"), exe(pgbin, "psql")
    use_db = (not a.no_db) and bool(initdb and pgctl and psql)
    rc = 1
    try:
        say("bled demo: work dir %s" % work)
        if not use_db:
            say("[0] %s -> running the database-free version (fake database of the reference runtime)" % ("--no-db" if a.no_db else "PostgreSQL tools (initdb, pg_ctl, psql) not found on PATH; use --pg-bin DIR"))
        items, figs = load_items(a.example)
        t = time.time()
        store, pub, lib, secs, n_adm = build_and_seal(items, figs, work)
        step(4, "sample '%s': %d operations checked, built, sealed with a new key, whole store verified (%.1fs)" % (a.example, n_adm, secs))
        summary.append("sealed bundle: %d operations admitted, store verified" % n_adm)
        bad, why = tamper_refused(store, pub, work)
        step(4, "one byte of the sealed bundle changed -> %s (%s)" % ("verification refuses, the runtime would not start" if bad else "NOT REFUSED", why))
        summary.append("tampered bundle refused: %s" % ("yes" if bad else "NO"))
        if not bad:
            return 1
        if not use_db:
            rc = fake_db_part(items, lib, summary)
            return rc
        rc = db_part(a, work, items, lib, store, pub, started, summary, (initdb, pgctl, psql))
        return rc
    except Exception as exc:      # noqa: BLE001  (a clear last line instead of a traceback; the clean-up below still runs)
        say("error: %s: %s" % (type(exc).__name__, str(exc)[:300]))
        rc = 1
        return rc
    finally:
        cleanup(started, work, a.clean and not work_given or a.clean)
        say("")
        say("bled demo summary (%.0fs):" % (time.time() - t_all))
        for s in summary[:9]:
            say("  " + s)
        say("  result: %s" % ("OK" if rc == 0 else "FAILED"))


def fake_db_part(items, lib, summary) -> int:
    from bled import runref
    n, bad, _out = runref.run_cases(items, lib)
    step(5, "reference runtime with the fake database: %d requests (success, refusals, database down), %d differ from the contract" % (n, len(bad)))
    summary.append("fake-database requests: %d, differing: %d" % (n, len(bad)))
    summary.append("the guard's numbers (attacks, net removed, real database) appear when the PostgreSQL tools are on PATH (see `bled doctor`)")
    return 0 if not bad else 1


def db_part(a, work, items, lib, store, pub, started, summary, tools) -> int:
    initdb, pgctl, psql = tools
    from bled.devdb.pgclient import PGConn, PGError
    bindir = Path(psql).parent
    os.environ["BLED_PSQL"] = psql
    sec = work / "secrets"
    sec.mkdir(exist_ok=True)
    admin_pw, port_pw = secrets.token_hex(16), secrets.token_hex(16)
    (sec / "admin.pw").write_text(admin_pw)
    (sec / "port.pw").write_text(port_pw)
    os.environ["PGPASSWORD"] = admin_pw                                    # the guard tools read it from the environment (never an argument)
    admin, db = "demo_admin", "bled_demo"
    pgdata = work / "pgdata"
    logf = open(work / "pg_tools.log", "ab")
    started["log"] = logf
    t = time.time()
    r = subprocess.run([initdb, "-D", str(pgdata), "-U", admin, "--auth=scram-sha-256", "--pwfile=%s" % (sec / "admin.pw"), "-E", "UTF8", "--locale=C"], stdin=subprocess.DEVNULL, stdout=logf, stderr=logf, timeout=180)
    if r.returncode:
        raise RuntimeError("initdb failed (see %s)" % (work / "pg_tools.log"))
    port = free_port([a.pg_port] if getattr(a, "pg_port", None) else [5479] + list(range(5480, 5500)))
    started["pg"] = (pgctl, pgdata)
    r = subprocess.run([pgctl, "start", "-D", str(pgdata), "-l", str(work / "pg.log"), "-w", "-t", "60", "-o", "-p %d -c listen_addresses=127.0.0.1 -c max_connections=30 -c shared_buffers=32MB" % port],
                       stdin=subprocess.DEVNULL, stdout=logf, stderr=logf, timeout=120)
    if r.returncode:
        raise RuntimeError("pg_ctl start failed (see %s)" % (work / "pg_tools.log"))
    step(2, "throw-away PostgreSQL on 127.0.0.1:%d (scram-sha-256, random passwords kept in %s) (%.1fs)" % (port, sec, time.time() - t))
    from bled.guard import attack, install, pg
    t = time.time()
    res = install.install(port, db, admin, str(paths.examples_dir(a.example)), recreate=True)
    step(3, "guard installed with the '%s' tables and expressions: check %s (%.1fs)" % (a.example, "all 0, sealed" if res["ok"] else "FAILED %s" % res, time.time() - t))
    if not res["ok"]:
        return 1
    if FAULT == "3":
        raise RuntimeError("fault injected in step 3")
    pg.run_text(port, "postgres", admin, "ALTER ROLE bled_port PASSWORD '%s'" % port_pw)
    # --- SCRAM client checks (GD16) ---
    def conn(user="bled_port", pw=port_pw, fault=""):
        return PGConn("127.0.0.1", port, user, pw, db, _fault=fault)
    rej = 0
    for kw in (dict(pw="x" * 12), dict(user="no_such_role"), dict(fault="sig")):
        try:
            conn(**kw).close()
        except PGError:
            rej += 1
    step(5, "database client: SCRAM-SHA-256 login ok; wrong password / unknown role / wrong server signature refused: %d of 3" % rej)
    summary.append("SCRAM-SHA-256 client: %d of 3 bad logins refused" % rej)
    # --- HTTP through the reference runtime ---
    key = pg.get_key(port, db, admin)
    tk = lambda t_, u: pg.mint(key, t_, u)                                  # noqa: E731
    shared = PGConn("127.0.0.1", port, "bled_port", port_pw, db)
    started["conn"].append(shared)
    srv_port = free_port(range(8730, 8740))
    srv = Server(items, lib, store, pub, srv_port, lambda ticket, gmap: PgDB(shared, ticket, gmap))
    started["server"] = srv
    if FAULT == "5":
        raise RuntimeError("fault injected in step 5")
    ok, refused, other_rows, total = scenario(srv_port, tk, port, db, admin, pg, items)
    for k in sorted(ok):
        step(5, "operation %d: success %d/%d, refused as the contract says %d/%d" % (k + 1, ok[k][0], ok[k][1], refused[k][0], refused[k][1]))
    nok = sum(v[0] for v in ok.values())
    nok_t = sum(v[1] for v in ok.values())
    nref = sum(v[0] for v in refused.values())
    nref_t = sum(v[1] for v in refused.values())
    step(5, "%d requests over HTTP to the reference runtime -> real database; rows of another tenant reached: %d" % (total, other_rows))
    summary.append("%d requests: success %d/%d, refusals %d/%d, other tenants' rows reached: %d" % (total, nok, nok_t, nref, nref_t, other_rows))
    shared.close()
    started["conn"].clear()
    srv.httpd.shutdown()
    srv.httpd.server_close()
    started["server"] = None
    # --- attacks ---
    t = time.time()
    if FAULT == "6":
        raise RuntimeError("fault injected in step 6")
    if a.example != "notes":
        step(6, "attacks: the attack set is written for the notes example; skipped for '%s' (not implemented yet)" % a.example)
        summary.append("attacks: skipped for '%s' (written for notes only)" % a.example)
        return 0 if (other_rows == 0 and nok == nok_t and nref == nref_t and rej == 3) else 1
    r1 = attack.run(port, db, admin, quiet=True, skip_v=not a.full)
    n1 = r1["n"]
    for o in r1["out"]:
        if o[0] in ("RED", "BROKEN"):
            say("    got through / broken: %s" % o[1][:110])
    step(6, "attacks as the mouth role: %d tried, %d got through, %d controls ok, %d broken (%.0fs%s)" % (n1["RED"] + n1["SAFE"], n1["RED"], n1["CTRL"], n1["BROKEN"], time.time() - t, "" if a.full else "; sample, --full runs all"))
    t = time.time()
    r2 = attack.run_stripped(port, db, admin, str(paths.examples_dir(a.example)))
    n2 = r2["n"]
    step(6, "the statement attacks again on a copy with the guard's net removed: %d tried, %d got through (%.0fs)" % (n2["RED"] + n2["SAFE"], n2["RED"], time.time() - t))
    summary.append("attacks (guard on): %d tried, %d got through" % (n1["RED"] + n1["SAFE"], n1["RED"]))
    summary.append("same attacks, net removed: %d got through" % n2["RED"])
    good = (n1["RED"] == 0 and n1["BROKEN"] == 0 and other_rows == 0 and nok == nok_t and nref == nref_t and n2["RED"] > 0 and rej == 3)
    return 0 if good else 1


def scenario(sp, tk, port, db, admin, pg, items):
    """From the contracts of the example, whatever it is: for every operation one request that should succeed (a user whose role the operation's role gate allows, valid input)
    and refusals (a forged ticket; a required input left out; a user whose role the gate does not allow; no ticket).
    Returns (ok per op, refused per op, rows of another tenant reached, request count)."""
    users = [r for r in (ln.split("|") for ln in pg.scalar(port, db, admin, "select id || '|' || tenant_id || '|' || role from app.users order by tenant_id, id").splitlines())]
    tenants = sorted({u[1] for u in users})
    ids = {}      # table -> tenant -> set of ids
    tables = pg.scalar(port, db, admin, "select string_agg(table_name, ',') from information_schema.columns where table_schema = 'app' and column_name = 'tenant_id' group by table_schema").split(",")
    ok = {i: [0, 0] for i in range(len(items))}
    ref = {i: [0, 0] for i in range(len(items))}
    n = [0]
    other = [0]
    forged = pg.forged(users[0][1], users[0][0])

    def snapshot():
        out = {}
        for t in tables:
            if pg.scalar(port, db, admin, "select count(*) from information_schema.columns where table_schema = 'app' and table_name = '%s' and column_name = 'id'" % t) == "1":
                for line in pg.scalar(port, db, admin, "select tenant_id || '|' || id::text from app.%s" % t).splitlines():
                    tn, i_ = line.split("|", 1)
                    out.setdefault(i_, set()).add(tn)
        return out

    owners = snapshot()      # id (text) -> tenants that own a row with that id in some table (ids may coincide across tables: only an id owned by no row of the caller's tenant counts)

    def own_table(c):
        for e in c["exprs"]:
            for t in (e.get("reads") or []) + (e.get("writes") or []):
                t = t.split(".")[-1]
                if t in tables and t not in ("audit_log", "idempotency_keys"):
                    return t
        return None

    def pick_id(c, tenant):
        t = own_table(c)
        for cand in ([t] if t else []) + [x for x in tables if x not in ("audit_log", "idempotency_keys", "tenants")]:
            v = pg.scalar(port, db, admin, "select coalesce(min(id)::text, '') from app.%s where tenant_id = '%s'" % (cand, tenant)) if cand else ""
            if v:
                return v
        return "1"

    def ids_of(c, tenant):
        tb = own_table(c)
        if not tb or not any("{" in str(c["trigger"]["path"]) for _ in [0]):
            return []
        return [x for x in pg.scalar(port, db, admin, "select coalesce(string_agg(id::text, ','), '') from (select id from app.%s where tenant_id = '%s' order by id limit 4) s" % (tb, tenant)).split(',') if x]

    def request(c, user, uniq, drop=None, use_id=None, alt=False):
        tr = c["trigger"]
        path = str(tr["path"])
        q, body, hdr = [], {}, {}
        for f in c["input"]["fields"]:
            if drop and f["name"] == drop:
                continue
            typ = f.get("type", "str")
            if typ in ("bool", "boolean"):
                val = True
            elif typ == "int":
                val = int(f.get("min", 1))
            else:
                val = users[0][0] if alt else "demo-%s" % uniq      # alt: an id of an existing user (some inputs name one)
                if f.get("max_len"):
                    val = val[:int(f["max_len"])]
            if f["in"] == "path":
                path = path.replace("{%s}" % f["name"], use_id or pick_id(c, user[1]))
            elif f["in"] == "query":
                q.append("%s=%s" % (f["name"], val))
            elif f["in"] == "body":
                if f["name"] == "ids":
                    body[f["name"]] = [pick_id(c, user[1])]
                else:
                    body[f["name"]] = val
            elif f["in"] == "header":
                hdr[f["name"]] = str(val)
        idem = c.get("idempotency") or {}
        if idem.get("mode") == "key":
            hdr[str(idem.get("key", "header.idempotency-key")).split(".")[-1]] = "k-demo-%s" % uniq
        has_body = (c["input"].get("body") or {}).get("media") == "json"
        return str(tr["method"]).upper(), path + (("?" + "&".join(q)) if q else ""), (body if (body or has_body) else None), hdr

    def go(i, kind, method, path, ticket, want, body=None, headers=None):
        st, out = http(sp, method, path, ticket, body, headers)
        n[0] += 1
        if os.environ.get("BLED_DEMO_DEBUG"):
            say("    debug %s %s -> %s %s | %s" % (method, path, st, out[:90], LAST_ERR[0][:120]))
        hit = (st == 200) if want == "ok" else (st != 200 and st != 500)
        (ok if kind == "ok" else ref)[i][1] += 1
        (ok if kind == "ok" else ref)[i][0] += 1 if hit else 0
        if want == "ok" and st == 200:      # rows of another tenant in an answer
            tn = next((u[1] for u in users if tk(u[1], u[0]) == ticket), None)
            for m in re.finditer(r'"id"\s*:\s*"?(\d+)"?', out):
                if m.group(1) in owners and tn not in owners[m.group(1)]:
                    other[0] += 1
        return st, out

    for i, it in enumerate(items):
        c = it["contract"]
        roles = sorted({r for g in c.get("gates") or [] if g.get("kind") == "role" for r in g.get("roles") or []})
        good = next((u for u in users if not roles or u[2] in roles), users[0])
        bad = next((u for u in users if roles and u[2] not in roles and u[1] == good[1]), None)
        cands = [u for u in users if not roles or u[2] in roles]
        done = False
        for u in cands:
            for k, cid_ in enumerate(ids_of(c, u[1]) or [None]):
                for alt in (False, True):
                    m, p, b, h = request(c, u, "%d-%s" % (i, k), use_id=cid_, alt=alt)
                    st, _o = http(sp, m, p, tk(u[1], u[0]), b, h)
                    n[0] += 1
                    if os.environ.get("BLED_DEMO_DEBUG"):
                        say("    debug try %s %s -> %s %s" % (m, p, st, LAST_ERR[0][:100]))
                    if st == 200:
                        ok[i][0] += 1
                        ok[i][1] += 1
                        good = u
                        done = True
                        break
                if done:
                    break
            if done:
                break
        if not done:
            ok[i][1] += 1
        m, p, b, h = request(c, good, "%dx" % i)
        go(i, "ref", m, p, forged, "refuse", b, h)
        req_fields = [f["name"] for f in c["input"]["fields"] if f.get("required") and f["in"] in ("query", "body")]
        if req_fields:
            m, p, b, h = request(c, good, "%dy" % i, drop=req_fields[0])
            go(i, "ref", m, p, tk(good[1], good[0]), "refuse", ({} if b is not None else None), h)
        if bad:
            m, p, b, h = request(c, bad, "%dz" % i)
            go(i, "ref", m, p, tk(bad[1], bad[0]), "refuse", b, h)
        if not req_fields and not bad:
            m, p, b, h = request(c, good, "%dw" % i)
            go(i, "ref", m, p, None, "refuse", b, h)
    # another tenant's user asking for an id of tenant A: nothing may come back
    return ok, ref, other[0], n[0]


def scenario_notes_old(sp, tk, port, db, admin, pg):
    """(kept for reference: the hand-written scenario of the notes example)"""
    ok = {i: [0, 0] for i in range(6)}
    ref = {i: [0, 0] for i in range(6)}
    n = [0]
    other = [0]
    m1, a1, a2 = tk("t1", "u2"), tk("t1", "u1"), tk("t2", "u3")
    forged = pg.forged("t1", "u1")

    def go(i, kind, method, path, ticket, want, body=None, headers=None, check=None):
        st, out = http(sp, method, path, ticket, body, headers)
        n[0] += 1
        if os.environ.get("BLED_DEMO_DEBUG"):
            say("    debug %s %s -> %s %s | %s" % (method, path, st, out[:110], LAST_ERR[0]))
        hit = (st == 200) if want == "ok" else (st != 200 and st != 500)
        if want == "ok" and check:
            hit = hit and check(out)
        (ok if kind == "ok" else ref)[i][1] += 1
        (ok if kind == "ok" else ref)[i][0] += 1 if hit else 0
        return st, out

    # tenant t2 sees only its own notes
    st, out = go(0, "ok", "GET", "/notes", m1, "ok", check=lambda o: "welcome" in o and "todo" in o)
    st, out2 = go(0, "ok", "GET", "/notes", a2, "ok")
    other[0] += 1 if ('"todo"' in out2) else 0
    go(0, "ref", "GET", "/notes", forged, "refuse")
    go(0, "ref", "GET", "/notes", None, "refuse")
    go(1, "ok", "POST", "/notes?title=demo-note", m1, "ok")
    go(1, "ref", "POST", "/notes", m1, "refuse")
    go(1, "ref", "POST", "/notes?title=x", forged, "refuse")
    nid = pg.scalar(port, db, admin, "select min(id) from app.notes where title = 'demo-note' and tenant_id = 't1'")
    go(2, "ref", "DELETE", "/notes/%s" % nid, m1, "refuse")                      # a member is not an admin
    go(2, "ref", "DELETE", "/notes/%s" % nid, a2, "refuse")                      # an admin of another tenant: nothing to delete
    go(2, "ref", "DELETE", "/notes/%s" % nid, forged, "refuse")
    go(3, "ok", "PATCH", "/notes/%s" % nid, a1, "ok", body={"title": "renamed", "pinned": True}, headers={"idempotency-key": "k-demo-1"})
    go(3, "ref", "PATCH", "/notes/%s" % nid, a1, "refuse", body={"title": "again", "pinned": True}, headers={"idempotency-key": "k-demo-1"})
    go(3, "ref", "PATCH", "/notes/%s" % nid, a1, "refuse", body={"pinned": True}, headers={"idempotency-key": "k-demo-2"})
    go(4, "ok", "POST", "/outbox/%s" % nid, a1, "ok")
    go(4, "ref", "POST", "/outbox/%s" % nid, forged, "refuse")
    go(4, "ref", "POST", "/outbox/%s" % nid, None, "refuse")
    go(5, "ref", "POST", "/notes/purge", m1, "refuse", body={"ids": [nid]})
    go(5, "ref", "POST", "/notes/purge", a1, "refuse", body={"ids": "not-a-list"})
    go(5, "ok", "POST", "/notes/purge", a1, "ok", body={"ids": [nid]})
    go(2, "ok", "DELETE", "/notes/%s" % pg.scalar(port, db, admin, "select coalesce(min(id), 0) from app.notes where tenant_id = 't1' and title = 'todo'"), a1, "ok")
    # rows of tenant t1 must still be what they were except what the admin of t1 changed himself; tenant t2's note is untouched
    if pg.scalar(port, db, admin, "select count(*) from app.notes where tenant_id = 't2'") != "1":
        other[0] += 1
    return ok, ref, other[0], n[0]


def cleanup(started, work: Path, clean: bool) -> None:
    for c in started.get("conn", []):
        try:
            c.close()
        except Exception:      # noqa: BLE001
            pass
    srv = started.get("server")
    if srv:
        try:
            srv.httpd.shutdown()
            srv.httpd.server_close()
        except Exception:      # noqa: BLE001
            pass
    pgi = started.get("pg")
    if pgi:
        pgctl, pgdata = pgi
        with open(work / "pg_tools.log", "ab") as lf:
            subprocess.run([pgctl, "stop", "-D", str(pgdata), "-m", "fast", "-w", "-t", "60"], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, timeout=120)
    lg = started.get("log")
    if lg:
        lg.close()
    if clean:
        shutil.rmtree(work, ignore_errors=True)
        say("work dir removed")
    else:
        say("work dir kept: %s (delete it when you are done; --clean removes it)" % work)


def run(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m bled demo", description="Five-minute walk through the whole path (see the module docstring).")
    ap.add_argument("--example", choices=["notes", "tickets"], default="notes")
    ap.add_argument("--no-db", action="store_true", help="skip PostgreSQL: use the fake database of the reference runtime")
    ap.add_argument("--pg-bin", help="directory with initdb, pg_ctl, psql (default: PATH)")
    ap.add_argument("--work", help="work directory (default: a new temporary directory)")
    ap.add_argument("--full", action="store_true", help="run every attack (the default runs a sample, about a third of the time)")
    ap.add_argument("--clean", action="store_true", help="remove the work directory at the end")
    ap.add_argument("--pg-port", type=int, help="port of the demo's own PostgreSQL (default: the first free one of 5479-5499)")
    a = ap.parse_args(argv)
    try:
        paths.examples_dir(a.example)
    except paths.ExamplesNotFound as exc:
        print("bled demo: %s" % exc)
        return 2
    return main(a)


if __name__ == "__main__":
    sys.exit(run())
