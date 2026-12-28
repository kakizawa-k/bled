# -*- coding: utf-8 -*-
"""runref.py -- 口 (binary) を、参照の実行系 (bled.refvm) で 1 回流す。どの OS でも動く。DB は起こさない: 式の返りは、偽の返りで渡す。
  run_mouth(口の binary, lib の binary, 要求, 偽の返り) -> dict(status, body, stop, verify, calls)
要求 (JSON): {"method": "POST", "path": "/notes?title=a", "headers": {"idempotency-key": "k"}, "body": "<文字列>" か {…}, "ticket": "…"}
偽の返り (JSON): {"<式の番号 か 契約の式の key か ctx|audit_auth|audit_perm>": {"status": 0, "cols": [列 0, 列 1, …]}}
  列の中身は文字列 (null = 無い)。列 0 = 門の印 (空 = 通す)・列 1 から = 式の結果 (rows の式は JSON の配列の文字列・書く式は変えた行の数の 10 進)。
  無い式 = status 0 で列が無い (rows = 0 行・書く式 = 0 行)。ctx の既定 = ログイン済みの admin の 1 人。"""
from __future__ import annotations

import json

from bled.refvm import refvm as R

ALIAS = {"ctx": 10, "audit_auth": 11, "audit_perm": 12}
DEFAULT_CTX = ("0", ["", "u1", "t1", '["admin"]'])     # 列 0 = 門の印・列 1 から = 共通の表の式 c.ctx の列 (user_id・tenant_id・roles)


def _b(x):
    return None if x is None else (x if isinstance(x, bytes) else str(x).encode("utf-8"))


def req_env(req):
    """要求 (JSON) -> REQ の種類 -> bytes (無い種類は入れない)。"""
    h = {str(k).lower(): v for k, v in (req.get("headers") or {}).items()}
    body = req.get("body")
    if body is not None and not isinstance(body, (str, bytes)):
        body = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    env = {0: _b(req.get("path", "/")), 1: _b(req.get("ticket", "ticket")), 4: _b(req.get("method", "GET")),
           6: _b(h.get("x-forwarded-for", "127.0.0.1")), 7: b"req-00000001", 8: b"2026-01-01T00:00:00"}
    if body is not None:
        env[2] = _b(body)
        env[5] = _b(h.get("content-type", "application/json"))
    for k in ("idempotency-key", "x-bled-idem"):
        if k in h:
            env[3] = _b(h[k])
    return {k: v for k, v in env.items() if v is not None}


def db_env(db, exprno=None):
    """偽の返り (JSON) -> {式の番号: (status, [列 bytes か None])}。式は、番号・契約の式の key・ctx など。"""
    exprno = exprno or {}
    out = {10: (0, [_b(x) for x in DEFAULT_CTX[1]])}
    for k, v in (db or {}).items():
        no = ALIAS.get(k) or exprno.get(k) or (int(k) if str(k).isdigit() else None)
        if no is None:
            raise ValueError("fake-return expression %r is neither a number nor an expression key of the contract: fix the key in the --db file" % k)
        for n_ in (no if isinstance(no, list) else [no]):                  # 名前が複数の操作に在る時は、全部の番号に同じ返りを置く
            out[n_] = (int(v.get("status", 0)), [_b(x) for x in v.get("cols", [])])
    return out


def run_mouth(mouth, lib, req, db=None, exprno=None, fuel=30_000_000):
    li = R.LibImage(lib)
    r = R.run(mouth, li, fuel, req=req_env(req), db=db_env(db, exprno))
    return r


# ---- 見本 (examples/notes の 6 操作) の試験の入力。selftest (i) と unittest が使う ----
def _t(n):                       # 「ログイン済みの admin」の authz の返り (列 1 = true)
    return {"status": 0, "cols": ["", "true"]}


