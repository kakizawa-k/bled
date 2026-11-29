# -*- coding: utf-8 -*-
"""図 → 契約の決まり 4 つの検査 (WF4)。汎用の部分: 製品の語を持たない。

  R1 組織図: どの契約も、木の葉の塊のちょうど 1 つに入る (契約の塊 = 図の口の塊。葉。`unassigned` = 無い)
  R2 関係図: 契約の式が触る表は、自分の塊が持つ表か、関係図が「書いてよい」「読んでよい」と言う塊の表だけ
  R3 相関図: 契約の外へ出る宛先は、相関図の外の相手の一覧に在る
  R4 依存関係図: 契約が積む仕事の鎖が、図の鎖に在り、輪が無く、上限の内

`skip` = 外す条件の名前の集合 (検査の変異の試験用。空なら本物)。
契約の形の前提 (契約の FORM.md): exprs[].reads / writes (表の名前・schema 付きでよい)・egress[].dest (外の相手の番号)・enqueues[].job (仕事の id)・trigger.method / path・block。
**前提 (依頼者に確かめる事)**: 契約の egress[].dest の番号は、相関図の party の id と同じ、enqueues[].job は、依存関係図の task の id と同じ。
"""
from __future__ import annotations

from collections import defaultdict

CONDS = ["R1_exists", "R1_leaf", "R1_consistent",
         "R2_unknown_table", "R2_write_owner", "R2_write_link", "R2_read_owner", "R2_read_link",
         "R3_dest_listed",
         "R4_job_listed", "R4_edge_listed", "R4_acyclic", "R4_limit",
         # the other direction: what the figures say must be matched by the contracts (set-level; see check_set)
         "R1_op_listed", "R1_op_has_contract", "R2_table_used", "R2_link_used", "R3_party_used", "R4_task_used", "R4_no_cycle_off",
         "R1_block_used", "R2_own_write"]

from bled.i18n import t as t_  # noqa: E402

# A fix for every rule (shown as `[fix: ...]` in English). messages.py has its own copy for the 7 set-level rules; whole.py adds these where it has none.
FIX = {
    "R1_exists": "add the block to the org figure, or write the block name of the contract correctly",
    "R1_leaf": "put the contract in a leaf block of the org figure (a block with no child block)",
    "R1_consistent": "make the block of the operation in the org figure the same as the block in its contract",
    "R2_unknown_table": "add the table to the relation figure with its owner block, or write the table name of the contract correctly",
    "R2_write_owner": "in the relation figure add a link from the contract's block to the owner block with write_allowed true, or move the write to the block that owns the table",
    "R2_write_link": "in the relation figure add a link from the contract's block to the owner block with write_allowed true",
    "R2_read_owner": "in the relation figure add a link from the contract's block to the owner block with read_allowed true, or read the table from its owner block",
    "R2_read_link": "in the relation figure add a link from the contract's block to the owner block with read_allowed true",
    "R3_dest_listed": "add the party to the correlation figure, or write the destination of the contract correctly",
    "R4_job_listed": "add the job as a task to the dependency figure, or write the job name of the contract correctly",
    "R4_edge_listed": "list the called job in `calls` of the calling task in the dependency figure, or remove that enqueue from the contract",
    "R4_acyclic": "remove the enqueue that closes the loop in the contracts",
    "R4_limit": "shorten the job chain in the contracts, or raise max_chain_len in the limits of the dependency figure",
    "R1_block_used": "remove the block from the org figure, or put a contract or a table owner in it",
    "R2_own_write": "make the block that writes the table its owner in the relation figure (only an audit expression may write another block's table through a link)",
    "R0_contract_shape": "fix the contract so that id, trigger, exprs, egress and enqueues have the documented types (`bled contract check` names the field)",
}


