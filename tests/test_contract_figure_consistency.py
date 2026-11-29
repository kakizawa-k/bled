"""The same thing said in two places must agree before anything is sealed. Each case below changes one side, emits the binary again from the
changed sources (what a developer does), and asks the chain. Before these rules every case here was admitted and sealed, and the binary did
something other than what the contract says (found by rewriting every leaf of the samples and re-emitting: 2026-11-29).

  1 the output shape (outputs) and the value the success end returns     F51
  2 the select names, cols, the column a flow reads, and the column types S38, F52, F23
  3 the name read from a write result (only rowcount exists)             F53
  5 built on every way a branch ends                                      F30
  6 the audit and may of a gate branch, and what the frame writes         S39, F34
  7 the expression numbers and expr_base + slot - 1                       S40
(4, a statement that does not parse, is found by the guard's check against the database: tests.test_guard.)"""
import copy
import json
import unittest

from bled import paths
from bled.chain import chain as C
from bled.emit import emit as E


def _op(example, op):
    d = paths.examples_dir(example)
    c, f, no = (json.loads((d / ("%s.%s.json" % (op, k))).read_text(encoding="utf-8")) for k in ("contract", "flow", "exprno"))
    return dict(op=op, contract=c, figure=f, exprno=no)


def _admit(it, contract=None, flow=None, exprno=None):
    b = copy.deepcopy(it)
    if contract:
        contract(b["contract"])
    if flow:
        flow(b["figure"])
    if exprno:
        exprno(b["exprno"])
    b["raw"], b["names"] = E.emit(b["contract"], b["figure"], b["exprno"])
    r = C.admit(b, C.Ctx())
    return r["ok"], " ".join(m for _n, st, m in r["stages"] if st != C.OK)


class Base(unittest.TestCase):
    def refused(self, code, *a, **k):
        ok, why = _admit(*a, **k)
        self.assertFalse(ok, "admitted; expected %s" % code)
        self.assertIn(code, why)


class OutputShape(Base):
    @classmethod
    def setUpClass(cls):
        cls.a01 = _op("notes", "op_0000000a01")          # GET /notes: outputs.ok = {items: list}, open: false

    def test_unchanged_passes(self):
        self.assertTrue(_admit(self.a01)[0])

    def test_end_returns_more_than_a_closed_output(self):
        def add(f):
            f["main"]["steps"][2]["v"][1].append([["c", "who"], ["ga", ["l", "user"], "email"]])
        self.refused("F51", self.a01, flow=add)

    def test_output_field_renamed(self):
        self.refused("F51", self.a01, contract=lambda c: c["outputs"]["ok"]["fields"][0].__setitem__("name", "itemsx"))

    def test_output_field_type(self):
        self.refused("F51", self.a01, contract=lambda c: c["outputs"]["ok"]["fields"][0].__setitem__("type", "int"))

    def test_success_branch_without_out(self):
        def drop(c):
            for b in c["branches"]:
                if b["by"] == "ok":
                    b["out"] = None
        self.refused("F51", self.a01, contract=drop)


class Columns(Base):
    @classmethod
    def setUpClass(cls):
        cls.a01 = _op("notes", "op_0000000a01")
        cls.c06 = _op("tickets", "op_0000000c06")        # get_status: select status ... ; the flow reads row["status"]

    def test_cols_without_the_select_names(self):
        self.refused("S38", self.a01, contract=lambda c: c["exprs"][0]["cols"].__setitem__(0, "idx"))

    def test_flow_reads_a_column_the_expression_does_not_have(self):
        def rename(c):
            e = next(e for e in c["exprs"] if e["key"] == "get_status")
            e["cols"][0] = "state"
            e["sql"][0] = e["sql"][0].replace("select status from", "select status as state from")
        self.refused("F52", self.c06, contract=rename)

    def test_column_types(self):
        self.refused("F23", self.c06, contract=lambda c: next(e for e in c["exprs"] if e["key"] == "get_status")["col_types"].__setitem__(0, "int"))


class WriteResult(Base):
    def test_only_rowcount(self):
        c05 = _op("tickets", "op_0000000c05")

        def rename(f):
            s = json.dumps(f)
            assert '"rowcount"' in s
            f.clear()
            f.update(json.loads(s.replace('"rowcount"', '"rowcountx"', 1)))
        self.refused("F53", c05, flow=rename)


class Built(Base):
    @classmethod
    def setUpClass(cls):
        cls.c06 = _op("tickets", "op_0000000c06")

    def test_every_built_branch(self):
        for key in ("ok", "input_path", "gate_g2", "gate_g1"):
            with self.subTest(branch=key):
                ok, why = _admit(self.c06, contract=lambda c, k=key: next(b for b in c["branches"] if b["key"] == k).__setitem__("built", False))
                self.assertFalse(ok, key)
                self.assertIn("F30", why)


class GateBranches(Base):
    @classmethod
    def setUpClass(cls):
        cls.c06 = _op("tickets", "op_0000000c06")

    def test_role_gate_audit(self):
        for wrong in (None, "c.unauth"):
            with self.subTest(audit=wrong):
                self.refused("S39", self.c06, contract=lambda c, w=wrong: next(b for b in c["branches"] if b["key"] == "gate_g2").__setitem__("audit", w))

    def test_login_gate_audit(self):
        self.refused("S39", self.c06, contract=lambda c: next(b for b in c["branches"] if b["key"] == "gate_g1").__setitem__("audit", None))

    def test_login_gate_may(self):
        self.refused("F34", self.c06, contract=lambda c: next(b for b in c["branches"] if b["key"] == "gate_g1").__setitem__("may", []))


class Numbers(Base):
    @classmethod
    def setUpClass(cls):
        cls.a02 = _op("notes", "op_0000000a02")

    def test_slot_moved_without_the_numbers(self):
        self.refused("S40", self.a02, contract=lambda c: c["exprs"][1].__setitem__("slot", c["exprs"][1]["slot"] + 1))

    def test_expr_base_null(self):
        self.refused("S40", self.a02, contract=lambda c: c.__setitem__("expr_base", None))


if __name__ == "__main__":
    unittest.main()
