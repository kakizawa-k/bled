# -*- coding: utf-8 -*-
"""Tests of bled.decompile (flow -> Python -> flow, the runtime of the Python view, edits brought back).
Run from the directory that holds bled/:  python -m unittest tests.test_decompile
Opens no port, starts no database, starts no process."""
import ast
import copy
import glob
import json
import os
import random
import tempfile
import unittest

from bled import runref
from bled.chain import chain as CH
from bled.decompile import from_python as FP
from bled.decompile import runtime as RT
from bled.decompile import to_python as TP
from bled.emit import emit as EM
from bled.refvm import refvm as RV

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ONE = {"status": 0, "cols": ["", "1"]}
ZERO = {"status": 0, "cols": ["", "0"]}
DOWN = {"status": 1, "cols": []}
EMPTY = {"status": 0, "cols": ["", "[]"]}
_CACHE = {}


def load_ops():
    """Every operation of the published examples: dict(stem, contract, flow, exprno)."""
    if "ops" not in _CACHE:
        ops = []
        for ex in ("notes", "tickets"):
            d = os.path.join(ROOT, "examples", ex)
            for c in sorted(glob.glob(os.path.join(d, "op_*.contract.json"))):
                stem = c[:-len(".contract.json")]
                with open(c, encoding="utf-8") as f:
                    contract = json.load(f)
                with open(stem + ".flow.json", encoding="utf-8") as f:
                    flow = json.load(f)
                with open(stem + ".exprno.json", encoding="utf-8") as f:
                    exprno = json.load(f)
                ops.append(dict(stem=os.path.basename(stem), contract=contract, flow=flow, exprno=exprno))
        _CACHE["ops"] = ops
    return _CACHE["ops"]


def ctx():
    if "ctx" not in _CACHE:
        _CACHE["ctx"] = CH.Ctx()
        _CACHE["lib"] = RV.LibImage(EM.real_lib()[0])
    return _CACHE["ctx"]


def view(flow, verify=False):
    """verify=False: the unchecked text, so that a wrong rule shows up as a difference here (the checked form is
    tested on its own)."""
    src, meta, stats = TP.to_python(flow, verify=verify)
    return src, meta, stats


def round_trip(flow):
    """Returns the list of problems of flow -> Python -> flow (empty = the same)."""
    src, meta, stats = view(flow)
    bad = []
    try:
        ast.parse(src)
    except SyntaxError as e:
        return ["not Python: %s" % e]
    long_lines = [i + 1 for i, ln in enumerate(src.split("\n")) if len(ln) > 100]
    if long_lines:
        bad.append("lines over 100 characters: %s" % long_lines[:3])
    if stats["raw"] or stats["raw_step"]:
        bad.append("kept as raw: %s" % stats)
    try:
        back = FP.from_python(src, meta, verify=False)
    except FP.Unreadable as e:
        return bad + ["read back refused: %s" % e]
    if json.dumps(back, ensure_ascii=False) != json.dumps(flow, ensure_ascii=False):
        bad.append("the flow read back differs")
    return bad


# ---------------- inputs made from the contract ----------------
def _walk(x, fn):
    if isinstance(x, dict):
        fn(x)
        for v in x.values():
            _walk(v, fn)
    elif isinstance(x, list):
        fn(x)
        for v in x:
            _walk(v, fn)


def pool_of(flow):
    """Text constants the flow compares with (so that fake rows can reach every side of a condition)."""
    out = []

    def see(x):
        if isinstance(x, list) and len(x) == 4 and x[0] == "cmp":
            for y in x[2:]:
                if isinstance(y, list) and len(y) == 2 and y[0] == "c" and isinstance(y[1], str):
                    out.append(y[1])
    _walk(flow, see)
    return sorted(set(out)) + ["zz"]


def authz_keys(flow):
    out = {}

    def see(x):
        if isinstance(x, dict) and x.get("op") == "authz":
            out[x["expr"]] = len(x.get("gates") or [])
    _walk(flow, see)
    return out


def good_value(fd):
    t = fd["type"]
    if t == "int":
        return fd["min"] if fd.get("min") is not None else 5
    if t == "bool":
        return True
    if t == "list":
        return ["1", "2"]
    if t == "object":
        return {"a": "b"}
    if t == "float":
        return 1.5
    return "a" * max(fd.get("min_len") or 1, 1)


def make_req(contract, drop=None, over=None):
    """A request that satisfies the contract; drop = a field key to leave out; over = {field key: value}."""
    over = over or {}
    t = contract["trigger"]
    path, query, body, headers = t["path"], [], {}, {}
    has_body = False
    for fd in contract["input"]["fields"]:
        key = "%s.%s" % (fd["in"], fd["name"])
        v = over.get(key, good_value(fd))
        if fd["in"] == "path":
            path = path.replace("{%s}" % fd["name"], str(v))
            continue
        if fd["in"] == "body":
            has_body = True
        if key == drop:
            continue
        if fd["in"] == "query":
            query.append("%s=%s" % (fd["name"], str(v).lower() if isinstance(v, bool) else v))
        elif fd["in"] == "header":
            headers[fd["name"]] = str(v)
        elif fd["in"] == "body":
            body[fd["name"]] = v
    req = dict(method=t["method"], path=path + ("?" + "&".join(query) if query else ""))
    if headers:
        req["headers"] = headers
    if has_body or (contract["input"].get("body") or {}).get("required"):
        req["body"] = body
    return req


