# -*- coding: utf-8 -*-
"""chain.py — 「契約と図に合う binary だけが載る」鎖の本体 (検査の束・許可の表・載せる集まりの組み立て)。

  admit(item, ctx)            1 つの口の、検査の全部。戻り = dict(ok, stages = [(段の名前, 状態, 文)])。1 つでも ok でない段が在れば、ok = False
  derive_allow(...)           許可の表を、契約の式の一覧から作る (binary の申告は使わない)
  build_store(items, out)     入れてよい口だけを集まり (store) に書く。入れなかった口は、理由つきで report に書く

段 (全部、呼ばれる。1 つ落ちても、残りも流す): contract・flow・inherit・reemit・conform・audit_flow・gates・route・facts・whole (集まり単位)
状態: ok / ng (落ちた) / unmodeled (検査が読めない = 通さない) / error (検査が例外 = 通さない) / absent (相手が無い = whole だけ・結果に「図が無い」と出す)
製品の語を持たない: 門の種類・式の番号・表の名前は、全部、契約と共通の表 (common.json) から読む。
"""
from __future__ import annotations

import hashlib
import time
import json
import struct
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
PKG = HERE.parent
CONTRACT_DIR = PKG / "contract"
from bled.conform import aterm  # noqa: E402
from bled.conform import audit_two_way as AUD  # noqa: E402
from bled.blex import blex  # noqa: E402
from bled.contract import check_contract as CC  # noqa: E402
from bled.flow import check_figure as CF  # noqa: E402
from bled.flow import check_inherit as CI  # noqa: E402
from bled.conform import conform as CONF  # noqa: E402
from bled.conform import lift_bin  # noqa: E402
from bled.conform import reemit as REEMIT  # noqa: E402
import re  # noqa: E402
import importlib.util as _iu  # noqa: E402


def _load_file(name, path):
    spec = _iu.spec_from_file_location(name, str(path))
    m = _iu.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m



BASE_FACTS = json.loads((HERE / "base_facts.json").read_text(encoding="utf-8"))
OK, NG, UNMODELED, ERROR, ABSENT = "ok", "ng", "unmodeled", "error", "absent"
PASS_STATES = (OK,)            # 通す状態は ok だけ (absent は、集まり単位の whole の時だけ別に数える)
STAGES = ("contract", "flow", "inherit", "reemit", "conform", "audit_flow", "gates", "route", "facts")
# 関門の登録の表: 名前 → (どの道か, 断る時に何が起きるか, 種類)。鎖・封・封の確かめの関門は、ここに載っている名前でしか、通す / 見えなくするを切り替えられない (gate_on)。
# 自己検査の項目 (o) は、この表を列挙して、どの関門にも「その関門だけが止める誤り」が在る事を見る (関門を足して、対の誤りを足し忘れると、自己検査が赤に成る)。
GATES = {
    "contract": ("chain", "mouth refused", "3"), "flow": ("chain", "mouth refused", "3"), "inherit": ("chain", "mouth refused", "3"), "reemit": ("chain", "mouth refused", "1"),
    "conform": ("chain", "mouth refused", "1'"), "audit_flow": ("chain", "mouth refused", "3"), "gates": ("chain", "mouth refused", "3"), "route": ("chain", "mouth refused", "3"), "facts": ("chain", "mouth refused", "3"),
    "lib": ("chain build", "build refused", "1"), "onemap": ("chain build", "both mouths refused", "2"), "whole_op": ("chain build", "mouth refused", "3"), "whole": ("chain build", "build refused", "3"),
    "rejected": ("chain build", "build refused", "2"),
    "seal_lib": ("seal sign", "not sealed", "1"), "seal_recheck": ("seal sign", "not sealed", "1"), "seal_onemap": ("seal sign", "not sealed", "2"), "shared": ("seal sign", "not sealed", "1"), "readback": ("seal sign", "not sealed", "1+3"),
    "store_odd": ("seal sign / verify", "not sealed / 36", "2"),
    "seal_snapshot": ("seal sign", "not sealed", "1"),
}
# 種類 (3 つ目の欄・必須): "1" = 正本から出し直した物との byte の一致 / "1'" = 独立の読み手との一致 / "2" = 効く所・効く時での、契約から生成した強制 /
# "3" = 形や一覧の照合 (替える予定の物。新しく登録しない)。"1+3" = 中に、種類 3 の部分が残っている (readback: 見本の要求を表に通す所)。
GATE_KINDS = ("1", "1'", "2", "3", "1+3")
assert all(len(v) == 3 and v[2] in GATE_KINDS for v in GATES.values()), "every gate in chain.GATES needs a kind"


def gates_of_kind3():
    """種類 3 (形や一覧の照合) の部分を持つ関門の名前 (自己検査が、数と名前を出す。0 にするのが線)。"""
    return sorted(g for g, v in GATES.items() if "3" in v[2])




