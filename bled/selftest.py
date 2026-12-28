# -*- coding: utf-8 -*-
"""selftest.py -- DB・network・GPU 無しで通る自己試験。1 行 1 項目: PASS / FAIL / NOTRUN (まだ入っていない)。"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from bled.i18n import t

RES = []
OS_NOTRUN = []          # items that cannot run on this OS: reported as NOTRUN with the reason, and do not make the exit code non-zero
CRLF = chr(13) + chr(10)


def _lib():
    """今の package の source から作った共有の部品 (1 回だけ組む)。"""
    from bled.emit import emit as E
    return E.real_lib()[0]


def rec(name, ok, note=""):
    RES.append((name, ok))
    print("%-6s %s%s" % ("PASS" if ok is True else ("NOTRUN" if ok is None else "FAIL"), name, (" -- " + note) if note else ""), flush=True)


def t_ed25519():
    from bled.seal import ed25519_ref as E
    sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pk = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    ok = E.publickey(sk) == pk and E.sign(sk, b"") == sig and E.verify(pk, b"", sig) and not E.verify(pk, b"x", sig)
    bad = bytearray(sig)
    bad[5] ^= 1
    ok = ok and not E.verify(pk, b"", bytes(bad))
    note = t("RFC 8032 test vector 1", "RFC 8032 の試験の値 1")
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519 as X
        s2 = X.Ed25519PrivateKey.from_private_bytes(sk).sign(b"abc")
        ok = ok and s2 == E.sign(sk, b"abc") and E.verify(pk, b"abc", s2)
        note += t(", matches cryptography", "・cryptography と一致")
    except ImportError:
        note += t(", cryptography not installed (reference implementation only)", "・cryptography は無い (参照の実装だけ)")
    rec(t("(d) Ed25519 verification", "(d) Ed25519 の検証"), ok, note)


def _figs(td):
    """the sample's 4 whole figures written into a directory under td (a store without figures is not sealed)."""
    import json
    from bled import sample
    d = Path(td) / "figs"
    d.mkdir(exist_ok=True)
    for k, v in sample.whole_figures().items():
        (d / ("%s.json" % k)).write_text(json.dumps(v), encoding="utf-8")
    from bled.figures import pair                          # 世界の契約 (文章の側の、世界に 1 つの値) も置く: 図から、逆向きの読みで作る (図を置く所は、対の比べを通る)
    (d / "world.json").write_bytes(pair.world_bytes(pair.world_from_figures(sample.whole_figures())))
    return d


def _items():
    from bled import sample
    from bled.emit import emit as E
    out = []
    for c, f in zip(sample.contracts(), sample.figures()):
        no = E.default_exprno(c)
        raw, names = E.emit(c, f, no)
        out.append(dict(op=c["id"], contract=c, figure=f, raw=raw, names=names, exprno=no))
    return out


def t_contract_flow(items, ctx):
    from bled.contract import check_contract as CC
    from bled.flow import check_figure as CF
    bad = []
    for it in items:
        sch = ctx.schema_rev2
        je = CC.validate(it["contract"], sch, sch)
        e1 = [("J", p, m) for p, m in je] if je else CC.semantic(it["contract"], ctx.common, False)
        e2, _i, _a = CF.check_pair(it["contract"], it["figure"], ctx.common, ctx.figure_schema)
        if e1 or e2:
            bad.append((it["op"], (e1 or e2)[:1]))
    rec(t("(a) sample contracts and flows pass the checks", "(a) 見本の契約と流れが検査を通る"), not bad, t("%d operation(s)", "操作 %d 個") % len(items) if not bad else str(bad))


def t_conform(items, ctx):
    from bled.conform import conform as CONF
    bad = []
    for it in items:
        r = CONF.check(it["contract"], it["figure"], it["raw"], it["names"], it["exprno"], ctx.common)
        if r["verdict"] != "ok":
            bad.append((it["op"], r["verdict"], (r["errors"] or r["need"])[:1]))
    rec(t("(b) sample mouths pass conform", "(b) 見本の口が conform を通る"), not bad, t("%d operation(s) matched path by path", "操作 %d 個を道ごとに突き合わせ") % len(items) if not bad else str(bad))


def _find_call(steps, kinds=("rows", "write", "outbox", "enqueue")):
    """図の中の、契約の式を呼ぶ式 (rows / write) の 1 つ。戻り = その list。"""
    stack = [steps]
    while stack:
        x = stack.pop()
        if isinstance(x, list):
            if len(x) >= 2 and x[0] in kinds and isinstance(x[1], str):
                return x
            stack.extend(x)
        elif isinstance(x, dict):
            stack.extend(x.values())
    return None


def _remove_audit(steps):
    """流れの中 (入れ子も) の、監査を呼ぶ `do` の段を 1 つ抜く。"""
    for x in list(steps):
        if x.get("op") == "do" and "audit" in str(x.get("v")):
            steps.remove(x)
            return True
        for k in ("then", "else", "do"):
            if isinstance(x.get(k), list) and _remove_audit(x[k]):
                return True
    return False


def _mutants(it):
    """誤りを 1 つ入れた物。戻り = [(名前, どの段が落とすか (集合), 変えた contract, 変えた figure, 変えた raw)]。"""
    import copy
    from bled.blex import blex as B
    from bled.emit import emit as E
    c, f, raw = it["contract"], it["figure"], it["raw"]
    steps = f["main"]["steps"]
    out = []

    def fig(fn):
        f1 = copy.deepcopy(f)
        fn(f1["main"]["steps"])
        return f1

    def drop(op):
        return lambda st: st.remove(next(x for x in st if x["op"] == op))
    c1 = copy.deepcopy(c)
    c1["gates"][0]["kind"] = "no_such_gate"
    out.append(("契約: 門の種類が表に無い", {"contract"}, c1, f, raw))
    c2 = copy.deepcopy(c)
    del c2["trigger"]["path"]
    out.append(("契約: 経路が無い", {"contract"}, c2, f, raw))
    out.append(("流れ: 終わりの枝が契約に無い", {"flow"}, c, fig(lambda st: st[-1].update(branch="no_such_branch")), raw))
    out.append(("流れ: 呼ぶ式が契約に無い", {"flow"}, c, fig(lambda st: _find_call(st).__setitem__(1, "no_such_expr")), raw))
    ops = [x["op"] for x in steps]
    if "audit" in str(steps):
        out.append(("流れ: 監査の呼び出しを抜く", {"flow", "inherit", "conform"}, c, fig(_remove_audit), raw))
    if "gate" in ops:
        out.append(("流れ: 門の段を抜く", {"flow", "gates", "conform"}, c, fig(drop("gate")), raw))
    if "check" in ops:
        out.append(("流れ: 入力の検査の段 (check) を抜く", {"flow", "conform"}, c, fig(drop("check")), raw))
    if "in" in ops:
        out.append(("流れ: 入力の欄を読む段を抜く", {"flow", "conform"}, c, fig(drop("in")), raw))
    if "body" in ops:
        out.append(("flow: drop the body step", {"flow", "conform"}, c, fig(drop("body")), raw))
        c5 = copy.deepcopy(c)
        next(x for x in c5["input"]["fields"] if x["in"] == "body")["nullable"] = True
        out.append(("contract: a body field becomes nullable", {"conform", "flow", "inherit"}, c5, f, raw))
        c6 = copy.deepcopy(c)
        c6["idempotency"] = {"mode": "na"}
        out.append(("contract: idempotency key dropped from a write", {"contract"}, c6, f, raw))
    for b in c["branches"]:
        if b.get("effect") == "none":
            wr = next(e["key"] for e in c["exprs"] if e["rw"] == "w")
            c7 = copy.deepcopy(c)
            nb = next(x for x in c7["branches"] if x["key"] == b["key"])
            nb["must"] = nb["must"] + [wr]
            out.append(("contract: a branch declared effect none calls a write", {"contract"}, c7, f, raw))
            c8 = copy.deepcopy(c)
            del next(x for x in c8["branches"] if x["key"] == b["key"])["effect"]
            out.append(("contract: a branch that calls no write does not declare effect none", {"contract"}, c8, f, raw))
            f9 = fig(lambda st: None)
            iff = next(x for x in f9["main"]["steps"] if x["op"] == "if")
            iff["then"] = [{"op": "do", "v": ["write", wr, [["c", "x"], ["c", "y"]]]}] + iff["then"]
            out.append(("flow: the no-write ending writes", {"flow", "inherit", "conform", "audit_flow"}, c, f9, raw))
    for b in c["branches"]:
        if b.get("code") == "E_NOT_FOUND":
            c3 = copy.deepcopy(c)
            next(x for x in c3["branches"] if x["key"] == b["key"])["code"] = "E_GONE"
            out.append(("契約: 拒否の error code を変える", {"conform", "contract", "audit_flow"}, c3, f, raw))
    for fl in c["input"]["fields"]:
        if fl.get("max_len"):
            c4 = copy.deepcopy(c)
            c4["input"]["fields"][0]["max_len"] = fl["max_len"] + 1
            out.append(("契約: 入力の欄の上限を変える", {"conform", "flow", "inherit"}, c4, f, raw))
    bx = B.Blex(raw)
    d = bytes(bx.data)

    def flip(needle, at, name):
        i = d.find(needle)
        if i >= 0:
            d2 = bytearray(d)
            d2[i + at] ^= 0x01
            out.append((name, {"conform"}, c, f, B.rebuild(bx, data=bytes(d2))))
    path = c["trigger"]["path"].split("{", 1)[0]
    flip(path.encode(), len(path) - 1, "口: 経路の文字列を 1 字変える")
    flip(b"tenant_id", 8, "口: 読む属性の名前を 1 字変える")
    flip(b"E_PERMISSION_DENIED", 3, "口: 拒否の error code を 1 字変える")
    flip(b"body.title", 5, "口: 本文の欄の名前を 1 字変える")
    flip(b"idempotency-key", 3, "口: header の欄の名前を 1 字変える")
    rows = [(no + 1, n) if no < 0xEFFF else (no, n) for no, n in bx.rows]
    out.append(("口: 式の表の番号をずらす", {"conform", "allow"}, c, f, B.rebuild(bx, rows=rows)))
    t = bytearray(raw)
    t[-5] ^= 0x01
    out.append(("口: 中身を 1 bit 変える (頭の指紋はそのまま)", {"conform"}, c, f, bytes(t)))
    idx = B.to_indexed(bx.ins)
    for nm in ("verr_flush", "cell_true"):
        k = next((i for i, (n, a) in enumerate(idx) if n == "LCALL" and a == ({n_: i_ for i_, (n_, _a, _b) in enumerate(E.real_lib()[1])}[nm],)), None)
        if k is not None:
            idx2 = list(idx)
            idx2[k] = ("PUSH", (0,))
            out.append(("口: 部品 %s の呼び出しを抜く" % nm, {"conform"}, c, f, B.rebuild(bx, code=B.relocate(idx2))))
    p0 = next(i for i, (n, a) in enumerate(idx) if n == "PROC")      # 入口 (main) の外 = 操作の本体の中の門の分かれ
    k = next((i for i, (n, a) in enumerate(idx) if i > p0 and n == "JNZ"), None)
    if k is not None:
        idx2 = list(idx)
        idx2[k] = ("JMP", idx[k][1])
        out.append(("口: 門の分かれを、いつも通す向きにする", {"conform"}, c, f, B.rebuild(bx, code=B.relocate(idx2))))
    return out


