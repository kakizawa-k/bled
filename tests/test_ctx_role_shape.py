"""The context row (expression c.ctx of the common table) and the shared part that reads it must agree on one shape.
The common table shipped with the package returned (user_id, tenant_id, role), the shared part read a fixed eleven-column row with the
roles as a JSON list in column 6, and the database's has_role reads the single role of bled.actor(). With the shipped table every request
of the tickets example ended in 500 (the context could not be read), and only the demo's hand-written adapter hid it.
Now the shared part builds the context from the columns that c.ctx declares (one place), the roles are a JSON list named "roles"
there, and the common table makes that list from the product's bled.actor() (whose single role the database guard keeps reading)."""
import json
import unittest

from bled import paths, runref
from bled.chain.chain import Ctx
from bled.emit import emit as E
from bled.flow import roleguard as RG


def _ctx_expr():
    return next(e for e in Ctx().common["exprs"] if e["key"] == "ctx")


def _row(role, roles_override=None):
    """what c.ctx returns for one user of the tickets example (bled.actor() = user u1, tenant t1, one role), column by declared column"""
    e = _ctx_expr()
    actor = {"user_id": "u1", "tenant_id": "t1", "role": role}
    out = [""]
    for col, typ in zip(e["cols"], e["col_types"]):
        if col in actor:
            out.append(actor[col])
        elif col == RG.ROLES and typ == "json":           # json_build_array(a.role)::text
            out.append(json.dumps([role]) if roles_override is None else roles_override)
        else:
            out.append(None)
    return out


class CtxRoleShape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            d = paths.examples_dir("tickets")
        except paths.ExamplesNotFound as exc:
            raise unittest.SkipTest("INFO: %s" % exc)
        cls.c, cls.f = (json.loads((d / ("op_0000000c05" + x)).read_text(encoding="utf-8")) for x in (".contract.json", ".flow.json"))
        cls.no = E.default_exprno(cls.c)
        cls.raw, _names = E.emit(cls.c, cls.f, cls.no)
        cls.lib = E.real_lib()[0]

    def _run(self, role, roles_override=None):
        one = {"status": 0, "cols": ["", "1"]}
        db = {"ctx": {"status": 0, "cols": _row(role, roles_override=roles_override)}, "authz_facts": {"status": 0, "cols": ["", "true"]},
              "set_assignee": one, "audit_ticket_assign": one}
        r = runref.run_mouth(self.raw, self.lib, dict(method="POST", path="/tickets/5/assign?assignee=u2"), db, self.no)
        calls = {x[0] if isinstance(x, (list, tuple)) else x for x in r.get("calls", [])}
        return r.get("status"), self.no["set_assignee"] in calls

    def test_the_shipped_ctx_finds_the_role(self):
        """op 05 (assign): the write expression set_assignee may be called by agent and admin"""
        self.assertEqual(self._run("agent"), (200, True))
        self.assertEqual(self._run("admin"), (200, True))
        self.assertEqual(self._run("requester"), (403, False))

    def test_non_list_roles_return_403_without_calling_db(self):
        for roles_val in (None, 42, True, False, 1.5, "xadminx", "agent", {"agent": True, "admin": True}, [["admin"]], [1, None, True]):
            with self.subTest(roles=roles_val):
                self.assertEqual(self._run("admin", roles_override=json.dumps(roles_val)), (403, False))

    def test_roles_are_a_json_list_in_the_shipped_ctx(self):
        e = _ctx_expr()
        self.assertIn(RG.ROLES, e["cols"])
        self.assertEqual(e["col_types"][e["cols"].index(RG.ROLES)], "json")

    def test_the_default_fake_ctx_has_the_declared_shape(self):
        self.assertEqual(len(runref.DEFAULT_CTX[1]), 1 + len(_ctx_expr()["cols"]))

    def test_emit_refuses_roles_without_a_roles_column(self):
        common = json.loads(json.dumps(Ctx().common))
        e = next(x for x in common["exprs"] if x["key"] == "ctx")
        i = e["cols"].index(RG.ROLES)
        e["cols"][i], e["col_types"][i] = "role", "text"
        with self.assertRaises(E.EmitError):
            E.emit(self.c, self.f, self.no, common=common)


if __name__ == "__main__":
    unittest.main()