def good_db(contract, flow, val, n_rows=1, yes=True):
    az = authz_keys(flow)
    db = {}
    for e in contract["exprs"]:
        if e["key"] in az:
            db[e["key"]] = {"status": 0, "cols": [""] + ["true" if yes else "false"] * max(az[e["key"]], 1)}
        elif e["rw"] == "r":
            db[e["key"]] = {"status": 0, "cols": ["", json.dumps([{c: val for c in e["cols"]}] * n_rows)]}
        else:
            db[e["key"]] = ONE
    for k in az:
        db.setdefault(k, {"status": 0, "cols": [""] + ["true" if yes else "false"] * max(az[k], 1)})
    return db


def make_inputs(op, seed, n=24):
    """At least n distinct (request, fake returns) made from the contract: success paths and refusals."""
    c, f = op["contract"], op["flow"]
    rnd = random.Random("%s/%s" % (seed, op["stem"]))
    pool = pool_of(f)
    out = []
    for v in pool:
        out.append((make_req(c), good_db(c, f, v)))
    base = good_db(c, f, pool[0])
    out.append((make_req(c), good_db(c, f, pool[0], yes=False)))
    out.append((make_req(c), dict(base, ctx=DOWN)))
    for e in c["exprs"]:
        out.append((make_req(c), dict(base, **{e["key"]: DOWN})))
        out.append((make_req(c), dict(base, **{e["key"]: EMPTY if e["rw"] == "r" else ZERO})))
    for fd in c["input"]["fields"]:
        key = "%s.%s" % (fd["in"], fd["name"])
        if fd["in"] != "path":
            out.append((make_req(c, drop=key), base))
        if fd["type"] == "str" and fd.get("max_len") is not None:
            out.append((make_req(c, over={key: "a" * (fd["max_len"] + 1)}), base))
        if fd["type"] == "str" and fd.get("min_len") and fd["in"] != "path":
            out.append((make_req(c, over={key: ""}), base))
        if fd["type"] == "int":
            for bad in ([fd["min"] - 1] if fd.get("min") is not None else []) + \
                       ([fd["max"] + 1] if fd.get("max") is not None else []) + ["abc"]:
                out.append((make_req(c, over={key: bad}), base))
        if fd["in"] == "body":
            out.append((make_req(c, over={key: None}), base))
            out.append((make_req(c, over={key: 7 if fd["type"] != "int" else "x"}), base))
    r = make_req(c)
    out.append((dict(r, method="PUT" if r["method"] != "PUT" else "GET"), base))
    if "body" in r:
        out.append((dict(r, body="[1]"), base))
        out.append((dict(r, body="{not json"), base))
    out.append((dict(r, path="/no-such-place"), base))
    words = pool + ["w%d" % i for i in range(40)]
    for _ in range(n + 12):
        over = {}
        for fd in c["input"]["fields"]:
            key = "%s.%s" % (fd["in"], fd["name"])
            if fd["type"] == "str":
                lo = max(fd.get("min_len") or 1, 1)
                over[key] = "".join(rnd.choice("abcxyz") for _i in range(rnd.randrange(lo, max(lo, min(fd.get("max_len") or 8, 8)) + 1)))
            elif fd["type"] == "int":
                lo = fd["min"] if fd.get("min") is not None else 1
                over[key] = rnd.randrange(lo, (fd["max"] if fd.get("max") is not None else lo + 8) + 1)
        r = make_req(c, over=over)
        db = good_db(c, f, rnd.choice(words), n_rows=rnd.randrange(0, 5), yes=rnd.random() < 0.8)
        for e in c["exprs"]:
            if e["rw"] != "r" and e["key"] not in authz_keys(f) and rnd.random() < 0.3:
                db[e["key"]] = rnd.choice([ZERO, DOWN, {"status": 0, "cols": ["", "2"]}])
        out.append((r, db))
    seen, uniq = set(), []
    for req, db in out:
        k = json.dumps([req, db], sort_keys=True)
        if k not in seen:
            seen.add(k)
            uniq.append((req, db))
    return uniq


def build(op, flow=None):
    """The sealed form of an operation: (binary, names) from the emitter."""
    return EM.emit(op["contract"], flow if flow is not None else op["flow"], op["exprno"], ctx().common)


def run_binary(op, raw, req, db):
    ctx()
    r = RV.run(raw, _CACHE["lib"], 30_000_000, req=runref.req_env(req), db=runref.db_env(db, op["exprno"]))
    if r["verify"][0] or r["stop"]:
        return ("binary stopped", r["verify"], r["stop"])
    return (r["status"], bytes(r["body"]), [(no, [bytes(a) for a in args]) for no, args in r["calls"]])