def gate_on(name):
    """関門 name が、今、見ているか (試験用の誤り CLOSE_FAULT に入っていなければ真)。登録の表 (GATES) に無い名前は、誤り (登録を通さない関門を作れない)。"""
    if name not in GATES:
        raise KeyError("gate %r is not registered in chain.GATES" % (name,))
    return name not in CLOSE_FAULT
CLOSE_FAULT = set()               # 試験用の誤り: "reemit" (口の出し直しの一致)・"lib" (共有の部品の作り直しの一致) を入れると、その検査を、見ずに通す (足した検査が効いている事を、外した版で見せる為)
BUDGET = 60000                 # 道の数の上限 (conform の既定)


class Ctx:
    """検査が読む共通の表 (契約の形の版 2 の共通の表・図と conform の共通の表)。"""

    def __init__(self, budget=BUDGET):
        self.common = self.common_rev2 = json.loads((CONTRACT_DIR / "common.json").read_text(encoding="utf-8"))   # 共通の表 (門の種類・式・文言・表の名前)
        self.schema_rev2 = json.loads((CONTRACT_DIR / "schema.json").read_text(encoding="utf-8"))
        self.figure_schema = CF.load_schema()
        self.budget = budget


def mouth_id(raw: bytes) -> int:
    return struct.unpack_from("<I", raw, 8)[0]


# ------------------------------------------------------------------ 門 (G3)
def walk_steps(steps, fn):
    for s in steps:
        fn(s)
        for k in ("then", "else", "body", "do"):
            if isinstance(s.get(k), list):
                walk_steps(s[k], fn)
        if isinstance(s.get("catch"), list):
            for h in s["catch"]:
                if isinstance(h, dict) and isinstance(h.get("do"), list):
                    walk_steps(h["do"], fn)


def gate_match(contract, figure, common):
    """契約の門のうち、権限を見る種類 (共通の表の gate_kinds.<種類>.authz = true) の全部が、流れの部分の「門の段」に在り、
    門の段の全部が契約の門である事・authz の段の gates が同じ集合である事。戻り = [落ちた理由]。"""
    kinds = common["gate_kinds"]
    need = [g["key"] for g in contract["gates"] if kinds.get(g["kind"], {}).get("authz")]
    allk = {g["key"]: g["kind"] for g in contract["gates"]}
    seen_gate, seen_authz = [], []

    def one(s):
        if s.get("op") == "gate":
            seen_gate.append(s.get("gate"))
        elif s.get("op") == "authz":
            seen_authz.append(list(s.get("gates", [])))

    walk_steps(figure["main"]["steps"], one)
    for p in figure.get("procs", []):
        walk_steps(p.get("steps", []), one)
    errs = []
    for k in need:
        n = seen_gate.count(k)
        if n != 1:
            errs.append("契約の門 %s (%s) の段が、流れの部分に %d 個 (1 個でなければならない)" % (k, allk[k], n))
    for k in seen_gate:
        if k not in need:
            errs.append("流れの部分の門の段 %s が、契約の権限を見る門に無い" % k)
    if need:
        if len(seen_authz) != 1:
            errs.append("権限の事実の段 (authz) が %d 個 (1 個でなければならない)" % len(seen_authz))
        elif sorted(seen_authz[0]) != sorted(need):
            errs.append("authz の段の門 %s が、契約の門 %s と違う" % (sorted(seen_authz[0]), sorted(need)))
    elif seen_authz:
        errs.append("契約に権限を見る門が無いのに、authz の段が在る")
    return errs


# (業務の上限の数の照合 number_match は外した: 上限は、契約の入力の欄の範囲 (min・max・min_len・max_len・enum) に書き、出し手が、契約から、断る機械語を出す。
#  流れの if の形を照合する検査は、比べの向きを逆にした流れ・飾りの比べを置いた流れを通していた)


def role_test(cond):
    """流れの条件が、役の調べなら、(R, 逆か)。そうでなければ None。役の調べは、専用の形 ["role", R] だけ (= 要求した人の券の役の一覧に、R が在るか)。
    この形には、役を読む相手を書く所が無い (券に決まっている)。`ga` で `roles` を読む形は、相手が何でも (券・定数の dict・局所・入力や DB の値)、役の調べに数えない
    (数えると、相手を {"roles": ["admin"]} の定数にするだけで、どの役でも admin の式に届く)。"""
    if isinstance(cond, list) and len(cond) == 2 and cond[0] == "role" and isinstance(cond[1], str):
        return cond[1], False
    return None


