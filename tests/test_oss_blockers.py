# -*- coding: utf-8 -*-
"""Regression tests for OSS release blockers fixed on this branch."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.pop("BLED_LANG", None)

from bled import cli, messages as M  # noqa: E402

NOTES = ROOT / "examples" / "notes"
OP = "op_0000000a01"


class OssBlockerFixes(unittest.TestCase):
    def test_english_contract_check_names_unknown_and_missing_fields(self):
        self.assertIn("unknown field bogus_col", M.localize("J", "知らない欄 bogus_col"))
        self.assertIn("field req_col is missing", M.localize("J", "欄 req_col が無い"))
        self.assertIn("the value is not 'abc'", M.localize("J", "値が 'abc' でない"))
        self.assertIn("undefined instruction FOOBAR", M._phr("定義に無い命令 FOOBAR"))

        with tempfile.TemporaryDirectory() as td:
            c = json.loads((NOTES / (OP + ".contract.json")).read_text(encoding="utf-8"))
            c["totally_unknown_field"] = 123
            p = Path(td) / "bad.contract.json"
            p.write_text(json.dumps(c), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                rc = cli.main(["contract", "check", str(p)])
            self.assertEqual(rc, 1)
            self.assertIn("totally_unknown_field", out.getvalue())

    def test_emit_refuses_flow_failing_flow_check(self):
        with tempfile.TemporaryDirectory() as td:
            f = json.loads((NOTES / (OP + ".flow.json")).read_text(encoding="utf-8"))
            # Break flow: remove the ending step so F11 fails
            f["main"]["steps"] = f["main"]["steps"][:-1]
            fp = Path(td) / "bad.flow.json"
            fp.write_text(json.dumps(f), encoding="utf-8")
            out_dir = Path(td) / "out"
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                rc = cli.main(["emit", str(NOTES / (OP + ".contract.json")), str(fp), "--out", str(out_dir)])
            self.assertNotEqual(rc, 0)
            self.assertFalse(list(out_dir.glob("*.mouth.blex")) if out_dir.exists() else [])

    def test_contract_sql_strip_and_app_table_precision(self):
        from bled.contract import check_contract as CC
        # 1. strip_sql handles PostgreSQL E'...' escapes, $$...$$ dollar strings, and nested /* */ comments
        s1 = CC.strip_sql(["SELECT E'don\\'t /* drop */', $$DELETE FROM app.x$$ /* outer /* inner */ still */ FROM app.notes"])
        self.assertNotIn("drop", s1)
        self.assertNotIn("delete", s1)
        self.assertIn("from app.notes", s1)
        # 2. S18 cannot be bypassed by putting 'category'/'action' inside a SQL comment
        common = json.loads((ROOT / "bled" / "contract" / "common.json").read_text(encoding="utf-8"))
        c = json.loads((NOTES / "op_0000000a02.contract.json").read_text(encoding="utf-8"))
        c["exprs"][1]["sql"] = [
            "insert into app.audit_log (tenant_id, user_id, category, action, status, target_type, target_id, metadata, created_at) "
            "values (bled.tenant(), bled.ticket_user(), 'other', 'spoof', $1->>2, $1->>3, $1->>4, $1->>5::jsonb, now()) -- 'notes' 'create'"
        ]
        errs = CC.semantic(c, common)
        self.assertTrue(any(code == "S18" for code, _, _ in errs), errs)
        # 3. S16 catches undeclared app.* table in SQL
        c2 = json.loads((NOTES / "op_0000000a01.contract.json").read_text(encoding="utf-8"))
        c2["exprs"][0]["sql"] = ["select id from app.notes join app.secret_tbl on true where tenant_id = bled.tenant()"]
        errs2 = CC.semantic(c2, common)
        self.assertTrue(any(code == "S16" and "app.secret_tbl" in msg for code, _, msg in errs2), errs2)

    def test_emit_rich_exprs_procs_and_builtins_conform(self):
        from bled.chain import chain as CH
        from bled.decompile import from_python as FP, to_python as TP
        from bled.emit import emit as E
        c = json.loads((NOTES / (OP + ".contract.json")).read_text(encoding="utf-8"))
        f = json.loads((NOTES / (OP + ".flow.json")).read_text(encoding="utf-8"))
        c.setdefault("parts", [])
        for part in ("lib.bi.abs", "lib.bi.isinstance", "lib.bi.max", "lib.bi.str"):
            if part not in c["parts"]:
                c["parts"].append(part)
        # Add helper proc using and/or/is not None/isinst/ife/builtins/return + for tuple unpack + break/continue
        f["procs"] = [
            {
                "name": "pick_tag",
                "params": ["a", "b"],
                "steps": [
                    {"op": "set", "to": "flag", "v": ["cmp", "isnot", ["l", "a"], ["c", None]]},
                    {"op": "if", "cond": ["and", [["l", "flag"], ["isinst", ["l", "b"], "int"]]],
                     "then": [{"op": "return", "v": ["ife", ["cmp", ">", ["l", "b"], ["c", 0]], ["builtin", "abs", [["l", "b"]]], ["or", [["l", "a"], ["c", "fallback"]]]]}],
                     "else": [{"op": "return", "v": ["builtin", "str", [["builtin", "max", [["list", [["c", 1], ["c", 7]]]]]]]}]},
                ],
            }
        ]
        extra = [
            {"op": "set", "to": "tval", "v": ["callfn", "pick_tag", [["c", "ok"], ["c", 5]]]},
            {"op": "for", "to": ["k", "v"], "in": ["list", [["list", [["c", "a"], ["c", 1]]]]], "do": [
                {"op": "if", "cond": ["cmp", "==", ["l", "k"], ["c", "skip"]], "then": [{"op": "continue"}], "else": []},
                {"op": "if", "cond": ["cmp", "==", ["l", "v"], ["c", 99]], "then": [{"op": "break"}], "else": []},
            ]},
        ]
        f["main"]["steps"] = f["main"]["steps"][:-1] + extra + [f["main"]["steps"][-1]]
        exprno = E.default_exprno(c)
        raw, names = E.emit(c, f, exprno)
        res = CH.admit(dict(contract=c, figure=f, raw=raw, names=names, exprno=exprno), CH.Ctx())
        self.assertTrue(res["ok"], res["stages"])
        # Also verify to_python -> from_python round-trip on the proc + rich expressions (without break/continue)
        f_rt = json.loads(json.dumps(f))
        f_rt["main"]["steps"] = f["main"]["steps"][:-2] + [f["main"]["steps"][-1]]
        src, meta, _ = TP.to_python(f_rt)
        self.assertEqual(TP.canon(FP.from_python(src, meta)), TP.canon(f_rt))

    def test_emit_methods_floats_fstr_add_neg_slice_conform(self):
        from bled.chain import chain as CH
        from bled.emit import emit as E
        c = json.loads((NOTES / (OP + ".contract.json")).read_text(encoding="utf-8"))
        f = json.loads((NOTES / (OP + ".flow.json")).read_text(encoding="utf-8"))
        c.setdefault("parts", [])
        for part in ("lib.str.strip", "lib.str.lower", "lib.dict.get", "lib.list.append"):
            if part not in c["parts"]:
                c["parts"].append(part)
        extra = [
            {"op": "set", "to": "s_clean", "v": ["meth", "lower", ["meth", "strip", ["c", "  Hello  "], []], []]},
            {"op": "set", "to": "s_sub", "v": ["sl", ["l", "s_clean"], ["c", 0], ["c", 3]]},
            {"op": "set", "to": "f_val", "v": ["bin", "+", ["c", 1.5], ["neg", ["c", 0.5]]]},
            {"op": "set", "to": "msg", "v": ["fstr", ["v=", ["fmt", ["l", "s_sub"], None], ":", ["fmt", ["l", "f_val"], None]]]},
            {"op": "set", "to": "d_map", "v": ["dict", [[["c", "a"], ["c", 10]]]]},
            {"op": "set", "to": "d_hit", "v": ["meth", "get", ["l", "d_map"], [["c", "a"], ["c", 0]]]},
            {"op": "set", "to": "lst_v", "v": ["list", [["l", "d_hit"]]]},
            {"op": "do", "v": ["meth", "append", ["l", "lst_v"], [["l", "msg"]]]},
        ]
        f["main"]["steps"] = f["main"]["steps"][:-1] + extra + [f["main"]["steps"][-1]]
        exprno = E.default_exprno(c)
        raw, names = E.emit(c, f, exprno)
        res = CH.admit(dict(contract=c, figure=f, raw=raw, names=names, exprno=exprno), CH.Ctx())
        self.assertTrue(res["ok"], res["stages"])


if __name__ == "__main__":
    unittest.main()