def t_mutants(items, ctx):
    from bled.chain import chain as C
    n = caught = 0
    miss = []
    for it in items:
        for name, kind, c, f, raw in _mutants(it):
            n += 1
            m = dict(it, contract=c, figure=f, raw=raw)
            r = C.admit(m, ctx)
            stages = {s: st for s, st, _m in r["stages"]}
            if not r["ok"] and any(stages.get(k) not in (None, "ok") for k in kind):
                caught += 1
            else:
                miss.append(name)
    extra = (" missed: %s" % miss) if miss else ""
    rec(t("(c) checks reject mutated mouths, contracts and flows", "(c) 誤りを入れた口・契約を検査が落とす"), n >= 12 and not miss,
        t("%d of %d rejected by the intended stage", "%d 個中 %d 個を、狙った段が落とした") % ((caught, n) if t("a", "b") == "a" else (n, caught)) + extra)


def t_whole(items, ctx):
    import copy
    import json
    from bled import sample
    from bled.chain import chain as C
    from bled.figures import whole
    contracts = [it["contract"] for it in items]
    figs = sample.whole_figures()
    st, lines = whole.check_figs(figs, contracts)
    ok_pos = st == "ok" and all(x.startswith("OK") for x in lines)

    def ex(fg, name, eid):
        return next(e for e in fg[name]["elements"] if e["id"] == eid)
    out = []                                   # (名前, 変えた契約, 変えた図, 期待する条件 (None = 形の誤り))

    def mut(name, cond, fn=None, cfn=None):
        f2, c2 = copy.deepcopy(figs), copy.deepcopy(contracts)
        if fn:
            fn(f2)
        if cfn:
            cfn(c2)
        out.append((name, c2, f2, cond))
    mut("writes a table whose owner has no write link", "R2_write_owner", lambda f: ex(f, "relation", "notes->platform")["fields"]["write_allowed"].update(v=False))
    mut("block is not in the org figure", "R1_exists", None, lambda c: c[0].update(block="ghost"))
    mut("block is not a leaf", "R1_leaf", None, lambda c: c[0].update(block="app"))
    mut("op belongs to another block in the figure", "R1_consistent", lambda f: ex(f, "org", "GET /notes")["fields"]["block"].update(v="platform"))
    mut("table is not in the relation figure", "R2_unknown_table", lambda f: f["relation"]["elements"].remove(ex(f, "relation", "audit_log")) or f["correlation"].update())
    mut("egress to a party that is not in the correlation figure", "R3_dest_listed", None, lambda c: c[0]["egress"].append({"dest": "ghost"}))
    mut("enqueue of a job that is not in the dependency figure", "R4_job_listed", None, lambda c: c[0]["enqueues"].append({"job": "ghost"}))

    def loop(c):
        c.append({"id": "job_a", "block": "notes", "trigger": {}, "exprs": [], "egress": [], "enqueues": [{"job": "job_b"}]})
        c.append({"id": "job_b", "block": "notes", "trigger": {}, "exprs": [], "egress": [], "enqueues": [{"job": "job_a"}]})
        c[0]["enqueues"].append({"job": "job_a"})

    def loop_fig(f):
        f["dependency"]["elements"] += [
            {"type": "task", "id": "job_a", "keys": {"name": "job_a"}, "fields": {"calls": sample._f(["job_b"])}},
            {"type": "task", "id": "job_b", "keys": {"name": "job_b"}, "fields": {"calls": sample._f(["job_a"])}}]
    mut("jobs call each other in a loop", "R4_acyclic", loop_fig, loop)
    caught, miss = 0, []
    for name, c2, f2, cond in out:
        st2, ln2 = whole.check_figs(f2, c2)
        if st2 == "ng" and any((" %s " % cond) in x for x in ln2):
            caught += 1
        else:
            miss.append(name)
    # 図の形の誤り: 読めない (判定できない)
    f3 = copy.deepcopy(figs)
    del ex(f3, "org", "GET /notes")["fields"]["block"]
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        for k, v in f3.items():
            (Path(td) / ("%s.json" % k)).write_text(json.dumps(v), encoding="utf-8")
        st3, _l = whole.check_dir(td, contracts)
        st4, _l = whole.check_dir(Path(td) / "nowhere", contracts)
    shape_ok = st3 == "unreadable" and st4 == "unreadable"
    # 検査の束: 図が無い時は、結果に書く (黙って通さない)
    with tempfile.TemporaryDirectory() as td:
        r = C.build_store(items, Path(td), ctx, _lib())
        absent = r["whole"]["status"] == "absent" and "no figures" in r["whole"]["note"] or r["whole"]["status"] == "absent"
    ok = ok_pos and caught == len(out) and shape_ok and absent and len(out) >= 6
    rec(t("(f) whole figures: contracts fit the 4 rules; broken figures and contracts are rejected; the chain reports a missing figure",
          "(f) 全体の図: 契約が決まり 4 つに合う・壊した図と契約を落とす・図が無い時は束が結果に書く"), ok,
        t("%d of %d broken cases rejected with the intended rule; shape errors give 'unreadable'; chain without figures = absent",
          "%d 個中 %d 個を狙った決まりが落とした・形の誤りは判定できない・図が無い時は absent") % ((caught, len(out)) if t("a", "b") == "a" else (len(out), caught))
        + ((" missed: %s" % miss) if miss else ""))
    # 見本 (examples/notes) の、file に成っている全体の図で、束を作る。見本の場所は bled.paths が返す (package を入れた後は、package の data の中)。見本が無い時は、理由つきの NOTRUN
    from bled import paths
    name2 = t("(f2) the sample's whole figures on disk (examples/notes/figures) pass with the chain", "(f2) 見本 (examples/notes) の、file の全体の図で、束が作れる")
    try:
        figs_dir = paths.examples_dir("notes") / "figures"
    except paths.ExamplesNotFound as exc:
        rec(name2, None, str(exc))
        return
    if not figs_dir.is_dir():
        rec(name2, None, t("the sample has no figures directory: %s", "見本に、図の dir が無い: %s") % figs_dir)
        return
    with tempfile.TemporaryDirectory() as td:
        r2 = C.build_store(items, Path(td), ctx, _lib(), whole_cmd=figs_dir)
    rec(name2, r2["ok"] and r2["whole"]["status"] == "ok", "%s: whole figures %s" % (figs_dir, r2["whole"]["status"]))


def t_loop(items, ctx):
    """出し手の for と本文の長さの範囲: 6 つ目の操作 (まとめて消す) の口が conform を通り、繰り返しと範囲の検査を 1 つ壊すと落ちる。"""
    import copy
    from bled import sample
    from bled.conform import conform as CONF
    from bled.emit import emit as E
    c, f = copy.deepcopy(sample.contracts()[-1]), sample.figures()[-1]
    c["input"]["fields"][0]["max_len"] = 50              # 長さの範囲の宣言を足した版 (契約の検査ではなく、conform だけを見る)
    no = E.default_exprno(c)
    raw, names = E.emit(c, f, no, ctx.common)
    r = CONF.check(c, f, raw, names, no, ctx.common)
    ok = r["verdict"] == "ok" and r["paths_bin"] >= 5
    f2 = copy.deepcopy(f)
    iff = next(x for x in f2["main"]["steps"] if x["op"] == "if")
    del next(x for x in iff["else"] if x["op"] == "for")["do"][0]
    r2 = CONF.check(c, f2, raw, names, no, ctx.common)
    c3 = copy.deepcopy(c)
    c3["input"]["fields"][0]["max_len"] = 51
    r3 = CONF.check(c3, f, raw, names, no, ctx.common)
    ok = ok and r2["verdict"] == "ng" and r3["verdict"] == "ng"
    rec(t("(g) emitter: for loop and body length range conform; breaking the loop body or the range is rejected",
          "(g) 出し手: for と本文の長さの範囲が conform を通り、繰り返しの中身か範囲を壊すと落ちる"), ok,
        t("%d paths matched", "道 %d 本が合う") % r["paths_bin"])