def role_match(contract, figure):
    """役で分かれる流れと、契約の役の宣言の突き合わせ。戻り = [落ちた理由]。
    契約の側: 役の門 (kind = role) の roles = この操作に入れる役。式の roles (在れば) = その式を呼んでよい役 (行の見え方が、役で変わる読みを、1 つの操作に書く為の宣言)。
    流れの側: 「券の役の一覧に、役 R が在るか」の if (role_test の形)。
      - 流れが分かれに使う役は、役の門の roles に在る事 (宣言に無い役で分かれない)。役の門が無い操作は、役で分かれない。
      - 役の門が許す役が 1 つだけなら、その役で分かれない (もう片方に来る役が無い)。
      - roles を宣言した式を呼ぶ所は、そこに着く役が、全部、その式の roles に在る事 (分かれが、門の役を覆う: どの役も、自分に許された式にだけ着く)。
      - 式の roles は、役の門の roles の中。roles を宣言した式が在るのに、流れが役で分かれないなら、落とす。"""
    gate_roles = set()
    for g in contract["gates"]:
        if g.get("kind") == "role":
            gate_roles |= set(g.get("roles") or [])
    expr_roles = {e["key"]: set(e["roles"]) for e in contract["exprs"] if e.get("roles")}
    errs, tested = [], []
    for k, rs in sorted(expr_roles.items()):
        if not rs <= gate_roles:
            errs.append("式 %s の roles %s が、役の門の roles %s に無い" % (k, sorted(rs - gate_roles), sorted(gate_roles)))

    def calls(x, out):
        if isinstance(x, list):
            if len(x) >= 2 and x[0] in ("rows", "write", "audit", "outbox", "enqueue") and isinstance(x[1], str):
                out.append(x[1])
            for y in x:
                calls(y, out)
        elif isinstance(x, dict):
            for kk, y in x.items():
                if kk not in ("then", "else", "do", "body", "catch"):
                    calls(y, out)

    def walk(steps, live, at):
        """live = ここに着き得る役の集まり (役の門が許す役から、分かれで絞った物)。"""
        for i, s in enumerate(steps):
            here = "%s[%d]" % (at, i)
            if s.get("op") == "if":
                rt = role_test(s.get("cond"))
                if rt is not None:
                    role, neg = rt
                    tested.append(role)
                    if not gate_roles:
                        errs.append("%s: 役の門が無い操作の流れが、役 %r で分かれる" % (here, role))
                    elif role not in gate_roles:
                        errs.append("%s: 流れが、役の門の roles %s に無い役 %r で分かれる" % (here, sorted(gate_roles), role))
                    elif len(gate_roles) == 1:
                        errs.append("%s: 役の門が許す役が %s だけなのに、流れが役で分かれる (もう片方に来る役が無い)" % (here, sorted(gate_roles)))
                    yes, no = live, live - {role}       # 「在る」の側: 複数の役を持つ人も来るので、絞らない (その役を持つ事だけが分かる)。「無い」の側: その役は来ない
                    has = {role}
                    walk(s.get("then") or [], (no if neg else has), here + ".then")
                    walk(s.get("else") or [], (has if neg else no), here + ".else")
                    continue
                walk(s.get("then") or [], live, here + ".then")
                walk(s.get("else") or [], live, here + ".else")
            elif s.get("op") in ("for", "while"):
                walk(s.get("do") or [], live, here + ".do")
            elif s.get("op") == "try":
                walk(s.get("do") or [], live, here + ".do")
                for ci, h in enumerate(s.get("catch") or []):
                    if isinstance(h, dict):
                        walk(h.get("do") or [], live, "%s.catch[%d]" % (here, ci))
                walk(s.get("else") or [], live, here + ".else")
            got = []
            calls({k_: v_ for k_, v_ in s.items()}, got)
            for key in got:
                if key in expr_roles and not (live and live <= expr_roles[key]):
                    errs.append("%s: 式 %s (roles %s) を、役 %s が着く所で呼ぶ" % (here, key, sorted(expr_roles[key]), sorted(live) if live else "(役の門が無い)"))

    walk(figure["main"]["steps"], set(gate_roles), "main")
    for p in figure.get("procs", []):
        walk(p.get("steps", []), set(gate_roles), "proc:%s" % p.get("name"))
    if expr_roles and not tested:
        errs.append("roles を宣言した式 %s が在るのに、流れが役で分かれない" % sorted(expr_roles))
    return errs


# ------------------------------------------------------------------ 許可の表 (G2)
def derive_allow(contract, exprno, common):
    """許可の表 = {式の番号: 引数の数}。契約の式の一覧と、式の番号の表 (key → 番号) と、共通の式から作る。binary は見ない。"""
    out = {}
    for e in contract["exprs"]:
        no = exprno.get(e["key"])
        if no is None:
            continue                                   # 番号を持たない式 (口が呼ばない) は、許さない
        out[int(no)] = len(e["args"])
    for e in common.get("exprs", []):
        out[int(e["no"])] = len(e["args"])
    return out


