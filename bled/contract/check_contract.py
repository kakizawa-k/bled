#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bled の契約 1 つを検査する (標準の library だけ)。形の版 2 (bled-contract/2)。
版 1 の検査から、tools/make_from_rev1.py が機械で作った (変えた所は、その脚本に全部在る)。

使い方:
  python -X utf8 check_contract.py [--common common.json] [--final] [--hash] 契約.json ...
終了コード: 全部通れば 0・1 つでも落ちれば 1。
出力: 1 契約 1 行 (OK / NG) と、落ちた検査の code (S01〜 / J = schema) と場所。

検査は 2 段:
  J  = schema.json (形)。この file の中の小さな検証器で見る (外の package を使わない)
  S* = schema で言えない検査 (参照・結びつき・枝と式の対応・門と式の条件の整合 等)。版 2 で足した: S31〜S34・F05
--final は「未確認が 0・式の番号の帯が割り当て済み・塊が決まっている・未訳の枝が無い」事も求める (受け入れに出す前の検査)。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


# ───────────────────────── J: 小さな JSON Schema の検証器 ─────────────────────────
def _type_ok(v, t):
    if t == "object":
        return isinstance(v, dict)
    if t == "array":
        return isinstance(v, list)
    if t == "string":
        return isinstance(v, str)
    if t == "integer":
        return isinstance(v, int) and not isinstance(v, bool)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "boolean":
        return isinstance(v, bool)
    if t == "null":
        return v is None
    raise ValueError("schema: 知らない type " + str(t))


_PAT_CACHE: dict[str, re.Pattern] = {}


def _pat(p: str) -> re.Pattern:
    rx = _PAT_CACHE.get(p)
    if rx is None:
        rx = re.compile(p)
        _PAT_CACHE[p] = rx
    return rx


def _path_fix(v):
    """形の違う経路を、許す形に書き直した例 (断る文に添える。機械は、これを採らない: 書く人が直す)。"""
    out = []
    for s in v.split("/"):
        m = re.search(r"\{[A-Za-z0-9_]+\}", s)
        s = m.group(0) if m else re.sub(r"[^A-Za-z0-9._~-]+", "-", s).strip("-")
        if s:
            out.append(s)
    return "/" + "/".join(out)


def pattern_ok(pattern, v):
    """文字列 v が、形 (正規表現) に合うか。両端を留めた形 (^…$) は、文字列の**全体**に合う事 (fullmatch)。
    '$' は、末尾の改行の前にも合うので、search で見ると、末尾に改行を足した値 (経路・id・名前) が通る。頭だけを留めた形 (^/ 等) は、頭の一致。"""
    rx = _pat(pattern)
    if pattern.endswith("$") and not pattern.endswith("\\$"):
        return rx.fullmatch(v) is not None
    return rx.search(v) is not None


def text_fault(v):
    """契約の文字列 (値・鍵) に在ってはならない物: 制御の字 (改行・tab・NUL 等)・前後の空白。在れば、その理由。無ければ None。"""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in v):
        return "制御の字 (改行・NUL 等) が在る"
    if v != v.strip():
        return "前後に空白が在る"
    return None


def validate(v, sch, root, path="", errs=None):
    """schema.json が使う部分集合だけを見る。errs に (場所, 文) を足す。"""
    if errs is None:
        errs = []
    if "$ref" in sch:
        ref = sch["$ref"]
        assert ref.startswith("#/"), ref
        node = root
        for part in ref[2:].split("/"):
            node = node[part]
        validate(v, node, root, path, errs)
        return errs
    if "const" in sch and v != sch["const"]:
        errs.append((path, "値が %r でない" % (sch["const"],)))
    if "enum" in sch and v not in sch["enum"]:
        errs.append((path, "値 %r が、許す値 %r に無い" % (v, sch["enum"])))
    if "type" in sch:
        ts = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_type_ok(v, t) for t in ts):
            errs.append((path, "型が %s でない" % "|".join(ts)))
            return errs
    if isinstance(v, str):
        if text_fault(v):
            errs.append((path, "文字列 %r に、%s" % (v, text_fault(v))))
        if "pattern" in sch and not pattern_ok(sch["pattern"], v):
            if path.endswith("/trigger/path"):                   # 経路は、直し方 (どう書き直すか) を、書き直した例と一緒に出す
                errs.append((path, "経路 '%s' の形が違う。直し方: 経路は / で始め、/ で区切った 1 つずつを、名前 (英数字と . _ ~ -) か {引数} だけにする。末尾の / ・続けた // ・{引数} の前後の文字は書かない (例: '%s')" % (v, _path_fix(v))))
            else:
                errs.append((path, "文字列 %r が形 %s に合わない" % (v, sch["pattern"])))
        if "minLength" in sch and len(v) < sch["minLength"]:
            errs.append((path, "短すぎる"))
        if "maxLength" in sch and len(v) > sch["maxLength"]:
            errs.append((path, "長すぎる"))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if "minimum" in sch and v < sch["minimum"]:
            errs.append((path, "%r は下限 %r より小さい" % (v, sch["minimum"])))
        if "maximum" in sch and v > sch["maximum"]:
            errs.append((path, "%r は上限 %r より大きい" % (v, sch["maximum"])))
    if isinstance(v, list):
        if "minItems" in sch and len(v) < sch["minItems"]:
            errs.append((path, "要素が %d 個より少ない" % sch["minItems"]))
        if "maxItems" in sch and len(v) > sch["maxItems"]:
            errs.append((path, "要素が %d 個より多い" % sch["maxItems"]))
        if sch.get("uniqueItems"):
            seen_set = set()
            seen_unhash = []
            for x in v:
                if isinstance(x, (str, int, float, bool, type(None))):
                    key = (type(x), x)
                    if key in seen_set:
                        errs.append((path, "同じ要素 %r が 2 つ在る" % (x,)))
                    seen_set.add(key)
                else:
                    if x in seen_unhash:
                        errs.append((path, "同じ要素 %r が 2 つ在る" % (x,)))
                    seen_unhash.append(x)
        if "items" in sch:
            for i, x in enumerate(v):
                validate(x, sch["items"], root, "%s/%d" % (path, i), errs)
    if isinstance(v, dict):
        props = sch.get("properties", {})
        for k in sch.get("required", []):
            if k not in v:
                errs.append((path, "欄 %s が無い" % k))
        pn = sch.get("propertyNames")
        pn_rx = _pat(pn["pattern"]) if (pn and "pattern" in pn) else None
        for k, x in v.items():
            if isinstance(k, str) and text_fault(k):
                errs.append((path, "鍵 %r に、%s" % (k, text_fault(k))))
            if pn and "pattern" in pn and not pattern_ok(pn["pattern"], k):
                errs.append((path, "鍵 %r が形 %s に合わない" % (k, pn["pattern"])))
            if k in props:
                validate(x, props[k], root, "%s/%s" % (path, k), errs)
            else:
                ap = sch.get("additionalProperties", True)
                if ap is False:
                    errs.append((path, "知らない欄 %s" % k))
                elif isinstance(ap, dict):
                    validate(x, ap, root, "%s/%s" % (path, k), errs)
    if "oneOf" in sch:
        hits, sub_errs = 0, []
        for alt in sch["oneOf"]:
            e = validate(v, alt, root, path, [])
            if not e:
                hits += 1
            else:
                sub_errs.append(e)
        if hits != 1:
            best = min(sub_errs, key=len) if sub_errs else []
            detail = "; ".join("%s %s" % (p or "/", m) for p, m in best[:3])
            errs.append((path, "oneOf のどれか 1 つに合わない (合った数 %d)%s" % (hits, " … " + detail if detail else "")))
    return errs