def _runtime_ports(allowed):
    """Check loopback binds without connecting to a listener belonging to another process."""
    from bled.runtime.proc import bind_loopback
    from contextlib import ExitStack
    override = os.environ.get("BLED_SELFTEST_PORT_BASE")
    try:
        base = int(override) if override else allowed[0]
    except ValueError:
        raise ValueError("BLED_SELFTEST_PORT_BASE must be a port number") from None
    if not 1024 <= base <= 65531 or (not override and len(allowed) < 4):
        raise ValueError("choose a range of at least four ports starting between 1024 and 65531")
    with ExitStack() as scope:
        for port in (base, base + 1, base + 3):
            try:
                scope.enter_context(bind_loopback(port))
            except OSError:
                raise ValueError(t("port %d is unavailable. Set BLED_SELFTEST_PORT_BASE to a free range.",
                                   "ポート %d を使えない。空き範囲の先頭を BLED_SELFTEST_PORT_BASE に指定する。") % port) from None
    return base


def t_runtime(items, ctx):
    """(h) Native HTTP. A sealed store starts and a changed one is refused."""
    import os
    import json
    import socket
    import time
    from bled.runtime import control
    name = t("(h) runtime: a sealed bundle starts, a missing or changed seal or bundle is refused", "(h) 実行系: 判つきの束は立ち上がり、判・束が違えば載らない")
    if not control.supported():
        import platform
        rec(name, None, t("cannot run on this OS (%s %s; the machine-code runtime is Windows x64 and Linux x86-64 only); item (i) runs the reference runtime in its place",
                          "この OS (%s %s) では流せない (機械語の実行系は Windows x64 と Linux x86-64 だけ)。代わりに (i) が参照の実行系で流れる") % (platform.system() or "?", platform.machine() or "?"))
        OS_NOTRUN.append(name)
        return
    import copy
    from bled.chain import chain as C
    from bled.seal import seal as S
    from bled.runtime import proc
    old_root, old_ports = proc.ROOT, proc.ALLOWED_PORTS
    try:
        base = _runtime_ports(old_ports)
    except ValueError as exc:
        rec(name, None, str(exc))
        return
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        proc.set_root(td / "run")
        if os.environ.get("BLED_SELFTEST_PORT_BASE"):
            proc.ALLOWED_PORTS = range(base, base + 5)
        notes = []
        ok = True
        try:
            store = td / "store"
            store.mkdir()
            from bled.lib import build as LB
            lib_bin, _lib_names = LB.build()
            r = C.build_store(items, store, ctx, lib_bin, whole_cmd=_figs(td))
            S.gen_keypair(td / "k", td / "k", temporary=True)
            S.gen_keypair(td / "k2", td / "k2", temporary=True)
            pub = (td / "k" / "seal.pub").read_bytes()
            res = S.sign_store(store, 1, 1, td / "k" / "seal.priv", ctx=ctx)
            ok = ok and r["ok"] and res["ok"]
            trust = control.make_trust(td / "trust", pub, 1)
            # (a) 正しい束と判: 立ち上がり、口の無い経路は 404・DB の要る口は DB に届かず 500
            from bled import runref
            from bled.devdb import DevDB
            exe, code, why = control.build(store, "a", trust, dbport=base + 3, headers=dict(ticket="x-ticket", idem="idempotency-key"))   # header の名前は、build の時の設定
            ok = ok and exe is not None and code == 0
            codes_a = None
            fake = None
            if exe is not None:
                fake = DevDB(base + 3)                     # 偽の DB (この process の中・127.0.0.1・port は既定で 8723)
                try:
                    control.start("a", exe, base, workers=1)

                    def http(m_, path, body=None, hdr=None):
                        c = socket.create_connection(("127.0.0.1", base), timeout=5)
                        c.settimeout(5)
                        h = {"Host": "x", "Connection": "close", "X-Ticket": "ticket"}
                        h.update(hdr or {})
                        b_ = b""
                        if body is not None:
                            b_ = json.dumps(body, separators=(",", ":")).encode()
                            h["Content-Type"] = "application/json"
                        h["Content-Length"] = str(len(b_))
                        c.sendall(("%s %s HTTP/1.1%s%s%s%s" % (m_, path, CRLF, CRLF.join("%s: %s" % kv for kv in h.items()), CRLF, CRLF)).encode() + b_)
                        d = b""
                        try:
                            while True:
                                x = c.recv(4096)
                                if not x:
                                    break
                                d += x
                        except OSError:
                            pass
                        c.close()
                        head, _s, payload = d.partition((CRLF + CRLF).encode())
                        return int(head[9:12] or 0), payload.decode("utf-8", "replace")
                    _n, _bad, ref = runref.run_cases(items, lib_bin)
                    diff_body, diff_status, want_bad = [], [], []
                    for (nm_, k_, req_, db_, want_, needle_), (_nm, rs, rb) in zip(runref.SAMPLE_CASES, ref):
                        fake.set_db(runref.db_env(db_, items[k_ - 1]["exprno"]))
                        ms, mb = http(req_["method"], req_["path"], req_.get("body"), req_.get("headers"))
                        if ms != want_ or needle_ not in mb:
                            want_bad.append(nm_)
                        if ms != rs:
                            diff_status.append(nm_)
                        elif mb != rb:
                            diff_body.append(nm_)
                    # 同じ 18 入力: status・error code・本文が、全部同じ (経路に合わない要求も、口が契約の形の JSON の誤りを返す)
                    ok = ok and not want_bad and not diff_status and not diff_body
                    notes.append("machine code vs reference, %d inputs: status same %d, body same %d; machine answers as the contract says %d"
                                 % (len(ref), len(ref) - len(diff_status), len(ref) - len(diff_status) - len(diff_body), len(ref) - len(want_bad)))
                    if diff_status or diff_body:
                        notes.append("differ: %s" % (diff_status + diff_body))
                finally:
                    control.stop("a")
                    fake.close()
                codes_a = control.worker_exit_codes("a")
                ok = ok and codes_a == [] and not proc.port_open(base) and not proc.port_open(base + 3)
            # (b)(c)(d)(e) 組まない (終了コード)
            exp = {}
            s_b = td / "s_b"
            s_c = td / "s_c"
            s_d = td / "s_d"
            s_d2 = td / "s_d2"
            for d in (s_b, s_c, s_d, s_d2):
                d.mkdir()
                for f in store.glob("*.bin"):
                    (d / f.name).write_bytes(f.read_bytes())
                for f in store.glob("*.json"):
                    (d / f.name).write_bytes(f.read_bytes())
                (d / "lib.blex").write_bytes(lib_bin)
            (s_b / "SEAL.bin").unlink()
            b = bytearray((s_c / "BUNDLE.bin").read_bytes())
            b[-12] ^= 1
            (s_c / "BUNDLE.bin").write_bytes(bytes(b))
            sl = bytearray((s_d / "SEAL.bin").read_bytes())
            sl[30] ^= 1
            (s_d / "SEAL.bin").write_bytes(bytes(sl))
            trust_other = control.make_trust(td / "trust_other", (td / "k2" / "seal.pub").read_bytes(), 1)
            trust_floor = control.make_trust(td / "trust_floor", pub, 5)
            for label, st, tr, want in (("b", s_b, trust, 31), ("c", s_c, trust, 33), ("d", s_d, trust, 34), ("d2", store, trust_other, 34), ("e", store, trust_floor, 35)):
                _e, c2, _w = control.build(st, "x" + label, tr)
                exp[label] = c2
                ok = ok and c2 == want
            # 機械語の側の確かめ: 束を変えた物を、build の確かめを外して組み、起こすと、働き手が 33 で終わる
            exe2, c3, _w = control.build(s_c, "m", trust, no_hostcheck=True)
            codes_m = None
            if exe2 is not None:
                try:
                    control.start("m", exe2, base + 1, workers=1)
                except SystemExit:
                    pass
                time.sleep(0.6)
                codes_m = control.worker_exit_codes("m")
                control.stop("m")
                ok = ok and 33 in (codes_m or [])
            else:
                ok = False
            left = control.leftover_pids()
            ok = ok and not left and not proc.port_open(base) and not proc.port_open(base + 1)
            notes.append("build refused: %s, machine code exit: %s, leftover processes: %d" % (exp, codes_m, len(left)))
        except (Exception, SystemExit) as exc:
            ok = False
            notes.append("%s: %s" % (type(exc).__name__, exc))
        finally:
            for tag in ("a", "m"):
                try:
                    control.stop(tag)
                except Exception:  # noqa: BLE001
                    pass
            proc.set_root(old_root)
            proc.ALLOWED_PORTS = old_ports
    rec(name, ok, "; ".join(notes))