ONE = {"status": 0, "cols": ["", "1"]}
ZERO = {"status": 0, "cols": ["", "0"]}
DOWN = {"status": 1, "cols": []}
HDR = {"idempotency-key": "k-1"}
SAMPLE_CASES = [
    # (名前, 操作 (1〜6), 要求, 偽の返り, 期待する status, 応答の本文に在る文字列)
    ("route: no mouth for the path -> 404", 1, dict(method="GET", path="/nowhere"), {}, 404, "Not Found"),
    ("route: wrong method -> 405", 1, dict(method="PUT", path="/notes"), {}, 405, "Method Not Allowed"),
    ("01 list -> 200 (success path)", 1, dict(method="GET", path="/notes"), {"list_notes": {"status": 0, "cols": ["", '[{"id":"1","title":"a"}]']}}, 200, '"items":[{"id":"1","title":"a"}]'),
    ("02 create -> 200 (success path)", 2, dict(method="POST", path="/notes?title=hello"), {"insert_note": ONE, "audit_note_create": ONE}, 200, ""),
    ("03 delete (admin) -> 200 (success path)", 3, dict(method="DELETE", path="/notes/5"), {"authz_facts": _t(0), "delete_note": ONE, "audit_note_delete": ONE}, 200, ""),
    ("04 update -> 200 (success path)", 4, dict(method="PATCH", path="/notes/5", headers=HDR, body={"title": "x", "pinned": True}), {"claim_key": ONE, "update_note": ONE, "audit_note_update": ONE}, 200, ""),
    ("05 outbox -> 200 (success path)", 5, dict(method="POST", path="/outbox/3"), {"queue_mail": ONE, "enqueue_send": ONE}, 200, ""),
    ("06 purge -> 200 (success path)", 6, dict(method="POST", path="/notes/purge", body={"ids": ["1", "2"]}), {"authz_facts": _t(0), "delete_one": ONE, "audit_notes_purge": ONE}, 200, ""),
    ("06 purge, empty list -> 200 (writes nothing)", 6, dict(method="POST", path="/notes/purge", body={"ids": []}), {"authz_facts": _t(0)}, 200, ""),
    ("input: 02 without the title -> 422 missing", 2, dict(method="POST", path="/notes"), {}, 422, '"loc":"query.title","type":"missing"'),
    ("input: 02 title too long -> 422", 2, dict(method="POST", path="/notes?title=" + "a" * 101), {}, 422, "string_too_long"),
    ("input: 04 body without the title -> 422", 4, dict(method="PATCH", path="/notes/5", headers=HDR, body={"pinned": True}), {}, 422, '"loc":"body.title","type":"missing"'),
    ("input: 04 without the idempotency key -> 422", 4, dict(method="PATCH", path="/notes/5", body={"title": "x", "pinned": True}), {}, 422, "header.idempotency-key"),
    ("gate: 03 as a non-admin -> 403", 3, dict(method="DELETE", path="/notes/5"), {"authz_facts": {"status": 0, "cols": ["", "false"]}}, 403, "E_PERMISSION_DENIED"),
    ("branch: 04 reused key -> 409", 4, dict(method="PATCH", path="/notes/5", headers=HDR, body={"title": "x", "pinned": True}), {"claim_key": ZERO}, 409, "E_CONFLICT"),
    ("branch: 03 no row deleted -> 404", 3, dict(method="DELETE", path="/notes/5"), {"authz_facts": _t(0), "delete_note": ZERO}, 404, "E_NOT_FOUND"),
    ("db down: 02 valid input reaches the database -> 500", 2, dict(method="POST", path="/notes?title=hello"), {"insert_note": DOWN}, 500, "E_INTERNAL"),
    ("db down: the context expression fails first -> 500", 1, dict(method="GET", path="/notes"), {"ctx": DOWN}, 500, "E_INTERNAL"),
]


def run_cases(items, lib, cases=None):
    """Run the sample requests, including expected and forbidden query calls when supplied."""
    if cases is None:
        cases = SAMPLE_CASES
    bad, out = [], []
    for name, k, req, db, want, needle, *checks in cases:
        it = items[k - 1]
        r = run_mouth(it["raw"], lib, req, db, it["exprno"])
        body = r["body"].decode("utf-8", "replace")
        out.append((name, r["status"], body))
        if r["verify"][0] or r["stop"] or r["status"] != want or needle not in body:
            bad.append((name, "%s %s" % (want, needle), "verify=%s stop=%s status=%s %s" % (r["verify"], r["stop"], r["status"], body[:120])))
        elif checks:
            must, forbidden = checks
            calls = {no for no, _ in r["calls"]}
            keys = {key for key, no in it["exprno"].items() if no in calls}
            if not keys.issuperset(must) or not keys.isdisjoint(forbidden):
                bad.append((name, "required %s, forbidden %s" % (must, forbidden), "called %s" % sorted(keys)))
    return len(cases), bad, out