# ───────────────────────── SQL の文を見る為の小道具 ─────────────────────────
_DOLLAR_RE = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")



_SEL_END = ("from", "where", "group", "order", "limit", "having", "union", "except", "intersect", "offset", "for", "window")
_PLAIN_COL = re.compile(r"^[a-z_][a-z0-9_]*(?:\.[a-z_][a-z0-9_]*)?$")


def select_names(sql_lines):
    """読む式の一番外側の select の列の名前 (DB が to_jsonb で行の鍵にする名前)。戻り = [名前 か None (名前が決まらない列)] か None (select が無い)。
    文字列と註釈は落とし (strip_sql)、括弧の中 (副問い合わせ・関数の引数・WITH の中身) は見ない。"""
    s = strip_sql(sql_lines)
    depth, i, n, start = 0, 0, len(s), None
    words = []                                     # (depth 0 の語, 位置)
    while i < n:
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and (ch.isalpha() or ch == "_") and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] in "_.$")):
            j = i
            while j < n and (s[j].isalnum() or s[j] == "_"):
                j += 1
            words.append((s[i:j], i, j))
            i = j
            continue
        i += 1
    sel = next((w for w in words if w[0] == "select"), None)
    if sel is None:
        return None
    end = next((w[1] for w in words if w[1] > sel[2] and w[0] in _SEL_END), n)
    body = s[sel[2]:end].strip()
    for lead in ("distinct ", "all "):
        if body.startswith(lead):
            body = body[len(lead):]
    items, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            items.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    items.append("".join(cur).strip())
    out = []
    for it in items:
        m = re.search(r"(?:^|\s)as\s+\"?([a-z_][a-z0-9_]*)\"?\s*$", it)
        if m and it[:m.start()].count("(") == it[:m.start()].count(")"):
            out.append(m.group(1))
        elif _PLAIN_COL.match(it):
            out.append(it.split(".")[-1])
        else:
            out.append(None)
    return out


def strip_sql(lines, keep_strings=False):
    """註釈 (-- と /* */ 入れ子含む) と文字列 ('…', E'…', $tag$…$tag$) を落とした文 (小文字) を返す。"""
    s = "\n".join(lines)
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "'" or (c in ("E", "e") and i + 1 < n and s[i + 1] == "'" and (i == 0 or not (s[i - 1].isalnum() or s[i - 1] == "_"))):
            is_esc = (c != "'")
            start = i
            i += 2 if is_esc else 1
            while i < n:
                if is_esc and s[i] == "\\" and i + 1 < n:
                    i += 2
                elif s[i] == "'" and i + 1 < n and s[i + 1] == "'":
                    i += 2
                elif s[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            out.append(s[start:i] if keep_strings else "''")
        elif c == "$":
            m = _DOLLAR_RE.match(s, i)
            if m:
                tag = m.group(0)
                end = s.find(tag, m.end())
                nxt = n if end < 0 else end + len(tag)
                out.append(s[i:nxt] if keep_strings else "''")
                i = nxt
            else:
                out.append(c)
                i += 1
        elif s.startswith("--", i):
            while i < n and s[i] != "\n":
                i += 1
        elif s.startswith("/*", i):
            depth = 1
            i += 2
            while i < n and depth > 0:
                if s.startswith("/*", i):
                    depth += 1
                    i += 2
                elif s.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out).lower()


FORBIDDEN_WORDS = ["do", "perform", "loop", "raise", "exception", "declare", "create", "alter", "drop",
                   "execute", "call", "begin", "commit", "rollback", "grant", "revoke", "truncate", "copy",
                   "listen", "notify", "prepare", "set_config", "pg_advisory_lock", "pg_sleep"]
FORBIDDEN_RE = re.compile(r"(?<![a-z0-9_\.])(" + "|".join(re.escape(w) for w in FORBIDDEN_WORDS) + r")(?![a-z0-9_])")
WRITE_RE = re.compile(r"\b(insert\s+into|update\s+(?:only\s+)?[a-z_\.\"]+(\s+(as\s+)?[a-z_][a-z_0-9]*)?\s+set|delete\s+from|merge\s+into)\b")
SQL_HEAD_RE = re.compile(r"\s*(with|select|insert|update|delete|merge)\b")
FROM_JOIN_RE = re.compile(r"\b(?:from|join)\s+((?:public|bled|app)\.[a-z_][a-z0-9_]*)\b(?!\s*\()")
WRITE_TBL_RE = re.compile(r"\b(?:insert\s+into|update\s+(?:only\s+)?|delete\s+from|merge\s+into)\s+((?:public|bled|app)\.[a-z_][a-z0-9_]*)\b")
GATE_OK_RE = re.compile(r"bled\.gate_ok\('([a-z0-9_]+)'\)")
HAS_ROLE_RE = re.compile(r"has_role\s*\(\s*array\s*\[([^\]]*)\]", re.I)      # the same pattern as bled.guard.gen_checks.lint
ARG_USE_RE = re.compile(r"\$1\s*->>\s*(\d+)")


def body_sha256(doc):
    """受け入れが覚える契約の指紋。accept の欄は入れない (受け入れが書く欄なので)。"""
    d = {k: v for k, v in doc.items() if k != "accept"}
    raw = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def pointer_exists(doc, ptr):
    node = doc
    for part in ptr.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            if not part.isdigit() or int(part) >= len(node):
                return False
            node = node[int(part)]
        elif isinstance(node, dict):
            if part not in node:
                return False
            node = node[part]
        else:
            return False
    return True