def t_lib(items, ctx):
    """共有の部品 (lib) を source から組み、口の出し手が呼ぶ名前の表と突き合わせる。既知の差 (main の部品 begin・route の署名と、header の読み) 以外が出たら落ちる。"""
    from bled.lib import build as LB
    binary, names = LB.build()
    missing, differ = LB.check_names(names)
    ok = len(binary) > 1000 and not missing and not differ
    rec(t("(i-lib) the shared library builds from source and agrees with the emitter's names (0 gaps)",
          "(i-lib) 共有の部品が source から組め、口の出し手の名前と合う (差 0)"), ok,
        t("%d bytes, %d procedures; missing %s, signature differs %s", "%d byte・手続き %d 個・欠け %s・署名の差 %s") % (len(binary), len(names), sorted(missing), sorted(d[0] for d in differ)))


def t_ref(items, ctx):
    """(i) 参照の実行系 (どの OS でも): 見本の 6 操作を、偽の DB の返りで流す。成功の道 (2xx)・入力の検査の拒否・門・分かれ・DB に届かない誤りが、契約どおりに返る。
    誤りを入れた lib (検査の誤りの status を 1 つ壊す) を載せると、入力の検査の拒否だけが変わる。"""
    from bled import runref
    from bled.lib import build as LB, rvlib_app
    lib, _names = LB.build()
    n, bad, out = runref.run_cases(items, lib)
    ok = not bad and n >= 18
    notes = [t("%d inputs, %d differ", "入力 %d 件・食い違い %d 件") % (n, len(bad))]
    saved = rvlib_app.SRC
    try:
        rvlib_app.SRC = saved.replace('app_err(422, S("E_VALIDATION")', 'app_err(400, S("E_VALIDATION")')
        broken, _nm = LB.build()
    finally:
        rvlib_app.SRC = saved
    _n2, bad2, _o2 = runref.run_cases(items, broken)
    names2 = {b[0] for b in bad2}
    want = {c[0] for c in runref.SAMPLE_CASES if c[4] == 422}
    ok = ok and names2 == want and len(want) >= 4
    notes.append(t("with a broken library: %d input-check cases change (expected %d), the rest do not", "誤りを入れた lib: 入力の検査の %d 件が変わる (想定 %d 件)・ほかは変わらない") % (len(names2), len(want)))
    rec(t("(i) reference runtime: the 6 sample operations run on fake database returns, 2xx and every refusal as the contract says; a broken library changes the input-check refusals",
          "(i) 参照の実行系: 見本の 6 操作が、偽の DB の返りで、成功の道 (2xx) も各拒否も契約どおりに返り、誤りを入れた lib では入力の検査の拒否が変わる"), ok, "; ".join(notes))


def t_since(items, ctx):
    """(j) 変えた口だけを当て直す (`chain build --since`): 前の束と同じ単位は飛ばし、変えた単位・増えた単位だけを流す。結果は、全部を流し直した時と同じ。
    変えたのに「同じ」と見て飛ばす誤り (単位の指紋から、契約・流れ・口の binary・式の番号・部品の名前のどれかを外す) を入れると、誤りを入れた口を通してしまい、この試験が見つける。"""
    import copy
    from bled.chain import chain as C
    from bled.lib import build as LB
    lib, _n = LB.build()
    noted = []
    ok = True

    def build(its, td, since=None):
        r = C.build_store(its, td, ctx, lib, since=since)
        return r, (sorted(r["admitted"]), sorted(o for o, _b in r["rejected"]))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # (1) 変えない・増やす・減らす
        a_full, base = build(items, td / "a")
        r0, k0 = build(items, td / "b", since=td / "a")
        ok = ok and r0["reused"] == len(items) and r0["rechecked"] == 0 and k0 == base
        extra = copy.deepcopy(items[0])
        extra["contract"]["id"] = "op_00000000ff"
        extra["contract"]["trigger"]["path"] = "/notes_added"      # 足す口は、別の経路 (同じ経路の 2 契約は、1 対 1 の表が両方とも落とす)
        extra["figure"]["contract"] = extra["contract"]["id"]
        extra["op"] = extra["contract"]["id"]
        r1, k1 = build(items + [extra], td / "c", since=td / "a")
        _r, k1f = build(items + [extra], td / "cf")
        ok = ok and r1["reused"] == len(items) and r1["rechecked"] == 1 and k1 == k1f
        r2, k2 = build(items[1:], td / "d", since=td / "a")
        ok = ok and r2["reused"] == len(items) - 1 and r2["rechecked"] == 0
        noted.append("unchanged: reused %d re-checked %d; one added: re-checked %d; one removed: re-checked %d" % (r0["reused"], r0["rechecked"], r1["rechecked"], r2["rechecked"]))
        # (2) 1 つを変えた口 (誤りを入れた口 + 名前の表・式の番号を壊した口): 全部流した結果と同じ事。誤りを入れた版では、違いが出る事
        variants = []
        for k, it in enumerate(items):
            for name, _kind, c, f, raw_ in _mutants(it):
                parts = {x for x, a_, b_ in (("contract", c, it["contract"]), ("figure", f, it["figure"]), ("raw", raw_, it["raw"])) if a_ != b_}
                variants.append((k, dict(it, contract=c, figure=f, raw=raw_), parts))
            ex2 = {kk: vv + 1 for kk, vv in it["exprno"].items()}
            variants.append((k, dict(it, exprno=ex2), {"exprno"}))
            nm2 = [list(x) for x in it["names"]]
            nm2[0], nm2[1] = nm2[1], nm2[0]
            variants.append((k, dict(it, names=nm2), {"names"}))
        def run(fault, tag):
            C.SINCE_FAULT.clear()
            C.SINCE_FAULT.update(fault)
            wrong = 0
            try:
                bases = {}
                for k, it in enumerate(items):                       # 前の束も、同じ (誤りを入れた) 道具が書いた物
                    bases[k] = td / ("one%s_%d" % (tag, k))
                    build([it], bases[k])
                for n, (k, v, parts) in enumerate(variants):
                    _r, ki = build([v], td / ("i" + tag), since=bases[k])
                    _r, kf = build([v], td / ("f" + tag))
                    wrong += 1 if ki != kf else 0
            finally:
                C.SINCE_FAULT.clear()
            return wrong
        n_ok = run(set(), "ok")
        ok = ok and n_ok == 0
        caught = {}
        for fault in ("contract", "figure", "raw", "exprno", "names"):
            caught[fault] = run({fault}, fault)
        ok = ok and all(v >= 1 for v in caught.values())
        noted.append("%d changed mouths: since-result differs from a full re-check in %d; with a wrong 'same' rule the test finds it: %s" % (len(variants), n_ok, caught))
    rec(t("(j) chain build --since re-checks only changed mouths and gives the same result as a full re-check; a rule that skips a changed mouth is found",
          "(j) chain build --since は、変えた口だけを当て直し、全部流し直した時と同じ結果になる。変えた口を飛ばす誤りは、この試験が見つける"), ok, "; ".join(noted))


def t_chain(items, ctx):
    import json
    from bled.chain import chain as C
    from bled.seal import seal as S
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        store = td / "store"
        store.mkdir()
        lib = _lib()                                            # 共有の部品は、今の package から作った物だけが通る (偽の部品は、束に入らない)
        r = C.build_store(items, store, ctx, lib, whole_cmd=_figs(td))
        ok1 = r["ok"] and len(r["admitted"]) == len(items) and not r["rejected"]
        S.gen_keypair(td / "k", td / "t", temporary=True)
        pub = (td / "t" / "seal.pub").read_bytes()
        res = S.sign_store(store, 1, 1, td / "k" / "seal.priv", ctx=ctx)
        ok2 = res["ok"]
        code, _w = S.verify_py((store / "SEAL.bin").read_bytes(), pub, (store / "BUNDLE.bin").read_bytes(), lib)
        b = bytearray((store / "BUNDLE.bin").read_bytes())
        b[-12] ^= 1
        c_bund, _w = S.verify_py((store / "SEAL.bin").read_bytes(), pub, bytes(b), lib)
        sl = bytearray((store / "SEAL.bin").read_bytes())
        sl[30] ^= 1
        c_seal, _w = S.verify_py(bytes(sl), pub, (store / "BUNDLE.bin").read_bytes(), lib)
        # 載せる前の口を 1 つ壊すと、押さない
        bad = Path(td / "store2")
        bad.mkdir()
        it2 = [dict(items[0], raw=items[0]["raw"][:-1] + bytes([items[0]["raw"][-1] ^ 1]))]
        r2 = C.build_store(it2, bad, ctx, lib)
        ok3 = not r2["admitted"] and r2["rejected"]
        ok = ok1 and ok2 and code == 0 and c_bund == 33 and c_seal == 34 and bool(ok3)
    rec(t("(e) check bundle, seal, verify; a changed bundle or seal fails; a broken mouth is not admitted", "(e) 検査の束を通し、判を押し、確かめる・束か判を変えると落ちる・壊れた口は載らない"), ok,
        t("admitted %d, sealed %s, verify %d, changed bundle %d, changed seal %d", "載せた %d・押した %s・確かめ %d・束を変えると %d・判を変えると %d") % (len(r["admitted"]), ok2, code, c_bund, c_seal))


