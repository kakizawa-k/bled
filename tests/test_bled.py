# -*- coding: utf-8 -*-
"""標準の unittest で、selftest と同じ中身を流す。実行: python -m unittest discover -s tests"""
import sys
import unittest
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bled import selftest  # noqa: E402
from bled.chain import chain as C  # noqa: E402


class BledSelfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = C.Ctx()
        cls.items = selftest._items()

    def last(self):
        name, ok = selftest.RES[-1]
        return name, ok

    def test_a_contract_and_flow(self):
        selftest.t_contract_flow(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_b_conform(self):
        selftest.t_conform(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_c_mutants(self):
        selftest.t_mutants(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_d_ed25519(self):
        selftest.t_ed25519()
        self.assertTrue(self.last()[1], self.last()[0])

    def test_e_chain_and_seal(self):
        selftest.t_chain(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_m_store_guard(self):
        selftest.t_store_guard(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_f_whole_figures(self):
        selftest.t_whole(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_g_loop(self):
        selftest.t_loop(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_h_runtime(self):
        from bled.runtime import control
        if not control.supported():
            self.skipTest('INFO: runtime requires Windows x64 or Linux x86-64')
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            selftest.t_runtime(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])
        self.assertEqual([str(w.message) for w in caught if issubclass(w.category, ResourceWarning)], [])

    def test_i_lib(self):
        selftest.t_lib(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_i_ref(self):
        selftest.t_ref(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])

    def test_o_stage_only_and_knockout(self):
        """each stage alone stops its fault (selftest item o); and with that one stage made blind, the item turns red for exactly that stage"""
        import functools
        from bled.seal import seal as S
        selftest.t_stage_only(self.items, self.ctx)
        self.assertTrue(self.last()[1], self.last()[0])
        base = selftest.stage_only(self.items, self.ctx)
        self.assertTrue(all(v >= 1 for v in base.values()), base)
        self.assertEqual(sorted(g for g in C.GATES if g not in base), [], "a registered gate has no fault of its own")
        for stage in list(C.GATES):                              # every registered gate, made blind one at a time
            C.CLOSE_FAULT.add(stage)
            try:
                got = selftest.stage_only(self.items, self.ctx)
            finally:
                C.CLOSE_FAULT.clear()
            self.assertEqual(got[stage], 0, "stage %s made blind, but item (o) did not turn red: %s" % (stage, got))
        blind_sealer = functools.partial(S.sign_store, admit_fn=lambda it, ctx, budget=None: dict(ok=True, stages=[]))      # a sealer that skips the re-check
        self.assertEqual(selftest.stage_only(self.items, self.ctx, sign=blind_sealer)["seal_recheck"], 0)
        real = C.run_whole
        C.run_whole = lambda *a, **k: (C.OK, "")                 # a chain that ignores the result of the whole figures
        try:
            self.assertEqual(selftest.stage_only(self.items, self.ctx)["whole"], 0)
        finally:
            C.run_whole = real

    def test_route_table_matches_whole_patterns(self):
        """two routes with one prefix (/notes/{id} and /notes/{id}/tags, same method) both get their own requests, whatever the order; two routes a request can fit both (/notes/{id} and /notes/zz) are refused, both"""
        import copy
        from bled.chain import onemap as OM
        from bled.emit import emit as E
        from bled.seal import seal as S
        base = next(it for it in self.items if "{" in it["contract"]["trigger"]["path"])
        method, path = base["contract"]["trigger"]["method"], base["contract"]["trigger"]["path"]

        def twin(new_path, cid):
            c, f = copy.deepcopy(base["contract"]), copy.deepcopy(base["figure"])
            c["id"] = f["contract"] = cid
            c["trigger"]["path"] = new_path
            raw, names = E.emit(c, f, base["exprno"])
            return dict(op=cid, contract=c, figure=f, raw=raw, names=names, exprno=base["exprno"])
        for cid in ("op_00000aaa01", "op_00000aaa02", "op_00000aaa03", "op_00000aaa04"):      # ids whose mouth ids fall on both sides of the original's
            tags = twin(path + "/tags", cid)
            for items in ([tags] + self.items, self.items + [tags]):
                self.assertEqual(OM.clashes(items), {})
                bund, _info = S.store_to_bundle(items, [], self.ctx)
                self.assertEqual(OM.bundle_errors(bund, items), [])
                for it, p in ((base, path.replace("{id}", "5")), (tags, path.replace("{id}", "5") + "/tags")):
                    r = OM.dispatch(bund, method, p)
                    self.assertEqual(r[5], C.mouth_id(it["raw"]), (cid, p))
        c_lit = copy.deepcopy(base["contract"])
        c_lit["id"], c_lit["trigger"]["path"] = "op_00000aaa05", path.replace("{id}", "zz")
        lit = dict(base, op="op_00000aaa05", contract=c_lit)
        cl = OM.clashes(self.items + [lit])
        self.assertEqual(sorted(cl), sorted([self.items.index(base), len(self.items)]))
        for bad in ("/a b", "/a//b", "/a/{x}{y}", "/a/{x", "/a\\b", "/a:b", "a", "/a/", "/notes/a{id}", "/notes/{id}.json", "/notes/{a}-{b}", "/a/%2e"):
            c = copy.deepcopy(base["contract"])
            c["trigger"]["path"] = bad
            from bled.contract import check_contract as CC
            self.assertTrue(CC.validate(c, self.ctx.schema_rev2, self.ctx.schema_rev2), bad)

    def test_role_branch(self):
        """a flow that branches on the caller's role: an expression that declares roles is reached only by those roles; a branch on a role the gate does not admit, or swapped branches, is refused by the gates stage"""
        import copy
        import json
        from bled import paths
        from bled.emit import emit as E
        try:
            d = paths.examples_dir("tickets")
        except paths.ExamplesNotFound as exc:
            self.skipTest("INFO: %s" % exc)
        c, f, no = (json.loads((d / ("op_0000000c02" + x)).read_text(encoding="utf-8")) for x in (".contract.json", ".flow.json", ".exprno.json"))
        la = next(e for e in c["exprs"] if e["key"] == "list_all")
        adm = copy.deepcopy(la)
        adm["key"], adm["slot"], adm["roles"] = "list_all_admin", max(e["slot"] for e in c["exprs"]) + 1, ["admin"]
        la["roles"] = ["agent"]
        c["exprs"].append(adm)
        for b in c["branches"]:
            for k in ("must", "may"):
                if isinstance(b.get(k), list) and "list_all" in b[k]:
                    b[k] = [x for x in b[k] if x != "list_all"]
                    b["may"] = sorted(set(b.get("may") or []) | {"list_all", "list_all_admin"})
        no["list_all_admin"] = (c.get("expr_base") or 10000) + adm["slot"] - 1
        steps = f["main"]["steps"]
        i = next(k for k, s in enumerate(steps) if s.get("op") == "set" and isinstance(s.get("v"), list) and s["v"][0] == "rows")
        user = next(s["to"] for s in steps if s.get("op") == "set" and s.get("v") == ["ctx"])
        agent, admin = copy.deepcopy(steps[i]), copy.deepcopy(steps[i])
        admin["v"][1] = "list_all_admin"
        steps[i] = {"op": "if", "cond": ["role", "admin"], "then": [admin], "else": [agent]}      # the dedicated form: the role of the caller's ticket (no operand to choose)

        def stages(c2, f2):
            raw, names = E.emit(c2, f2, no)
            return {a: b for a, b, _m in C.admit(dict(op="x", contract=c2, figure=f2, raw=raw, names=names, exprno=no), self.ctx)["stages"]}
        self.assertEqual([a for a, b in stages(c, f).items() if b != "ok"], [])
        # the roles of an expression are enforced where the expression is called: the emitter writes the check from the contract, before the call.
        # Whatever the flow says (the role test removed, swapped, made constant, the ticket rewritten), a ticket without the role never reaches the expression.
        from bled import runref
        lib = E.real_lib()[0]
        rows = {"status": 0, "cols": ["", json.dumps([{k: "5" for k in la["cols"]}])]}

        def run(f2, roles):
            raw, _names = E.emit(c, f2, no)
            tk = {"status": 0, "cols": ["", "u1", "t1", json.dumps(roles)]}
            r = runref.run_mouth(raw, lib, dict(method="GET", path="/tickets"), {"ctx": tk, "authz_facts": {"status": 0, "cols": ["", "true"]}, "list_all": rows, "list_all_admin": rows}, no)
            return r.get("status"), {x[0] if isinstance(x, (list, tuple)) else x for x in r.get("calls", [])}
        f_owner = copy.deepcopy(f)
        f_owner["main"]["steps"][i]["cond"][1] = "owner"                          # a role no ticket carries
        f_swap = copy.deepcopy(f)
        f_swap["main"]["steps"][i]["then"], f_swap["main"]["steps"][i]["else"] = [agent], [admin]      # the branches swapped
        f_none = copy.deepcopy(f)
        f_none["main"]["steps"][i] = copy.deepcopy(admin)                           # the role test removed: every caller is sent to the admin's read
        f_const = copy.deepcopy(f)
        f_const["main"]["steps"][i]["cond"] = ["cmp", "==", ["c", 1], ["c", 1]]     # the role test replaced by a constant
        f_forged = copy.deepcopy(f_none)
        f_forged["main"]["steps"].insert(i, {"op": "setitem", "on": ["ctx"], "key": ["c", "roles"], "v": ["list", [["c", "admin"]]]})   # the ticket rewritten by the flow
        for name, f2 in (("honest", f), ("owner", f_owner), ("swap", f_swap), ("none", f_none), ("const", f_const), ("forged", f_forged)):
            for roles in (["agent"], ["admin"], ["agent", "admin"], []):
                _st, cl = run(f2, roles)
                self.assertFalse(no["list_all_admin"] in cl and "admin" not in roles, (name, roles))
                self.assertFalse(no["list_all"] in cl and "agent" not in roles, (name, roles))
        f_not = copy.deepcopy(f)
        f_not["main"]["steps"][i] = {"op": "if", "cond": ["not", ["role", "admin"]], "then": [agent], "else": [admin]}
        self.assertEqual([a for a, b in stages(c, f_not).items() if b != "ok"], [])
        for bad_roles in (None, 42, True, "xadminx", {"admin": True}):
            for name, f2 in (("honest", f), ("not_admin", f_not), ("forged", f_forged)):
                st, cl = run(f2, bad_roles)
                self.assertEqual(st, 403, (name, bad_roles))
                self.assertNotIn(no["list_all_admin"], cl, (name, bad_roles))
                self.assertNotIn(no["list_all"], cl, (name, bad_roles))
        self.assertEqual(run(f, ["agent"])[0], 200)
        self.assertEqual(run(f_none, ["agent"])[0], 403)
        self.assertEqual(run(f_forged, ["agent"])[0], 403)
        self.assertEqual(run(f_none, ["admin"])[0], 200)
        # a contract whose roles changed needs a new binary: the old one is refused (re-emit)
        c_more = copy.deepcopy(c)
        next(e for e in c_more["exprs"] if e["key"] == "list_all")["roles"] = ["agent", "admin"]
        raw0, names0 = E.emit(c, f, no)
        st = {a: b for a, b, _m in C.admit(dict(op="x", contract=c_more, figure=f, raw=raw0, names=names0, exprno=no), self.ctx)["stages"]}
        self.assertNotEqual(st["reemit"], "ok")

    def test_business_number(self):
        """a business limit is a range of an input field in the contract: the emitter writes the refusal from the contract, so an input over the limit never reaches an expression, whatever the flow says"""
        import copy
        from bled import runref
        from bled.emit import emit as E
        it = next(x for x in self.items if x["contract"]["trigger"]["method"] == "POST" and x["contract"]["trigger"]["path"] == "/notes")
        c, f, no = copy.deepcopy(it["contract"]), copy.deepcopy(it["figure"]), it["exprno"]
        fld = next(x for x in c["input"]["fields"] if x["in"] == "query" and x["name"] == "title")
        fld["max_len"] = 3                                               # the business limit
        lib = E.real_lib()[0]
        one = {"status": 0, "cols": ["", "1"]}
        steps = f["main"]["steps"]
        at = next(i for i, s in enumerate(steps) if s.get("op") == "check") + 1
        tl = next(s["to"] for s in steps if s.get("op") == "in" and s["field"] == "query.title")
        br = next(b["key"] for b in c["branches"] if b.get("by") == "input")
        fail = {"op": "fail", "branch": br, "msg": ["text"], "det": ["c", None]}
        ln = ["builtin", "len", [["l", tl]]]
        c_len = copy.deepcopy(c)
        c_len["parts"] = sorted(set(c_len.get("parts") or []) | {"lib.bi.len"})

        def run(c2, f2, title):
            raw, _names = E.emit(c2, f2, no)
            r = runref.run_mouth(raw, lib, dict(method="POST", path="/notes?title=" + title), {"insert_note": one, "audit_note_create": one}, no)
            return r.get("status"), {x[0] if isinstance(x, (list, tuple)) else x for x in r.get("calls", [])}
        flows = [(c, f)]                                                 # the flow says nothing about the limit
        for cond in (["cmp", "<", ln, ["c", 3]], ["cmp", ">", ["c", 3], ["c", 3]], ["cmp", ">", ln, ["c", 99]]):      # a reversed test, a decoy, another number
            f2 = copy.deepcopy(f)
            f2["main"]["steps"].insert(at, {"op": "if", "cond": cond, "then": [copy.deepcopy(fail)], "else": []})
            flows.append((c_len, f2))
        for c2, f2 in flows:
            st, cl = run(c2, f2, "abcd")                                 # one over the limit
            self.assertEqual(st, 422)
            self.assertNotIn(no["insert_note"], cl)
        st, cl = run(c, f, "abc")                                        # at the limit
        self.assertEqual(st, 200)
        self.assertIn(no["insert_note"], cl)
        # the limit is in the binary: a contract whose limit changed needs a new binary (re-emit refuses the old one)
        c99 = copy.deepcopy(c)
        next(x for x in c99["input"]["fields"] if x["in"] == "query" and x["name"] == "title")["max_len"] = 99
        raw0, names0 = E.emit(c, f, no)
        st = {a: b for a, b, _m in C.admit(dict(op="x", contract=c99, figure=f, raw=raw0, names=names0, exprno=no), self.ctx)["stages"]}
        self.assertNotEqual(st["reemit"], "ok")
        self.assertEqual([a for a, b, _m in C.admit(dict(op="x", contract=c, figure=f, raw=raw0, names=names0, exprno=no), self.ctx)["stages"] if b != "ok"], [])

    def test_close_unknown_key_refused_by_shape(self):
        """a key the shape does not declare, added to any object of a contract / flow, is refused by the shape check (nothing can hide outside the checks)"""
        import json
        from bled.contract import check_contract as CC
        from bled.flow import check_figure as CF
        n = kept = 0
        for it in self.items:
            for which, doc in (("contract", it["contract"]), ("figure", it["figure"])):
                paths = []

                def walk(x, p):
                    if isinstance(x, dict):
                        paths.append(p)
                        for k, v in x.items():
                            walk(v, p + (k,))
                    elif isinstance(x, list):
                        for i, v in enumerate(x):
                            walk(v, p + (i,))
                walk(doc, ())
                for p in paths:
                    d = json.loads(json.dumps(doc))
                    x = d
                    for k in p:
                        x = x[k]
                    x["unknown_x"] = 1
                    bad = CC.validate(d, self.ctx.schema_rev2, self.ctx.schema_rev2) if which == "contract" else CF.validate(d, self.ctx.figure_schema, self.ctx.figure_schema)
                    n += 1
                    kept += not bad
        self.assertGreater(n, 200)
        self.assertEqual(kept, 0, "%d of %d unknown keys were not refused by the shape check" % (kept, n))

    def test_close_every_leaf_changes_the_fingerprint(self):
        """every rewrite of every leaf of a contract / flow (notes aside) changes the source fingerprint the emitter puts into the binary"""
        from bled.conform import mutate_src as MS
        from bled.emit import emit as E
        n = same = 0
        for it in self.items:
            c, f, no = it["contract"], it["figure"], it["exprno"]
            base = E.src_digest(c, f, no)
            for mut in MS.enumerate_all(c, f):
                if MS.is_note(mut):
                    continue
                try:
                    d = MS.apply(c if mut[0] == "contract" else f, mut)
                except (KeyError, IndexError, TypeError):
                    continue
                if d is None:
                    continue
                n += 1
                same += E.src_digest(d if mut[0] == "contract" else c, d if mut[0] == "flow" else f, no) == base
        self.assertGreater(n, 5000)
        self.assertEqual(same, 0, "%d of %d rewrites left the fingerprint unchanged" % (same, n))

    def test_emit_compare_and_len(self):
        """the emitter writes < and > on len(); a flow with one comparison made wrong is refused by conform and by the re-emit match"""
        import copy
        import json
        from bled.emit import emit as E
        from bled import paths
        try:
            d = paths.examples_dir("tickets") / "finding_body_range"
        except paths.ExamplesNotFound as exc:
            self.skipTest("INFO: %s" % exc)
        if not (d / "op_0000000c05.contract.json").is_file():
            self.skipTest("INFO: %s has no op_0000000c05" % d)
        c = json.loads((d / "op_0000000c05.contract.json").read_text(encoding="utf-8"))
        f = json.loads((d / "op_0000000c05.flow.json").read_text(encoding="utf-8"))
        no = json.loads((d / "op_0000000c05.exprno.json").read_text(encoding="utf-8"))
        steps = f["main"]["steps"]
        ifs = [i for i, s in enumerate(steps) if s.get("op") == "if" and s["cond"][0] == "cmp" and s["cond"][1] in ("<", ">") and s["cond"][2][0] == "builtin"]     # the sample's own length checks
        self.assertGreaterEqual(len(ifs), 2)
        raw, names = E.emit(c, f, no)
        r = C.admit(dict(op="x", contract=c, figure=f, raw=raw, names=names, exprno=no), self.ctx)
        self.assertTrue(r["ok"], [(a, b, m[:120]) for a, b, m in r["stages"] if b != "ok"])
        n = 0
        for i in ifs:
            op, lhs, rhs = steps[i]["cond"][1:]
            for cond in (["cmp", {"<": ">", ">": "<"}[op], lhs, rhs], ["cmp", op, lhs, ["c", rhs[1] + 1]], ["cmp", op, lhs, ["c", rhs[1] - 1]],
                         ["cmp", op, lhs[2][0], rhs], ["cmp", op + "=", lhs, rhs], ["cmp", op, rhs, lhs]):
                f3 = copy.deepcopy(f)
                f3["main"]["steps"][i]["cond"] = cond
                st = {a: b for a, b, _m in C.admit(dict(op="x", contract=c, figure=f3, raw=raw, names=names, exprno=no), self.ctx)["stages"]}
                n += 1
                self.assertNotEqual(st["conform"], "ok", cond)
                self.assertNotEqual(st["reemit"], "ok", cond)
        self.assertGreaterEqual(n, 12)

    def test_run_cli(self):
        """`bled run <口> --input <JSON> --db <偽の返り>`: 成功の道 (2xx) と、入力の検査の拒否 (422)。"""
        import contextlib
        import io
        import json
        import tempfile
        from bled import cli
        it = self.items[1]                                    # POST /notes?title=...
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "m.mouth.blex").write_bytes(it["raw"])
            (td / "m.exprno.json").write_text(json.dumps(it["exprno"]), encoding="utf-8")
            (td / "db.json").write_text(json.dumps({"insert_note": {"status": 0, "cols": ["", "1"]}, "audit_note_create": {"status": 0, "cols": ["", "1"]}}), encoding="utf-8")
            outs = []
            for path in ("/notes?title=hello", "/notes"):
                (td / "in.json").write_text(json.dumps(dict(method="POST", path=path)), encoding="utf-8")
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = cli.main(["run", str(td / "m.mouth.blex"), "--input", str(td / "in.json"), "--db", str(td / "db.json"), "--calls"])
                outs.append((code, buf.getvalue()))
        self.assertEqual(outs[0][0], 0)
        self.assertIn("status: 200", outs[0][1])
        self.assertIn("call: 10001", outs[0][1])             # 書く式が呼ばれた
        self.assertIn("status: 422", outs[1][1])
        self.assertNotIn("call: 10001", outs[1][1])          # 検査で断られた入力は、書く式に届かない

    def test_timing(self):
        """chain build の段ごとの時間 (--timing の元): 段の名前と全体の図の時間が集まる。"""
        import tempfile
        C.timing_start()
        with tempfile.TemporaryDirectory() as td:
            C.build_store(self.items, td, self.ctx, selftest._lib())
        T = dict(C.TIMES)
        C.TIMES = None
        for k in ("contract", "flow", "conform", "audit_flow", "whole"):
            self.assertIn(k, T)
            self.assertGreaterEqual(T[k], 0.0)

    def test_devdb(self):
        """偽の DB: open・式・COMMIT の組に、実行系が読める形で答える。status が 0 でなければ ErrorResponse。"""
        import socket
        import struct
        from bled.devdb import DevDB, _msg
        db = DevDB(0, {5: (0, [b"", b"abc"]), 6: (1, [])})
        try:
            address = db.srv.getsockname()
            with self.assertRaises(OSError):
                DevDB(address[1])
            self.assertEqual(db.conns, 0)
            c = socket.create_connection(address, timeout=3)
            c.sendall(struct.pack(">II", 8, 196608))
            self.assertIn(b"Z", c.recv(200))

            def unit(no):
                bind = b"\0\0" + struct.pack(">HH", 0, 2) + struct.pack(">i", 1) + b"t" + struct.pack(">i", len(str(no))) + str(no).encode() + struct.pack(">H", 0)
                return _msg(b"P", b"\0select 1\0" + struct.pack(">H", 0)) + _msg(b"B", bind) + _msg(b"E", b"\0" + struct.pack(">I", 0)) + _msg(b"S")
            c.sendall(unit(5))
            self.assertIn(b"abc", c.recv(500))
            c.sendall(unit(6))
            self.assertIn(b"fake database error", c.recv(500))
            c.close()
        finally:
            db.close()


class NewAndDoctor(unittest.TestCase):
    def test_new_project_and_messages(self):
        ctx = C.Ctx()
        selftest.t_new(selftest._items(), ctx)
        for name, ok in selftest.RES[-2:]:
            self.assertTrue(ok, name)

    def test_doctor_runs(self):
        import io
        from contextlib import redirect_stdout
        from bled import doctor
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = doctor.run()
        self.assertEqual(code, 0)
        self.assertIn("Python", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