# ───────────────────────── S: schema で言えない検査 ─────────────────────────
def semantic(doc, common, final=False):
    E = []  # (code, 場所, 文)

    def err(code, where, msg):
        E.append((code, where, msg))

    kind = doc["kind"]
    trig = doc["trigger"]
    gk = common["gate_kinds"]
    c_exprs = {e["key"]: e for e in common["exprs"]}
    c_texts = common["texts"]
    c_audits = common["audits"]
    exprs = doc["exprs"]
    ex = {}
    for e in exprs:
        ex.setdefault(e["key"], e)

    def find_expr(ref):
        if ref.startswith("c."):
            return c_exprs.get(ref[2:])
        return ex.get(ref)

    def emitters_of(aref):
        """その監査の種類を書く式の参照の集合 (この契約の式と、共通の式)。"""
        out = set()
        for e in exprs:
            if aref in e["audit_emit"]:
                out.add(e["key"])
        if aref.startswith("c."):
            for e in common["exprs"]:
                if aref[2:] in e.get("audit_emit", []):
                    out.add("c." + e["key"])
        return out

    # S01 型と起こし方と id
    http = trig["type"] == "http"
    if (kind == "job") == http:
        err("S01", "/trigger", "型 %s と起こし方 %s が合わない (job は clock か queue・ほかは http)" % (kind, trig["type"]))
    if doc["id"].startswith("job_") != (kind == "job"):
        err("S01", "/id", "id の頭 (op_ / job_) と型が合わない")

    # S02 経路の {名前} と、入力の path の欄
    fields = doc["input"]["fields"]
    fset = set()
    for i, f in enumerate(fields):
        k = "%s.%s" % (f["in"], f["name"])
        if k in fset:
            err("S03", "/input/fields/%d" % i, "入力の欄 %s が 2 つ在る" % k)
        fset.add(k)
        if http and f["in"] == "job":
            err("S02", "/input/fields/%d" % i, "http の操作に job の欄は書けない")
        if not http and f["in"] != "job":
            err("S02", "/input/fields/%d" % i, "仕事の入力は in=job だけ")
        if (f["type"] == "list") != ("items" in f):
            err("S02", "/input/fields/%d/items" % i, "items (要素の型) は、一覧の欄に必ず書く・ほかの欄には書かない")
    if http:
        in_path = set(re.findall(r"\{([A-Za-z0-9_]+)\}", trig["path"]))
        decl = {f["name"] for f in fields if f["in"] == "path"}
        if in_path != decl:
            err("S02", "/trigger/path", "経路の {…} %s と、入力の path の欄 %s が違う" % (sorted(in_path), sorted(decl)))
    else:
        if doc["input"]["dialect"] != "strict":
            err("S02", "/input/dialect", "仕事の入力の読み方は strict")
    body = doc["input"]["body"]
    if body["media"] == "none" and (body["required"] or body["max_bytes"] != 0):
        err("S25", "/input/body", "本文なし (none) なのに required か max_bytes が 0 でない")
    if any(f["in"] == "body" for f in fields) and body["media"] == "none":
        err("S25", "/input/body", "body の欄が在るのに media が none")

    # S03 鍵の重なり
    for name, items, key in (("gates", doc["gates"], "key"), ("exprs", exprs, "key"), ("exprs", exprs, "slot"),
                             ("branches", doc["branches"], "key"), ("egress", doc["egress"], "key")):
        seen = set()
        for i, it in enumerate(items):
            if it[key] in seen:
                err("S03", "/%s/%d/%s" % (name, i, key), "%s が 2 つ在る: %r" % (key, it[key]))
            seen.add(it[key])

    # S04 身元の門はちょうど 1 つ・先頭
    gates = doc["gates"]
    gmap = {g["key"]: g for g in gates}
    ident = [g for g in gates if gk.get(g["kind"], {}).get("identity")]
    idg = None
    if len(ident) != 1:
        err("S04", "/gates", "身元を決める門 (login・operator・public・credential・job_ticket) は、ちょうど 1 つ (今 %d)" % len(ident))
    else:
        idg = ident[0]
        if gates[0] is not idg:
            err("S04", "/gates/0", "身元を決める門を先頭に置く")
        if (idg["kind"] == "job_ticket") != (kind == "job"):
            err("S04", "/gates", "job_ticket の門は仕事の型だけ・仕事の型は job_ticket だけ")
        if idg["kind"] == "public" and len(gates) != 1:
            err("S04", "/gates", "公開の口に、ほかの門は置けない (資格つきなら credential を身元の門にする)")
    for i, g in enumerate(gates):
        if g["kind"] == "other" and g["change"] != "unknown":
            err("S04", "/gates/%d/change" % i, "種類の付いていない門 (other) の change は unknown")
        if g["kind"] == "other" and "/gates/%d" % i not in doc["unknown"]:
            err("S04", "/gates/%d" % i, "種類の付いていない門 (other) は、unknown に /gates/%d を書いた下書きの間だけ" % i)
        # S05 門の引数の参照
        if g["kind"] == "operator":
            sc = [s["scope"] for s in g["steps"] if "scope" in s]
            if len(sc) > 1:
                err("S05", "/gates/%d/steps" % i, "運営の門の段 scope (相手の会社) は 1 つまで")
            for x in sc:
                if x not in fset:
                    err("S05", "/gates/%d/steps" % i, "入力の欄 %s が無い" % x)
    authz_gate = any(gk.get(g["kind"], {}).get("authz") for g in gates)

    # 身元の門ごとの、式に許す範囲
    if idg is None:
        allowed_scopes = None
    elif idg["kind"] == "job_ticket":
        allowed_scopes = set(gk["job_ticket"]["scopes_by"][idg["scope"]])
    elif idg["kind"] == "operator":
        op_scope = next((s["scope"] for s in idg["steps"] if "scope" in s), None)
        allowed_scopes = set(gk["operator"]["scopes"]) - (set() if op_scope else {"target_tenant"})
    else:
        allowed_scopes = set(gk[idg["kind"]]["scopes"])

    # 式の区画が丸ごと未確認の下書き (機械が、台帳と code から出したばかりの契約)。式に頼る検査は、式が入るまで待つ
    exprs_unknown = "/exprs" in doc["unknown"]
    audit_table = common["tables"]["audit"]
    outbox_table = common["tables"]["outbox"]
    jobs_table = common["tables"]["jobs"]
    unaudited = set(common["tables"]["unaudited"])

    last_tx = max([e["tx"] for e in exprs] + [0])
    authz_keys = [g["key"] for g in gates if gk.get(g["kind"], {}).get("authz")]
    # 式ごと
    for i, e in enumerate(exprs):
        w = "/exprs/%d" % i
        afters = e["after"] + e["after_any"]
        after_refs = {a["expr"] for a in afters}
        # S06・S07 参照
        for j, a in enumerate(afters):
            t = find_expr(a["expr"])
            if t is None:
                err("S06", w + "/after", "式 %s が無い" % a["expr"])
            elif "col" in a and a["col"] not in t["cols"]:
                err("S07", w + "/after", "式 %s に列 %s が無い" % (a["expr"], a["col"]))
            if a["expr"] == e["key"]:
                err("S09", w + "/after", "自分を先に要る式に書いている")
        # S30 何番目の transaction か
        if kind in ("read", "write") and e["tx"] != 1:
            err("S30", w + "/tx", "読む型・書く型は 1 要求 = 1 transaction (tx は 1 だけ)")
        if e["tx"] == 0 and e["rw"] != "r" and [t for t in e["writes"] if t not in unaudited]:
            err("S30", w + "/tx", "単独で確定する式 (tx: 0) が書けるのは、土台の表だけ")
        if 0 < e["tx"] < last_tx and [t for t in e["writes"] if t not in unaudited]:
            err("S30", w + "/tx", "途中の transaction (tx %d) で書けるのは、土台の表だけ。業務の表と監査は、最後の transaction (tx %d) でまとめて書く" % (e["tx"], last_tx))
        for a in afters:
            t = find_expr(a["expr"])
            if t is not None and not a["expr"].startswith("c.") and (t["tx"] != e["tx"] or e["tx"] == 0):
                err("S30", w + "/after", "after の相手 %s が、別の transaction に在る (土台が覚えているのは、同じ transaction の中だけ)" % a["expr"])
        names = set()
        for j, a in enumerate(e["args"]):
            aw = "%s/args/%d" % (w, j)
            if a["name"] in names:
                err("S03", aw, "引数の名前 %s が 2 つ在る" % a["name"])
            names.add(a["name"])
            src = a["src"]
            if "expr" in src:
                t = find_expr(src["expr"])
                if t is None:
                    err("S06", aw, "結びつきの相手の式 %s が無い" % src["expr"])
                else:
                    if "arg" in src and src["arg"] not in [x["name"] for x in t["args"]]:
                        err("S07", aw, "式 %s に引数 %s が無い" % (src["expr"], src["arg"]))
                    if "col" in src and src["col"] not in t["cols"]:
                        err("S07", aw, "式 %s に列 %s が無い" % (src["expr"], src["col"]))
                # S08 結びつきの相手は、先に呼ばれる事が決まっている式だけ
                if src["expr"] not in after_refs:
                    err("S08", aw, "結びつきの相手 %s が、この式の after / after_any に無い (先に呼ばれる事が決まっていない)" % src["expr"])
                elif "col" in src and not any(x["expr"] == src["expr"] and (x.get("rows") or "col" in x) for x in afters):
                    err("S08", aw, "列に結ぶ相手 %s は、行を返した後 (rows: true) でなければならない" % src["expr"])
            if "input" in src and src["input"] not in fset:
                err("S10", aw, "入力の欄 %s が無い" % src["input"])
            # S11 行を指す引数を、口の自由にしない
            if "mouth" in src and a["use"] == "key" and e["rw"] in ("w", "a"):
                err("S11", aw, "書く式・監査の式の、行を指す引数 (use: key) を、口の自由 (mouth) にしている")
        # S12 範囲と身元の門
        if allowed_scopes is not None and e["scope"] not in allowed_scopes:
            err("S12", w + "/scope", "範囲 %s は、身元の門 %s では使えない (使える: %s)" % (e["scope"], idg["kind"], sorted(allowed_scopes)))
        sql = strip_sql(e["sql"]).replace('"', "")      # 版 2: 表・列の引用符は、在っても無くても同じに読む
        unwritten = not e["sql"]          # 文がまだ無い式 (契約が先・式は後)。unknown に印が要る
        if unwritten and (w + "/sql") not in doc["unknown"]:
            err("S15", w + "/sql", "式の文が空。未作成なら unknown に %s/sql を書く" % w)
        # S13 範囲の印が式の文に在る
        for m in common["scope_markers"].get(e["scope"], []):
            if not unwritten and m.lower() not in sql:
                err("S13", w + "/sql", "範囲 %s の印 %s が、式の文に無い" % (e["scope"], m))
        if e["scope"] == "none" and (e["reads"] or e["writes"]):
            err("S13", w + "/scope", "範囲 none の式は、表を読まない・書かない")
        if e["scope"] != "none" and not (e["reads"] or e["writes"]):
            err("S13", w + "/scope", "表を読まない・書かない式の範囲は none")
        # S14 読む・書く・監査
        has_write = unwritten or WRITE_RE.search(sql) is not None
        if e["rw"] == "r":
            if e["writes"] or (has_write and not unwritten):
                err("S14", w, "読む式 (r) が書いている")
        elif e["rw"] == "a":
            if e["writes"] != [audit_table]:
                err("S14", w + "/writes", "監査の式 (a) が書く表は %s だけ" % audit_table)
        else:
            if not [t for t in e["writes"] if t != audit_table]:
                err("S14", w + "/writes", "書く式 (w) の書く表が無い (監査の表だけなら a)")
            if not has_write:
                err("S14", w + "/sql", "書く式 (w) の文に、書く文が無い")
            if not e.get("roles"):                 # 書く式は、呼んでよい役を必ず書く (省いたら門と同じ、の既定は置かない: 書き漏れを黙って通さない)
                err("S35", w + "/roles", "書く式 %s に roles (この式を呼んでよい役) が無い。直し方: roles に、この式を呼んでよい役を書く (門の roles の中から)" % e["key"])
            else:                                  # S36 書く式の役 = その式が従う役の門の役 (全部を通る役 = 共通の部分)。門だけ・式だけを直すと、片方が古いまま判まで通っていた
                role_sets = [set(g_.get("roles") or []) for g_ in doc["gates"] if g_.get("kind") == "role" and g_.get("key") in e["enforces"]]
                if role_sets:
                    want = sorted(set.intersection(*role_sets))
                    if sorted(e["roles"]) != want:
                        err("S36", w + "/roles", "書く式 %s の roles %s が、従う役の門の roles %s と違う" % (e["key"], sorted(e["roles"]), want))
            if e["scope"] == "shared" and idg is not None and not gk[idg["kind"]].get("may_write_shared"):
                err("S12", w + "/scope", "身元の門 %s の操作は、tenant に閉じない表 (shared) を書けない" % idg["kind"])
        # S15 1 文・手続き無し
        body_sql = sql.strip()
        if body_sql.endswith(";"):
            body_sql = body_sql[:-1]
        if ";" in body_sql:
            err("S15", w + "/sql", "文が 2 つ以上在る (; は末尾だけ)")
        for m in FORBIDDEN_RE.finditer(body_sql):
            err("S15", w + "/sql", "式に書けない語 %s" % m.group(1))
        if not unwritten and not SQL_HEAD_RE.match(body_sql):
            err("S15", w + "/sql", "式の頭が WITH・SELECT・INSERT・UPDATE・DELETE でない")
        # S16 宣言した表が文に在る・文に在る public / bled / app の表が宣言に在る
        for t in e["reads"] + e["writes"]:
            if not unwritten and re.search(r"(?<![a-z0-9_])%s(?![a-z0-9_])" % re.escape(t.lower()), sql) is None:
                err("S16", w, "宣言した表 %s が、式の文に無い" % t)
        in_sql = set(FROM_JOIN_RE.findall(sql))
        in_sql_w = set(WRITE_TBL_RE.findall(sql))
        for t in sorted(in_sql | in_sql_w):
            if t not in e["reads"] + e["writes"]:
                err("S16", w, "式の文に在る表 %s が、reads / writes に無い" % t)
        for t in sorted(in_sql_w):
            if t not in e["writes"]:
                err("S16", w, "式の文が書く表 %s が、writes に無い" % t)
        # S38 読む式の select の列の名前 = cols (DB は、この名前を行の鍵にして返し、口は cols の名前で引く。片方だけ変えると、行の在る時だけ 500)
        if e["rw"] == "r" and not unwritten:
            names = select_names(e["sql"])
            if names is not None and None in names:
                err("S38", w + "/sql", "読む式 %s の select の %d 番目の列に名前が無い (as で名前を付ける)" % (e["key"], names.index(None) + 1))
            elif names is not None and names != list(e["cols"]):
                err("S38", w + "/cols", "読む式 %s の select の列の名前 %s が、cols %s と違う" % (e["key"], names, list(e["cols"])))
        if len(e["col_types"]) != len(e["cols"]):
            err("S07", w + "/col_types", "列の型 (col_types) の数 %d が、列 (cols) の数 %d と違う" % (len(e["col_types"]), len(e["cols"])))
        # S32 式が見る門
        sql_ks = strip_sql(e["sql"], keep_strings=True) if not unwritten else ""
        in_sql_gates = GATE_OK_RE.findall(sql_ks)
        for g_ in e["enforces"]:
            if g_ not in authz_keys:
                err("S32", w + "/enforces", "式が見る門 %s が、契約の権限の門に無い" % g_)
            elif not unwritten and g_ not in in_sql_gates and (w + "/enforces") not in doc["unknown"]:
                err("S32", w + "/sql", "式が見る門 %s の印 bled.gate_ok('%s') が、式の文に無い (機械で入れられない文は、unknown に %s/enforces を書いた下書きの間だけ)" % (g_, g_, w))
        for g_ in in_sql_gates:
            if g_ not in e["enforces"]:
                err("S32", w + "/enforces", "式の文が見る門 %s が、enforces に無い" % g_)
        # S37 式の文に書いた役の一覧 (bled.has_role(array[...])) = 契約の役の門の役。DB の守りを作る時 (guard gen-checks の lint) にだけ見ていて、判を押す時は素通りだった
        role_union = sorted({x for g_ in doc["gates"] if g_.get("kind") == "role" for x in g_.get("roles") or []})
        for m_ in HAS_ROLE_RE.finditer(" ".join(e["sql"]) if not unwritten else ""):
            got = sorted(x.strip().strip("'") for x in m_.group(1).split(",") if x.strip())
            if got != role_union:
                err("S37", w + "/sql", "式 %s の文が名指す役 %s が、契約の役の門の roles %s と違う" % (e["key"], got, role_union))
        if e["rw"] == "w":
            for g_ in authz_keys:
                if g_ not in e["enforces"]:
                    err("S32", w + "/enforces", "書く式が、契約の権限の門 %s を見ていない (門を足した・変えた時に、式の文が古いまま、を無くす。門の中身は、土台が契約の gates から引く)" % g_)
        # S33 相手の会社の行を読む・書く式は、その会社を、運営の門の段 scope と同じ入力の欄から受ける
        if e["scope"] == "target_tenant" and idg is not None and idg["kind"] == "operator":
            def origin_of(ex_, name, depth=0):
                a_ = next((x for x in ex_["args"] if x["name"] == name), None)
                if a_ is None or depth > 8:
                    return None
                if "input" in a_["src"]:
                    return a_["src"]["input"]
                if "expr" in a_["src"] and "arg" in a_["src"]:
                    t_ = find_expr(a_["src"]["expr"])
                    return origin_of(t_, a_["src"]["arg"], depth + 1) if t_ is not None else None
                return None
            if not any(a_["use"] == "key" and origin_of(e, a_["name"]) == op_scope for a_ in e["args"]):
                err("S33", w + "/args", "範囲 target_tenant の式に、運営の門の段 scope と同じ入力の欄 %s から来る、行を指す引数が無い (土台は、この引数の位置で、対象の会社かを確かめる)" % op_scope)
        # S34 null は {"null": true} と書く (2 通りに書ける欄を作らない)
        for j, a in enumerate(e["args"]):
            if a["src"] == {"const": "\u0001N"}:
                err("S34", "%s/args/%d" % (w, j), "引数に null を渡す時は、src を {\"null\": true} と書く (口と式の間の約束の文字列を、定数として書かない)")
        nargs = len(e["args"])
        used = [int(x) for x in ARG_USE_RE.findall(sql)]
        if used and max(used) >= nargs:
            err("S16", w + "/args", "式の文が引数 %d を使うが、宣言は %d 個" % (max(used), nargs))
        # S17 権限の条件
        for g in e["guards"]:
            if not unwritten and g.startswith("bled.") and (g + "(") not in sql:
                err("S17", w + "/guards", "宣言した権限の部品 %s が、式の文に無い" % g)
        if e["rw"] == "w" and not (e["guards"] or e["scope"] in ("tenant_user", "fleet_ids") or authz_gate):
            err("S17", w + "/guards", "書く式に、権限の条件が 1 つも無い (役割の門・自分の行 (tenant_user)・guards のどれも無い)")
        if e["rw"] != "w" and "any_member" in e["guards"]:
            err("S17", w + "/guards", "any_member は書く式だけ")
        if "system" in e["guards"] and (idg is None or idg["kind"] != "job_ticket"):
            err("S17", w + "/guards", "system (人の権限に依らない) は、仕事の式だけ")
        # S18 監査
        if e["rw"] == "r" and (e["audit_need"] or e["audit_emit"]):
            err("S18", w, "読む式に監査の欄は書けない")
        biz = [t for t in e["writes"] if t not in unaudited and t != audit_table]
        if e["rw"] == "w" and not e["audit_need"] and biz and jobs_table not in e["writes"]:
            err("S18", w + "/audit_need", "書く式が要る監査の種類が空 (書いたら、同じ transaction で監査。仕事を積む式だけは、積んだ仕事に任せられる)")
        if e["rw"] == "a":
            if not e["audit_emit"] or e["audit_need"]:
                err("S18", w, "監査の式は audit_emit が要る・audit_need は書けない")
            if not afters:
                err("S18", w + "/after", "監査の式に原因 (after / after_any) が無い (単独で書ける監査は共通の式だけ)")
        for a in e["audit_need"]:
            if not emitters_of(a):
                err("S18", w + "/audit_need", "監査の種類 %s を書く式が、どこにも無い" % a)
        for a in e["audit_emit"]:
            ad = c_audits.get(a[2:]) if a.startswith("c.") else doc["audits"].get(a)
            if ad is None:
                err("S18", w + "/audit_emit", "監査の種類 %s が audits に無い" % a)
            elif a.startswith("c."):
                err("S18", w + "/audit_emit", "共通の監査の種類 %s は、共通の式だけが書く" % a)
            else:
                if not unwritten and (("'%s'" % ad["action"].lower()) not in sql_ks or ("'%s'" % ad["category"].lower()) not in sql_ks):
                    err("S18", w + "/sql", "監査の種類 %s の category / action が、式の文に固定で書かれていない" % a)
        if (e["rw"] == "w" and bool(e["audit_emit"])) != ("audit_col" in e):
            err("S18", w + "/audit_col", "audit_col は、書く式 (w) が自分で監査も書く時にだけ要る")
        if "audit_col" in e and e["audit_col"] not in e["cols"]:
            err("S18", w + "/audit_col", "列 %s が cols に無い" % e["audit_col"])
    for a in doc["audits"]:
        if not emitters_of(a) and not exprs_unknown:
            err("S18", "/audits/%s" % a, "この監査の種類を書く式が無い")

    # S09 先に要る式の輪
    graph = {e["key"]: [a["expr"] for a in e["after"] + e["after_any"] if not a["expr"].startswith("c.")] for e in exprs}
    state = {}

    def visit(k):
        if state.get(k) == 1:
            return True
        if state.get(k) == 2 or k not in graph:
            return False
        state[k] = 1
        if any(visit(n) for n in graph[k]):
            return True
        state[k] = 2
        return False

    if any(visit(k) for k in list(graph)):
        err("S09", "/exprs", "after / after_any が輪になっている")

    # S20 枝
    used_exprs, used_texts, used_outs, gate_branches = set(), set(), set(), {}
    ok_count, ok_with_write, max_calls_path = 0, False, 0
    for i, b in enumerate(doc["branches"]):
        w = "/branches/%d" % i
        by = b["by"]
        if by == "ok":
            ok_count += 1
        has = lambda k: k in b
        if kind == "job":
            if not has("result") or any(has(k) for k in ("status", "code", "text", "out", "phase")):
                err("S20", w, "仕事の枝は result だけを書く (status・code・text・out・phase は書かない)")
            if by == "ok" and b.get("result") not in ("done", "more"):
                err("S20", w, "成功の枝の result は done か more")
            if by != "ok" and b.get("result") == "done":
                err("S20", w, "成功でない枝の result に done は書けない")
        else:
            if has("result"):
                err("S20", w, "result は仕事の枝だけ")
            if (kind == "stream") != has("phase"):
                err("S20", w, "phase は、流す型の枝に必ず書く・ほかの型には書かない")
            if by == "gate":
                if any(has(k) for k in ("status", "code", "text")):
                    err("S20", w, "門の枝に status・code・text は書かない (門の種類の表から出る)")
            elif by == "unbuilt":
                if any(has(k) for k in ("status", "code", "text", "out")) or b["built"] is not False or b["audit"] is not None:
                    err("S20", w, "未訳の枝 (by: unbuilt) は built: false・audit: null で、status・code・text・out を書かない (口は「作っていない」と返す)")
            else:
                for k in ("status", "code", "text"):
                    if not has(k):
                        err("S20", w, "欄 %s が無い" % k)
                if by == "ok":
                    if b.get("code") is not None or b.get("text") is not None or not (200 <= b.get("status", 0) < 400):
                        err("S20", w, "成功の枝は status 2xx / 3xx・code と text は null")
                elif has("status") and has("code"):
                    if b["code"] is None or b["text"] is None:
                        err("S20", w, "拒否の枝に code と text が要る")
                    if b["code"] == "E_NOT_IMPLEMENTED":
                        err("S20", w, "「作っていない」は、by: unbuilt の枝で書く (状態 501 の枝を借りない)")
                    if b["status"] < 400 and b.get("phase") != "stream":
                        err("S20", w, "拒否の枝の status は 4xx / 5xx (流し始めた後の枝だけ 200)")
        if (by == "gate") != has("gate"):
            err("S20", w, "gate の欄は、門の枝に必ず書く・ほかの枝には書かない")
        if (by == "input") != has("in"):
            err("S20", w, "in の欄は、入力の枝に必ず書く・ほかの枝には書かない")
        if by == "gate" and has("gate"):
            if b["gate"] not in gmap:
                err("S06", w + "/gate", "門 %s が無い" % b["gate"])
            elif b["gate"] in gate_branches:
                err("S20", w + "/gate", "門 %s の枝が 2 つ在る" % b["gate"])
            else:
                gate_branches[b["gate"]] = b
        if b.get("text") is not None:
            t = b["text"]
            used_texts.add(t)
            if (c_texts.get(t[2:]) if t.startswith("c.") else doc["texts"].get(t)) is None:
                err("S06", w + "/text", "文言 %s が無い" % t)
        if b.get("out") is not None:
            used_outs.add(b["out"])
            if b["out"] not in doc["outputs"]:
                err("S06", w + "/out", "応答の形 %s が無い" % b["out"])
        path_refs = b["must"] + b["may"]
        if len(set(b["must"])) != len(b["must"]) or set(b["must"]) & set(b["may"]):
            err("S20", w, "must と may に、同じ式が 2 回在る")
        max_calls_path = max(max_calls_path, len(path_refs))
        resolved = []
        for r in path_refs:
            t = find_expr(r)
            if t is None:
                err("S06", w, "式 %s が無い" % r)
            else:
                resolved.append((r, t))
                used_exprs.add(r)
        # 呼ぶ順が after に合う
        pos = {r: n for n, r in enumerate(b["must"])}
        for r, t in resolved:
            for a in t.get("after", []):
                if a["expr"] not in path_refs:
                    err("S20", w, "式 %s は %s の後でしか呼べないが、この枝は %s を呼ばない" % (r, a["expr"], a["expr"]))
                elif r in pos and a["expr"] in pos and pos[a["expr"]] > pos[r]:
                    err("S20", w, "must の順が逆: %s は %s の後" % (r, a["expr"]))
                elif r in pos and a["expr"] not in pos:
                    err("S20", w, "必ず呼ぶ式 %s の前提 %s が、may に在る (must に置く)" % (r, a["expr"]))
            anyl = t.get("after_any", [])
            if anyl and not any(a["expr"] in path_refs for a in anyl):
                err("S20", w, "式 %s の after_any のどれも、この枝は呼ばない" % r)
        writers = [(r, t) for r, t in resolved if t["rw"] == "w"]
        called_writers = [r for r, _ in writers if r in b["must"] or (by == "ok" and r in b["may"])]
        if by == "ok" and b.get("effect") == "none":
            # 書かないと宣言した成功の枝: 書く式を 1 つも呼ばない・残す監査は無い
            if called_writers or any(t["rw"] == "w" for _r, t in resolved):
                err("S20", w, "effect: none (書かない成功) と宣言した枝が、書く式を呼ぶ")
            if b["audit"] is not None:
                err("S20", w + "/audit", "effect: none の枝は、監査を残さない (書かないので)")
        elif by == "ok" and kind == "write":
            if called_writers:
                ok_with_write = True
            else:
                err("S20", w, "書く型の成功の枝は、書く式を呼ぶか、effect: none (書かない成功) と宣言するか、のどちらか")
        elif by == "ok" and any(r in b["must"] for r, _ in writers):
            ok_with_write = True
        if "effect" in b and by != "ok":
            err("S20", w, "effect は成功の枝にだけ書ける")
        if by == "gate" and writers:
            err("S20", w, "門が断る枝で、書く式を呼んでいる")
        emitted, emitted_tx = set(), set()
        for r, t in resolved:
            for a in t.get("audit_emit", []):
                ak = a if not r.startswith("c.") else "c." + a
                emitted.add(ak)
                emitted_tx.add((ak, t.get("tx")))
        for r, t in writers:
            # 監査が null の枝 = 監査の要る表に 1 行も書かない枝 (書く式を呼んでも 0 行)。受け入れが DB の変更で確かめる
            if b["audit"] is not None and r in b["must"] and t["audit_need"] and not any((a, t["tx"]) in emitted_tx for a in t["audit_need"]):
                err("S20", w, "書く式 %s が要る監査 %s を、同じ transaction (tx %d) で書く式を、この枝は呼ばない" % (r, t["audit_need"], t["tx"]))
        if by == "gate":                       # S39 門が断る時に残す監査は、枠が書く物 (共通の表のその門の種類の deny の audit)。契約が別の事を言っても、binary は同じ監査を書く
            gk_ = next((g_ for g_ in doc["gates"] if g_.get("key") == b.get("gate")), None)
            deny_ = (gk.get(gk_["kind"], {}).get("deny") or [{}])[0] if gk_ is not None else {}
            if gk_ is not None and b["audit"] != deny_.get("audit"):
                err("S39", w + "/audit", "門 %s の枝の監査 %s が、枠が書く監査 %s (共通の表の門の種類 %s) と違う" % (b.get("gate"), b["audit"], deny_.get("audit"), gk_["kind"]))
        if b["audit"] is not None:
            a = b["audit"]
            if (c_audits.get(a[2:]) if a.startswith("c.") else doc["audits"].get(a)) is None:
                err("S06", w + "/audit", "監査の種類 %s が無い" % a)
            elif by != "gate" and a not in emitted and not exprs_unknown:
                err("S20", w + "/audit", "枝が残す監査 %s を書く式を、この枝は呼ばない" % a)
        elif by == "ok" and kind in ("write", "stream") and b.get("effect") != "none" and any((r in b["must"] or r in b["may"]) and t["audit_need"] for r, t in writers):
            err("S20", w + "/audit", "監査の要る書く式を必ず呼ぶ成功の枝なのに、残す監査が null")
    if ok_count == 0:
        err("S20", "/branches", "成功の枝 (by: ok) が無い")
    has_unbuilt = any(b["by"] == "unbuilt" for b in doc["branches"])
    ok_statuses = sorted({b.get("status") for b in doc["branches"] if b["by"] == "ok" and "status" in b})
    if kind in ("read", "write") and len(ok_statuses) > 1:
        err("S31", "/branches", "読む型・書く型の、成功の枝の状態 code が 1 つでない %s" % ok_statuses)
    if kind == "write" and not ok_with_write and not exprs_unknown and not has_unbuilt:
        err("S20", "/branches", "書く型なのに、書く式を呼ぶ成功の枝が無い (書かない成功の枝だけでは足りない)")
    if kind == "read" and any(e["rw"] == "w" for e in exprs):
        err("S14", "/exprs", "読む型の操作に、書く式 (w) が在る (拒否や閲覧の記録は a)")
    for i, g in enumerate(gates):
        if gk.get(g["kind"], {}).get("denies") and g["key"] not in gate_branches:
            err("S20", "/gates/%d" % i, "門 %s が断る枝が、branches に無い" % g["key"])
    for e in exprs:
        if e["key"] not in used_exprs:
            err("S20", "/exprs", "式 %s を、どの枝も呼ばない" % e["key"])
    for t in doc["texts"]:
        if t not in used_texts:
            err("S29", "/texts/%s" % t, "どの枝も使わない文言")
    for o in doc["outputs"]:
        if o not in used_outs:
            err("S29", "/outputs/%s" % o, "どの枝も使わない応答の形")

    # S21 応答の形
    for k, o in doc["outputs"].items():
        if (o["media"] == "sse") != ("events" in o):
            err("S21", "/outputs/%s" % k, "events は media が sse の時に必ず書く・ほかには書かない")
        if o["media"] in ("sse", "bytes") and kind != "stream":
            err("S21", "/outputs/%s" % k, "少しずつ返す形 (sse・bytes) は、流す型だけ")
    if kind == "stream" and not any(doc["outputs"].get(b.get("out") or "", {}).get("media") in ("sse", "bytes")
                                    for b in doc["branches"] if b["by"] == "ok"):
        err("S21", "/outputs", "流す型なのに、少しずつ返す成功の枝が無い")

    # S22 外へ出る宛先 (network の層への依頼)
    max_tx = max([e["tx"] for e in exprs] + [0])
    for i, g in enumerate(doc["egress"]):
        w = "/egress/%d" % i
        if g["via"] == "outbox":
            t = find_expr(g["expr"]) if g["expr"] else None
            if t is None or g["expr"].startswith("c."):
                err("S22", w + "/expr", "出箱に積む式が無い")
            elif t["rw"] != "w" or outbox_table not in t["writes"]:
                err("S22", w + "/expr", "式 %s は、出箱の表 %s を書く式でない" % (g["expr"], outbox_table))
            if g["recv"] != "none" or g["after_tx"] is not None:
                err("S22", w + "/recv", "出箱に積む依頼は recv: none・after_tx: null (答えを待たない)")
        else:
            if g["expr"] is not None or g["recv"] == "none":
                err("S22", w, "network の層へ直に出す依頼は expr: null・recv は whole か stream")
            if g["after_tx"] is None or g["after_tx"] > max_tx:
                err("S22", w + "/after_tx", "network の層へ直に出す依頼は、どの transaction の後に出るか (after_tx) を書く。transaction の途中からは出ない")
            if kind == "write" and w not in doc["unknown"] and "/egress" not in doc["unknown"]:
                err("S22", w + "/via", "書く型の操作は、transaction の途中で外へ直に出ない (出箱に積む)。応答に外の答えが要る操作は、形が未確定なので、unknown に %s を書いた下書きの間だけ置ける" % w)
            if g["recv"] == "stream" and kind not in ("stream", "job"):
                err("S22", w + "/recv", "少しずつ受けるのは、流す型と仕事だけ")
        if g["send"] == "none" and g["max_req_bytes"] != 0:
            err("S22", w + "/send", "送る中身が無い (send: none) のに max_req_bytes が 0 でない")
    # S23 積む仕事
    for i, q in enumerate(doc["enqueues"]):
        t = find_expr(q["expr"])
        if t is None or q["expr"].startswith("c."):
            err("S23", "/enqueues/%d/expr" % i, "仕事を積む式が無い")
        elif t["rw"] != "w" or jobs_table not in t["writes"]:
            err("S23", "/enqueues/%d/expr" % i, "式 %s は、仕事の表 %s を書く式でない" % (q["expr"], jobs_table))
        if q["job"] == doc["id"] and not (trig["type"] == "queue" and trig["resumable"]):
            err("S23", "/enqueues/%d/job" % i, "自分を積めるのは、続きを持つ仕事 (resumable) だけ")
    if trig["type"] == "clock" and trig["fanout"] is not None:
        if trig["fanout"] not in [q["job"] for q in doc["enqueues"]]:
            err("S23", "/trigger/fanout", "配る先の仕事 %s を enqueues に書く" % trig["fanout"])
        if idg is not None and idg.get("scope") != "fleet":
            err("S23", "/gates/0", "全 tenant に配る仕事の券は fleet")
    for e in exprs:
        if jobs_table in e["writes"] and e["key"] not in [q["expr"] for q in doc["enqueues"]]:
            err("S23", "/exprs", "式 %s は仕事の表を書くが、enqueues に無い" % e["key"])
        if outbox_table in e["writes"] and e["key"] not in [g["expr"] for g in doc["egress"]]:
            err("S22", "/exprs", "式 %s は出箱の表を書くが、egress に無い" % e["key"])

    # S24 冪等
    idem = doc["idempotency"]
    bkeys = {b["key"] for b in doc["branches"]}
    if (kind == "read") != (idem["mode"] == "na"):
        err("S24", "/idempotency/mode", "na は読む型だけ・読む型は na だけ")
    if kind == "job" and idem["mode"] not in ("natural", "key"):
        err("S24", "/idempotency/mode", "仕事は、2 回動いても 1 回分 (natural か key)")
    for k in ("repeat_branch", "conflict_branch"):
        if k in idem and idem[k] not in bkeys:
            err("S24", "/idempotency/%s" % k, "枝 %s が無い" % idem[k])
    if idem["mode"] == "key" and (kind != "job") != ("conflict_branch" in idem):
        err("S24", "/idempotency/conflict_branch", "conflict_branch は、http の操作に必ず書く・仕事には書かない")
    if "key" in idem and idem["key"] not in fset and idem["key"] != "job.id":
        err("S24", "/idempotency/key", "入力の欄 %s が無い" % idem["key"])

    # S25 上限
    lim = doc["limits"]
    if lim["req_bytes"] < body["max_bytes"]:
        err("S25", "/limits/req_bytes", "要求の上限が、本文の上限より小さい")
    if (kind == "stream") != ("stream_ms" in lim):
        err("S25", "/limits/stream_ms", "stream_ms は流す型に必ず書く・ほかには書かない")
    if lim["db_calls"] < max_calls_path:
        err("S25", "/limits/db_calls", "DB の呼び出しの上限 %d が、枝の式の数 %d より小さい" % (lim["db_calls"], max_calls_path))

    # S26 未確認の印
    for p in doc["unknown"]:
        if not pointer_exists(doc, p):
            err("S26", "/unknown", "未確認の印 %s が指す場所が無い" % p)
    # S27 受け入れの記録
    if doc["accept"]:
        h = body_sha256(doc)
        for i, a in enumerate(doc["accept"]):
            if a["rev"] > doc["rev"]:
                err("S27", "/accept/%d" % i, "受け入れの版が、契約の版より新しい")
            if a["rev"] == doc["rev"] and a["body_sha256"] != h:
                err("S27", "/accept/%d" % i, "今の版の受け入れの記録の指紋が、契約の中身と違う (契約を変えたら rev を上げる)")
            if a["built"] > a["known"]:
                err("S27", "/accept/%d" % i, "作った枝が、分かっている枝より多い")

    if exprs_unknown and exprs:
        err("S26", "/unknown", "式が 1 つでも入ったら、/exprs の印を外し、式ごとの印 (/exprs/番号/sql 等) にする")
    if final:
        if doc["unknown"]:
            err("F01", "/unknown", "未確認が %d 個残っている" % len(doc["unknown"]))
        if doc["expr_base"] is None and exprs:
            err("F02", "/expr_base", "式の番号の帯が割り当てられていない")
        if doc["block"] == "unassigned":
            err("F03", "/block", "塊が決まっていない")
        if any(b["by"] == "unbuilt" for b in doc["branches"]):
            err("F05", "/branches", "未訳の枝 (by: unbuilt) が残っている")
        for i, g in enumerate(gates):
            if g["change"] == "unknown":
                err("F04", "/gates/%d/change" % i, "門を寄せた時に挙動が変わるかが、未確認")
    return E


