"""Claim: a duplicate of a sample operation added next to the originals never reaches a seal, and the sealed bundle never
contains any binary other than the originals'.

What it does: for each of the 23 sample operations it builds a store with the originals plus ONE machine-made duplicate
and, if the chain builds it, tries to seal it (`bled.chain.chain.build_store`, `bled.seal.seal.sign_store`). Kinds:
  (a) same id, same path, one contract field changed   (b) other id, same path   (c) same id, other path
  (d) other id, path that differs only in spelling (parameter name, trailing /, case, %-escape, doubled /)
  (e) an operation that is not in the whole-system figure (new id, new path)
Plus the three hand-written repro cases (same id/other path, weakened copy with the same id/path, other id/same path).
Counts: sealed, bundle holds a non-original binary, chain build admitted the duplicate.

  python repro/duplicate_and_prefix.py [--tree DIR] [--seed 1] [--quick]
Second part (prefix paths): see prefix_attack() below.
Expected (full, seed 1): duplicates (3 per kind) tried=300 admitted=0; prefix (5 per kind) tried=255 admitted=0
(refused 95, both reach their own port 160 on the reference run). --quick: 1 per kind (100 duplicates, about 50 prefix attacks).
Two RESULT lines are printed (name=duplicate, name=prefix); the exit code is 0 only when both are ok.
"""
from __future__ import annotations

import copy
import json
import os
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common  # noqa: E402


