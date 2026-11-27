# -*- coding: utf-8 -*-
"""mutate_bin.py — 口の binary (BLEX 3) を、data として編集する部品 (線 V1・V4 の為)。実行はしない。

編集は 2 種類:
  (b) 挙動を変える編集 = 誤り (条件を逆にする・繰り返しの端・応答の欄の名前・式の引数の取り違え・比べる定数・if の 2 つの側の入れ替え・答えの置き場)
  (a) 挙動を変えない書き直し (何もしない命令を足す・同じ意味の別の命令に替える・定数を計算に割る・積む順を替えて SWAP・DUP を局所の出し入れに替える)
どの編集も、頭の指紋 (SHA-256) を付け直す (指紋の検査で落ちる、を数えない為)。飛び先は、命令を足しても崩れないように、命令そのものを指して持つ。
"""
from __future__ import annotations

import json
import struct

from bled.blex import blex

CMP_LIBS = ("v_eq", "v_ne", "v_lt", "v_le", "v_gt", "v_ge")
JUMPS = ("JMP", "JZ", "JNZ", "PCALL")


class Prog:
    """命令の列を、編集しやすい形で持つ。items = [[名前, operand, 飛び先の命令 (か None)]]。"""

    def __init__(self, raw, lib_names):
        self.bx = blex.Blex(raw)
        self.names = [x[0] for x in lib_names]
        ins = self.bx.ins
        self.items = [[n, a, None] for _pc, n, a in ins]
        at = {pc: i for i, (pc, _n, _a) in enumerate(ins)}
        for it, (_pc, n, a) in zip(self.items, ins):
            if n in JUMPS:
                it[2] = self.items[at[a[0]]]
        self.data = bytearray(self.bx.data)
        self.first_proc = next((i for i, it in enumerate(self.items) if it[0] == "PROC"), len(self.items))

    def lib(self, i):
        it = self.items[i]
        return self.names[it[1][0]] if it[0] == "LCALL" else None

    def proc_range(self, i):
        """位置 i を含む手続きの [頭, 終わり)。"""
        s = i
        while s > 0 and self.items[s][0] != "PROC":
            s -= 1
        e = i + 1
        while e < len(self.items) and self.items[e][0] != "PROC":
            e += 1
        return s, e

    def build(self):
        pcs, pc = {}, 0
        for it in self.items:
            pcs[id(it)] = pc
            pc += blex.ins_len(it[0])
        out = []
        for n, a, tg in self.items:
            out.append((n, (pcs[id(tg)],)) if tg is not None else (n, a))
        return blex.rebuild(self.bx, code=blex.encode(out), data=bytes(self.data))

    # ---- data ----
    def u32(self, addr):
        o = addr - self.bx.L
        if 0 <= o and o + 4 <= len(self.data):
            return struct.unpack_from("<I", self.data, o)[0]
        return None

    def const_kind(self, addr):
        t = self.u32(addr)
        return {3: "int", 5: "str"}.get(t)

    def str_of(self, addr):
        ln, p = self.u32(addr + 4), self.u32(addr + 8)
        o = p - self.bx.L
        return bytes(self.data[o:o + ln]).decode("utf-8", "replace")


def _carried(p, i):
    """例外の見張り i を外しても、次の見張りが、同じ受け口へ運ぶだけか (その間に、式・手続き・method・入れ物への書き込みを 1 つも呼ばない)。
    その時は、外しても挙動が変わらないので、編集の場所にしない。間に呼び出しが在る場所だけを残す
    (図が言う区切りで例外を見ない口。挙動が変わるかは、間の部品が例外の後に何をするかに依る)。"""
    it = p.items
    k, event = i + 1, False
    while k < len(it):
        x = it[k]
        if x[0] == "JNZ" and x[2] is it[i][2] and it[k - 1][0] == "LD32":
            return not event
        if x is it[i][2] or x[0] in ("PRET", "PROC"):
            return True                                         # 次の見張りの前に、try の中身が終わる (変わるかを、命令の列だけでは言えないので、入れない)
        lb = p.lib(k)
        if x[0] == "PCALL" or (lb and (lb.startswith(("x_", "m_")) or lb in ("app_err", "app_err0", "rt_raise", "v_setitem", "verr_add", "verr_flush"))):
            event = True
        k += 1
    return True


