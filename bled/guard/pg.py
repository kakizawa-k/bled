"""Thin psql driver for the guard tools (standard library only). One call = one psql session, so session state (SET SESSION AUTHORIZATION, BEGIN, prepared statements) lives across steps.
The password, if any, comes from the usual libpq places (PGPASSWORD, PGPASSFILE); nothing is read or printed here."""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import os
import pathlib
import shutil
import subprocess
from dataclasses import dataclass, field

SEP = "\x1f"
FAR = 4102444800   # a ticket expiry far in the future
_SUBST: list = []      # (compiled regex, replacement) applied to every SQL text sent; empty = the default names


_NAMES: dict = {}


class own_mouth:
    """For a second guarded database in the same cluster (the tools' copies: mutants, the stripped net): its own mouth roles (<port>_<suffix>, <entry>_<suffix>) while inside."""
    def __init__(self, suffix: str):
        self.saved = dict(_NAMES) or {}
        self.suffix = suffix

    def __enter__(self):
        n = dict(self.saved)
        n["port"] = n.get("port", "bled_port") + "_" + self.suffix
        n["entry"] = n.get("entry", "bled_in") + "_" + self.suffix
        set_names(**n)
        return self

    def __exit__(self, *exc):
        set_names(**self.saved) if self.saved else set_names()
        return False


def set_names(owner="bled_owner", exec_="bled_exec", port="bled_port", entry="bled_in", split=False, bled_schema="bled", api_schema="api") -> None:
    """Every SQL text of the guard (core, seal, product, generated rules, attacks) is written with the default names; here they are replaced in one place.
    entry = split configuration: the role that connects (LOGIN, no privileges); the mouth role `port` then only runs (NOLOGIN) and is reached by SET ROLE."""
    _SUBST.clear()
    _NAMES.clear()
    _NAMES.update(owner=owner, exec_=exec_, port=port, entry=entry, split=split, bled_schema=bled_schema, api_schema=api_schema)
    rules = []
    if split:
        rules.append((r"SET SESSION AUTHORIZATION bled_port\b", "SET SESSION AUTHORIZATION %s; SET ROLE %s" % (entry, port)))
    for a, b in (("bled_owner", owner), ("bled_exec", exec_), ("bled_port", port), ("bled_in", entry)):
        if a != b:
            rules.append((r"\b%s\b" % a, b))
    if bled_schema != "bled":
        rules += [(r"\bbled\.(?=[A-Za-z_])", bled_schema + "."), (r"\bSCHEMA bled\b", "SCHEMA " + bled_schema), (r"(?<=')bled(?=')", bled_schema)]
    if api_schema != "api":
        rules += [(r"\bapi\.(?=[A-Za-z_])", api_schema + "."), (r"\bSCHEMA api\b", "SCHEMA " + api_schema), (r"(?<=')api(?=')", api_schema)]
    _SUBST.extend((re.compile(a), b) for a, b in rules)


def _x(sql: str) -> str:
    for rx, b in _SUBST:
        sql = rx.sub(b, sql)
    return sql



def psql_exe() -> str:
    p = os.environ.get("BLED_PSQL") or shutil.which("psql")
    if not p:
        raise SystemExit("psql not found (put it on PATH or set BLED_PSQL)")
    return p


@dataclass
class Res:
    rows: list[list[str]] = field(default_factory=list)
    error: bool = False
    sqlstate: str = ""
    msg: str = ""

    @property
    def c1(self) -> str | None:
        return self.rows[0][0] if self.rows else None


def conn_args(port: int, db: str, admin: str) -> list[str]:
    return ["-X", "-q", "-h", "127.0.0.1", "-p", str(port), "-U", admin, "-d", db]


def run_file(port: int, db: str, admin: str, path: pathlib.Path | str, variables: dict[str, str] | None = None) -> None:
    """Run a SQL file; any error stops it and raises."""
    if _SUBST:
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as tf:
            tf.write(_x(pathlib.Path(path).read_text(encoding="utf-8")))
        try:
            return run_file_raw(port, db, admin, tf.name, variables)
        finally:
            os.unlink(tf.name)
    return run_file_raw(port, db, admin, path, variables)


def run_file_raw(port, db, admin, path, variables=None) -> None:
    cmd = [psql_exe(), *conn_args(port, db, admin), "-v", "ON_ERROR_STOP=1", "-f", str(path)]
    for k, v in (variables or {}).items():
        cmd += ["-v", f"{k}={v}"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"psql failed on {path} (exit {r.returncode}): {r.stderr.strip()[:800]}")


def run_text(port: int, db: str, admin: str, sql: str, variables: dict[str, str] | None = None) -> None:
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as t:
        t.write(sql)
    try:
        run_file(port, db, admin, t.name, variables)
    finally:
        os.unlink(t.name)


def scalar(port: int, db: str, admin: str, sql: str) -> str:
    r = subprocess.run([psql_exe(), *conn_args(port, db, admin), "-At", "-v", "ON_ERROR_STOP=1", "-c", _x(sql)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:500])
    return r.stdout.strip()


def session(port: int, db: str, admin: str, stmts: list[str], timeout: int = 60) -> list[Res]:
    """Run the statements in ONE session; errors do not stop the session. Returns one Res per statement.
    A statement beginning with a backslash is a psql meta command (not sent to the server)."""
    lines = ["\\set ON_ERROR_STOP off", "\\set VERBOSITY terse"]
    for i, s in enumerate(stmts):
        lines.append(f"\\echo @@B {i}")
        lines.append(s if s.lstrip().startswith("\\") else s.rstrip().rstrip(";") + ";")
        lines.append(f"\\echo @@E {i} :ERROR :SQLSTATE")
        lines.append("\\echo :LAST_ERROR_MESSAGE")
        lines.append("\\echo @@X")
    p = subprocess.run([psql_exe(), *conn_args(port, db, admin), "-At", "-F", SEP, "-f", "-"], input=_x("\n".join(lines) + "\n"), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    out = [Res() for _ in stmts]
    cur = None
    mode = ""
    for ln in p.stdout.splitlines():
        if ln.startswith("@@B "):
            cur, mode = int(ln.split()[1]), "rows"
        elif ln.startswith("@@E ") and cur is not None:
            parts = ln.split()
            out[int(parts[1])].error = parts[2] == "true"
            out[int(parts[1])].sqlstate = parts[3]
            mode = "msg"
        elif ln == "@@X":
            cur, mode = None, ""
        elif cur is not None and mode == "rows":
            out[cur].rows.append(ln.split(SEP))
        elif cur is not None and mode == "msg":
            out[cur].msg += ln + "\n"
    for r in out:
        r.msg = r.msg.strip()
    if p.returncode not in (0, 3) and not any(r.rows or r.error for r in out):
        raise RuntimeError(f"psql failed (exit {p.returncode}): {p.stderr.strip()[:500]}")
    return out


def mint(key: bytes, tenant: str, user: str, exp: int = FAR) -> str:
    body = f"{tenant}.{user}.{exp}"
    return body + ":" + hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def forged(tenant: str, user: str, exp: int = FAR) -> str:
    """Right shape, no signature (what an attacker without the key can write)."""
    return f"{tenant}.{user}.{exp}:" + "0" * 64


def get_key(port: int, db: str, admin: str) -> bytes:
    return bytes.fromhex(scalar(port, db, admin, "select encode(k, 'hex') from bled.keys where id = 1"))


def call(ticket: str, no: int, args: list | None = None) -> str:
    return "select * from api.call('%s', %d, '%s'::jsonb)" % (ticket.replace("'", "''"), no, json.dumps(args or []).replace("'", "''"))
