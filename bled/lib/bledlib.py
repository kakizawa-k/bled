"""共有の部品 (lib) の source = BLEX 3 の手続き 。
口 (口の source) は `CMouth` (この file) で書く。口は、領域の先頭の「ctx」 (ここで決めた欄と buffer の並び) を lib と共有し、lib の手続きを `lcall` で呼ぶ。
lib は書き込める領域を持たない ([0, L) は読むだけ) ので、lib が使う書き込みの場所は全部、口の領域の中の ctx (または引数で渡された番地)。
元の口の部品 (mouthlib.py: std_head・std_rid・gate_block・lib_decode・lib_pathq・lib_path_ip・lib_qget・lib_intlax・lib_itoa・col_uint・bcol・lower_copy・std_fail_tail・fail・norm) と
同じ挙動 (命令の列は別。応答・式の呼び出しの順・文言は同じ) になるように、元の定義を 1 つずつ手続きに写した。
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

from bled.lib.blexdsl import Mouth, LibBuilder, Stream, K, NO_VAL, TOO_BIG   # noqa: E402

CTX, AUDIT_AUTH, AUDIT_PERM = 10, 11, 12          # 式の番号 (mouthlib.py と同じ)
ERR_ENV_HEAD = '{"error":{"code":"'
INTERNAL_MSG = "サーバー内部でエラーが発生しました。時間をおいて再度お試しください"

# ───── ctx の並び (口の領域の先頭の buffer。lib と口が同じ番地を使う) ─────
WORDS = ["tkl", "pql", "mthl", "xffl", "ridl", "tsl", "pdl", "ipl", "qpos", "o_MSG", "o_DET", "nerr", "e_pend", "outp", "outc"]
BUFS = [("ARGV", 128), ("TK", 1700), ("PQ", 2112), ("METH", 32), ("XFF", 272), ("RID", 80), ("TS", 80), ("PD", 2112), ("G", 16), ("IP", 272),
        ("NUM", 32), ("NB", 32), ("NT", 32), ("MSG", 1536), ("DET", 3072)]
OFFS = {}
_o = 0
for _w in WORDS:
    OFFS[_w] = _o
    _o += 4
for _n, _s in BUFS:
    OFFS[_n] = _o
    _o += (_s + 3) & ~3
CTX_SIZE = _o


def fld(name):
    return ("ld32", "$ctx", OFFS[name])


def addr(name):
    return ("add", "$ctx", OFFS[name])


def stf(p, name, val):
    p.ex("$ctx")
    p.ex(val)
    p.emit("st32 %d" % OFFS[name])


def norm(p, v):
    p.if_(("geu", "$" + v, TOO_BIG), lambda: p.set(v, 0))


def st8(p, a, v):
    p.ex(a)
    p.ex(v)
    p.emit("st8 0")


def putk(p, ob, o, c):
    k = c if isinstance(c, K) else p.k(c)
    p.cpy(("add", "$" + ob, "$" + o), k, k.n)
    p.inc(o, k.n)


def putm(p, ob, o, ptr, n):
    p.cpy(("add", "$" + ob, "$" + o), ptr, n)
    p.set(o, ("add", "$" + o, n))


def _p(L, name, nin, nout, *args):
    p = L.defproc(name, nin, nout)
    if nin:
        p.args(*args)
    return p


def build_lib() -> LibBuilder:
    L = LibBuilder()
    L.argv = ("add", "$ctx", OFFS["ARGV"])

    # ── begin(ctx, outp, outc): 全部の口の頭 = 要求の読み (head)・経路の部品 (pathprep)・券の利用者の事実の式 (CTX = 10)・式の失敗の検査・要求の id と時刻 (rid)・門 (gate) ──
    p = _p(L, "begin", 3, 0, "ctx", "outp", "outc")
    p.var("st")
    p.pcall("head", ["$ctx", "$outp", "$outc"])
    p.pcall("pathprep", ["$ctx"])
    p.call(CTX, [], "st")
    p.pcall("chk500", ["$ctx", "$st"])
    p.pcall("rid", ["$ctx"])
    p.pcall("gate", ["$ctx"])
    p.emit("pret")

    # ── 0 head(ctx, outp, outc): 要求の読み (券・経路と query・method・x-forwarded-for) ──
    p = _p(L, "head", 3, 0, "ctx", "outp", "outc")
    p.var("t")
    stf(p, "outp", "$outp")
    stf(p, "outc", "$outc")
    for kind, field, buf, cap in ((1, "tkl", "TK", 1600), (0, "pql", "PQ", 2048), (4, "mthl", "METH", 16), (6, "xffl", "XFF", 256)):
        p.req(kind, addr(buf), cap, "t")
        norm(p, "t")
        stf(p, field, "$t")
    p.emit("pret")

    # ── 1 rid(ctx): 要求の id と時刻 (DB が決めた物。最初の CALL の後) ──
    p = _p(L, "rid", 1, 0, "ctx")
    p.var("t")
    p.req(7, addr("RID"), 64, "t")
    norm(p, "t")
    stf(p, "ridl", "$t")
    p.req(8, addr("TS"), 64, "t")
    norm(p, "t")
    stf(p, "tsl", "$t")
    p.emit("pret")

    # ── 2 gate(ctx): 全部の口の最初の門。列 0 の印 (A = 券が無効 → 401 + 見張りの監査・E = 緊急停止 → 503・S = 一時停止 / 削除予定 → 503) ──
    p = _p(L, "gate", 1, 0, "ctx")
    p.vars_("gl", "c")

    def call_fail(status, code, msg, audit):
        kc, km = p.k(code), p.k(msg)
        p.pcall("fail", ["$ctx", status, kc, kc.n, km, km.n, audit])
    p.col(0, addr("G"), 8, "gl")
    norm(p, "gl")
    p.if_(("ne", "$gl", 0), lambda: (
        p.set("c", ("ld8", addr("G"))),
        p.if_(("eq", "$c", 65), lambda: call_fail(401, "E_AUTH_REQUIRED", "authentication required", 3)),
        p.if_(("eq", "$c", 69), lambda: call_fail(503, "E_EMERGENCY_STOP_ACTIVE", "このテナントは緊急停止中です。 復旧までお待ちください。", 0)),
        call_fail(503, "E_TENANT_SUSPENDED", "このテナントの利用は停止されています。 管理者にお問い合わせください。", 0)))
    p.emit("pret")

    # ── 3 chk500(ctx, st): st != 0 なら 500 (E_INTERNAL)。details は空にする ──
    p = _p(L, "chk500", 2, 0, "ctx", "st")

    def f500():
        kc, km = p.k("E_INTERNAL"), p.k(INTERNAL_MSG)
        p.pcall("fail", ["$ctx", 500, kc, kc.n, km, km.n, 0])
    p.if_(("ne", "$st", 0), f500)
    p.emit("pret")

    # ── 4 pathprep(ctx): '?' の位置 qpos・復号した経路 PD (pdl)・ip (x-forwarded-for の最後の空でない要素) IP (ipl) ──
    p = _p(L, "pathprep", 1, 0, "ctx")
    p.vars_("i", "j", "k", "x", "c", "t")
    stf(p, "qpos", fld("pql"))
    p.set("i", 0)
    p.while_(("ltu", "$i", fld("pql")), lambda: (
        p.if_(("eq", ("ld8", ("add", addr("PQ"), "$i")), 63), lambda: (stf(p, "qpos", "$i"), p.set("i", fld("pql")))),
        p.inc("i")))
    p.pcall("decode", [addr("PQ"), fld("qpos"), addr("PD")])
    p.take("t")
    stf(p, "pdl", "$t")
    stf(p, "ipl", 0)
    p.set("j", fld("xffl"))
    done = p.label("IPD")

    def lp():
        p.set("k", "$j")
        p.while_(("and_", ("ltu", 0, "$j"), ("ne", ("ld8", ("add", addr("XFF"), ("sub", "$j", 1))), 44)), lambda: p.set("j", ("sub", "$j", 1)))
        p.set("x", "$j")
        p.while_(("and_", ("ltu", "$x", "$k"), ("eq", ("ld8", ("add", addr("XFF"), "$x")), 32)), lambda: p.inc("x"))
        p.set("c", "$k")
        p.while_(("and_", ("ltu", "$x", "$c"), ("eq", ("ld8", ("add", addr("XFF"), ("sub", "$c", 1))), 32)), lambda: p.set("c", ("sub", "$c", 1)))
        p.if_(("ltu", "$x", "$c"), lambda: (
            p.cpy(addr("IP"), ("add", addr("XFF"), "$x"), ("sub", "$c", "$x")),
            stf(p, "ipl", ("sub", "$c", "$x")),
            p.jmp(done)))
        p.if_(("eq", "$j", 0), lambda: p.jmp(done), lambda: p.set("j", ("sub", "$j", 1)))
    p.if_(("ltu", 0, fld("xffl")), lambda: p.while_(1, lp))
    p.put(done)
    p.emit("pret")

    # ── 5 qget(ctx, name, nl, dst, qk) → (found, vl): query (PQ の qpos+1 から) の名前 name の値を復号して dst へ。同じ名前が複数なら最後 ──
    p = _p(L, "qget", 5, 2, "ctx", "name", "nl", "dst", "qk")
    p.vars_("found", "vl", "ps", "pe", "eq", "t")
    p.set("found", 0)
    p.set("vl", 0)
    p.set("ps", ("add", fld("qpos"), 1))

    def one_piece():
        p.set("eq", "$ps")
        p.while_(("and_", ("ltu", "$eq", "$pe"), ("ne", ("ld8", ("add", addr("PQ"), "$eq")), 61)), lambda: p.inc("eq"))
        p.pcall("decode", [("add", addr("PQ"), "$ps"), ("sub", "$eq", "$ps"), "$qk"])
        p.take("t")
        p.if_(("and_", ("eq", "$t", "$nl"), ("meq", "$qk", "$name", "$t")), lambda: (
            p.set("found", 1),
            p.if_(("ltu", "$eq", "$pe"), lambda: p.pcall("decode", [("add", addr("PQ"), ("add", "$eq", 1)), ("sub", "$pe", ("add", "$eq", 1)), "$dst"]),
                  lambda: p.pcall("decode", [("add", addr("PQ"), ("add", "$eq", 1)), 0, "$dst"])),
            p.take("vl")))

    def piece():
        p.set("pe", "$ps")
        p.while_(("and_", ("ltu", "$pe", fld("pql")), ("ne", ("ld8", ("add", addr("PQ"), "$pe")), 38)), lambda: p.inc("pe"))
        p.if_(("ltu", "$ps", "$pe"), one_piece)
        p.set("ps", ("add", "$pe", 1))
    p.if_(("ltu", fld("qpos"), fld("pql")), lambda: p.while_(("leu", "$ps", fld("pql")), piece))
    p.ret("$found", "$vl")

    # ── 6 ctjson(ctb, ctl, wbuf) → ct_json: content-type が application/json か application/*+json か (; 以降は捨て・前後の空白は落とし・小文字にそろえる) ──
    p = _p(L, "ctjson", 3, 1, "ctb", "ctl", "wbuf")
    p.vars_("ct_json", "j", "k", "l", "x2", "wl", "c", "i")
    p.set("ct_json", 0)
    p.set("j", 0)
    p.while_(("and_", ("ltu", "$j", "$ctl"), ("ne", ("ld8", ("add", "$ctb", "$j")), 59)), lambda: p.inc("j"))
    p.set("k", 0)
    p.while_(("and_", ("ltu", "$k", "$j"), ("eq", ("ld8", ("add", "$ctb", "$k")), 32)), lambda: p.inc("k"))
    p.set("l", "$j")
    p.while_(("and_", ("ltu", "$k", "$l"), ("eq", ("ld8", ("add", "$ctb", ("sub", "$l", 1))), 32)), lambda: p.set("l", ("sub", "$l", 1)))
    p.pcall("lower", [("add", "$ctb", "$k"), ("sub", "$l", "$k"), "$wbuf"])
    p.take("wl")

    def ct_rest():
        p.set("x2", ("sub", "$wl", 12))
        p.if_(("and_", ("eq", "$x2", 4), ("meq", ("add", "$wbuf", 12), p.k("json"), 4)), lambda: p.set("ct_json", 1))

        def plus_json():
            p.set("ct_json", 1)
            p.set("i", 0)
            p.while_(("ltu", "$i", ("sub", "$x2", 5)), lambda: (
                p.set("c", ("ld8", ("add", "$wbuf", ("add", 12, "$i")))),
                p.if_(("or_", ("or_", ("eq", "$c", 47), ("eq", "$c", 59)), ("or_", ("eq", "$c", 32), ("ltu", ("sub", "$c", 9), 5))), lambda: p.set("ct_json", 0)),
                p.inc("i")))
        p.if_(("and_", ("geu", "$x2", 5), ("meq", ("add", "$wbuf", ("add", 12, ("sub", "$x2", 5))), p.k("+json"), 5)), plus_json)
    p.if_(("and_", ("geu", "$wl", 16), ("meq", "$wbuf", p.k("application/"), 12)), ct_rest)
    p.ret("$ct_json")

    # ── route(ctx, ok, k, kn): 経路が合わなければ 404・method が定数 (k, kn) でなければ 405 (経路が先) ──
    p = _p(L, "route", 4, 0, "ctx", "ok", "k", "kn")
    p.if_(("not", "$ok"), lambda: p.pcall("f404", ["$ctx"]))
    p.if_(("not", ("and_", ("eq", fld("mthl"), "$kn"), ("meq", addr("METH"), "$k", "$kn"))), lambda: p.pcall("f405", ["$ctx"]))
    p.emit("pret")

    # ── 標準の失敗 (どの操作にも在る形): f404 = 経路が無い・f405 = method が違う・f422k = 検査の誤りの一覧 (details は口が組んだ物を残す)・f500 = 内部の誤り ──
    for nm, status, code, msg, audit in (("f404", 404, "E_HTTP", "Not Found", 0), ("f405", 405, "E_HTTP", "Method Not Allowed", 0),
                                         ("f422k", 422, "E_VALIDATION", "request validation failed", 16),
                                         ("f500", 500, "E_INTERNAL", INTERNAL_MSG, 0)):
        p = _p(L, nm, 1, 0, "ctx")
        kc, km = p.k(code), p.k(msg)
        p.pcall("fail", ["$ctx", status, kc, kc.n, km, km.n, audit])
        p.emit("pret")

    # ── 7 fail(ctx, status, cp, cl, mp, ml, audit): 失敗の応答。監査 → 確定 → 本文 → 応答 (戻らない)。
    #    audit = 0 なし / 1 拒否の監査 origin なし / 2 origin 付き / 3 認証の失敗の監査 (+16 = details を残す・無ければ空にする)。e_pend (記録だけの行を書いた旗) が在れば、audit 0 でも確定する。
    #    監査か確定が通らなければ 500 (E_INTERNAL) に変える。details は ctx の DET (o_DET が 0 なら無し) ──
    p = _p(L, "fail", 7, 0, "ctx", "status", "cp", "cl", "mp", "ml", "audit")
    p.vars_("st", "orgp", "ob", "o")
    p.if_(("eq", ("and", "$audit", 16), 0), lambda: stf(p, "o_DET", 0))          # audit の 16 = details (DET) を残す。無ければ空にする
    p.set("audit", ("and", "$audit", 15))
    p.if_(("and_", ("eq", "$audit", 0), ("ne", fld("e_pend"), 0)), lambda: p.set("audit", 4))

    def audit_and_commit():
        p.set("st", 0)
        ip_args = (addr("IP"), fld("ipl"))
        meth = (addr("METH"), fld("mthl"))
        pd = (addr("PD"), fld("pdl"))
        rid = (addr("RID"), fld("ridl"))
        p.if_(("eq", "$audit", 3), lambda: p.call(AUDIT_AUTH, [meth, pd, ip_args, rid], "st"))

        def perm():
            p.set("orgp", p.k("0"))
            p.if_(("eq", "$audit", 2), lambda: p.set("orgp", p.k("1")))
            p.call(AUDIT_PERM, [meth, pd, ip_args, ("$cp", "$cl"), rid, ("$orgp", 1)], "st")
        p.if_(("or_", ("eq", "$audit", 1), ("eq", "$audit", 2)), perm)
        p.if_(("eq", "$st", 0), lambda: p.txc("st"))
        p.if_(("ne", "$st", 0), lambda: (
            p.set("status", 500), p.set("cp", p.k("E_INTERNAL")), p.set("cl", 10),
            p.set("mp", p.k(INTERNAL_MSG)), p.set("ml", p.k(INTERNAL_MSG).n), stf(p, "o_DET", 0)))
    p.if_(("ne", "$audit", 0), audit_and_commit)
    p.set("ob", fld("outp"))
    p.set("o", 0)
    putk(p, "ob", "o", ERR_ENV_HEAD)
    putm(p, "ob", "o", "$cp", "$cl")
    putk(p, "ob", "o", '","message":"')
    putm(p, "ob", "o", "$mp", "$ml")
    putk(p, "ob", "o", '","timestamp":"')
    putm(p, "ob", "o", addr("TS"), fld("tsl"))
    putk(p, "ob", "o", '"')
    p.if_(("ne", fld("o_DET"), 0), lambda: (putk(p, "ob", "o", ',"details":'), putm(p, "ob", "o", addr("DET"), fld("o_DET"))))
    putk(p, "ob", "o", ',"request_id":"')
    putm(p, "ob", "o", addr("RID"), fld("ridl"))
    putk(p, "ob", "o", '"},"meta":{"request_id":"')
    putm(p, "ob", "o", addr("RID"), fld("ridl"))
    putk(p, "ob", "o", '"}}')
    p.resp("$status", "$ob", "$o")

    # ── 8 decode(src, n, dst) → len: '+' = 空白・%XX = byte に直して dst に書く。% の後が 16 進 2 桁でなければ '%' のまま ──
    p = _p(L, "decode", 3, 1, "src", "n", "dst")
    p.vars_("len", "i", "c", "h1", "h2")

    def hexval(src, dst):
        p.set(dst, 0xFFFFFFFF)
        p.if_(("ltu", ("sub", "$" + src, 48), 10), lambda: p.set(dst, ("sub", "$" + src, 48)))
        p.if_(("ltu", ("sub", "$" + src, 97), 6), lambda: p.set(dst, ("sub", "$" + src, 87)))
        p.if_(("ltu", ("sub", "$" + src, 65), 6), lambda: p.set(dst, ("sub", "$" + src, 55)))

    def put(v):
        st8(p, ("add", "$dst", "$len"), v)
        p.inc("len")

    def lp():
        p.set("c", ("ld8", ("add", "$src", "$i")))
        p.if_(("eq", "$c", 43), lambda: (put(32), p.inc("i")), lambda: (
            p.set("h1", 0xFFFFFFFF),
            p.if_(("and_", ("eq", "$c", 37), ("ltu", ("add", "$i", 2), "$n")), lambda: (
                p.set("c", ("ld8", ("add", "$src", ("add", "$i", 1)))),
                hexval("c", "h1"),
                p.set("c", ("ld8", ("add", "$src", ("add", "$i", 2)))),
                hexval("c", "h2"),
                p.if_(("and_", ("ne", "$h1", 0xFFFFFFFF), ("ne", "$h2", 0xFFFFFFFF)), lambda: (
                    put(("or", ("shl", "$h1", 4), "$h2")), p.inc("i", 3)), lambda: (
                    put(37), p.inc("i"))))
            , lambda: (put(("ld8", ("add", "$src", "$i"))), p.inc("i")))))
    p.while_(("ltu", "$i", "$n"), lp)
    p.ret("$len")

    # ── 9 lower(src, n, dst) → n: ASCII の大文字を小文字にして dst に写す ──
    p = _p(L, "lower", 3, 1, "src", "n", "dst")
    p.vars_("x", "c")
    p.while_(("ltu", "$x", "$n"), lambda: (
        p.set("c", ("ld8", ("add", "$src", "$x"))),
        p.if_(("ltu", ("sub", "$c", 65), 26), lambda: p.set("c", ("add", "$c", 32))),
        st8(p, ("add", "$dst", "$x"), "$c"),
        p.inc("x")))
    p.ret("$n")

    # ── 10 intlax(src, n, lo, hi) → (err, val): pydantic の lax の整数。err = 0 ok / 1 int_parsing / 2 greater_than_equal / 3 less_than_equal ──
    p = _p(L, "intlax", 4, 2, "src", "n", "lo", "hi")
    p.vars_("err", "val", "pp", "e", "neg", "nd", "ch", "big", "prev")

    def isws(v):
        return ("or_", ("eq", v, 32), ("ltu", ("sub", v, 9), 5))
    p.set("e", "$n")
    p.while_(("and_", ("ltu", "$pp", "$e"), isws(("ld8", ("add", "$src", "$pp")))), lambda: p.inc("pp"))
    p.while_(("and_", ("ltu", "$pp", "$e"), isws(("ld8", ("add", "$src", ("sub", "$e", 1))))), lambda: p.set("e", ("sub", "$e", 1)))
    p.if_(("ltu", "$pp", "$e"), lambda: (
        p.set("ch", ("ld8", ("add", "$src", "$pp"))),
        p.if_(("eq", "$ch", 45), lambda: (p.set("neg", 1), p.inc("pp"))),
        p.if_(("eq", "$ch", 43), lambda: p.inc("pp"))))
    err_l, done_l, frac_l = p.label("IE"), p.label("ID"), p.label("IF")

    def lpi():
        p.set("ch", ("ld8", ("add", "$src", "$pp")))
        p.if_(("ltu", ("sub", "$ch", 48), 10), lambda: (
            p.if_(("gtu", "$val", 99999999), lambda: p.set("big", 1)),
            p.if_(("not", "$big"), lambda: p.set("val", ("add", ("mul", "$val", 10), ("sub", "$ch", 48)))),
            p.inc("nd"), p.set("prev", 1), p.inc("pp")),
            lambda: (
            p.if_(("and_", ("eq", "$ch", 95), ("eq", "$prev", 1)), lambda: (p.set("prev", 2), p.inc("pp")), lambda: (
                p.if_(("eq", "$ch", 46), lambda: p.jmp(frac_l), lambda: p.jmp(err_l))))))
    p.while_(("ltu", "$pp", "$e"), lpi)
    p.put(frac_l)
    p.if_(("or_", ("eq", "$nd", 0), ("eq", "$prev", 2)), lambda: p.jmp(err_l))
    p.if_(("ltu", "$pp", "$e"), lambda: (
        p.if_(("ne", ("ld8", ("add", "$src", "$pp")), 46), lambda: p.jmp(err_l)),
        p.inc("pp"),
        p.if_(("geu", "$pp", "$e"), lambda: p.jmp(err_l)),
        p.while_(("ltu", "$pp", "$e"), lambda: (
            p.if_(("ne", ("ld8", ("add", "$src", "$pp")), 48), lambda: p.jmp(err_l)),
            p.inc("pp")))))
    p.if_(("or_", "$neg", ("ltu", "$val", "$lo")), lambda: p.set("err", 2), lambda: (
        p.if_(("or_", "$big", ("gtu", "$val", "$hi")), lambda: p.set("err", 3))))
    p.jmp(done_l)
    p.put(err_l)
    p.set("err", 1)
    p.put(done_l)
    p.ret("$err", "$val")

    # ── 11 itoa(val, nb, nt) → len: 符号なしの val を nb に 10 進の文字列で書く (nt = 作業の buffer) ──
    p = _p(L, "itoa", 3, 1, "val", "nb", "nt")
    p.vars_("len", "i")
    p.if_(("eq", "$val", 0), lambda: (st8(p, "$nb", 48), p.set("len", 1)), lambda: (
        p.while_(("ne", "$val", 0), lambda: (
            st8(p, ("add", "$nt", "$i"), ("add", 48, ("remu", "$val", 10))),
            p.set("val", ("divu", "$val", 10)), p.inc("i"))),
        p.while_(("ne", "$i", 0), lambda: (
            p.inc("i", 0xFFFFFFFF),
            st8(p, ("add", "$nb", "$len"), ("ld8", ("add", "$nt", "$i"))),
            p.inc("len")))))
    p.ret("$len")

    # ── 12 uintc(ctx, col) → val: 直前の式の結果の col 列目 (10 進の文字列) を数にする (NULL・空・大きすぎる = 0・数字かの検査はしない) ──
    p = _p(L, "uintc", 2, 1, "ctx", "col")
    p.vars_("l", "val", "i")
    p.col("$col", addr("NUM"), 15, "l")
    p.if_(("ltu", "$l", 0xFFFFFFFE), lambda: p.while_(("ltu", "$i", "$l"), lambda: (
        p.set("val", ("add", ("mul", "$val", 10), ("sub", ("ld8", ("add", addr("NUM"), "$i")), 48))),
        p.inc("i"))))
    p.ret("$val")

    # ── 13 bcolp(ctx, col) → bool: 結果の col 列目 (true / false の文字列) の先頭が 't' か。NULL = 偽 ──
    p = _p(L, "bcolp", 2, 1, "ctx", "col")
    p.var("gl")
    p.col("$col", addr("G"), 8, "gl")
    p.ret(("and_", ("ltu", "$gl", 0xFFFFFFFE), ("eq", ("ld8", addr("G")), 116)))

    # ── 14 colz(i, dst, cap) → len: 結果の i 列目を dst に (NULL・大きすぎる = 0) ──
    p = _p(L, "colz", 3, 1, "i", "dst", "cap")
    p.var("l")
    p.col("$i", "$dst", "$cap", "l")
    norm(p, "l")
    p.ret("$l")

    # ── 15 colapp(i, dst, cap) → n: 結果の i 列目を dst に。書いた長さ (NULL・大きすぎる = 0)。出力の流れに足す時用 ──
    p = _p(L, "colapp", 3, 1, "i", "dst", "cap")
    p.var("l")
    p.col("$i", "$dst", "$cap", "l")
    p.ret(("mul", ("ltu", "$l", TOO_BIG), "$l"))

    # ── 16 ferr(ctx, locp, locl, typp, typl): 検査の誤りを details (DET) に足す。{"loc":"..","type":".."}・2 つ目からは前に ',' ──
    p = _p(L, "ferr", 5, 0, "ctx", "locp", "locl", "typp", "typl")
    p.vars_("ob", "o")
    p.set("ob", addr("DET"))
    p.set("o", fld("o_DET"))
    p.if_(("ne", fld("nerr"), 0), lambda: putk(p, "ob", "o", ","))
    putk(p, "ob", "o", '{"loc":"')
    putm(p, "ob", "o", "$locp", "$locl")
    putk(p, "ob", "o", '","type":"')
    putm(p, "ob", "o", "$typp", "$typl")
    putk(p, "ob", "o", '"}')
    stf(p, "o_DET", "$o")
    stf(p, "nerr", ("add", fld("nerr"), 1))
    p.emit("pret")
    # ── fldbegin(ctx): 検査の誤りの一覧 details の始め ({"fields":[・誤りの数 0) / fldend(ctx): 終わり (]}) ──
    p = _p(L, "fldbegin", 1, 0, "ctx")
    p.vars_("ob", "o")
    stf(p, "o_DET", 0)
    p.set("ob", addr("DET"))
    p.set("o", 0)
    putk(p, "ob", "o", '{"fields":[')
    stf(p, "o_DET", "$o")
    stf(p, "nerr", 0)
    p.emit("pret")
    p = _p(L, "fldend", 1, 0, "ctx")
    p.vars_("ob", "o")
    p.set("ob", addr("DET"))
    p.set("o", fld("o_DET"))
    putk(p, "ob", "o", "]}")
    stf(p, "o_DET", "$o")
    p.emit("pret")

    # ── eqc(ptr, n, k, kn) → bool: 領域の (ptr, n) が、定数 (k, kn) と同じか ──
    p = _p(L, "eqc", 4, 1, "ptr", "n", "k", "kn")
    p.ret(("and_", ("eq", "$n", "$kn"), ("meq", "$ptr", "$k", "$kn")))

    # ── flagc(ctx, col) → bool: 結果の col 列目を G に読み、先頭が 't' か (NULL の時は G に前の中身が残る = 元の口の「col → ld8 G」と同じ) ──
    p = _p(L, "flagc", 2, 1, "ctx", "col")
    p.var("gl")
    p.col("$col", addr("G"), 8, "gl")
    p.ret(("eq", ("ld8", addr("G")), 116))
    return L


_LIB = {}


def get_lib():
    """戻り = (binary, LibInfo, LibBuilder)。何度呼んでも同じ"""
    if "v" not in _LIB:
        L = build_lib()
        b, info = L.build()
        _LIB["v"] = (b, info, L)
    return _LIB["v"]


class CStream(Stream):
    """ctx の MSG / DET や口の OUT の流れ。col は lib の colapp で足す (NULL・大きすぎるなら何も足さない)"""
    def col(self, i, tmp=None):
        m = self.m
        m.ex(i)
        m.ex(("add", self.name, "$" + self.ov))
        m.ex(("sub", self.size, "$" + self.ov))
        m.emit("lcall colapp")
        m.ex("$" + self.ov)
        m.emit("add")
        m.take(self.ov)


class CMouth(Mouth):
    """lib を使う口。領域の先頭 (口の data の後) に ctx。口の変数のうち、ctx の欄の名前 (WORDS) は領域の欄・それ以外は局所 (32 個を超えると口の領域へ)"""
    def __init__(self, name, mouth_id, out_size=0x4000):
        Mouth.__init__(self, name, mouth_id)
        binary, info, L = get_lib()
        self.lib = info
        self.bufs = [("CTX", CTX_SIZE)]
        self.argv = "ARGV"
        for w in WORDS:
            self.vars[w] = ("m", w)
        for no, n in L.stmts:                    # lib が呼ぶ式は、口の表にも要る (実行は口の表で照合する)
            self.stmt(no, n)
        self.vars_("l", "st", "i", "j", "c", "k", "x", "gl")
        self.MSG = CStream(self, "MSG", 1536, "o_MSG")
        self.DET = CStream(self, "DET", 3072, "o_DET")
        self.OUT = self.stream("OUT", out_size)
        self.OUT.__class__ = CStream
        self.out_size = out_size

    def text(self):
        base = self.lib.libdata + sum((len(c.data) + 3) & ~3 for c in self.const_list)
        self.equs = [(n, base + o) for n, o in OFFS.items()]
        self._ctx_base = base
        return Mouth.text(self)

    def build(self):
        b = Mouth.build(self)
        assert self.asm.sym["CTX"] == self._ctx_base, (self.asm.sym["CTX"], self._ctx_base)
        return b

    # ---- 口から lib を呼ぶ薄い包み ----
    def begin(self):
        """口の頭: 要求の読み・経路の部品・CTX の式・要求の id と時刻・門 (全部 lib の begin)"""
        self.lcall("begin", ["CTX", "OUT", self.out_size])

    def flag(self, col, var):
        self.lcall("flagc", ["CTX", col])
        self.take(var)

    def ex(self, x):
        if isinstance(x, tuple) and x and x[0] == "eqc":
            for a in x[1:]:
                Mouth.ex(self, a)
            self.emit("lcall eqc")
            return
        return Mouth.ex(self, x)

    def eq_const(self, ptr, n, c):
        k = c if isinstance(c, K) else self.k(c)
        return ("eqc", ptr, n, k, k.n)

    def chk(self, stvar="st"):
        """式の呼び出しの status が 0 でなければ 500"""
        self.lcall("chk500", ["CTX", "$" + stvar])

    def pathprep(self):
        self.lcall("pathprep", ["CTX"])

    def bcol(self, col, var):
        self.lcall("bcolp", ["CTX", col])
        self.take(var)

    def uintc(self, col, var):
        self.lcall("uintc", ["CTX", col])
        self.take(var)

    def colz(self, i, dst, cap, var):
        self.lcall("colz", [i, dst, cap])
        self.take(var)

    def fields_begin(self):
        self.lcall("fldbegin", ["CTX"])

    def fields_end(self):
        self.lcall("fldend", ["CTX"])

    def route(self, ok, method):
        k = self.k(method)
        self.lcall("route", ["CTX", ok, k, k.n])

    def ferr(self, loc, typ):
        kl, kt = self.k(loc), self.k(typ)
        self.lcall("ferr", ["CTX", kl, kl.n, kt, kt.n])

    def fail(self, status, code, msg, audit=0, details=None):
        """失敗の応答 (戻らない)。msg = 文字列か、MSG に足す関数。details = None (lib が空にする) か "keep" (組み済みの DET を残す) か、DET に足す関数"""
        std = {(404, "E_HTTP", "Not Found", 0, None): "f404", (405, "E_HTTP", "Method Not Allowed", 0, None): "f405",
               (422, "E_VALIDATION", "request validation failed", 0, "keep"): "f422k",
               (500, "E_INTERNAL", INTERNAL_MSG, 0, None): "f500"}
        if not callable(msg) and (status, code, msg, audit, details) in std:
            self.lcall(std[(status, code, msg, audit, details)], ["CTX"])
            return
        kc = self.k(code)
        if callable(msg):
            self.MSG.reset()
            msg()
            mp, ml = self.MSG.name, "$o_MSG"
        else:
            km = self.k(msg)
            mp, ml = km, km.n
        keep = details is not None
        if callable(details):
            self.DET.reset()
            details()
        self.lcall("fail", ["CTX", status, kc, kc.n, mp, ml, audit + (16 if keep else 0)])