class FigIndex:
    def __init__(self, figs):
        org = {e["id"]: e for e in figs["org"]["elements"]}
        self.blocks = {i: e for i, e in org.items() if e["type"] == "block"}
        parent = {}
        for i, e in self.blocks.items():
            pf = e["fields"]["parent"]
            parent[i] = pf["v"] if pf["src"] != "empty" else None
        self.parent = parent
        self.nonleaf = {p for p in parent.values() if p}
        self.leaves = {b for b in self.blocks if b not in self.nonleaf}
        self.op_block = {}
        self.op_by_trigger = {}
        for e in figs["org"]["elements"]:
            if e["type"] == "op":
                f = e["fields"]["block"]
                self.op_block[e["id"]] = f["v"] if f["src"] != "empty" else None
                self.op_by_trigger[(e["keys"]["method"], e["keys"]["path"])] = e["id"]
        self.owner = {}
        self.links = {}
        for e in figs["relation"]["elements"]:
            if e["type"] == "table":
                f = e["fields"]["owner_block"]
                self.owner[e["id"]] = f["v"] if f["src"] != "empty" else None
            elif e["type"] == "link":
                k = (e["keys"]["from"], e["keys"]["to"])
                self.links[k] = (e["fields"]["read_allowed"]["v"] is True, e["fields"]["write_allowed"]["v"] is True)
        self.parties = set()
        self.tasks = {}
        self.timers = {}
        self.limit = None
        self.no_cycle = None
        for e in figs["correlation"]["elements"]:
            if e["type"] == "party":
                self.parties.add(e["id"])
        for e in figs["dependency"]["elements"]:
            if e["type"] == "task":
                f = e["fields"]["calls"]
                self.tasks[e["id"]] = set(f["v"]) if f["src"] != "empty" else None
            elif e["type"] == "limits":
                f = e["fields"]["max_chain_len"]
                self.limit = f["v"] if f["src"] != "empty" else None
                self.no_cycle = e["fields"]["no_cycle"].get("v")
            elif e["type"] == "timer":
                f = e["fields"]["calls"]
                self.timers[e["id"]] = set(f["v"]) if f["src"] != "empty" else set()
        self.figs = figs


def _tab(name):
    return name.split(".")[-1]