def reachable(p):
    """頭から辿り着ける命令 (位置の集合)。辿り着けない命令 (飛んだ直後の、誰も指さない命令) への編集は、挙動を変えない。"""
    it = p.items
    pos = {id(x): i for i, x in enumerate(it)}
    seen, todo = set(), [0] + [i for i, x in enumerate(it) if x[0] == "PROC"]
    while todo:
        i = todo.pop()
        while i < len(it) and i not in seen:
            seen.add(i)
            nm = it[i][0]
            if nm in ("JZ", "JNZ"):
                todo.append(pos[id(it[i][2])])
            elif nm == "JMP":
                todo.append(pos[id(it[i][2])])
                break
            elif nm in ("PRET", "RESP", "RESPDB"):
                break
            i += 1
    return seen


def same_arms(p, i):
    """分かれ i の 2 つの側が、同じ命令の列で始まり、同じ所で終わるか (向きを逆にしても、挙動が同じ)。飛び先が次の命令 (中身の無い if) も同じ扱い。"""
    it = p.items
    pos = {id(x): k for k, x in enumerate(it)}
    j = pos[id(it[i][2])]
    if j == i + 1:
        return True

    def run(k):
        out = []
        # 頭の「例外の印を見て飛ぶ」3 命令 (PUSH LIBL+8; LD32 0; JNZ) は、比べる前に飛ばす
        while k + 2 < len(it) and it[k][0] == "PUSH" and it[k][1] == (p.bx.L + 8,) and it[k + 1][0] == "LD32" and it[k + 2][0] == "JNZ":
            k += 3
        while k < len(it) and len(out) < 12:
            x = it[k]
            out.append((x[0], x[1] if x[2] is None else pos[id(x[2])]))
            if x[0] in ("JMP", "JZ", "JNZ", "PRET"):
                break
            k += 1
        return out
    a, b = run(i + 1), run(j)
    return bool(a) and a == b and a[-1][0] in ("JMP", "PRET")


def sites(p, kind, covered=None):
    """編集できる場所の一覧 (手続きの中だけ)。挙動が変わらない事が、命令の列だけで分かる場所 (辿り着けない命令・2 つの側が同じ分かれ) は外す。
    covered (検査が、元の口で流した命令の pc の集合) を渡すと、検査が流していない命令 (定数の条件で届かない側 等) も外す。"""
    out = _sites(p, kind)
    if covered is not None:
        pcs, pc = [], 0
        for x in p.items:
            pcs.append(pc)
            pc += blex.ins_len(x[0])
        out = [i for i in out if pcs[i] in covered]
    if kind in ("nop", "pushsplit", "jzexpand", "commute", "dupexpand"):
        return out
    live = reachable(p)
    out = [i for i in out if i in live]
    if kind in ("cond", "armswap"):
        out = [i for i in out if not same_arms(p, i)]
    return out