def run_python(op, src, req, db):
    try:
        r = RT.run(src, op["contract"], op["exprno"], ctx().common, runref.req_env(req), runref.db_env(db, op["exprno"]))
    except RT.Unsupported as e:
        return ("unsupported", str(e))
    return (r["status"], r["body"], r["calls"])


def compare(op, src, raw, inputs):
    """Returns (compared, mismatches [(request, binary, python)], unsupported, successes, refusals)."""
    n = ok2 = ref = 0
    bad, uns = [], []
    for req, db in inputs:
        a = run_binary(op, raw, req, db)
        b = run_python(op, src, req, db)
        if b[0] == "unsupported":
            uns.append(b[1])
            continue
        n += 1
        if a[0] != "binary stopped":
            ok2 += a[0] < 300
            ref += a[0] >= 400
        if a != b:
            bad.append((req, a, b))
    return n, bad, uns, ok2, ref


# ---------------- edits a person might make ----------------
def _is(n, who):
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name) and n.func.value.id == who)


def _step(n, names):
    return isinstance(n, ast.Expr) and _is(n.value, "flow") and n.value.func.attr in names


EDIT_KINDS = ("const", "cond", "step", "bound")
BAD_KINDS = ("bad_expr", "bad_code", "bad_branch")


def edit(kind, src, rnd):
    """Returns the edited source, or None when the operation has no place for this kind of edit."""
    tree = ast.parse(src)
    main = tree.body[0]
    if kind == "const":
        c = [a for n in ast.walk(main) if _is(n, "db") and len(n.args) > 1 and isinstance(n.args[1], ast.List)
             for a in ast.walk(n.args[1]) if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        c = [a for a in c if not any(isinstance(d, ast.Dict) and a in d.keys for d in ast.walk(main))]
        if not c:
            return None
        x = rnd.choice(c)
        x.value = x.value + "_x"
    elif kind == "cond":
        c = [n for n in ast.walk(main) if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.Eq, ast.NotEq))]
        if not c:
            return None
        x = rnd.choice(c)
        x.ops[0] = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}[type(x.ops[0])]()
    elif kind == "step":
        lo = 0
        while lo < len(main.body) and _step(main.body[lo], ("authz", "gate")):
            lo += 1
        i = rnd.randrange(lo, len(main.body)) if lo < len(main.body) else lo
        # a value that is set and then read (a value that is never read is refused by the chain, rightly)
        main.body[i:i] = ast.parse("ed_tally = {}\ned_tally['n'] = 'edited%d'" % rnd.randrange(100)).body
    elif kind == "bound":
        c = [n for n in ast.walk(main) if isinstance(n, ast.Compare) and isinstance(n.comparators[0], ast.Constant)
             and isinstance(n.comparators[0].value, int) and not isinstance(n.comparators[0].value, bool)]
        if not c:
            return None
        x = rnd.choice(c)
        x.comparators[0] = ast.Constant(x.comparators[0].value + rnd.choice([1, 2]))
    elif kind == "bad_expr":
        lo = 0
        while lo < len(main.body) and _step(main.body[lo], ("authz", "gate")):
            lo += 1
        main.body.insert(rnd.randrange(lo, len(main.body)), ast.parse("db.write('no_such_expr_zz', [])").body[0])
    elif kind == "bad_code":
        c = [s for s in ast.walk(main) if _step(s, ("fail",))]
        if not c:
            return None
        v = rnd.choice(c).value
        v.keywords = [k for k in v.keywords if k.arg not in ("code", "status")] + [
            ast.keyword("code", ast.Constant("E_EDITED_ZZ")), ast.keyword("status", ast.Constant(418))]
    elif kind == "bad_branch":
        c = [s for s in ast.walk(main) if _step(s, ("fail", "end"))]
        if not c:
            return None
        for kw in rnd.choice(c).value.keywords:
            if kw.arg == "branch":
                kw.value = ast.Constant("no_such_branch_zz")
    ast.fix_missing_locations(tree)
    return ast.unparse(tree) + "\n"


def bring_back(op, edited_src, meta):
    """Edited Python -> flow -> binary -> chain. Returns (admitted, where it stopped, flow, binary)."""
    try:
        flow2 = FP.from_python(edited_src, meta)
    except FP.Unreadable as e:
        return False, "read back: %s" % e, None, None
    pre = CH.admit(dict(contract=op["contract"], figure=flow2, raw=b"", names=[], exprno=op["exprno"]), ctx(),
                   only={"contract", "flow", "inherit"})
    if not pre["ok"]:
        return False, "check: " + "; ".join("%s=%s" % (n, st) for n, st, _m in pre["stages"] if st != CH.OK), flow2, None
    try:
        raw2, names2 = build(op, flow2)
    except Exception as e:
        return False, "emit: %s: %s" % (type(e).__name__, e), flow2, None
    r = CH.admit(dict(contract=op["contract"], figure=flow2, raw=raw2, names=names2, exprno=op["exprno"]), ctx())
    if not r["ok"]:
        return False, "chain: " + "; ".join("%s=%s" % (n, st) for n, st, _m in r["stages"] if st != CH.OK), flow2, raw2
    return True, "", flow2, raw2