def check_contract(ix: FigIndex, c, jobs, skip=frozenset(), notes=None):
    """契約 1 つに 4 つの決まりを当てる。違反の (条件名, 説明) の一覧。notes = 判定できなかった物の一覧 (INFO)。"""
    v = []
    notes = notes if notes is not None else []
    blk = c.get("block")
    # R1
    if "R1_exists" not in skip and blk not in ix.blocks:
        v.append(("R1_exists", f"塊が組織図に無い: {blk}"))
    if "R1_leaf" not in skip and blk in ix.blocks and blk not in ix.leaves:
        v.append(("R1_leaf", f"葉でない塊: {blk}"))
    tr = c.get("trigger") or {}
    oid = ix.op_by_trigger.get((tr.get("method"), tr.get("path")))
    if "R1_consistent" not in skip and oid is not None and ix.op_block.get(oid) not in (None, blk):
        v.append(("R1_consistent", f"図の口の塊 ({ix.op_block.get(oid)}) と契約の塊 ({blk}) が違う"))
    if oid is None:
        notes.append(("no_op", f"契約の入口が図に無い: {tr.get('method')} {tr.get('path')}"))
    # R2
    for ex in c.get("exprs", []):
        wr = {_tab(t) for t in ex.get("writes", [])}
        rd = {_tab(t) for t in ex.get("reads", [])} | wr
        for t in sorted(wr | rd):
            if t not in ix.owner:
                if "R2_unknown_table" not in skip:
                    v.append(("R2_unknown_table", f"関係図に無い表: {t}"))
                continue
            ow = ix.owner[t]
            if ow is None:
                notes.append(("owner_unknown", t))
                continue
            if ow == blk:
                continue
            r_ok, w_ok = ix.links.get((blk, ow), (False, False))
            if t in wr:
                ok = w_ok and "R2_write_link" not in skip
                if "R2_write_owner" not in skip and not ok:
                    v.append(("R2_write_owner", f"持ち主でない表に書く: {t} (持ち主 {ow}・塊 {blk})"))
            else:
                ok = (r_ok or w_ok) and "R2_read_link" not in skip
                if "R2_read_owner" not in skip and not ok:
                    v.append(("R2_read_owner", f"持ち主でない表を読む: {t} (持ち主 {ow}・塊 {blk})"))
    # R2 (own data): an expression that writes data of its own (rw "w") writes a table of its own block; only an audit expression (rw "a") may write another block's table through a link
    for ex in c.get("exprs", []):
        if ex.get("rw") == "w":
            for tb in sorted({_tab(x) for x in ex.get("writes", [])}):
                ow = ix.owner.get(tb)
                if "R2_own_write" not in skip and ow not in (None, blk):
                    v.append(("R2_own_write", t_("expression %s writes its own data to table %s, which block %s owns (the contract is in block %s)", "式 %s が、自分のデータを、表 %s (持ち主の塊 %s) に書く (契約の塊は %s)") % (ex.get("key"), tb, ow, blk)))
    # R3
    for g in c.get("egress", []):
        if "R3_dest_listed" not in skip and g.get("dest") not in ix.parties:
            v.append(("R3_dest_listed", f"外の相手の一覧に無い宛先: {g.get('dest')}"))
    # R4
    for q in c.get("enqueues", []):
        j = q.get("job")
        if "R4_job_listed" not in skip and j not in ix.tasks:
            v.append(("R4_job_listed", f"依存関係図に無い仕事: {j}"))
        chain = _walk(j, jobs, set(), [j])
        for kind, info in chain:
            if kind == "cycle" and "R4_acyclic" not in skip:
                v.append(("R4_acyclic", f"仕事の鎖に輪: {info}"))
            if kind == "edge" and "R4_edge_listed" not in skip:
                a, b = info
                if a in ix.tasks and (ix.tasks[a] is None or b not in ix.tasks[a]):
                    if ix.tasks[a] is not None:
                        v.append(("R4_edge_listed", f"図に無い鎖の辺: {a} -> {b}"))
            if kind == "len" and "R4_limit" not in skip and ix.limit is not None and info > ix.limit:
                v.append(("R4_limit", f"鎖が上限 ({ix.limit}) を超える: {info}"))
    return v


def _walk(j, jobs, onpath, path):
    """契約の鎖 (仕事 → その仕事の契約が積む仕事 …) を辿る。(種類, 情報) の一覧: edge (a, b)・cycle・len n。"""
    out = []

    def go(a, trail):
        best = len(trail)
        for q in (jobs.get(a) or {}).get("enqueues", []):
            b = q.get("job")
            out.append(("edge", (a, b)))
            if b in trail:
                out.append(("cycle", " -> ".join(trail + [b])))
                continue
            best = max(best, go(b, trail + [b]))
        return best

    n = go(j, [j])
    out.append(("len", n))
    return out


def _usage(contracts):
    """(block, table) -> kinds used by the contracts' expressions. A table in an expression's writes is a write; any other table it touches is a read."""
    wr_used, rd_used = set(), set()
    for c in contracts:
        blk = c.get("block")
        for ex in c.get("exprs", []):
            wr = {_tab(t) for t in ex.get("writes", [])}
            rd = {_tab(t) for t in ex.get("reads", [])} - wr
            wr_used |= {(blk, t) for t in wr}
            rd_used |= {(blk, t) for t in rd}
    return wr_used, rd_used