def allow_rows(mid, allow):
    """実行系の許可の表の行: (口の id u32, 式の番号 u16, 引数の数 u16) 8 byte。"""
    return b"".join(struct.pack("<IHH", mid, no, na) for no, na in sorted(allow.items()))


# ------------------------------------------------------------------ 検査の束
def _stage(fn):
    try:
        return fn()
    except aterm.Budget as exc:
        return UNMODELED, "道の上限: %s" % exc
    except aterm.NotModeled as exc:
        return UNMODELED, "読めない形: %s" % exc
    except Exception as exc:  # noqa: BLE001  (検査が例外 = 通さない)
        if isinstance(exc, KeyError):
            return ERROR, "a name is not found: %s (the flow or the mouth refers to something the contract does not declare?)" % str(exc)[:80]
        return ERROR, "%s: %s" % (type(exc).__name__, str(exc)[:160])


TIMES = None                      # 段ごとの時間 (秒) の集計。None = 測らない。`timing_start()` で {} にする (bled chain build --timing)


def timing_start():
    global TIMES
    TIMES = {}
    return TIMES


def timed(name, fn):
    """fn() を測って TIMES[name] に足す (測らない時は、そのまま流す)。"""
    if TIMES is None:
        return fn()
    t0 = time.perf_counter()
    try:
        return fn()
    finally:
        TIMES[name] = TIMES.get(name, 0.0) + time.perf_counter() - t0