def _sites(p, kind):
    it, out = p.items, []
    n = len(it)
    for i in range(p.first_proc, n):
        nm = it[i][0]
        if kind == "cond" and nm in ("JZ", "JNZ") and i >= 1:
            prev = it[i - 1]
            if prev[0] == "EQZ" or (prev[0] == "LCALL" and (p.lib(i - 1) in CMP_LIBS or p.lib(i - 1) in ("v_is_none", "v_truthy", "v_in", "v_isinstance"))):
                out.append(i)
        elif kind == "loopflip" and nm == "JZ" and i >= 1 and it[i - 1][0] == "LTU":
            out.append(i)
        elif kind == "loopswap" and nm == "JZ" and i >= 3 and it[i - 1][0] == "LTU":
            top, bk = it[i - 3], it[i][2]
            e = next(k for k in range(n) if it[k] is bk)
            if any(it[k][0] == "JMP" and it[k][2] is top for k in range(i + 1, e)):
                out.append(i)
        elif kind == "chkdrop" and nm == "JNZ" and i >= 2 and it[i - 1][0] == "LD32" and it[i - 2][0] == "PUSH" and it[i - 2][1] == (p.bx.L + 8,):
            tg = it[i][2]
            j = next(k for k in range(n) if it[k] is tg)
            if j + 1 < n and it[j][0] == "PUSH" and it[j][1] == (p.bx.L + 8,) and it[j + 1][0] == "LD32" and not _carried(p, i):
                out.append(i)                                   # try の受け口へ飛ぶ、例外の見張りで、直前の文が手続きを呼ぶ物 (外すと、呼んだ先の拒否を受け口が受けない)。
                                                                # 直前の文が何も起こさない見張りは、外しても、次の見張りが同じ受け口へ運ぶ (挙動が変わらない) ので、入れない
        elif kind == "loop0" and nm == "PUSH" and it[i][1] == (0,) and i + 3 < n and it[i + 1][0] == "LSET" and it[i + 2][0] == "LGET" and p.lib(i + 3) == "v_list_len":
            out.append(i)
        elif kind == "loopstep" and nm == "PUSH" and it[i][1] == (1,) and i + 2 < n and it[i + 1][0] == "ADD" and it[i + 2][0] == "LSET" and i >= 1 and it[i - 1][0] == "LGET" and it[i - 1][1] == it[i + 2][1]:
            out.append(i)
        elif kind == "field" and nm == "PUSH" and i >= 1 and it[i - 1][0] == "DUP" and p.const_kind(it[i][1][0]) == "str":
            # dict の key (DUP の直後の文字列の定数で、その後の最初の入れ物の操作が v_dset)
            k, depth = i + 1, 0
            while k < n and it[k][0] not in ("PROC", "PRET"):
                lb = p.lib(k)
                if lb in ("v_dict", "v_list"):
                    depth += 1
                if lb in ("v_dset", "v_push", "v_concat"):
                    if depth == 0:
                        if lb == "v_dset":
                            out.append(i)
                        break
                    if lb != "v_concat":
                        pass
                if lb == "v_dset" and depth > 0:
                    pass
                k += 1
                if k - i > 12:
                    break
        elif kind == "argswap" and nm == "DUP" and i + 5 < n and it[i + 3][0] == "DUP" and p.lib(i + 2) == "v_push" and p.lib(i + 5) == "v_push" \
                and it[i + 1][0] in ("PUSH", "LGET") and it[i + 4][0] in ("PUSH", "LGET") and (it[i + 1][0], it[i + 1][1]) != (it[i + 4][0], it[i + 4][1]):
            # その一覧が、式の呼び出し (x_exec / x_rows) の引数か
            k = i + 6
            while k < n and it[k][0] == "DUP" and k + 2 < n and p.lib(k + 2) == "v_push":
                k += 3
            j = k
            while j < n and j < k + 4 and p.lib(j) not in ("x_exec", "x_rows"):
                j += 1
            if j < n and p.lib(j) in ("x_exec", "x_rows"):
                out.append(i)
        elif kind == "cmpconst" and nm == "PUSH" and i + 1 < n and p.lib(i + 1) in CMP_LIBS and p.const_kind(it[i][1][0]) == "int":
            out.append(i)
        elif kind == "armswap" and nm == "JZ":
            tg = it[i][2]
            j = next(k for k in range(n) if it[k] is tg)
            if j > i + 2 and it[j - 1][0] == "JMP":
                e = next(k for k in range(n) if it[k] is it[j - 1][2])
                if e > j and not any(x[0] in ("PROC",) for x in it[i:e]):
                    out.append(i)
        elif kind == "retslot" and nm == "LSET" and i + 1 < n and it[i + 1][0] == "JMP":
            # s_ret: 値を「戻り値の局所」に置いて、終わりへ飛ぶ。終わり = LGET 同じ局所; PRET
            tg = it[i + 1][2]
            j = next(k for k in range(n) if it[k] is tg)
            if j + 1 < n and it[j][0] == "LGET" and it[j][1] == it[i][1] and it[j + 1][0] == "PRET" and not (it[i - 1][0] == "PUSH" and it[i - 1][1] == (p.bx.L + 64,)):
                out.append(i)                                   # None を返す所は外す (置き場を変えても、答えが同じ = 挙動を変えない編集になる)
        elif kind == "status" and nm == "PUSH" and 400 <= it[i][1][0] <= 599:
            k = i + 1
            while k < n and k < i + 40 and p.lib(k) not in ("app_err", "app_err0"):
                if it[k][0] in JUMPS or it[k][0] == "PROC":
                    k = n
                    break
                k += 1
            if k < n and p.lib(k) in ("app_err", "app_err0"):
                out.append(i)
        elif kind in ("nop", "pushsplit") and nm == "PUSH":
            out.append(i)
        elif kind == "jzexpand" and nm == "JZ":
            out.append(i)
        elif kind == "commute" and nm in ("PUSH", "LGET") and i + 1 < n and it[i + 1][0] in ("PUSH", "LGET"):
            out.append(i)
        elif kind == "dupexpand" and nm == "DUP":
            out.append(i)
    return out