def check_file(path, schema, common, final=False):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, [("J00", "", "読めない: %s" % exc)]
    je = validate(doc, schema, schema)
    if je:
        return doc, [("J", p or "/", m) for p, m in je]
    return doc, semantic(doc, common, final)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    final = "--final" in argv
    show_hash = "--hash" in argv
    common_path = HERE / "common.json"
    if "--common" in argv:
        common_path = Path(argv[argv.index("--common") + 1])
        args.remove(str(argv[argv.index("--common") + 1]))
    schema = json.loads((HERE / "schema.json").read_text(encoding="utf-8"))
    common = json.loads(common_path.read_text(encoding="utf-8"))
    if not args:
        print(__doc__)
        return 2
    bad = 0
    for p in args:
        doc, errs = check_file(p, schema, common, final)
        name = Path(p).name
        if errs:
            bad += 1
            print("NG  %s  (%d 件)" % (name, len(errs)))
            for code, where, msg in errs:
                print("    %-4s %s  %s" % (code, where, msg))
        else:
            n_unknown = len(doc["unknown"])
            built = sum(1 for b in doc["branches"] if b["built"])
            state = "下書き (未確認 %d)" % n_unknown if n_unknown else "未確認 0"
            print("OK  %s  %s・型 %s・式 %d・枝 %d (作った %d)・%s%s" % (
                name, doc["id"], doc["kind"], len(doc["exprs"]), len(doc["branches"]), built, state,
                "  sha256=" + body_sha256(doc) if show_hash else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