def check_set(ix: FigIndex, contracts, skip=frozenset()):
    """The other direction: what the figures declare must be matched by the contracts (nothing declared that no contract uses).
    Returns [(subject, condition, message)]. Together with check_contract this makes the contracts and the figures fit both ways."""
    v = []
    http = [c for c in contracts if (c.get("trigger") or {}).get("method") and (c.get("trigger") or {}).get("path")]
    trig = {(c["trigger"]["method"], c["trigger"]["path"]) for c in http}
    if "R1_op_listed" not in skip:
        for c in http:
            if (c["trigger"]["method"], c["trigger"]["path"]) not in ix.op_by_trigger:
                v.append((c.get("id"), "R1_op_listed", f"契約の入口が組織図に無い: {c['trigger']['method']} {c['trigger']['path']}"))
    if "R1_op_has_contract" not in skip:
        for key, oid in sorted(ix.op_by_trigger.items()):
            if key not in trig:
                v.append(("org:" + oid, "R1_op_has_contract", f"組織図の口に、契約が無い: {key[0]} {key[1]}"))
    wr_used, rd_used = _usage(contracts)
    used_tabs = {t for _b, t in wr_used | rd_used}
    if "R2_table_used" not in skip:
        for t in sorted(ix.owner):
            if t not in used_tabs:
                v.append(("relation:" + t, "R2_table_used", f"関係図の表を、どの契約も使わない: {t}"))
    if "R2_link_used" not in skip:
        wr_pairs = {(b, ix.owner.get(t)) for b, t in wr_used}
        rd_pairs = {(b, ix.owner.get(t)) for b, t in rd_used}
        for (frm, to), (r_ok, w_ok) in sorted(ix.links.items()):
            w_use = (frm, to) in wr_pairs
            r_use = (frm, to) in rd_pairs
            if w_ok and not w_use:
                v.append((f"relation:{frm}->{to}", "R2_link_used", f"書いてよいと言う link を、どの契約も使わない: {frm}->{to}"))
            if r_ok and not r_use:                         # read_allowed is exact too: "write implies read" is a rule of the check, so the flag says only what is read on its own
                v.append((f"relation:{frm}->{to}", "R2_link_used", f"読んでよいと言う link を、どの契約も使わない: {frm}->{to}"))
    if "R1_block_used" not in skip:                        # a leaf block that no contract is in and that owns no table is declared but unused
        used_blocks = {c.get("block") for c in contracts} | {o for o in ix.owner.values() if o}
        for b in sorted(ix.leaves - used_blocks):
            v.append(("org:" + b, "R1_block_used", t_("no contract is in block %s and it owns no table", "塊 %s に、契約も表の持ち主も無い") % b))
    if "R3_party_used" not in skip:
        dests = {g.get("dest") for c in contracts for g in c.get("egress", [])}
        for p in sorted(ix.parties - dests):
            v.append(("correlation:" + p, "R3_party_used", f"外の相手を、どの契約も呼ばない: {p}"))
    if "R4_task_used" not in skip:
        seen, todo = set(), [q.get("job") for c in contracts for q in c.get("enqueues", [])] + [x for s in ix.timers.values() for x in s]
        while todo:
            j = todo.pop()
            if j in seen:
                continue
            seen.add(j)
            todo += list(ix.tasks.get(j) or [])
        for j in sorted(set(ix.tasks) - seen):
            v.append(("dependency:" + j, "R4_task_used", f"依存関係図の仕事を、どの契約も積まない: {j}"))
    if "R4_no_cycle_off" not in skip and ix.no_cycle is not True:
        v.append(("dependency:limits", "R4_no_cycle_off", "依存関係図が、仕事の鎖の輪を許している (no_cycle が真でない)"))
    return v


def contract_shape_error(c):
    """The parts of a contract that the figure rules read must have the shape they expect. Returns a message, or None when the shape is fine."""
    if not isinstance(c, dict) or not isinstance(c.get("id"), str):
        return "the contract is not an object with a text id"
    for k, ty in (("trigger", dict), ("exprs", list), ("egress", list), ("enqueues", list)):
        if k in c and not isinstance(c[k], ty):
            return "the contract field %s is not a %s" % (k, ty.__name__)
    for k in ("exprs", "egress", "enqueues"):
        if any(not isinstance(x, dict) for x in c.get(k, [])):
            return "the contract field %s has an entry that is not an object" % k
    for ex in c.get("exprs", []):
        if any(not isinstance(ex.get(k, []), list) for k in ("reads", "writes")):
            return "an expression of the contract has reads or writes that is not a list"
    if "block" in c and not isinstance(c["block"], (str, type(None))):
        return "the contract field block is not text"
    return None