def stale_pair_refused(op, flow2, names):
    """The edited flow with the ORIGINAL binary: the chain must stop it at the re-emit stage."""
    raw0, names0 = build(op)
    r = CH.admit(dict(contract=op["contract"], figure=flow2, raw=raw0, names=names0, exprno=op["exprno"]), ctx(),
                 only={"reemit"})
    return [st for n, st, _m in r["stages"] if n == "reemit"] == [CH.NG] and not r["ok"]


def _lists(steps, out=None):
    out = [] if out is None else out
    out.append(steps)
    for s in steps:
        for k in ("then", "else", "do"):
            if isinstance(s.get(k), list):
                _lists(s[k], out)
    return out


class DecompileTest(unittest.TestCase):
    def test_round_trip_all_operations(self):
        ops = load_ops()
        self.assertEqual(len(ops), 20)
        for op in ops:
            self.assertEqual(round_trip(op["flow"]), [], op["stem"])

    def test_long_statement_is_wrapped(self):
        flow = copy.deepcopy(load_ops()[0]["flow"])
        long_list = ["list", [["c", "value number %d of a long list" % i] for i in range(12)]]
        flow["main"]["steps"].insert(0, {"op": "set", "to": "many", "v": ["dict", [[["c", "k"], long_list]]]})
        src, _meta, _ = view(flow)
        self.assertGreater(len(src.split("\n")), 15)
        self.assertEqual(round_trip(flow), [])

    def test_faulty_rules_are_caught(self):
        ops = load_ops()
        caught = 0
        for mod in (TP, FP):
            for name in mod.FAULTS:
                mod.FAULT = name
                try:
                    caught += any(round_trip(op["flow"]) for op in ops)
                finally:
                    mod.FAULT = None
        self.assertGreaterEqual(caught, 8)

    def test_refusal_names_the_line(self):
        op = load_ops()[0]
        src, meta, _ = view(op["flow"])
        for extra, word in (("    while True:\n        pass\n", "While"), ("    x = lambda: 1\n", "Lambda"),
                            ("    import os\n", "Import"), ("    x = db.nope('k', [])\n", "db.nope")):
            lines = src.rstrip("\n").split("\n")
            lines.insert(3, extra.rstrip("\n"))
            with self.assertRaises(FP.Unreadable) as cm:
                FP.from_python("\n".join(lines) + "\n", meta)
            self.assertIn("line 4", str(cm.exception))
            self.assertIn(word, str(cm.exception))

    def test_python_view_runs_like_the_binary(self):
        for op in load_ops():
            src, _meta, _ = view(op["flow"])
            raw, _names = build(op)
            n, bad, uns, ok2, ref = compare(op, src, raw, make_inputs(op, 1)[:12])
            self.assertEqual(bad, [], op["stem"])
            self.assertGreaterEqual(n, 8, (op["stem"], uns[:2]))

    def test_edit_comes_back_through_the_chain(self):
        op = next(o for o in load_ops() if any(s.get("op") == "if" for s in o["flow"]["main"]["steps"]))
        src, meta, _ = view(op["flow"])
        done = 0
        for kind in EDIT_KINDS:
            ed = edit(kind, src, random.Random(kind))
            if ed is None:
                continue
            ok, why, flow2, raw2 = bring_back(op, ed, meta)
            if not ok:
                continue
            done += 1
            n, bad, _uns, _a, _b = compare(op, ed, raw2, make_inputs(op, 2)[:10])
            self.assertEqual(bad, [], kind)
            self.assertTrue(stale_pair_refused(op, flow2, None), kind)
        self.assertGreaterEqual(done, 2)
        ok, why, _f, _r = bring_back(op, edit("bad_expr", src, random.Random(1)), meta)
        self.assertFalse(ok)


    # ---------------- the three closed holes ----------------
    def test_package_runs_no_text_of_a_person(self):
        """No exec, eval, compile-and-run, __import__, process or loader in the package (the source is scanned)."""
        pkg = os.path.join(ROOT, "bled", "decompile")
        bad = []
        for fn in sorted(glob.glob(os.path.join(pkg, "*.py"))):
            with open(fn, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in (
                        "exec", "eval", "compile", "__import__", "breakpoint", "open_code"):
                    bad.append((os.path.basename(fn), n.lineno, n.func.id))
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    mods = [a.name for a in n.names] + [getattr(n, "module", None) or ""]
                    for m in mods:
                        if m.split(".")[0] in ("os", "subprocess", "ctypes", "importlib", "runpy", "code", "codeop",
                                               "builtins", "pickle", "marshal", "types", "sys"):
                            if not (os.path.basename(fn) == "__main__.py" and m.split(".")[0] in ("os", "sys")):
                                bad.append((os.path.basename(fn), n.lineno, "import " + m))
        self.assertEqual(bad, [])

    def test_run_does_not_execute_the_text(self):
        op = load_ops()[0]
        with tempfile.TemporaryDirectory() as d:
            marker = os.path.join(d, "marker.txt").replace("\\", "/")
            for evil in ("def main():\n    for c in ().__class__.__base__.__subclasses__():\n"
                         "        c.__init__.__globals__['system']('echo x > %s')\n" % marker,
                         "def main():\n    x = [c for c in ()]\n",
                         "import os\ndef main():\n    os.system('echo x > %s')\n" % marker,
                         "def main():\n    x = open('%s', 'w')\n" % marker,
                         "def main():\n    x = db.__class__\n    y = ().__class__\n"):
                with self.assertRaises((FP.Unreadable, RT.Unsupported)):
                    RT.run(evil, op["contract"], op["exprno"], ctx().common, runref.req_env(make_req(op["contract"])),
                           runref.db_env(good_db(op["contract"], op["flow"], "zz"), op["exprno"]))
            self.assertFalse(os.path.exists(marker))

    def test_names_that_nfkc_changes_are_never_merged(self):
        op = load_ops()[1]
        flow = copy.deepcopy(op["flow"])
        flow["main"]["steps"] = [{"op": "set", "to": "a", "v": ["c", 1]}, {"op": "set", "to": "ａ", "v": ["c", 2]},
                                 {"op": "set", "to": "out", "v": ["l", "a"]}] + flow["main"]["steps"]
        src, meta, _ = TP.to_python(flow)            # checked: the full-width name is kept as a raw step
        self.assertEqual(FP.from_python(src, meta), flow)
        # a person who types the full-width name into the text: refused, with the line
        hand = src.replace("out = a", "out = a\n    ｂ = 3", 1)
        with self.assertRaises(FP.Unreadable) as cm:
            FP.from_python(hand, meta)
        self.assertIn("NFKC", str(cm.exception))
        self.assertRegex(str(cm.exception), r"^line \d+:")
        # a look-alike that NFKC leaves alone is a different name and stays different
        homo = src.replace("out = a", "out = a\n    а = 3", 1)
        back = FP.from_python(homo, meta)
        self.assertIn({"op": "set", "to": "а", "v": ["c", 3]}, back["main"]["steps"])

    def test_keys_travel_with_their_statement(self):
        op = next(o for o in load_ops() if len([s for s in o["flow"]["main"]["steps"] if s["op"] in ("in", "set")]) >= 3)
        flow = copy.deepcopy(op["flow"])
        marked = [i for i, s in enumerate(flow["main"]["steps"]) if s["op"] in ("in", "set")][1]
        flow["main"]["steps"][marked]["marker"] = "KEEP"
        flow["main"]["steps"][marked]["note"] = {"why": ["x", 1]}
        flow["main"]["steps"][0]["tag"] = "FIRST"
        src, meta, _ = TP.to_python(flow)
        self.assertEqual(FP.from_python(src, meta), flow)
        self.assertNotIn("#", src.split("\n", 1)[1])            # no comment carries anything
        body = ast.parse(src).body[0].body
        self.assertIsInstance(body[marked], ast.With)
        lines = src.split("\n")
        # a tool that rewrites the code and drops comments: ast.unparse
        self.assertEqual(FP.from_python(ast.unparse(ast.parse(src)), meta), flow)
        # delete the first statement: the key stays on the same step, one place up
        first = body[0]
        gone = lines[:first.lineno - 1] + lines[first.end_lineno:]
        back = FP.from_python("\n".join(gone), meta)
        self.assertEqual([s.get("marker") for s in back["main"]["steps"]].index("KEEP"), marked - 1)
        self.assertEqual(sum("marker" in s for s in back["main"]["steps"]), 1)
        self.assertEqual(sum("tag" in s for s in back["main"]["steps"]), 0)
        # delete the marked statement itself: the key is gone, no other step gets it
        mk = body[marked]
        gone = lines[:mk.lineno - 1] + lines[mk.end_lineno:]
        back = FP.from_python("\n".join(gone), meta)
        self.assertEqual(sum("marker" in s for s in back["main"]["steps"]), 0)
        # only the inner statement is deleted: the with is left empty and the text is refused
        inner = lines[:mk.body[0].lineno - 1] + lines[mk.body[0].end_lineno:]
        with self.assertRaises(FP.Unreadable):
            FP.from_python("\n".join(inner), meta)
        # flow.keys in the middle of a block, around a statement that cannot carry keys, the retired comment form
        stray = lines[:]
        stray.insert(body[1].lineno - 1, '    flow.keys({"marker": "X"})')
        with self.assertRaises(FP.Unreadable):
            FP.from_python("\n".join(stray), meta)
        end = next(i for i, ln in enumerate(lines) if "flow.end(" in ln)
        bad = lines[:end] + ["    with flow.keys({'marker': 'X'}):", "    " + lines[end]] + lines[end + 1:]
        with self.assertRaises(FP.Unreadable):
            FP.from_python("\n".join(bad), meta)
        old = lines[:]
        old[body[0].lineno - 1] += '  # flow-keys: {"marker": "X"}'
        with self.assertRaises(FP.Unreadable) as cm:
            FP.from_python("\n".join(old), meta)
        self.assertIn("flow.keys", str(cm.exception))

    def test_unparse_and_comment_removal_keep_the_flow(self):
        for op in load_ops():
            flow = copy.deepcopy(op["flow"])
            n = 0
            for st in [s for l in _lists(flow["main"]["steps"]) for s in l]:
                if st["op"] in ("set", "in", "if", "do", "for", "setitem") and n % 2 == 0:
                    st["marker"] = "m%d" % n
                n += 1
            src, meta, _ = TP.to_python(flow)
            self.assertEqual(FP.from_python(ast.unparse(ast.parse(src)), meta), flow, op["stem"])
            no_comments = "\n".join(ln.split("  #")[0] if ln.strip() and not ln.strip().startswith("#") else ln
                                    for ln in src.split("\n"))
            self.assertEqual(FP.from_python(no_comments, meta), flow, op["stem"])

    def test_forms_without_a_binary_are_refused_with_the_line(self):
        op = load_ops()[1]
        req, db = make_inputs(op, 1)[0]
        flow = copy.deepcopy(op["flow"])
        flow["main"]["steps"].insert(2, {"op": "try", "do": [{"op": "set", "to": "zz", "v": ["c", 1]}],
                                         "catch": [{"types": ["any"], "as": None, "do": []}], "else": []})
        src = TP.to_python(flow)[0]
        line = next(i + 1 for i, ln in enumerate(src.split("\n")) if ln.strip() == "try:")
        r = run_python(op, src, req, db)
        self.assertEqual(r[0], "unsupported")
        self.assertIn("line %d:" % line, r[1])
        self.assertIn("binary", r[1])
        # the old text that doubled a string is not run at all (nothing is made): the method call is written now,
        # and the refusal names the first statement the emitter does not write (return in the main flow: the main flow ends with end)
        grow = "def main():\n    s = 'a'\n    for x in [1, 2, 3, 4, 5, 6, 7, 8]:\n        s = s.replace('a', 'aaaaaaaaaa')\n    return len(s)\n"
        r = run_python(op, grow, req, db)
        self.assertEqual(r[0], "unsupported")
        self.assertIn("line 5:", r[1])

    def test_growth_and_big_values_answer_like_the_binary(self):
        op = load_ops()[1]
        req, db = make_inputs(op, 1)[0]
        S = lambda to, v: {"op": "set", "to": to, "v": v}      # noqa: E731
        seen = set()
        for n in (3, 60, 200, 500):
            flow = copy.deepcopy(op["flow"])
            flow["main"]["steps"][0:0] = [S("s", ["c", "a"]), {"op": "for", "to": "x", "in": ["list", [["c", i] for i in range(n)]],
                                                               "do": [S("s", ["dict", [[["c", "k"], ["list", [["l", "s"], ["c", 1]]]]]])]}]
            op2 = dict(op, flow=flow)
            raw, _names = build(op2)
            a, b = run_binary(op2, raw, req, db), run_python(op2, view(flow)[0], req, db)
            seen.add(a[0] == "binary stopped")
            self.assertEqual(a[0] == "binary stopped", b[0] == 0, n)       # the heap is used up: no answer, in both
            if a[0] != "binary stopped":
                self.assertEqual(a, b, n)
        self.assertEqual(seen, {True, False})
        # a value shared in many places (it would be 2**60 places written out): the binary never answers, and the run says the same
        flow = copy.deepcopy(op["flow"])
        i = max(i for i, s in enumerate(flow["main"]["steps"]) if s["op"] == "end")
        flow["main"]["steps"][i:i] = [S("s", ["list", [["c", 1]]]),
                                      {"op": "for", "to": "x", "in": ["list", [["c", k] for k in range(60)]],
                                       "do": [S("s", ["list", [["l", "s"], ["l", "s"]]])]}]
        flow["main"]["steps"][i + 2] = dict(flow["main"]["steps"][i + 2], v=["l", "s"])
        op3 = dict(op, flow=flow)
        raw3, _names3 = build(op3)
        a3, b3 = run_binary(op3, raw3, req, db), run_python(op3, view(flow)[0], req, db)
        self.assertEqual((a3[0] == "binary stopped", b3[0]), (True, 0))         # the binary stops, and so does the run

    def test_new_shapes_round_trip_and_run_like_the_binary(self):
        from bled import selftest
        it = next(x for x in selftest._items() if any(s.get("op") == "body" for s in x["figure"]["main"]["steps"]))
        c, f = copy.deepcopy(it["contract"]), copy.deepcopy(it["figure"])
        base = next(x for x in c["input"]["fields"] if x["in"] == "body")
        steps = f["main"]["steps"]
        bi = next(i for i, s in enumerate(steps) if s.get("op") == "body")
        at = next(i for i in range(bi, len(steps)) if steps[i].get("op") == "check") + 1
        br = next(b["key"] for b in c["branches"] if b.get("by") == "input" and "body" in (b.get("in") or []))
        fail = [{"op": "fail", "branch": br, "msg": ["text"], "det": ["c", None]}]
        tgt = lambda nm: ["ga", ["l", steps[bi]["to"]], nm]  # noqa: E731
        c["input"]["fields"] += [dict(copy.deepcopy(base), name="rank", type="int", min=1, max=5),
                                 dict(copy.deepcopy(base), name="mode", type="str", enum=["a", "b"])]
        steps[bi]["fields"] += ["rank", "mode"]
        steps[at:at] = [{"op": "if", "cond": ["cmp", "<", tgt("rank"), ["c", 1]], "then": copy.deepcopy(fail), "else": []},
                        {"op": "if", "cond": ["cmp", ">", tgt("rank"), ["c", 5]], "then": copy.deepcopy(fail), "else": []},
                        {"op": "if", "cond": ["cmp", "notin", tgt("mode"), ["list", [["c", "a"], ["c", "b"]]]],
                         "then": copy.deepcopy(fail), "else": []}]
        op = dict(stem="body_shape", contract=c, flow=f, exprno=it["exprno"])
        self.assertEqual(round_trip(f), [])
        src, _meta, _ = view(f)
        raw, _names = build(op)
        reqs = []
        for rank, mode in ((1, "a"), (5, "b"), (0, "a"), (6, "a"), (-1, "a"), (3, "c"), (3, ""), (3, "a")):
            for base_req, db in make_inputs(op, 1)[:2]:
                req = copy.deepcopy(base_req)
                if isinstance(req.get("body"), dict):
                    req["body"].update(rank=rank, mode=mode)
                reqs.append((req, db))
        n, bad, uns, ok2, ref = compare(op, src, raw, reqs)
        self.assertEqual(bad, [])
        self.assertEqual(uns, [])
        self.assertGreater(ref, 0)

    def test_rows_must_have_the_declared_columns(self):
        op = next(o for o in load_ops() if any(e["rw"] == "r" and e.get("cols") for e in o["contract"]["exprs"]))
        src, _meta, _ = view(op["flow"])
        raw, _names = build(op)
        e = next(e for e in op["contract"]["exprs"] if e["rw"] == "r" and e.get("cols"))
        req = make_req(op["contract"])
        for label, row in (("ok", {k: "5" for k in e["cols"]}), ("extra", dict({k: "5" for k in e["cols"]}, zz_extra="x")),
                           ("missing", {k: "5" for k in e["cols"][:-1]})):
            db = good_db(op["contract"], op["flow"], "5")
            db[e["key"]] = {"status": 0, "cols": ["", json.dumps([row])]}
            a, b = run_binary(op, raw, req, db), run_python(op, src, req, db)
            self.assertEqual(a, b, label)
            if label != "ok":
                self.assertEqual(b[0], 500, label)

    def test_role_check_round_trips(self):
        for cond in (["role", "admin"], ["not", ["role", "admin"]]):
            flow = copy.deepcopy(load_ops()[0]["flow"])
            flow["main"]["steps"].insert(2, {"op": "if", "cond": cond, "then": [{"op": "set", "to": "zz", "v": ["c", 1]}], "else": []})
            src, meta, stats = TP.to_python(flow)
            self.assertIn("flow.role('admin')", src)
            self.assertEqual(stats, {"raw": 0, "raw_step": 0})
            self.assertEqual(FP.from_python(src, meta), flow)

    def test_bad_inputs_of_the_commands_are_one_line(self):
        import contextlib
        import io
        from bled.decompile import __main__ as CLI
        ex = os.path.join(ROOT, "examples", "notes")
        contract = os.path.join(ex, "op_0000000a01.contract.json")
        with tempfile.TemporaryDirectory() as d:
            py = os.path.join(d, "a01.py")
            with open(py, "w", encoding="utf-8") as f:
                f.write(TP.to_python(load_ops()[0]["flow"])[0])
            files = {}
            for name, text in (("empty", ""), ("notjson", "{no"), ("list", "[1]"), ("badshape", '{"x": {"status": "a"}}'),
                               ("other", json.dumps({"insert_note": {"status": 0, "cols": ["", "1"]}}))):
                files[name] = os.path.join(d, name + ".json")
                with open(files[name], "w", encoding="utf-8") as f:
                    f.write(text)
            files["missing"] = os.path.join(d, "none.json")
            for what, args in [("db", ["--db", files[k]]) for k in files] + [("req", ["--req", files[k]]) for k in files] + \
                    [("contract", None)]:
                for name in (files if what == "contract" else ["x"]):
                    argv = ["run", py, "--contract", files[name] if what == "contract" else contract] + ([] if what == "contract" else args)
                    err, out = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                        rc = CLI.main(argv)
                    self.assertIn(rc, (1, 2), argv)
                    lines = [x for x in err.getvalue().split("\n") if x.strip()]
                    self.assertEqual(len(lines), 1, (argv, err.getvalue()))
                    self.assertTrue(lines[0].startswith(("error:", "refused:")), lines)
        # the sample file of all operations names the expression it does not have, with the fix
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = CLI.main(["run", py if False else os.path.join(ex, "none.py"), "--contract", contract])
        self.assertEqual(rc, 2)

    def test_refusal_says_how_to_run_it_now(self):
        op = load_ops()[1]
        req, db = make_inputs(op, 1)[0]
        flow = copy.deepcopy(op["flow"])
        # a form the emitter does not write yet (the step 'try'); and / or are written now
        flow["main"]["steps"].insert(0, {"op": "try", "do": [{"op": "set", "to": "zz", "v": ["c", 1]}],
                                         "catch": [{"types": ["ValueError"], "as": None,
                                                    "do": [{"op": "set", "to": "zz", "v": ["c", 2]}]}], "else": []})
        r = run_python(op, TP.to_python(flow)[0], req, db)
        self.assertEqual(r[0], "unsupported")
        self.assertIn("step 'try'", r[1])
        self.assertIn("To run it now:", r[1])
        self.assertIn("if", r[1].split("To run it now:")[1])

    def test_to_python_refuses_what_does_not_read_back(self):
        refused = 0
        spare = copy.deepcopy(load_ops()[0]["flow"])          # the examples have no and / or
        spare["main"]["steps"].insert(0, {"op": "set", "to": "t", "v": ["or", [["c", 1], ["c", 0]]]})
        flows = [op["flow"] for op in load_ops()] + [spare]
        for name in TP.FAULTS:
            TP.FAULT = name
            try:
                for flow in flows:
                    try:
                        TP.to_python(flow)
                    except TP.RoundTripError as e:
                        refused += 1
                        self.assertIn("flow/", str(e))
                        break
            finally:
                TP.FAULT = None
        self.assertEqual(refused, len(TP.FAULTS))
        flow = copy.deepcopy(load_ops()[0]["flow"])
        flow["main"]["steps"].insert(0, {"op": "set", "to": "z", "v": ["c", float("nan")]})
        with self.assertRaises((TP.RoundTripError, ValueError)):
            TP.to_python(flow)
        with self.assertRaises(FP.Unreadable):
            FP.from_python("def main():\n    z = 1e999\n", {})

    def test_decompile_precision_edge_cases(self):
        # 1. Negative zero (-0.0) survives round-trip cleanly (no UnaryOp failure)
        flow_nz = copy.deepcopy(load_ops()[0]["flow"])
        flow_nz["main"]["steps"].insert(0, {"op": "set", "to": "nz", "v": ["c", -0.0]})
        src_nz, meta_nz, _ = TP.to_python(flow_nz)
        back_nz = FP.from_python(src_nz, meta_nz)
        self.assertEqual(TP.canon(back_nz), TP.canon(flow_nz))
        # 2. Negative numeric literals and single-type except are accepted cleanly
        edited = "def main():\n    x = -42\n    y = -1.5\n    try:\n        z = x\n    except KeyError:\n        z = 0\n"
        fl = FP.from_python(edited, {})
        self.assertEqual(fl["main"]["steps"][0]["v"], ["c", -42])
        self.assertEqual(fl["main"]["steps"][1]["v"], ["c", -1.5])
        self.assertEqual(fl["main"]["steps"][2]["catch"][0]["types"], ["KeyError"])
        # 3. flow.one(...) expression round-trips cleanly without raw fallback
        flow_one = copy.deepcopy(load_ops()[0]["flow"])
        flow_one["main"]["steps"].insert(0, {"op": "set", "to": "x", "v": ["one", ["l", "xs"]]})
        src_one, meta_one, stats_one = TP.to_python(flow_one)
        self.assertEqual(stats_one["raw"], 0)
        self.assertIn("flow.one(xs)", src_one)
        self.assertEqual(TP.canon(FP.from_python(src_one, meta_one)), TP.canon(flow_one))
        # 4. Asymmetric/reserved definitions must be refused with line-numbered Unreadable
        for bad_src in (
            "def main(*args):\n    pass\n",
            "def main(**kw):\n    pass\n",
            "def main():\n    for flow in xs:\n        pass\n",
            "def main():\n    pass\n\ndef helper(flow):\n    return 1\n",
            "def main():\n    try:\n        x = 1\n    except KeyError as flow:\n        pass\n",
        ):
            with self.assertRaises(FP.Unreadable, msg=bad_src):
                FP.from_python(bad_src, {})


if __name__ == "__main__":
    unittest.main()