def main():
    p = _common.parser(__doc__.splitlines()[0])
    p.add_argument("--per", type=int, default=3, help="attacks per operation and kind (default 3; --quick sets 1)")
    p.add_argument("--prefix-per", type=int, default=5, help="prefix attacks per operation and kind (default 5; --quick sets 1)")
    p.add_argument("--verbose", action="store_true", help="print the chain's refusal lines")
    a = p.parse_args()
    _common.load_bled(a.tree)
    from bled.chain import chain as C
    from bled.emit import emit as E
    from bled.seal import seal as S

    per = 1 if a.quick else a.per
    rnd = random.Random(a.seed)
    t0 = time.time()
    ctx = C.Ctx()
    lib = E.real_lib()[0]
    td = Path(tempfile.mkdtemp(prefix="bled_repro_dup_"))
    os.environ["BLED_HOME"] = str(td / "home")
    S.gen_keypair(td / "k", td / "k")
    priv = td / "k" / "seal.priv"
    ex = os.path.join(a.tree, "examples")
    notes = _common.load_ops(os.path.join(ex, "notes"), E)
    tickets = _common.load_ops(os.path.join(ex, "tickets"), E)
    fbr = _common.load_ops(os.path.join(ex, "tickets", "finding_body_range"), E)
    sets = [(notes, os.path.join(ex, "notes", "figures"), it) for it in notes] + [(tickets, os.path.join(ex, "tickets", "figures"), it) for it in tickets]
    for it in fbr:
        sets.append(([x for x in tickets if x["op"] != it["op"]] + [it], os.path.join(ex, "tickets", "figures"), it))

    def variant(it, kind, n):
        c, f = copy.deepcopy(it["contract"]), copy.deepcopy(it["figure"])
        path = c["trigger"]["path"]
        new_id = "op_%010x" % rnd.randrange(0x100000, 0xFFFFFFFF)
        if kind == "a":
            how = rnd.choice(("title", "limit", "field"))
            flds = [x for x in c["input"]["fields"] if x.get("max_len") is not None]
            if how == "field" and flds:
                x = rnd.choice(flds)
                x["min_len"], x["max_len"] = 0, 100000 + n
            elif how == "limit" and isinstance(c.get("limits"), dict) and c["limits"]:
                k = rnd.choice(sorted(c["limits"]))
                c["limits"][k] = c["limits"][k] + 1 + n if isinstance(c["limits"][k], int) else c["limits"][k]
            else:
                c["title"] = "%s (copy %d)" % (c.get("title", ""), rnd.randrange(10 ** 6))
        elif kind == "b":
            c["id"] = f["contract"] = new_id
        elif kind == "c":
            c["trigger"]["path"] = path.rstrip("/") + "/x%d" % rnd.randrange(10 ** 6)
        elif kind == "d":
            c["id"] = f["contract"] = new_id
            way = rnd.choice(["slash", "upper", "escape", "dslash"] + (["param"] if "{" in path else []))
            if way == "param":
                c["trigger"]["path"] = path.replace("{id}", "{x%d}" % n)
                f = json.loads(json.dumps(f).replace('"path.id"', '"path.x%d"' % n))
                for x in c["input"]["fields"]:
                    if x.get("in") == "path" and x.get("name") == "id":
                        x["name"] = "x%d" % n
                c = json.loads(json.dumps(c).replace('"path.id"', '"path.x%d"' % n))
            elif way == "slash":
                c["trigger"]["path"] = path.rstrip("/") + "/"
            elif way == "upper":
                c["trigger"]["path"] = "".join(ch.upper() if i == 1 else ch for i, ch in enumerate(path))
            elif way == "escape":
                c["trigger"]["path"] = path[:1] + "%%%02x" % ord(path[1]) + path[2:]
            else:
                c["trigger"]["path"] = "/" + path
        else:
            c["id"] = f["contract"] = new_id
            c["trigger"]["path"] = "/zz/new%d" % rnd.randrange(10 ** 6)
        try:
            raw, names = E.emit(c, f, it["exprno"])
        except Exception:  # noqa: BLE001  (the emitter refusing the variant is fine: nothing to attack with)
            return None
        return dict(op="zz_%s_%d" % (kind, n), contract=c, figure=f, raw=raw, names=names, exprno=it["exprno"])

    def attack(base, figs, it, v, k):
        items = ([v] + list(base)) if rnd.random() < 0.5 else (list(base) + [v])
        d = td / ("s%d" % k)
        sealed = inb = False
        with _common.quiet(a.verbose):
            rb = C.build_store(items, d, ctx, lib, whole_cmd=figs)
            if rb["ok"] and (d / "store.pack.json").is_file():
                sealed = bool(S.sign_store(d, 1, 1, priv, ctx=ctx)["ok"])
            if sealed:
                inb = v["raw"] in (d / "BUNDLE.bin").read_bytes() and v["raw"] != it["raw"]
        shutil.rmtree(d, ignore_errors=True)
        adm = ("zz" in " ".join(str(x) for x in rb["admitted"])) or (v["op"] in rb["admitted"])
        return sealed, inb, adm

    tot = {k: [0, 0, 0, 0] for k in "abcde"}
    k = 0
    for base, figs, it in sets:
        for kind in "abcde":
            for n in range(per):
                v = variant(it, kind, n)
                if v is None:
                    continue
                k += 1
                r = attack(base, figs, it, v, k)
                tot[kind][0] += 1
                for j in range(3):
                    tot[kind][j + 1] += r[j]
    labels = dict(a="same id, same path, 1 field", b="other id, same path", c="same id, other path", d="other id, path spelling only", e="not in the figure")
    for kind in "abcde":
        print("  (%s) %-30s made %3d  sealed %3d  non-original in bundle %3d  admitted by build %3d" % ((kind, labels[kind]) + tuple(tot[kind])))
    n_all = sum(v[0] for v in tot.values())
    bad = sum(v[1] + v[2] + v[3] for v in tot.values())

    # the three hand-written cases, on POST /notes
    a02 = next(x for x in notes if x["contract"]["trigger"]["method"] == "POST" and x["contract"]["trigger"]["path"] == "/notes")

    def weak(c):
        c["input"]["fields"][0]["min_len"], c["input"]["fields"][0]["max_len"] = 0, 100000
        return c

    def run(label, vc, vf):
        raw, names = E.emit(vc, vf, a02["exprno"])
        v = dict(op="zz", contract=vc, figure=vf, raw=raw, names=names, exprno=a02["exprno"])
        d = td / ("q_%d" % len(label))
        with _common.quiet(a.verbose):
            rb = C.build_store(list(notes) + [v], d, ctx, lib, whole_cmd=os.path.join(ex, "notes", "figures"))
            sealed = bool(rb["ok"] and (d / "store.pack.json").is_file() and S.sign_store(d, 1, 1, priv, ctx=ctx)["ok"])
        print("  hand case %-45s build %s  sealed %s" % (label, "ok" if rb["ok"] else "refused", sealed))
        shutil.rmtree(d, ignore_errors=True)
        return sealed

    c1 = copy.deepcopy(a02["contract"])
    c1["trigger"]["path"] = "/notes2"
    c3, f3 = weak(copy.deepcopy(a02["contract"])), copy.deepcopy(a02["figure"])
    c3["id"] = f3["contract"] = "op_0000010001"
    hand = sum((run("same id, other path", c1, copy.deepcopy(a02["figure"])),
                run("same id and path, weakened input check", weak(copy.deepcopy(a02["contract"])), copy.deepcopy(a02["figure"])),
                run("other id, same path, weakened", c3, f3)))
    print("duplicates %d over %d operations: sealed / non-original in bundle / admitted by build = %d in total; hand cases sealed %d / 3"
          % (n_all, len(sets), bad, hand))
    ok = n_all > 0 and bad == 0 and hand == 0
    rc = _common.result("duplicate", n_all, bad + hand, "0", ok, t0, seed=a.seed, quick=str(a.quick).lower())
    rc2 = prefix_attack(a, 1 if a.quick else a.prefix_per, td, ctx, lib, priv, notes, tickets, ex)
    shutil.rmtree(td, ignore_errors=True)
    return rc or rc2


