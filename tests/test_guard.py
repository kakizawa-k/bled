# -*- coding: utf-8 -*-
"""Tests of bled.guard against a real PostgreSQL. Skipped unless a server is named:
  BLED_GUARD_PORT=<port> [BLED_GUARD_ADMIN=<superuser role>] [PGPASSWORD=...] python -m unittest tests.test_guard
The tests install the notes example into the database bled_guard_test (recreated), so use a throwaway server."""
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bled.guard import attack, gen_checks, install, pg  # noqa: E402

PORT = os.environ.get("BLED_GUARD_PORT")
ADMIN = os.environ.get("BLED_GUARD_ADMIN", "postgres")
DB = "bled_guard_test"
HAVE = bool(PORT) and bool(os.environ.get("BLED_PSQL") or shutil.which("psql"))


class GenChecks(unittest.TestCase):          # no database needed
    def test_rules_from_contracts(self):
        rows = gen_checks.build(gen_checks.load(gen_checks.default_product()))
        self.assertEqual(sorted(rows)[:3], [1000, 2000, 2001])
        d = rows[3001]                                      # delete_note: needs the role check's row, binds the tenant, owes one audit kind
        self.assertEqual((d["kind"], d["rr"], d["aud"]), ("w", [3000], ["notes|delete"]))
        self.assertEqual(d["binds"][0][:2], [0, "t"])
        a = rows[3002]                                      # the audit expression: after the delete, kind caused by the delete
        self.assertEqual((a["kind"], a["req"], a["emit"]), ("a", [3001], "notes|delete"))
        self.assertEqual(a["akinds"]["notes|delete"]["after"], [{"e": 3001}])
        self.assertEqual(gen_checks.generate(), gen_checks.generate())      # deterministic