def t_store_guard(items, ctx):
    """(m) the seal covers every file of the store; forged since-records do not skip a check; no figures = no seal; figures and contracts fit both ways; a key file is not overwritten."""
    import copy
    import json
    import os
    import shutil
    from bled import sample
    from bled.chain import chain as C
    from bled.figures import whole
    from bled.seal import seal as S
    old_home = os.environ.get("BLED_HOME")
    notes, ok = [], True
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        os.environ["BLED_HOME"] = str(td / "home")
        try:
            figs, store = _figs(td), td / "store"
            lib = _lib()                                            # 共有の部品は、今の package から作った物だけが通る (偽の部品は、束に入らない)
            C.build_store(items, store, ctx, lib, whole_cmd=figs)
            S.gen_keypair(td / "k", td / "k", temporary=True)
            pub = (td / "k" / "seal.pub").read_bytes()
            sealed = S.sign_store(store, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"] and S.verify_store(store, pub)[0] == 0
            found = total = 0
            for rel in sorted(S.store_files(store)) + list(S.SEAL_FILES):
                for how in ("flip", "delete"):
                    d = td / "c"
                    shutil.rmtree(d, ignore_errors=True)
                    shutil.copytree(store, d)
                    if how == "flip":
                        b = bytearray((d / rel).read_bytes())
                        b[len(b) // 2] ^= 1
                        (d / rel).write_bytes(bytes(b))
                    else:
                        (d / rel).unlink()
                    total += 1
                    found += S.verify_store(d, pub)[0] != 0
            d = td / "c"
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(store, d)
            (d / "extra.bin").write_bytes(b"x")
            total += 1
            found += S.verify_store(d, pub)[0] != 0
            bad = copy.deepcopy(items[0])
            bad["raw"] = bad["raw"][:-1] + bytes([bad["raw"][-1] ^ 1])
            forged = 0
            for tag in (None, "", "0" * 64):
                d = td / "s"
                shutil.rmtree(d, ignore_errors=True)
                shutil.copytree(store, d)
                m = json.loads((d / "STORE.json").read_text(encoding="utf-8"))
                e = next(x for x in m["mouths"] if x["id"] == bad["contract"]["id"])
                e["unit"] = C.unit_hash(bad)
                e["tag"] = tag
                (d / "STORE.json").write_text(json.dumps(m), encoding="utf-8")
                rr = C.build_store([bad] + items[1:], td / "o", ctx, lib, since=d, whole_cmd=figs)
                forged += any(o == bad["op"] for o, _b in rr["rejected"])
            nofig = []
            for how in ("none", "deleted", "emptied"):
                d = td / "n"
                shutil.rmtree(d, ignore_errors=True)
                C.build_store(items, d, ctx, lib, whole_cmd=None if how == "none" else figs)
                if how == "deleted":
                    shutil.rmtree(d / "figures")
                if how == "emptied":
                    (d / "figures" / "org.json").write_text("", encoding="utf-8")
                nofig.append(not S.sign_store(d, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
            contracts, wf = [it["contract"] for it in items], sample.whole_figures()
            f1 = copy.deepcopy(wf)
            f1["org"]["elements"].append(copy.deepcopy(next(e for e in f1["org"]["elements"] if e["type"] == "op")) | {"id": "GET /ghost", "keys": {"method": "GET", "path": "/ghost"}})
            f2 = copy.deepcopy(wf)
            f2["org"]["elements"] = [e for e in f2["org"]["elements"] if e["id"] != "GET /notes"]
            both = [whole.check_figs(f1, contracts)[0] == "ng", whole.check_figs(f2, contracts)[0] == "ng", whole.check_figs(wf, contracts[1:])[0] == "ng"]
            try:
                S.gen_keypair(td / "k", td / "k", temporary=True)
                kept = False
            except ValueError:
                kept = True
            ok = sealed and found == total and forged == 3 and all(nofig) and all(both) and kept
            notes.append("sealed %s; store tampering found %d of %d; forged since-records rejected %d of 3; no/broken figures not sealed %s; figures-contracts both ways %s; key file kept %s" % (sealed, found, total, forged, nofig, both, kept))
        finally:
            if old_home is None:
                os.environ.pop("BLED_HOME", None)
            else:
                os.environ["BLED_HOME"] = old_home
    rec(t("(m) the seal covers every file of the store; forged since-records and missing figures do not get a bundle through; figures and contracts fit both ways; a key file is not overwritten",
          "(m) 封は store の全部の file を覆う・偽の since の記録と図の欠けは束を通さない・図と契約は両方向で合う・鍵の file は上書きしない"), ok, "; ".join(notes))


def t_new(items, ctx):
    """(k) bled new: the starting project passes every check up to the seal; a typo in its flow is refused. (l) every refusal of the 88 seeded faults reads in English with a fix."""
    import json
    import re
    from bled import messages as M, newproj
    from bled.contract import check_contract as CC
    from bled.emit import emit as E
    from bled.flow import check_figure as CF
    from bled.conform import conform as CONF
    from bled.chain import chain as C
    from bled.seal import seal as S
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        files = newproj.write(td / "p")
        c = json.loads((td / "p" / (newproj.OP + ".contract.json")).read_text(encoding="utf-8"))
        f = json.loads((td / "p" / (newproj.OP + ".flow.json")).read_text(encoding="utf-8"))
        sch = ctx.schema_rev2
        e1 = CC.validate(c, sch, sch) or CC.semantic(c, ctx.common_rev2, False)
        e2, _i, _a = CF.check_pair(c, f, ctx.common, ctx.figure_schema)
        no = E.default_exprno(c)
        raw, names = E.emit(c, f, no)
        r0 = CONF.check(c, f, raw, names, no, ctx.common)
        item = dict(op=c["id"], contract=c, figure=f, raw=raw, names=names, exprno=no)
        store = td / "store"
        store.mkdir()
        r = C.build_store([item], store, ctx, _lib(), whole_cmd=td / "p" / "figures")
        S.gen_keypair(td / "k", td / "t", temporary=True)
        res = S.sign_store(store, 1, 1, td / "k" / "seal.priv", ctx=ctx)
        code, _w = S.verify_py((store / "SEAL.bin").read_bytes(), (td / "t" / "seal.pub").read_bytes(), (store / "BUNDLE.bin").read_bytes(), (store / "lib.blex").read_bytes())
        bad = json.loads(json.dumps(f).replace("list_items", "list_item"))
        e3, _i, _a = CF.check_pair(c, bad, ctx.common, ctx.figure_schema)
        refused = bool(e3)
        try:
            newproj.write(td / "p")
            again = True
        except ValueError:
            again = False
        ok = not e1 and not e2 and r0["verdict"] == "ok" and r["ok"] and len(r["admitted"]) == 1 and res["ok"] and code == 0 and refused and not again
    rec(t("(k) bled new: the starting project passes contract, flow, conform, whole figures, bundle, seal and verify; a typo in its flow is refused; a non-empty directory is refused",
          "(k) bled new: 雛形が、契約・流れ・conform・全体の図・束・判・確かめを通る・流れの誤字は断る・空でない dir は断る"), ok,
        t("%d files, 1 operation sealed", "file %d 個・操作 1 つに判") % len(files))
    cjk = re.compile(r"[　-ヿ㐀-鿿＀-￯]")
    n = left = nofix = 0
    for it in items:
        for _name, _kind, mc, mf, mraw in _mutants(it):
            for stg, st, m in C.admit(dict(it, contract=mc, figure=mf, raw=mraw), ctx)["stages"]:
                if st == C.OK:
                    continue
                for part in str(m).split("; "):
                    n += 1
                    en = M.localize_stage(part)
                    left += bool(cjk.search(en))
                    nofix += "[fix:" not in en
    rec(t("(l) refusals of the seeded faults read in English (no Japanese left) and carry a fix", "(l) 入れた誤りへの断りが、英語で (日本語が残らず) 直し方つきで出る"), n > 100 and left == 0 and nofix <= n // 20,
        t("%d messages, %d with Japanese left, %d without a fix", "文 %d 個・日本語が残る %d・直し方が無い %d") % (n, left, nofix))


def t_close(items, ctx):
    """(n) a rewritten contract / flow never passes the chain together with the original binary (200 rewrites per operation; the full count is run by the measure, not here)."""
    from bled.conform import mutate_src as MS
    n = passed = 0
    for it in items:
        muts = MS.enumerate_all(it["contract"], it["figure"])
        for mut in muts[::max(1, len(muts) // 200)][:200]:
            st = MS.run_one(it, mut, ctx)
            if st is None or MS.is_note(mut):
                continue
            n += 1
            passed += MS.passes(st)
    rec(t("(n) a rewritten contract / flow with the original binary is refused (re-emit must match byte for byte)", "(n) 書き換えた契約 / 流れと、元の binary は、鎖を通らない (出し直しの一致)"), passed == 0 and n >= 150 * len(items),
        t("%d rewrites, %d passed", "書き換え %d 件・通った %d") % (n, passed))


# 段 → [(見本の番号, どちら, 書き換えの種類, 道)]。その段だけが止める誤り (鎖のほかの段は、全部通す)。機械で探した物 (見本 6 操作の全部の葉の書き換え 8,111 件から)。
# reemit は、書き換えた契約と、元の binary。ほかは、書き換えた後の契約 / 流れから出し直した binary と一緒に入れる (出し直しの一致は通る形)。
# 見本を変えて、ここの誤りが、その段だけの物でなく成ったら、項目 (o) が赤に成る (探し直して、ここを替える)。
STAGE_ONLY = {
    "contract": [(0, "contract", "delkey", "form"), (0, "contract", "str+", "form")],
    "flow": [(0, "contract", "num+1", "rev"), (0, "contract", "str+", "branches/1/key")],
    "inherit": [(1, "flow", "delitem", "main/steps/4/v/2/3/1/0"), (3, "flow", "str+", "main/steps/6/cond/2/2")],
    "reemit": [(0, "contract", "str+", "title"), (0, "contract", "str+", "block")],
    "gates": [(2, "flow", "dupitem", "main/steps/1"), (5, "flow", "dupitem", "main/steps/1")],
    "audit_flow": [(1, "contract", "flip", "exprs/1/after/0/rows"), (5, "contract", "flip", "exprs/2/after/0/rows")],
    "facts": [(1, "contract", "num+1", "branches/1/status"), (2, "contract", "num+1", "branches/3/status")],
}
MID_PAIR = ("op_0000001477", "op_000000a4d1")       # 契約の id が違い、口の id (SHA-256 の頭 32 bit) が同じ 2 つ


def stage_only(items, ctx, sign=None):
    """鎖の段ごとに、「その段だけが止める誤り」を入れて、その段だけが止めた数を返す {段: 数}。0 の段が在れば、その段が見ていない (か、見本が変わった)。
    鎖の外の段: lib (部品の作り直しの一致)・mid (口の id の重なり)・whole (全体の図)・seal_recheck (封の時の流し直し)・shared (契約を持たない binary)。
    sign = 封を押す関数 (試験が、流し直しを外した版を渡す)。"""
    import copy
    import json
    from bled.chain import chain as C
    from bled.conform import mutate_src as MS
    from bled.emit import emit as E
    from bled.seal import seal as S
    def refusal_probe(*args, **kwargs):
        """These deliberate failures belong to the stage verdict, not the user's input."""
        import contextlib
        import io
        import sys
        diagnostic = io.StringIO()
        result = None
        try:
            with contextlib.redirect_stderr(diagnostic):
                result = C.build_store(*args, **kwargs)
            return result
        finally:
            if result is None or result["ok"]:
                sys.stderr.write(diagnostic.getvalue())

    got = {}
    for stage, lst in STAGE_ONLY.items():
        n = 0
        for k, which, kind, path in lst:
            it = items[k]
            doc = it["contract"] if which == "contract" else it["figure"]
            p, x = [], doc
            for part in path.split("/"):
                key = int(part) if isinstance(x, list) else part
                p.append(key)
                x = x[key]
            d = MS.apply(doc, (which, kind, tuple(p), None))
            c2, f2 = (d, it["figure"]) if which == "contract" else (it["contract"], d)
            raw, names = (it["raw"], it["names"]) if stage == "reemit" else E.emit(c2, f2, it["exprno"])
            st = C.admit(dict(it, contract=c2, figure=f2, raw=raw, names=names), ctx)["stages"]
            n += [a for a, b, _m in st if b != C.OK] == [stage]
        got[stage] = n
    # route: 出し手の誤り (経路の、最後の固定の部分を比べない binary を出す) を、この process の中だけで入れる。出し直しの一致は、同じ出し手で出し直すので通る。止めるのは route の段だけ
    real = E.Emitter._parse_pattern

    def no_last(pattern):
        out = real(pattern)
        return out[:-1] if len(out) >= 2 and out[-1][0] == "lit" and any(k_ == "par" for k_, _v in out) else out
    c_r = copy.deepcopy(next(it for it in items if "{" in it["contract"]["trigger"]["path"])["contract"])
    it_r = next(it for it in items if it["contract"]["id"] == c_r["id"])
    c_r["trigger"]["path"] = c_r["trigger"]["path"].rstrip("/") + "/tail"
    E.Emitter._parse_pattern = staticmethod(no_last)
    try:
        raw, names = E.emit(c_r, it_r["figure"], it_r["exprno"])
        st = C.admit(dict(it_r, contract=c_r, raw=raw, names=names), ctx)["stages"]
    finally:
        E.Emitter._parse_pattern = staticmethod(real)
    got["route"] = int([a for a, b, _m in st if b != C.OK] == ["route"] and raw != E.emit(c_r, it_r["figure"], it_r["exprno"])[0])
    # conform: 出し手の誤り (式の表の、引数の数を 1 つ多く申告する binary を出す) を、同じ様に入れる。止めるのは conform の段だけ
    # (源の書き換えで「conform だけが止める」物は、出し手を直した後は 0 件 = 出し手と読み手が食い違う所が、見本の書き換えの中に無い)
    from bled.blex import blex as BX
    real_build = E.Emitter.build

    def bad_build(self):
        bx = BX.Blex(real_build(self))
        rows = list(bx.rows)
        i = next(i for i, r in enumerate(rows) if 10000 <= r[0] < 0xEFFF)
        rows[i] = (rows[i][0], rows[i][1] + 1) + tuple(rows[i][2:])
        return BX.rebuild(bx, rows=rows)
    it_c = items[0]
    E.Emitter.build = bad_build
    try:
        raw, names = E.emit(it_c["contract"], it_c["figure"], it_c["exprno"])
        st = C.admit(dict(it_c, raw=raw, names=names), ctx)["stages"]
    finally:
        E.Emitter.build = real_build
    got["conform"] = int([a for a, b, _m in st if b != C.OK] == ["conform"] and raw != it_c["raw"])
    lib = _lib()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        figs = _figs(td)
        # lib: 1 byte 違う部品
        got["lib"] = int(not refusal_probe(items, td / "l", ctx, lib[:100] + bytes([lib[100] ^ 1]) + lib[101:], whole_cmd=figs)["ok"])
        # mid: 口の id が重なる 2 契約 (どちらも、検査は通る)
        it0 = next(it for it in items if it["contract"]["trigger"]["method"] == "POST" and "{" not in it["contract"]["trigger"]["path"])
        two = []
        for cid, path in zip(MID_PAIR, ("/aaa", "/bbb")):
            c = copy.deepcopy(it0["contract"])
            c["id"], c["trigger"]["path"] = cid, path
            f = copy.deepcopy(it0["figure"])
            f["contract"] = cid
            raw, names = E.emit(c, f, it0["exprno"])
            two.append(dict(op=cid, contract=c, figure=f, raw=raw, names=names, exprno=it0["exprno"]))
        # onemap: 1 対 1 の対応の表。口の id が重なる 2 契約・同じ経路の 2 契約・同じ id の 2 契約 (どれも、1 つずつなら検査は通る) は、両方とも入らない
        def twin(**kw):
            c = copy.deepcopy(it0["contract"])
            f = copy.deepcopy(it0["figure"])
            c["id"] = f["contract"] = kw.get("id", c["id"])
            c["trigger"]["path"] = kw.get("path", c["trigger"]["path"])
            c["title"] = kw.get("title", c.get("title"))
            if kw.get("field"):
                c["input"]["fields"].append({"in": "path", "name": kw["field"], "type": "str", "required": True, "nullable": False})
            raw, names = E.emit(c, f, it0["exprno"])
            return dict(op=kw.get("op", c["id"]), contract=c, figure=f, raw=raw, names=names, exprno=it0["exprno"])
        pairs = [two, [it0, twin(id="op_00000ffff1", op="other_id")], [it0, twin(path="/elsewhere", op="same_id")], [it0, twin(title="copy", op="copy")],
                 [it0, twin(id="op_00000ffff2", path="/{k}", field="k", op="overlap")]]      # 終わりの組 = どちらにも合う要求が在る 2 経路 (/notes と /{k})
        ok_alone = all(C.admit(x, ctx)["ok"] for p_ in pairs for x in p_)
        # whole_op: 全体の図に無い新しい操作 (1 つだけなら検査は通る) は、鎖の段で、名指しで断る
        new_op = twin(id="op_00000ffff3", path="/not_in_figures", op="not_in_figures")
        r = refusal_probe(items + [new_op], td / "wo", ctx, lib, whole_cmd=figs)
        got["whole_op"] = int(C.admit(new_op, ctx)["ok"] and "not_in_figures" not in r["admitted"] and any(op_ == "not_in_figures" and any(s_[0] == "whole" for s_ in bad_) for op_, bad_ in r["rejected"]))
        # rejected: 断った口が 1 つでも在れば、組み立ては「良くない」(束を書かない)
        broken = dict(items[0], raw=items[0]["raw"][:-1] + bytes([items[0]["raw"][-1] ^ 1]))
        r = C.build_store([broken] + items[1:], td / "rj", ctx, lib, whole_cmd=figs)
        got["rejected"] = int(len(r["rejected"]) == 1 and not r["ok"] and not (td / "rj" / "store.pack.json").exists())
        got["onemap"] = int(C.mouth_id(two[0]["raw"]) == C.mouth_id(two[1]["raw"]) and ok_alone and all(len(C.build_store(p_, td / ("m%d" % k_), ctx, lib)["admitted"]) == 0 for k_, p_ in enumerate(pairs)))
        # whole: 全体の図が壊れている (組織図が空) → 束を作らない
        bad_figs = td / "figs_bad"
        bad_figs.mkdir()
        for f_ in Path(figs).glob("*.json"):
            (bad_figs / f_.name).write_bytes(b"{}" if f_.name == "org.json" else f_.read_bytes())
        got["whole"] = int(not refusal_probe(items, td / "w", ctx, lib, whole_cmd=bad_figs)["ok"])
        # seal_recheck: 束を作った後で、store の口の binary を 1 byte 変える → 封の時の流し直しが止める
        S.gen_keypair(td / "k", td / "k", temporary=True)
        sign = sign or S.sign_store
        base = td / "s"
        C.build_store(items, base, ctx, lib, whole_cmd=figs)
        pk = json.loads((base / "store.pack.json").read_text(encoding="utf-8"))
        b_ = bytearray.fromhex(pk["mouths"][0]["raw"])
        b_[-40] ^= 1
        pk["mouths"][0]["raw"] = b_.hex()
        (base / "store.pack.json").write_text(json.dumps(pk), encoding="utf-8")
        got["seal_recheck"] = int(not sign(base, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        # shared: 束を作った後で、store\shared に、契約を持たない binary を置く → 封を押さない
        base2 = td / "s2"
        C.build_store(items, base2, ctx, lib, whole_cmd=figs)
        (base2 / "shared").mkdir()
        (base2 / "shared" / "x.blex").write_bytes(items[0]["raw"])
        got["shared"] = int(not S.sign_store(base2, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        # seal_lib: 束を作った後で、store の lib.blex を 1 byte 変える → 封の時の、部品の作り直しの一致が止める
        base3 = td / "s3"
        C.build_store(items, base3, ctx, lib, whole_cmd=figs)
        (base3 / "lib.blex").write_bytes(lib[:100] + bytes([lib[100] ^ 1]) + lib[101:])
        got["seal_lib"] = int(not S.sign_store(base3, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        # seal_snapshot: 封の道具が動いている最中に、store の file を書き換える (束を組む直前に、契約の 1 欄) → 終わりの「最初に読んだ byte と同じか」が止める
        base4 = td / "s4"
        C.build_store(items, base4, ctx, lib, whole_cmd=figs)
        real_sb = S.store_to_bundle

        def swap_sb(items_, shared_, ctx_):
            pk4 = json.loads((base4 / "store.pack.json").read_text(encoding="utf-8"))
            pk4["mouths"][0]["contract"]["title"] = "swapped while sealing"
            (base4 / "store.pack.json").write_text(json.dumps(pk4), encoding="utf-8")
            return real_sb(items_, shared_, ctx_)
        S.store_to_bundle = swap_sb
        try:
            got["seal_snapshot"] = int(not S.sign_store(base4, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        finally:
            S.store_to_bundle = real_sb
        # readback: 束の組み立てが、口の binary を 1 つ取り違える (この process の中だけで入れる誤り) → 束から読み戻した表が、通った口の集まりと違うので、判を押さない
        from bled.chain import bundle as BU
        real_mb = BU.make_bundle

        def bad_mb(blobs, rows, allow_bytes):
            names_ = sorted(blobs)
            blobs = dict(blobs)
            blobs[names_[0]] = (blobs[names_[0]][0], blobs[names_[1]][1])
            return real_mb(blobs, rows, allow_bytes)
        base4 = td / "s4"
        C.build_store(items, base4, ctx, lib, whole_cmd=figs)
        BU.make_bundle = bad_mb
        try:
            got["readback"] = int(not S.sign_store(base4, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        finally:
            BU.make_bundle = real_mb
        # store_odd: 封を押した store に、空の dir を足す → 封の確かめが断る (封は、置き場の全部を覆う)。封の前に足した時は、判を押さない
        base5 = td / "s5"
        C.build_store(items, base5, ctx, lib, whole_cmd=figs)
        ok5 = S.sign_store(base5, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"]
        pub5 = (td / "k" / "seal.pub").read_bytes()
        ok5 = ok5 and S.verify_store(base5, pub5)[0] == 0
        (base5 / "empty").mkdir()
        base6 = td / "s6"
        C.build_store(items, base6, ctx, lib, whole_cmd=figs)
        (base6 / "empty").mkdir()
        got["store_odd"] = int(ok5 and S.verify_store(base5, pub5)[0] == 36 and not S.sign_store(base6, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        # seal_onemap: 束を作った後で、store に、別の id・同じ経路の口 (1 つだけなら検査は通る) を足す → 封の時の 1 対 1 の表が止める (全体の図も、流し直しも、束の読み戻しも、これは通す)
        base7 = td / "s7"
        C.build_store(items, base7, ctx, lib, whole_cmd=figs)
        dup = twin(id="op_00000ffff4", path="/{k}", field="k", op="overlap_route")      # 元の経路 (/notes) と、どちらにも合う要求が在る経路。束の表では、元の経路が先に合うので、束の読み戻しは通る
        org7 = json.loads((base7 / "figures" / "org.json").read_text(encoding="utf-8"))  # (store の図にも足す: 全体の図の検査は通る形)
        e7 = copy.deepcopy(next(e_ for e_ in org7["elements"] if e_.get("type") == "op" and e_["keys"]["method"] == it0["contract"]["trigger"]["method"] and e_["keys"]["path"] == it0["contract"]["trigger"]["path"]))
        e7["id"], e7["keys"]["path"] = "%s /{k}" % it0["contract"]["trigger"]["method"], "/{k}"
        org7["elements"].append(e7)
        (base7 / "figures" / "org.json").write_text(json.dumps(org7, ensure_ascii=False), encoding="utf-8")
        pk = json.loads((base7 / "store.pack.json").read_text(encoding="utf-8"))
        pk["mouths"].append(dict(name="m%08x" % C.mouth_id(dup["raw"]), contract=dup["contract"], figure=dup["figure"], exprno=dup["exprno"], names=0, raw=dup["raw"].hex()))
        (base7 / "store.pack.json").write_text(json.dumps(pk), encoding="utf-8")
        got["seal_onemap"] = int(not S.sign_store(base7, 1, 1, td / "k" / "seal.priv", ctx=ctx)["ok"])
        # verify_lib・verify_floor: 判の確かめ (verify_py) が、部品の SHA-256 と、版の床を見る (封の記録の確かめとは別に)
        seal5, bund5 = (base5 / "SEAL.bin").read_bytes(), (base5 / "BUNDLE.bin").read_bytes()
        got["verify_lib"] = int(S.verify_py(seal5, pub5, bund5, lib)[0] == 0 and S.verify_py(seal5, pub5, bund5, lib[:100] + bytes([lib[100] ^ 1]) + lib[101:])[0] == 33)
        got["verify_floor"] = int(S.verify_py(seal5, pub5, bund5, lib, 1)[0] == 0 and S.verify_py(seal5, pub5, bund5, lib, 2)[0] == 35)
        # build_verify: 封の後に物を足した store (base5。束・部品・判は元のまま) からは、実行 file を組まない (組む道の、store の全部の封の確かめ。組む道具の判の確かめは、これを通す)
        from bled.runtime import control
        if control.supported():
            from bled.runtime import proc
            old_root = proc.ROOT
            proc.set_root(td / "run")
            try:
                exe_, code_, _why = control.build(base5, "o", control.make_trust(td / "trust", pub5, 1))
                got["build_verify"] = int(exe_ is None and code_ == 36)
                # host_check: 組む道具を、control を通さずに直に呼ぶ道。判の無い束・違う鍵の判・版の床より古い判を、直に渡すと、組む道具が自分で断る
                from bled.runtime import seal_asm

                def hc(seal_p, trust_p):
                    try:
                        seal_asm.host_check(seal_p, base5 / "BUNDLE.bin", lib, trust_dir=str(trust_p))
                        return 0
                    except SystemExit:
                        return 1
                S.gen_keypair(td / "k2", td / "k2", temporary=True)
                (td / "noseal.bin").write_bytes(b"")
                got["host_check"] = int(hc(base5 / "SEAL.bin", control.make_trust(td / "trust_ok", pub5, 1)) == 0 and hc(td / "noseal.bin", td / "trust_ok") == 1
                                        and hc(base5 / "SEAL.bin", control.make_trust(td / "trust_k2", (td / "k2" / "seal.pub").read_bytes(), 1)) == 1
                                        and hc(base5 / "SEAL.bin", control.make_trust(td / "trust_fl", pub5, 5)) == 1)
            finally:
                proc.set_root(old_root)
    # checker_fp: 検査の道具の指紋が、検査が呼ぶ code の dir の全部を覆う (狭めると、前の結果の使い回しが、検査の変更を見逃す)
    files_ = C.checker_files()
    got["checker_fp"] = int(all(any(p_.startswith(d_ + "/") and p_.endswith(".py") for p_ in files_) for d_ in ("conform", "flow", "contract", "chain", "figures", "emit", "seal", "lib", "blex", "runtime"))
                            and {"chain/base_facts.json", "contract/common.json", "contract/schema.json", "flow/figure.schema.json"} <= set(files_))
    # role_match (gates の段の中): 役の門が無い操作の流れが、券の役で分かれる。number_match (facts の段の中): 流れが、契約に無い数と大小を比べる。どちらも、その検査だけが止める
    it_n = items[0]
    # 役の確かめ (式を呼ぶ所): 契約の式に roles を足すと、出し手が、その式を呼ぶ段の手前に確かめを出すので、binary が変わる。元の binary のままでは、出し直しの一致が断る
    rg_ = 0
    for e_i in range(len(it_n["contract"]["exprs"])):
        c_r = copy.deepcopy(it_n["contract"])
        c_r["exprs"][e_i]["roles"] = ["admin"]
        try:
            raw_r, _nm = E.emit(c_r, it_n["figure"], it_n["exprno"])
        except E.EmitError:
            continue
        if len(raw_r) > len(it_n["raw"]):
            new_ = {a: b for a, b, _m in C.admit(dict(it_n, contract=c_r, raw=raw_r, names=_nm), ctx)["stages"]}      # 出し直した binary: 読み手 (道ごとの突き合わせ) が、同じ確かめを読む
            rg_ = int("reemit" in [a for a, b, _m in C.admit(dict(it_n, contract=c_r), ctx)["stages"] if b != C.OK] and new_.get("conform") == C.OK and new_.get("reemit") == C.OK)
            break
    got["role guard: roles in the contract are in the binary"] = rg_
    # 役の確かめの前提に成る、出し手の断り 2 つ: (1) 流れの中の、NUL で始まる名前 (隠しの欄に届く名前) (2) authz が読む式の roles。どちらも、binary を作らない
    def _emit_refuses(c_, f_, no_):
        try:
            E.emit(c_, f_, no_)
        except E.EmitError:
            return 1
        return 0
    f_nul = copy.deepcopy(it_n["figure"])
    f_nul["main"]["steps"].insert(0, {"op": "set", "to": chr(0) + "role:admin", "v": ["c", True]})
    got["emitter refuses a name that starts with NUL (with expression roles)"] = int(bool(rg_) and _emit_refuses(c_r, f_nul, it_n["exprno"]))
    it_a = next((x for x in items if any(s_.get("op") == "authz" for s_ in x["figure"]["main"]["steps"])), None)
    az_ = 0
    if it_a is not None:
        c_a = copy.deepcopy(it_a["contract"])
        key_a = next(s_["expr"] for s_ in it_a["figure"]["main"]["steps"] if s_.get("op") == "authz")
        next(e for e in c_a["exprs"] if e["key"] == key_a)["roles"] = ["admin"]
        az_ = _emit_refuses(c_a, it_a["figure"], it_a["exprno"])
    got["emitter refuses roles on the expression read by authz"] = az_
    # 全体の図の欄の表: 形の定義の欄の全部が、分けを持ち、決まりの source が読む・読まないと合う (欄を足して、表に書き忘れると、ここで赤)
    from bled.figures import pair as PAIR_, wf_form as WF_, whole as WH_
    form_ = WF_.load_form(WH_.HERE / "whole_form.json")
    src_ = (WH_.HERE / "wf_rules.py").read_text(encoding="utf-8") + (WH_.HERE / "wf_form.py").read_text(encoding="utf-8").split("def check_figures", 1)[1]
    got["figure field table: every field has a class that fits what the rules read"] = int(not WF_.field_table_errors(form_, src_))
    # 契約と図は 2 個 1: 見本の契約から出し直した図の部分が、見本の図の同じ部分と、丁度同じ。契約の入口を 1 つ変えると、食い違いが出る
    from bled import sample as SM_
    cs_, figs_ = SM_.contracts(), SM_.whole_figures()
    c_bad = copy.deepcopy(cs_)
    c_bad[0]["trigger"]["path"] += "x"
    w_ = PAIR_.world_from_figures(figs_)                   # 世界の契約 (図から、逆向きの読みで)
    w_bad = copy.deepcopy(w_)
    w_bad["blocks"][0]["owner"] = "someone else"           # 世界の契約の値を 1 つ変える (図は変えない)
    f_bad = copy.deepcopy(figs_)
    next(e for e in f_bad["correlation"]["elements"] if e["type"] == "table")["fields"]["pii"]["v"] ^= True      # 図の値を 1 つ変える (契約は変えない)
    got["pair: the figures made again from the operation contracts and the world contract are the placed figures; a change on either side shows"] = int(
        PAIR_.same(cs_, w_, figs_) and not PAIR_.diff(cs_, w_, figs_) and bool(PAIR_.diff(c_bad, w_, figs_)) and bool(PAIR_.diff(cs_, w_bad, figs_)) and bool(PAIR_.diff(cs_, w_, f_bad)))
    # 段の手前の確かめの一覧 (roleguard.guards) が、式の呼びを落としても (この process の中だけで入れる誤り)、出し手は、確かめ無しで、roles を持つ式を呼ぶ機械語を作らない
    from bled.flow import roleguard as RG_
    real_guards = RG_.guards
    RG_.guards = lambda c_, s_: []
    try:
        got["emitter refuses a call to a roles expression that has no check before it"] = int(bool(rg_) and _emit_refuses(c_r, it_n["figure"], it_n["exprno"]))
    finally:
        RG_.guards = real_guards
    # 封の床の範囲: 判の中身を作る所 (make_payload) が、床 > 版 を断る
    from bled.seal import seal as S_
    try:
        S_.make_payload(1, 2, bytes(32), bytes(32), bytes(32), 1)
        got["seal payload refuses a floor above the version"] = 0
    except ValueError:
        got["seal payload refuses a floor above the version"] = 1
    # 束の読み戻しは、見本の引数の全部 (端の値を含む) を、表に通す: 引数の所が、決まった字 "1" に成った行 (引数 "1" の要求だけを受ける) を、読み戻しが見つける
    from bled.chain import onemap as OM_
    real_wire = OM_.wire
    OM_.wire = lambda path_: real_wire(path_).replace(bytes([OM_.WILD]), b"1")
    try:
        bund_w, _iw = S_.store_to_bundle(items, [], ctx)
    except ValueError:
        bund_w = None
    finally:
        OM_.wire = real_wire
    got["readback: a row that takes only one sample argument"] = int(bund_w is not None and bool(OM_.bundle_errors(bund_w, items)))
    return got


def t_stage_only(items, ctx):
    """(o) every stage of the chain stops a fault that no other stage stops (so a stage that stops looking turns this item red)."""
    from bled.chain import chain as C
    got = stage_only(items, ctx)
    # 1 対 1 の表の鍵ごと: その鍵だけが重なる 2 操作を、表が両方とも断る (鍵を 1 つ外した表は、ここで赤に成る)。同じ id は、必ず同じ口の id に成るので、id だけが重なる 2 操作は作れない (口の id の鍵が覆う)
    import copy
    from bled.chain import onemap as ONEMAP
    a_, b_ = items[0], items[1]
    cb_ = copy.deepcopy(b_["contract"])
    cb_["trigger"] = copy.deepcopy(a_["contract"]["trigger"])
    got["onemap key: operation name"] = int(set(ONEMAP.clashes([a_, dict(b_, op=a_["op"])])) == {0, 1})
    got["onemap key: route"] = int(set(ONEMAP.clashes([a_, dict(b_, contract=cb_)])) == {0, 1})
    got["onemap: two distinct operations pass"] = int(not ONEMAP.clashes([a_, b_]))
    blind = sorted(k for k, v in got.items() if v < 1) + sorted("%s (registered gate without a fault of its own)" % g for g in C.GATES if g not in got)
    rec(t("(o) each stage of the chain stops a fault that no other stage stops", "(o) 鎖の段ごとに、その段だけが止める誤りを、その段が止める"), not blind,
        t("%d stages, each alone stops its fault%s", "段 %d 個・どれも、自分だけが止める誤りを止めた%s") % (len(got), "" if not blind else t("; blind: %s", "。見ていない段: %s") % blind)
        + t("; registered gates %d, of kind 3 (form or list matching, to be replaced) %d: %s", "。登録された関門 %d 個・そのうち種類 3 (形や一覧の照合。替える予定) %d 個: %s") % (len(C.GATES), len(C.gates_of_kind3()), ", ".join(C.gates_of_kind3())))


def run():
    RES.clear()
    OS_NOTRUN.clear()
    from bled.chain import chain as C
    try:
        ctx = C.Ctx()
        items = _items()
        for fn in (t_contract_flow, t_conform, t_mutants):
            fn(items, ctx)
    except Exception as exc:  # noqa: BLE001
        rec("(a)(b)(c) 準備", False, "%s: %s" % (type(exc).__name__, exc))
        items = ctx = None
    for fn in (t_ed25519,):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            rec(fn.__name__, False, "%s: %s" % (type(exc).__name__, exc))
    if items is not None:
        for fn in (t_chain, t_whole, t_loop, t_runtime, t_lib, t_ref, t_since,
                   t_store_guard, t_close, t_stage_only, t_new):
            try:
                fn(items, ctx)
            except Exception as exc:  # noqa: BLE001
                rec(fn.__name__, False, "%s: %s" % (type(exc).__name__, exc))
    nfail = sum(1 for _n, ok in RES if ok is False)
    nrun = sum(1 for _n, ok in RES if ok is None)
    print(t("PASS %d, FAIL %d, NOTRUN %d", "PASS %d・FAIL %d・NOTRUN %d") % (sum(1 for _n, ok in RES if ok is True), nfail, nrun))
    return 1 if nfail else (2 if nrun > len(OS_NOTRUN) else 0)