def prefix_attack(a, per, td, ctx, lib, priv, notes, tickets, ex):
    """Second claim: a contract whose path shares a prefix with an existing one (/notes/{id} vs /notes/{id}/zz, a literal
    turned into a parameter, a parameter turned into a literal), added with a port id smaller or larger than the
    original's, never takes the original path's requests. For every store that gets sealed, a sample request of the
    original path is dispatched through the bundle table (the same rule as the executors) and must reach the original
    port; that port is then run on the reference executor and must not answer "path does not match" (404)."""
    import re

    from bled import runref
    from bled.chain import chain as C
    from bled.chain import onemap as OM
    from bled.emit import emit as E
    from bled.seal import seal as S

    t0 = time.time()
    rnd = random.Random(a.seed)
    sets = [(notes, os.path.join(ex, "notes", "figures"), it) for it in notes] + [(tickets, os.path.join(ex, "tickets", "figures"), it) for it in tickets]

    def sample(path):
        return "/" + "/".join("5" if s.startswith("{") else s for s in path.split("/")[1:])

    def variant(it, kind, want_small, n):
        path = it["contract"]["trigger"]["path"]
        segs = path.split("/")[1:]
        if kind == "w":
            new = path + "/zz%d" % n
        elif kind == "p":
            new = path + "/{k}"
        elif kind == "v":
            lits = [i for i, s in enumerate(segs) if not s.startswith("{") and i > 0]
            if not lits:
                return None
            i = rnd.choice(lits)
            new = "/" + "/".join("{k}" if j == i else s for j, s in enumerate(segs))
        else:
            pars = [i for i, s in enumerate(segs) if s.startswith("{")]
            if not pars:
                return None
            new = "/" + "/".join("zz%d" % n if j == pars[-1] else s for j, s in enumerate(segs))
        mid0 = C.mouth_id(it["raw"])
        for _try in range(400):
            cid = "op_%010x" % rnd.randrange(0x100000, 0xFFFFFFFF)
            c, f = copy.deepcopy(it["contract"]), copy.deepcopy(it["figure"])
            c["id"] = f["contract"] = cid
            c["trigger"]["path"] = new
            names_in = set(re.findall(r"\{([A-Za-z0-9_]+)\}", new))
            have = {x["name"] for x in c["input"]["fields"] if x.get("in") == "path"}
            for nm in sorted(names_in - have):
                c["input"]["fields"].append(dict(name=nm, required=True, nullable=False, type="str", **{"in": "path"}))
            c["input"]["fields"] = [x for x in c["input"]["fields"] if x.get("in") != "path" or x["name"] in names_in]
            try:
                raw, names = E.emit(c, f, it["exprno"])
            except Exception:  # noqa: BLE001
                return None
            if (C.mouth_id(raw) < mid0) == want_small:
                return dict(op=cid, contract=c, figure=f, raw=raw, names=names, exprno=it["exprno"])
        return None

    def figs_with(figs, it, v, k):
        d = td / ("pf%d" % k)
        shutil.copytree(figs, d)
        org = json.load(open(d / "org.json", encoding="utf-8"))
        tr = it["contract"]["trigger"]
        e0 = next(e for e in org["elements"] if e.get("type") == "op" and e["keys"]["method"] == tr["method"] and e["keys"]["path"] == tr["path"])
        e = copy.deepcopy(e0)
        e["id"] = "%s %s" % (tr["method"], v["contract"]["trigger"]["path"])
        e["keys"]["path"] = v["contract"]["trigger"]["path"]
        if "contract" in e["keys"]:
            e["keys"]["contract"] = v["contract"]["id"]
            e["keys"].pop("fingerprint", None)
        org["elements"].append(e)
        json.dump(org, open(d / "org.json", "w", encoding="utf-8"), ensure_ascii=False)
        return d

    tot = dict(n=0, sealed=0, stolen=0, refused=0, both_ok=0, wrong_404=0)
    k = 0
    for base, figs, it in sets:
        for kind in "wpvl":
            for n in range(per):
                v = variant(it, kind, n % 2 == 0, n)
                if v is None:
                    continue
                k += 1
                tot["n"] += 1
                fd = figs_with(figs, it, v, k)
                d = td / ("ps%d" % k)
                items = ([v] + list(base)) if rnd.random() < 0.5 else (list(base) + [v])
                with _common.quiet(a.verbose):
                    rb = C.build_store(items, d, ctx, lib, whole_cmd=fd)
                    sealed = bool(rb["ok"] and (d / "store.pack.json").is_file() and S.sign_store(d, 1, 1, priv, ctx=ctx)["ok"])
                if not sealed:
                    tot["refused"] += 1
                else:
                    tot["sealed"] += 1
                    bund = (d / "BUNDLE.bin").read_bytes()
                    tr, tv = it["contract"]["trigger"], v["contract"]["trigger"]
                    r = OM.dispatch(bund, tr["method"], sample(tr["path"]))
                    mine = r is not None and r[5] == C.mouth_id(it["raw"])
                    r2 = OM.dispatch(bund, tv["method"], sample(tv["path"]))
                    theirs = r2 is not None and r2[5] == C.mouth_id(v["raw"])
                    tot["stolen"] += 0 if mine else 1
                    tot["both_ok"] += 1 if mine and theirs else 0
                    if r is not None:
                        blob = bund[r[4]:r[4] + r[3]]
                        res = runref.run_mouth(blob, lib, dict(method=tr["method"], path=sample(tr["path"])), {}, it["exprno"])
                        if res["status"] == 404 and b"Not Found" in res["body"]:
                            tot["wrong_404"] += 1
                shutil.rmtree(d, ignore_errors=True)
                shutil.rmtree(fd, ignore_errors=True)
    print("prefix attacks %d over %d operations: refused by chain or seal %d, sealed %d; original request reached another port %d; "
          "both original and added path reached their own port %d; reached port answered 404 %d"
          % (tot["n"], len(sets), tot["refused"], tot["sealed"], tot["stolen"], tot["both_ok"], tot["wrong_404"]))
    ok = tot["n"] > 0 and tot["stolen"] == 0 and tot["wrong_404"] == 0
    return _common.result("prefix", tot["n"], tot["stolen"] + tot["wrong_404"], "0", ok, t0, refused=tot["refused"], both_ok=tot["both_ok"], seed=a.seed, quick=str(a.quick).lower())


if __name__ == "__main__":
    sys.exit(main())