def admit(it, ctx, only=None, budget=None):
    """it = dict(contract, figure, raw, names, exprno)。戻り = dict(ok, stages)。only = 段の名前の集合 (試験用: その段だけ流す)。"""
    c, f, raw, names, exprno = it["contract"], it["figure"], it["raw"], it["names"], it["exprno"]
    bud = budget or ctx.budget
    stages = []

    def run(name, fn):
        if only and name not in only:
            return
        t0 = time.perf_counter()
        st, msg = _stage(fn) if gate_on(name) else (OK, "")           # 段は、関門の登録の表 (GATES) に載っている名前でだけ流れる。試験用の誤り: 名前を CLOSE_FAULT に入れると、見ずに通す
        if TIMES is not None:
            TIMES[name] = TIMES.get(name, 0.0) + time.perf_counter() - t0
        stages.append((name, st, msg))

    def s_contract():
        mod, sch, com = CC, ctx.schema_rev2, ctx.common_rev2
        je = mod.validate(c, sch, sch)
        errs = [("J", p or "/", m) for p, m in je] if je else mod.semantic(c, com, False)
        if not errs and c.get("exprs"):
            # 式の番号: 番号の表 (exprno) は、契約の「番号 = expr_base + slot - 1」と丁度同じ。片方だけ変えると、DB の守りの番号がずれ (前の操作の帯にはみ出す)、
            # expr_base が null なら出し手は 10000 と読み、DB の守りの導入は止まる
            from bled.emit.emit import default_exprno
            if not isinstance(c.get("expr_base"), int) or isinstance(c.get("expr_base"), bool):
                errs = [("S40", "/expr_base", "式の番号の帯 expr_base が整数でない (%r)" % (c.get("expr_base"),))]
            elif exprno != default_exprno(c):
                errs = [("S40", "/exprs", "番号の表 %s が、契約の expr_base + slot - 1 %s と違う" % (json.dumps(exprno, sort_keys=True), json.dumps(default_exprno(c), sort_keys=True)))]
        return (NG, "; ".join("%s %s %s" % e for e in errs[:3])) if errs else (OK, "")

    flow_errs_box = [None]

    def s_flow():
        E, _I, _a = CF.check_pair(c, f, ctx.common, ctx.figure_schema)
        flow_errs_box[0] = E
        return (NG, "; ".join("%s %s %s" % e for e in E[:3])) if E else (OK, "")

    def s_inherit():
        hits = CI.scan(c, f, ctx.common, flow_errors=flow_errs_box[0])
        return (NG, "; ".join("%s %s" % (h["type"], h["at"]) for h in hits[:3])) if hits else (OK, "")

    def s_reemit():
        """出し直しの一致: 今の契約と流れから出し手で出し直した binary と、1 byte も違わない物だけを通す (道ごとの突き合わせ conform とは、独立の検査)。
        口の binary は、元 (契約・流れ・式の番号) の指紋を持つので、元のどの葉を変えても、出し直した binary が変わる。知らない欄は、形の検査が拒む。"""
        if "reemit" in CLOSE_FAULT:
            return OK, ""
        ok, msg = REEMIT.check(c, f, raw, exprno, ctx.common)
        return (OK, "") if ok else (NG, msg)

    main_info_box = [None]

    def s_conform():
        r = CONF.check(c, f, raw, names, exprno, ctx.common, budget=bud)
        if "main_info" in r:
            main_info_box[0] = r["main_info"]
        v = r["verdict"]
        if v == "ok":
            return OK, ""
        return (NG if v == "ng" else UNMODELED), ("" if v == "ng" else "読めない形: ") + "; ".join((r["errors"] or r["need"])[:2])      # (「読めない形」の頭で、断りの文の英語の見出しが付く)

    def s_audit_flow():
        r = AUD.check_flow(c, f, ctx.common, budget=bud)
        return {"ok": (OK, ""), "ng": (NG, "; ".join("(%s) %s" % v for v in r["viol"][:2])), "unmodeled": (UNMODELED, str(r.get("need")))}[r["verdict"]]

    # (audit_mouth の段 = 口の側の監査の検査は外した: 口の道は、conform が流れの道と 1 本ずつ突き合わせるので、流れの側の監査の検査 (audit_flow) と conform が、同じ物を止める。
    #  源の書き換え 11,928 件で、audit_mouth だけが止めた物 0・出し手に監査の誤りを入れた版 3 種 × 14 操作で、conform が全部止め、audit_mouth だけが止めた物 0)

    def s_gates():
        errs = gate_match(c, f, ctx.common)
        if errs:
            return NG, "; ".join(errs[:3])
        # 式の roles は、式を呼ぶ所で、出し手が契約から出す確かめが強制する (bled.flow.roleguard)。流れの役の分かれの形は、合否を決めない。
        # role_match は、親切の警告だけ (流れが、ある役では必ず 403 に成る式を呼んでいる): 関門の登録の表には無い
        warn = role_match(c, f)
        return OK, ("warning (not a refusal; the role check before each call decides): " + "; ".join(warn[:3])) if warn else ""

    # (allow の段は外した: binary の式の表が、契約に無い式・違う引数の数を持つ事は、conform が同じ物を止める。出し手に誤りを入れた版 23 操作 × 2 種で、2 つの段が止める物は同じだった)

    def s_route():
        """契約の経路の、最初の「{」より後の固定の部分の全部を、口が比べている事 (conform は、口が比べる文字列が契約に在る向きだけを見る)。
        出し手が、経路の最後の固定の部分を比べない binary を出す誤りは、この段だけが止める (出し直しの一致は、同じ出し手で出し直すので通る)。"""
        mi = main_info_box[0] if main_info_box[0] is not None else lift_bin.Mouth(raw, names, exprno).main_info()
        after = re.split(r"\{[^}]*\}", c["trigger"].get("path", ""))[1:]
        miss = [p for p in after if p and not any(x == p or x.rstrip("/") == p.rstrip("/") for x in mi["literals"])]
        return (NG, "契約の経路の固定の部分 %s を、口が比べていない" % miss) if miss else (OK, "")

    def s_facts():
        """土台の事実 (base_facts.json) と、契約の文の突き合わせ: 入力の検査の枝 (by = input・built) の状態 code は、共有の部品が返す物と同じ。"""
        want = BASE_FACTS["input_error_status"]
        bad = [(b["key"], b.get("status")) for b in c["branches"] if b.get("by") == "input" and b.get("built") and b.get("status") != want]
        if bad:
            return NG, "入力の検査の枝の状態 code が、土台の返す %s と違う: %s" % (want, bad)
        return OK, ""

    run("contract", s_contract)
    run("flow", s_flow)
    run("inherit", s_inherit)
    run("reemit", s_reemit)
    run("conform", s_conform)
    run("audit_flow", s_audit_flow)
    run("gates", s_gates)
    run("route", s_route)
    run("facts", s_facts)
    return dict(ok=all(st == OK for _n, st, _m in stages) and len(stages) == len(STAGES if not only else only), stages=stages)


# ------------------------------------------------------------------ 全体の図の口 (G8)
def run_whole(contracts, whole_cmd, universe=None, say=None):
    """全体の図の検査。whole_cmd = None (図が無い) か、図の file 4 つの入った dir。
    戻り = (状態, 文)。図が無い時は absent と「図が無い」を返す (黙って通さない)。図が読めない・形が違う時は error (通さない)。"""
    from bled.i18n import t
    if not whole_cmd:
        return ABSENT, t("no figures: the whole-figure check was not run", "図が無い (全体の図の検査は流していない)")
    from bled.figures import whole
    st, lines = whole.check_dir(whole_cmd, contracts, universe=universe)
    bad = [x for x in lines if not x.startswith("OK")]
    note = "; ".join(bad)[:300] or t("all contracts fit the 4 figure rules", "全部の契約が、図の決まり 4 つに合う")
    if st != "ok" and say is not None:                    # 落ちた理由 (規則の名前と場所) を、figures check と同じ行で出す
        for x in bad:
            say(x)
    return {"ok": OK, "ng": NG}.get(st, ERROR), note