def free_local(p, i):
    s, e = p.proc_range(i)
    used = {it[1][0] for it in p.items[s:e] if it[0] in ("LGET", "LSET")}
    for k in range(31, 0, -1):
        if k not in used:
            return k
    return None


def apply(p, kind, i, rng):
    """編集を 1 つ入れる。戻り = 何をしたかの文 (入れられなければ None)。"""
    it = p.items
    if kind == "cond":
        it[i][0] = "JNZ" if it[i][0] == "JZ" else "JZ"
        return "分かれの向きを逆にする (%s → %s)" % ("JZ" if it[i][0] == "JNZ" else "JNZ", it[i][0])
    if kind == "loopflip":
        it[i][0] = "JNZ"
        return "繰り返しに入る・入らないを逆にする"
    if kind == "loopswap":
        top, bk = it[i - 3], it[i][2]
        e = next(k for k in range(len(it)) if it[k] is bk)
        for k in range(i + 1, e):
            if it[k][0] == "JMP" and it[k][2] is top:
                it[k][2] = bk                                   # 中身を 1 回通ったら、頭へ戻らずに出る
        it[i][0] = "JNZ"
        return "繰り返しの中身を、回す物が空の時にだけ 1 回通す (在る時は通さない)"
    if kind == "chkdrop":
        it[i][0], it[i][1], it[i][2] = "DROP", (), None
        return "try の中の、例外の見張りを 1 つ外す (その区切りで起きた例外を、受け口が受けない)"
    if kind == "loop0":
        it[i][1] = (1,)
        return "繰り返しの始まりの位置を 0 から 1 にする (最初の 1 つを飛ばす)"
    if kind == "loopstep":
        it[i][1] = (2,)
        return "繰り返しの進み方を 1 から 2 にする (1 つ置きに飛ばす)"
    if kind == "field":
        cur = it[i][1][0]
        others = sorted({it[k][1][0] for k in _sites(p, "field")} - {cur})
        others = [a for a in others if p.str_of(a) != p.str_of(cur)]
        if not others:
            return None
        new = rng.choice(others)
        it[i][1] = (new,)
        return "応答の欄の名前を取り違える (%r → %r)" % (p.str_of(cur), p.str_of(new))
    if kind == "argswap":
        a, b = it[i + 1], it[i + 4]
        (a[0], a[1], a[2]), (b[0], b[1], b[2]) = (b[0], b[1], b[2]), (a[0], a[1], a[2])
        return "式の引数の 2 つを取り違える"
    if kind == "cmpconst":
        addr = it[i][1][0]
        o = addr - p.bx.L
        v = struct.unpack_from("<I", p.data, o + 8)[0]
        struct.pack_into("<I", p.data, o + 8, (v + 1) & 0xFFFFFFFF)
        return "比べる定数を 1 ずらす (%d → %d)" % (v, v + 1)
    if kind == "armswap":
        n = len(it)
        tg = it[i][2]
        j = next(k for k in range(n) if it[k] is tg)
        jmp = it[j - 1]
        e = next(k for k in range(n) if it[k] is jmp[2])
        then_body, else_body = it[i + 1:j - 1], it[j:e]
        if not then_body or not else_body:
            return None
        p.items = it[:i + 1] + else_body + [jmp] + then_body + it[e:]
        p.items[i][2] = then_body[0]
        return "if の 2 つの側を入れ替える (then の中身と else の中身)"
    if kind == "retslot":
        k = free_local(p, i)
        if k is None:
            return None
        it[i][1] = (k,)
        return "答えの置き場を変える (戻り値の局所 → 別の局所 %d。計算は同じ)" % k
    if kind == "status":
        it[i][1] = (it[i][1][0] + 1,)
        return "拒否の状態 code を 1 ずらす"
    if kind == "nop":
        p.items = it[:i] + [["PUSH", (rng.randrange(1, 1 << 16),), None], ["DROP", (), None]] + it[i:]
        return "何もしない命令 (PUSH・DROP) を足す"
    if kind == "jzexpand":
        it[i][0] = "JNZ"
        eqz = ["EQZ", (), None]
        for x in it:
            if x[2] is it[i]:
                x[2] = eqz                                     # この JZ へ飛んで来る命令は、足した EQZ から入る
        p.items = it[:i] + [eqz] + it[i:]
        return "JZ を、EQZ + JNZ (同じ意味) に替える"
    if kind == "pushsplit":
        v = it[i][1][0]
        a = rng.randrange(0, v + 1) if v else 0
        new = [["PUSH", (a,), None], ["PUSH", (v - a,), None], ["ADD", (), None]]
        # 元の PUSH を指して飛んで来る命令が在れば、新しい列の頭を指すように直す
        for x in it:
            if x[2] is it[i]:
                x[2] = new[0]
        p.items = it[:i] + new + it[i + 1:]
        return "定数 %d を、%d + %d の計算に割る" % (v, a, v - a)
    if kind == "commute":
        if any(x[2] is it[i + 1] for x in it):
            return None
        it[i], it[i + 1] = it[i + 1], it[i]
        # 入れ替えた先頭を指す飛び先は、そのまま (同じ命令を指す)。順を戻す SWAP を足す
        first = it[i]
        for x in it:
            if x[2] is it[i + 1]:
                x[2] = first
        p.items = it[:i + 2] + [["SWAP", (), None]] + it[i + 2:]
        return "2 つの値を積む順を替えて、SWAP で戻す"
    if kind == "dupexpand":
        k = free_local(p, i)
        if k is None:
            return None
        new = [["LSET", (k,), None], ["LGET", (k,), None], ["LGET", (k,), None]]
        for x in it:
            if x[2] is it[i]:
                x[2] = new[0]
        p.items = it[:i] + new + it[i + 1:]
        return "DUP を、局所 %d への出し入れ (同じ意味) に替える" % k
    raise ValueError(kind)


def mutate(raw, lib_names, kind, rng, which=None):
    """戻り = (新しい binary, 何をしたか, 場所) か None。"""
    p = Prog(raw, lib_names)
    ss = sites(p, kind)
    if not ss:
        return None
    i = ss[which % len(ss)] if which is not None else rng.choice(ss)
    what = apply(p, kind, i, rng)
    if what is None:
        return None
    new = p.build()
    if new == raw:
        return None
    return new, what, i