@unittest.skipUnless(HAVE, "set BLED_GUARD_PORT (and have psql) to run against PostgreSQL")
class Guard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = int(PORT)
        cls._mouth = pg.own_mouth("test")      # its own mouth roles: another guarded database may already stand in the same cluster (one mouth role per guarded database)
        cls._mouth.__enter__()
        cls.res = install.install(cls.port, DB, ADMIN, recreate=True)
        cls.key = pg.get_key(cls.port, DB, ADMIN)

    @classmethod
    def tearDownClass(cls):
        cls._mouth.__exit__(None, None, None)

    def S(self, stmts):
        return pg.session(self.port, DB, ADMIN, ["BEGIN", attack.PORT_AS, *stmts, "ROLLBACK"])[2:-1]

    def tk(self, t, u):
        return pg.mint(self.key, t, u)

    def test_check_clean(self):
        self.assertTrue(self.res["ok"], self.res)

    def test_install_never_drops_by_default(self):
        other = "bled_guard_unmarked"
        pg.run_text(self.port, "postgres", ADMIN, f'DROP DATABASE IF EXISTS "{other}" WITH (FORCE)')
        pg.run_text(self.port, "postgres", ADMIN, f'CREATE DATABASE "{other}"')
        pg.run_text(self.port, other, ADMIN, "CREATE TABLE keepme (x int); INSERT INTO keepme VALUES (1)")
        try:
            for rec in (False, True):      # an unmarked database is not dropped, with or without --recreate
                with self.assertRaises(RuntimeError):
                    install.install(self.port, other, ADMIN, recreate=rec)
                self.assertEqual(pg.scalar(self.port, other, ADMIN, "select count(*) from keepme"), "1")
            with self.assertRaises(RuntimeError):      # a marked database without --recreate: stops, nothing changed
                install.install(self.port, DB, ADMIN)
            self.assertEqual(pg.scalar(self.port, DB, ADMIN, "select count(*) from app.users"), "4")
            pg.run_text(self.port, DB, ADMIN, "CREATE TABLE zz_marker (x int)")      # a marked database with recreate: rebuilt (the marker table is gone)
            install.install(self.port, DB, ADMIN, recreate=True)
            self.assertEqual(pg.scalar(self.port, DB, ADMIN, "select to_regclass('zz_marker') is null"), "t")
            type(self).key = pg.get_key(self.port, DB, ADMIN)      # the rebuild made a new key
        finally:
            pg.run_text(self.port, "postgres", ADMIN, f'DROP DATABASE IF EXISTS "{other}" WITH (FORCE)')

    def test_contract_drift(self):
        from bled.guard import drift_test
        self.assertEqual(self.res["contract_drift"], 0, self.res["drift_lines"])
        r = drift_test.run(quiet=True)
        self.assertGreaterEqual(r["total"], 90)
        self.assertEqual(r["passed_after"], 0, r["missed"])
        cases = dict(drift_test.against_database(self.port, DB, ADMIN))
        self.assertTrue(all(v != 0 for v in cases.values()), cases)      # a changed contract is seen by guard check (or generation refuses = -1)

    def test_op1_list_only_own_tenant(self):
        t = self.tk("t1", "u2")
        r = self.S([pg.call(t, 0), pg.call(t, 1), pg.call(t, 1000, ["t1"])])
        self.assertEqual((r[1].c1, r[1].rows[0][1]), ("", "u2"))
        items = json.loads(r[2].rows[0][1])
        self.assertEqual(sorted(i["title"] for i in items), ["todo", "welcome"])       # not tenant t2's note

    def test_op2_create_audited(self):
        t = self.tk("t1", "u2")
        pg.run_text(self.port, DB, ADMIN, "DELETE FROM app.notes WHERE title = 'unit'")
        rs = pg.session(self.port, DB, ADMIN, ["BEGIN", attack.PORT_AS, pg.call(t, 0), pg.call(t, 1), pg.call(t, 2000, ["t1", "unit", "u2"]),
                                                 pg.call(t, 2001, ["notes", "create", "success", "note", "unit", "{}", "r1", "127.0.0.1"]), "COMMIT"])
        self.assertEqual((rs[4].rows[0][1], rs[5].rows[0][1]), ("1", "1"))
        self.assertFalse(rs[6].error, rs[6].msg)
        self.assertEqual(pg.scalar(self.port, DB, ADMIN, "select count(*) from app.notes where title = 'unit' and tenant_id = 't1' and author_id = 'u2'"), "1")
        self.assertEqual(pg.scalar(self.port, DB, ADMIN, "select count(*) from app.audit_log where category = 'notes' and action = 'create' and target_id = 'unit'"), "1")
        pg.run_text(self.port, DB, ADMIN, "DELETE FROM app.notes WHERE title = 'unit'; DELETE FROM app.audit_log WHERE target_id = 'unit'")

    def test_op3_member_cannot_delete_other_tenant_invisible(self):
        t1m, t2a = self.tk("t1", "u2"), self.tk("t2", "u3")
        # a member of t1: the role gate returns false, the delete removes 0 rows
        r = self.S([pg.call(t1m, 0), pg.call(t1m, 1), pg.call(t1m, 3000), pg.call(t1m, 3001, ["t1", "1"])])
        self.assertEqual(r[2].rows[0][1], "false")
        self.assertTrue(r[3].error and "role not allowed" in r[3].msg, r[3].msg)      # the entrance refuses the admin-only expression for a member (it does not reach the SQL)
        # an admin of t2 cannot see (so cannot delete) a note of t1
        r = self.S([pg.call(t2a, 0), pg.call(t2a, 1), pg.call(t2a, 3000), pg.call(t2a, 3001, ["t2", "1"])])
        self.assertEqual((r[2].rows[0][1], r[3].rows[0][1]), ("true", "0"))

    def test_op4_to_op6_run_through(self):
        t = self.tk("t1", "u1")
        r = self.S([pg.call(t, 0), pg.call(t, 1), pg.call(t, 4002, ["t1", "k-unit"]), pg.call(t, 4000, ["t1", "1", "renamed", "true"]), pg.call(t, 4001, ["notes", "update", "success", "note", "1", "{}", "r", "ip"]),
                    pg.call(t, 5000, ["t1", "1"]), pg.call(t, 5001, ["t1", "1"]), pg.call(t, 6000)])
        self.assertTrue(all(not x.error for x in r), [x.msg for x in r])
        self.assertEqual([x.rows[0][1] for x in r[2:5]], ["1", "1", "1"])

    def test_closed_gate_for_tenant_on_hold(self):
        pg.run_text(self.port, DB, ADMIN, "INSERT INTO app.tenant_hold VALUES ('t2')")
        try:
            t = self.tk("t2", "u4")
            r = self.S([pg.call(t, 0), pg.call(t, 1)])
            self.assertEqual(r[1].c1, "S")
        finally:
            pg.run_text(self.port, DB, ADMIN, "DELETE FROM app.tenant_hold")

    def test_attacks_all_refused(self):
        r = attack.run(self.port, DB, ADMIN, quiet=True)
        self.assertEqual(r["n"]["RED"], 0, [o for o in r["out"] if o[0] == "RED"])
        self.assertEqual(r["n"]["BROKEN"], 0, [o for o in r["out"] if o[0] == "BROKEN"])
        self.assertEqual(r["n"]["CTRL"], 6)
        self.assertEqual(r["n"]["MISS"], 0, [o for o in r["out"] if o[0] == "MISS"])      # every refusal was the guard's own (an attack that failed for another reason does not count as stopped)
        self.assertTrue(self.res["ok"], self.res)      # the fresh install: sealed, no state drift, no function or view left open to the mouth role
        self.assertEqual((self.res["state_drift"], self.res["mouth_exec_extra"]), (0, 0))
        self.assertGreaterEqual(sum(r["n"][k] for k in ("SAFE", "RED")), 50)


    # ── asked by the seal / check side (A) ──
    def test_mouth_cannot_run_aggregates_window_functions_or_read_catalog_tables(self):
        for q in ("SELECT count(*) FROM (VALUES (1)) v(x)", "SELECT row_number() OVER () FROM (VALUES (1)) v(x)", "SELECT relname FROM pg_class LIMIT 1"):
            r = self.S([q])
            self.assertTrue(r[0].error and r[0].sqlstate == "42501", (q, r[0].sqlstate, r[0].msg))

    def test_mouth_exec_check_is_empty(self):
        self.assertEqual(pg.scalar(self.port, DB, ADMIN, "select count(*) from bled.mouth_exec_check()"), "0")

    def test_attack_a_all_safe(self):
        from bled.guard import attack_a
        res = attack_a.run(self.port, DB, ADMIN)["result"]
        bad = {k: v for k, v in res.items() if not k.endswith("_part") and v != "SAFE"}
        self.assertEqual(bad, {})

    def test_aggregate_expressions_run_on_the_executing_side(self):
        nos = [int(x) for x in pg.scalar(self.port, DB, ADMIN, "select string_agg(query_no::text, ',') from bled.exprs where sql ~* 'jsonb_agg[(]'").split(",")]
        self.assertIn(1000, nos)
        t = self.tk("t1", "u2")
        r = self.S([pg.call(t, 0), pg.call(t, 1), pg.call(t, 1000, ["t1"])])
        self.assertFalse(r[2].error, r[2].msg)
        self.assertTrue(r[2].rows[0][1].startswith("["), r[2].rows)

    # ── the entrance side (B) ──
    def test_roles_every_expression_every_role(self):
        from bled.guard import attack_b
        out = []
        n = attack_b.roles(self.port, DB, ADMIN, lambda k, name, info="": out.append((k, name, info)))
        self.assertGreater(n["exprs"], 0)
        self.assertEqual(n["refused"], n["pairs_wrong"], [o for o in out if o[0] == "RED"])
        self.assertEqual(n["right_refused"], 0, [o for o in out if o[0] == "BROKEN"])

    def test_connection_state_does_not_reach_the_expression(self):
        from bled.guard import attack_b
        out = []
        n = attack_b.session_state(self.port, DB, ADMIN, lambda k, name, info="": out.append((k, name, info)), sweep=False)
        self.assertEqual((n["reached"], n["next_refused"]), (0, 0), [o for o in out if o[0] in ("RED", "BROKEN")])
        self.assertEqual(n["items"] + n["skipped"] + n["refused"], len(attack_b.STATE_ITEMS))      # every kind was tried (the mouth cannot make a temporary table: skipped)
        self.assertGreaterEqual(n["items"], 3)
        self.assertTrue(install.check(self.port, DB, ADMIN)["ok"])      # the probe expression was taken out and the seal taken again

    def test_grants_of_guard_roles_reach_no_row(self):
        from bled.guard import attack_b
        n = attack_b.grants(self.port, DB, ADMIN, lambda *a: None)
        self.assertEqual((n["read_rows"], n["write_rows"]), (0, 0))

    def test_audit_rows_take_what_the_contract_binds(self):
        # GI6: status, target type and target id of the delete's audit come from the contract (constants / the write's own argument); 20 KB of the mouth's text is refused
        rows = gen_checks.build(gen_checks.load(gen_checks.default_product()))
        self.assertEqual([b[:2] for b in rows[3002]["binds"]], [[2, "k"], [3, "k"], [4, "a"]])
        self.assertTrue(rows[3001]["keep_a"])
        from bled.guard import attack_b
        out = []
        attack_b.audit_size(self.port, DB, ADMIN, lambda k, name, info="": out.append((k, name, info)))
        self.assertEqual(len(out), 4)
        self.assertEqual([o for o in out if o[0] != "SAFE"], [])


if __name__ == "__main__":
    unittest.main()
