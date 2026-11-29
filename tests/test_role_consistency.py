"""Who may do what is written in more than one place: the role gate at the entrance, the roles of each write expression, and the roles named
inside a statement (bled.has_role(array[...])). A change made in one place and not the others used to pass every check and get a seal,
because the binary is emitted again from the changed contract (reported on the tickets example: widen the entrance, keep the write
expression). Each case below changes the contract, emits the binary again from it (what a developer does), and asks the chain; the last
case asks the whole-figure check, which runs before sealing and sees every operation."""
import copy
import json
import unittest

from bled import paths
from bled.chain import chain as C
from bled.emit import emit as E
from bled.figures import whole

GATE_SQL_OLD = "array['agent', 'admin']"
GATE_SQL_NEW = "array['admin', 'agent', 'requester']"


def _op(example, op):
    d = paths.examples_dir(example)
    c, f, no = (json.loads((d / ("%s.%s.json" % (op, k))).read_text(encoding="utf-8")) for k in ("contract", "flow", "exprno"))
    return dict(op=op, contract=c, figure=f, exprno=no)


def _admit(it, edit):
    b = copy.deepcopy(it)
    edit(b["contract"])
    b["raw"], b["names"] = E.emit(b["contract"], b["figure"], b["exprno"])
    r = C.admit(b, C.Ctx())
    return r["ok"], " ".join(m for _n, st, m in r["stages"] if st != C.OK)


def _gate(c, roles):
    for g in c["gates"]:
        if g["kind"] == "role":
            g["roles"] = roles


def _writes(c, roles):
    for e in c["exprs"]:
        if e["rw"] == "w":
            e["roles"] = roles


def _sql(c):
    for e in c["exprs"]:
        e["sql"] = [s.replace(GATE_SQL_OLD, GATE_SQL_NEW) for s in e["sql"]]


class RolesInOneOperation(unittest.TestCase):
    """tickets op 05 (assign a ticket): role gate g2 = agent, admin; the write expression set_assignee enforces g2."""

    @classmethod
    def setUpClass(cls):
        cls.it = _op("tickets", "op_0000000c05")
        assert GATE_SQL_OLD in json.dumps(cls.it["contract"])

    def test_unchanged_and_the_whole_change_pass(self):
        self.assertTrue(_admit(self.it, lambda c: None)[0])
        ok, why = _admit(self.it, lambda c: (_gate(c, ["admin", "agent", "requester"]), _writes(c, ["admin", "agent", "requester"]), _sql(c)))
        self.assertTrue(ok, why)

    def test_gate_widened_write_kept(self):
        ok, why = _admit(self.it, lambda c: (_gate(c, ["admin", "agent", "requester"]), _sql(c)))
        self.assertFalse(ok)
        self.assertIn("S36", why)

    def test_write_narrowed_alone(self):
        ok, why = _admit(self.it, lambda c: _writes(c, ["admin"]))
        self.assertFalse(ok)
        self.assertIn("S36", why)

    def test_write_wider_than_gate(self):
        ok, why = _admit(self.it, lambda c: _writes(c, ["admin", "agent", "requester"]))
        self.assertFalse(ok)
        self.assertIn("S36", why)

    def test_statement_roles_kept(self):
        ok, why = _admit(self.it, lambda c: (_gate(c, ["admin", "agent", "requester"]), _writes(c, ["admin", "agent", "requester"])))
        self.assertFalse(ok)
        self.assertIn("S37", why)


class RolesAcrossOperations(unittest.TestCase):
    def test_no_role_gate_means_every_role(self):
        for example in ("notes", "tickets"):
            d = paths.examples_dir(example)
            cs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("op_*.contract.json"))]
            self.assertEqual(whole.check_dir(d / "figures", cs)[0], "ok")
            bad = copy.deepcopy(cs)
            c = next(c for c in bad if not any(g["kind"] == "role" for g in c["gates"]) and any(e["rw"] == "w" for e in c["exprs"]))
            e = next(e for e in c["exprs"] if e["rw"] == "w")
            e["roles"] = e["roles"][:1]
            st, lines = whole.check_dir(d / "figures", bad)
            self.assertNotEqual(st, "ok", example)
            self.assertTrue(any("D2_roles" in x for x in lines), (example, lines[:3]))


if __name__ == "__main__":
    unittest.main()