# ------------------------------------------------------------------ 載せる集まりの組み立て
def sha(b):
    return hashlib.sha256(b).hexdigest()


SINCE_FAULT = set()               # 試験用の誤り: 単位の指紋から、その部分 (contract・figure・raw・exprno・names) を外す = 変わったのに「同じ」と見て飛ばす


def unit_hash(it):
    """1 つの口の単位 (契約・流れ・口の binary・式の番号・部品の名前) の指紋。検査が読む物の全部。"""
    h = hashlib.sha256()
    for k in ("contract", "figure", "exprno", "names"):
        if k not in SINCE_FAULT:
            h.update(json.dumps(it[k], ensure_ascii=False, sort_keys=True).encode("utf-8"))
    if "raw" not in SINCE_FAULT:
        h.update(it["raw"])
    return h.hexdigest()


def checker_fp(ctx):
    """検査の道具そのもの (共通の表・形の表・検査の source) の指紋。変われば、前の結果は使わない。"""
    h = hashlib.sha256()
    for o in (ctx.common, ctx.schema_rev2, ctx.figure_schema):
        h.update(json.dumps(o, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8"))
    base = Path(__file__).resolve().parent.parent
    for rel in checker_files():                               # package の木の全部の file (拡張子に依らない: 検査が読む data = base_facts.json・common.json・schema も、code も)
        h.update(rel.encode("utf-8"))
        h.update((base / rel).read_bytes())
    return h.hexdigest()


def checker_files():
    """検査の道具の指紋に入れる file (package の根からの相対 path・並びは決まっている)。package の木の全部 (__pycache__ と、見本の写し data/examples を除く)。"""
    base = Path(__file__).resolve().parent.parent
    out = []
    for f in base.rglob("*"):
        rel = f.relative_to(base).as_posix()
        if f.is_file() and "__pycache__" not in rel and not rel.startswith("data/examples/"):
            out.append(rel)
    return sorted(out)


def _since_key(create=False):
    """The key that tags the since record. It lives outside the store (BLED_HOME or ~/.bled), so whoever can only change a store cannot make a valid tag.
    Without the key nothing is reused (everything is re-checked)."""
    import os
    d = Path(os.environ.get("BLED_HOME") or (Path.home() / ".bled"))
    p = d / "chain.key"
    try:
        if p.is_file() and p.stat().st_size >= 32:
            return p.read_bytes()
        if not create:
            return None
        d.mkdir(parents=True, exist_ok=True)
        k = os.urandom(32)
        p.write_bytes(k)
        return k
    except OSError:
        return None


def unit_tag(key, cid, unit, cfp):
    import hmac
    return hmac.new(key, json.dumps([cid, unit, cfp]).encode("utf-8"), hashlib.sha256).hexdigest()


def load_since(since, ctx, _cfp=None):
    """前の束 (build_store の出力) の、契約 id → 単位の指紋。検査の道具が違う・読めない時は、空 (全部を当て直す)。"""
    try:
        meta = json.loads((Path(since) / "STORE.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    cfp = _cfp if _cfp is not None else checker_fp(ctx)
    if not isinstance(meta, dict) or meta.get("checker_fp") != cfp:
        return {}
    key = _since_key()
    if key is None or not isinstance(meta.get("mouths"), list):
        return {}
    import hmac
    out = {}
    for m in meta["mouths"]:                                    # (SINCE_FAULT "tag" = a test-only fault that trusts untagged records)
        if "tag" in SINCE_FAULT and isinstance(m, dict) and isinstance(m.get("unit"), str) and isinstance(m.get("id"), str):
            out[m["id"]] = m["unit"]
            continue
        # a record without a valid tag (edited, forged, or made on another machine) is not trusted
        if isinstance(m, dict) and isinstance(m.get("unit"), str) and isinstance(m.get("id"), str) and isinstance(m.get("tag"), str)                 and hmac.compare_digest(m["tag"], unit_tag(key, m["id"], m["unit"], meta["checker_fp"])):
            out[m["id"]] = m["unit"]
    return out


def lib_check(lib_raw):
    """共有の部品 (lib.blex) の、作り直しの一致: 今の package の source から作り直した部品と、1 byte も違わない物だけを通す。戻り = (状態, 文)。
    口の binary は、部品の手続きを番号で呼ぶので、部品が違えば、違う物が動く。口の「出し直しの一致」と同じ作り (束に入れる時と、封の時の両方で呼ぶ)。"""
    if "lib" in CLOSE_FAULT:
        return OK, ""
    from bled.emit import emit as _E
    from bled.i18n import t
    want = _E.real_lib()[0]
    raw = bytes(lib_raw)
    if raw == want:
        return OK, ""
    return NG, t("the shared library (lib.blex) differs from the one built from this package's source (given %d bytes, built %d bytes, first differing offset %d) [fix: run `bled lib build --out lib.blex` with this package and pass that file]",
                 "共有の部品 (lib.blex) が、今の package の source から作り直した物と違う (渡された物 %d byte・作り直し %d byte・最初に違う番地 %d) [直し方: この package で `bled lib build --out lib.blex` を流し、その file を渡す]") % (
        len(raw), len(want), REEMIT.first_diff(raw, want))


def build_store(items, out_dir, ctx, lib_raw, whole_cmd=None, budget=None, admit_fn=None, shared=None, since=None, *, cache_tags=True, exclusive=False):
    """items = [dict(op, contract, figure, raw, names, exprno)]。入れてよい口だけを out_dir に書く。
    戻り = dict(ok, admitted [op], rejected [(op, 段, 文)], whole, store, reused, rechecked)。全体の図の検査が落ちたら ok = False (何も書かない)。
    共有の部品が、今の package から作り直した物と違う時は、ok = False (何も書かない。理由は lib と whole の note・標準 error)。
    since = 前の束の dir: 単位の指紋が前と同じ口は、前の結果 (通った) を使い、検査を流さない。変わった・増えた口だけを流す。全体の図の検査は、毎回流す (口の数に依らず数 ms)。"""
    if shared:
        raise ValueError("shared mouths (binaries without a contract) cannot be bundled: there is no source to re-emit them from")
    lst, lmsg = timed("lib", lambda: lib_check(lib_raw))
    if lst != OK:
        print("refused: " + lmsg, file=sys.stderr)
        return dict(ok=False, admitted=[], rejected=[("(lib.blex)", [("lib", lst, lmsg)])], whole=dict(status=ERROR, note=lmsg), lib=dict(status=lst, note=lmsg), store=str(out_dir), reused=0, rechecked=0)
    adm = admit_fn or admit
    out = Path(out_dir)
    admitted, rejected, results = [], [], {}
    admitted_by_mid: dict[int, dict] = {}
    admitted_ops: set[str] = set()
    cfp = checker_fp(ctx)
    prev = load_since(since, ctx, _cfp=cfp) if since else {}
    units, reused = {}, 0
    valid_contracts = []
    from bled.figures import wf_rules
    from bled.chain import onemap as ONEMAP
    # 1 対 1 の対応の表: 操作の名前 ⇄ 契約の id ⇄ 経路 ⇄ 口の id。1 対 1 でない物は、両方とも入れない (並べ方で勝つ方が変わらない様に)
    shaped = [it for it in items if not wf_rules.contract_shape_error(it.get("contract"))]
    one_clash = {id(shaped[i]): why_ for i, why_ in ONEMAP.clashes(shaped).items()} if gate_on("onemap") else {}
    for it in items:
        why = wf_rules.contract_shape_error(it.get("contract"))          # a contract of the wrong shape is refused with a reason, not with an exception
        if why:
            rejected.append((it.get("op"), [("contract", NG, why)]))
            continue
        valid_contracts.append(it["contract"])
        if id(it) in one_clash:
            rejected.append((it.get("op"), [("onemap", NG, one_clash[id(it)][0])]))
            continue
        uh = unit_hash(it)
        units[it["op"]] = uh
        if prev.get(it["contract"]["id"]) == uh:
            r = dict(ok=True, stages=[("(same as the previous bundle)", OK, "")])
            reused += 1
        else:
            r = adm(it, ctx, budget=budget)
        results[it["op"]] = r
        if r["ok"]:                                              # (口の id・契約の id・経路・名前の重なりは、上の 1 対 1 の表が、両方とも落としている)
            admitted.append(it)
        else:
            bad = [(n, st, m) for n, st, m in r["stages"] if st != OK]
            rejected.append((it["op"], bad or [("(段が足りない)", ERROR, "")]))
    def say(line):
        from bled import messages as M
        print(M.say(line), file=sys.stderr)
    if whole_cmd and gate_on("whole_op"):
        # 全体の図と合わない操作 (図に無い操作・図の決まりに合わない契約) は、鎖の段で、その操作を名指しして断る (入れた後に、封で止めるのでなく)
        from bled.figures import whole as _WH
        _st, _lines = timed("whole", lambda: _WH.check_dir(whole_cmd, [a["contract"] for a in admitted]))
        per = {}
        for ln in _lines:
            p_ = ln.split(" ", 3)
            if len(p_) >= 3 and p_[0] == "NG":
                per.setdefault(p_[1], []).append(ln)
        for a in list(admitted):
            if a["contract"]["id"] in per:
                admitted.remove(a)
                rejected.append((a["op"], [("whole", NG, "; ".join(per[a["contract"]["id"]][:2]))]))
    wst, wmsg = timed("whole", lambda: run_whole([a["contract"] for a in admitted], whole_cmd, universe=valid_contracts, say=say))
    if not gate_on("whole"):
        wst, wmsg = OK, ""
    # 断った物が 1 つでも在れば、組み立ては「良くない」(束を書かない): 断られた口を抜いた束が、黙って出来上がらない
    res = dict(ok=wst in (OK, ABSENT) and (not rejected or not gate_on("rejected")), admitted=[a["op"] for a in admitted], rejected=rejected, whole=dict(status=wst, note=wmsg), store=str(out), reused=reused, rechecked=len(items) - reused)
    if not res["ok"]:
        return res
    out.mkdir(parents=True, exist_ok=not exclusive)
    meta, pack, name_tabs, name_idx = [], [], [], {}
    key = _since_key(create=True) if cache_tags else None
    allow_buf = bytearray()
    for a in sorted(admitted, key=lambda x: mouth_id(x["raw"])):
        mid = mouth_id(a["raw"])
        allow = derive_allow(a["contract"], a["exprno"], ctx.common)
        allow_buf += allow_rows(mid, allow)
        name = "m%08x" % mid
        nk = json.dumps(a["names"], sort_keys=True)
        if nk not in name_idx:                                # 共有の部品の名前の表は、口ごとに同じ物なので 1 つだけ持つ
            name_idx[nk] = len(name_tabs)
            name_tabs.append(a["names"])
        pack.append(dict(name=name, contract=a["contract"], figure=a["figure"], exprno=a["exprno"], names=name_idx[nk], raw=a["raw"].hex()))
        meta.append(dict(name=name, mid=mid, op=a["op"], id=a["contract"]["id"], sha256=sha(a["raw"]), unit=units[a["op"]], tag=(unit_tag(key, a["contract"]["id"], units[a["op"]], cfp) if key else None), method=a["contract"]["trigger"].get("method"), path=a["contract"]["trigger"].get("path")))
    allow_all = bytes(allow_buf)
    # 口の一式は、1 つの file (口ごとに 5 file 書くと、store が大きい時に、書く・読み戻すの時間が口の数より速く伸びる)
    timed("store_write", lambda: (out / "store.pack.json").write_text(json.dumps(dict(names=name_tabs, mouths=pack), ensure_ascii=False, sort_keys=True), encoding="utf-8"))
    (out / "lib.blex").write_bytes(lib_raw)
    figs_out = out / "figures"                                  # 通した全体の図を store に写す: 判を押す道具が、これを当て直す (図が無い束には封をしない)
    if whole_cmd:
        figs_out.mkdir(exist_ok=True)
        for k in ("org", "relation", "correlation", "dependency"):
            from bled.figures import whole as _WHC          # 図は、並びの正規形の byte で写す (要素の並びだけが違う図は、同じ store・同じ封の記録に成る)
            (figs_out / (k + ".json")).write_bytes(_WHC.canonical((Path(whole_cmd) / (k + ".json")).read_bytes()))
        if (Path(whole_cmd) / "world.json").is_file():           # 世界の契約 (文章の側の、世界に 1 つの値) も、一緒に写す: 封の時に、同じ対の比べを流し直す
            (figs_out / "world.json").write_bytes((Path(whole_cmd) / "world.json").read_bytes())
        elif (figs_out / "world.json").is_file():
            (figs_out / "world.json").unlink()
    elif figs_out.is_dir():
        import shutil
        shutil.rmtree(figs_out)
    if (out / "shared").is_dir():                               # 契約を持たない binary (共有の口) は、束に入らない (出し直せる正本が無い)。前の store に残っていれば、消す
        import shutil
        shutil.rmtree(out / "shared")
    (out / "allow.bin").write_bytes(allow_all)
    (out / "STORE.json").write_text(json.dumps(dict(mouths=meta, checker_fp=cfp, lib_sha256=sha(lib_raw), allow_sha256=sha(allow_all), whole=res["whole"]), ensure_ascii=False, indent=1), encoding="utf-8")
    return res


# ------------------------------------------------------------------ 材料の読み込み
def load_mouth_dir(d):
    d = Path(d)
    return dict(op=d.name, contract=json.loads((d / "pair.contract.json").read_text(encoding="utf-8")), figure=json.loads((d / "pair.figure.json").read_text(encoding="utf-8")),
                raw=(d / "build" / "mouth.blex").read_bytes(), names=json.loads((d / "build" / "lib.blex.names").read_text(encoding="utf-8")),
                exprno=json.loads((d / "exprno.json").read_text(encoding="utf-8")))


def load_all(root, only=None):
    root = Path(root)
    return [load_mouth_dir(d) for d in sorted(root.iterdir()) if d.is_dir() and (d / "pair.contract.json").exists() and (not only or d.name in only)]
