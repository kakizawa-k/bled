import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bled import newproj
from bled.figures import emit, whole
from tests.test_cli import run


class FiguresEmit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "shop"
        newproj.write(self.project)
        self.figures = self.project / "figures"

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.figures.glob("*.json")}

    def emit(self):
        return run("figures", "emit", str(self.project))

    def test_add_operation_preserves_authored_fields_and_is_idempotent(self):
        org = self.figures / "org.json"
        data = json.loads(org.read_bytes())
        data["elements"][-1]["fields"]["block"] = {"src": "stamped", "by": "author", "note": "keep", "v": "items"}
        org.write_text(json.dumps(data), encoding="utf-8")
        second = newproj.contract()
        second.update(id="op_0000000002", title="GET /items/recent")
        second["trigger"]["path"] = "/items/recent"
        second["origin"]["ledger_id"] = "op:GET /items/recent"
        (self.project / "op_0000000002.contract.json").write_text(json.dumps(second), encoding="utf-8")
        before = self.snapshot()
        rc, out = run("figures", "check", str(self.project))
        self.assertEqual(rc, 1, out)
        self.assertIn("R1_op_listed", out)
        self.assertEqual(self.snapshot(), before)
        rc, out = self.emit()
        self.assertEqual(rc, 0, out)
        after = self.snapshot()
        self.assertEqual([name for name in before if before[name] != after[name]], ["org.json"])
        result = json.loads(after["org.json"])
        self.assertEqual(result["elements"][:-1], data["elements"])
        self.assertEqual(result["elements"][-1]["id"], "GET /items/recent")
        result = run("figures", "check", str(self.project))
        paths = sorted(str(p) for p in self.project.glob("*.contract.json"))
        self.assertEqual(result, run("figures", "check", "--figures", str(self.figures), *paths))
        self.assertEqual(result[0], 0, result[1])
        self.assertIn("OK op_0000000002", result[1])
        self.assertEqual(self.emit()[0], 0)
        self.assertEqual(self.snapshot(), after)

    def test_check_rejects_ambiguous_and_empty_inputs(self):
        contract = next(self.project.glob("*.contract.json"))
        for inputs in ([str(contract)], [str(self.project), str(contract)]):
            rc, out = run("figures", "check", *inputs)
            self.assertEqual(rc, 2)
            self.assertIn("--figures", out)
        contract.unlink()
        rc, out = run("figures", "check", str(self.project))
        self.assertEqual(rc, 2)
        self.assertIn("no *.contract.json", out)

    def test_project_check_names_the_unreadable_contract(self):
        (self.project / "broken.contract.json").write_text("{", encoding="utf-8")
        before = self.snapshot()
        rc, out = run("figures", "check", str(self.project))
        self.assertEqual(rc, 2)
        self.assertIn("broken.contract.json", out)
        self.assertEqual(self.snapshot(), before)

    def test_emit_from_world_only_and_distinguish_screens(self):
        for name in whole.FIG_NAMES:
            (self.figures / (name + ".json")).unlink()
        path = self.figures / "world.json"
        world = json.loads(path.read_bytes())
        world["screens"] = [dict(root="web", route=route, calls=["GET /items"]) for route in ["/a", "/b"]]
        path.write_text(json.dumps(world), encoding="utf-8")
        rc, out = self.emit()
        self.assertEqual(rc, 0, out)
        screens = [e for e in json.loads((self.figures / "correlation.json").read_bytes())["elements"] if e["type"] == "screen"]
        self.assertEqual([e["keys"]["route"] for e in screens], ["/a", "/b"])
        self.assertEqual(whole.check_dir(self.figures, [newproj.contract()])[0], "ok")
        path = self.figures / "correlation.json"
        figure = json.loads(path.read_bytes())
        figure["elements"].append(dict(screens[0], id="duplicate screen"))
        path.write_text(json.dumps(figure), encoding="utf-8")
        self.assertIn("E04", whole.check_dir(self.figures, [newproj.contract()])[1][0])

    def test_conflicting_contracts_leave_files_alone(self):
        duplicate = newproj.contract()
        duplicate["id"] = "op_0000000002"
        (self.project / "second.contract.json").write_text(json.dumps(duplicate), encoding="utf-8")
        before = self.snapshot()
        rc, out = self.emit()
        self.assertEqual(rc, 1)
        self.assertIn("duplicate", out)
        self.assertEqual(self.snapshot(), before)

    def test_changed_value_keeps_note_and_requires_new_provenance(self):
        path = self.figures / "org.json"
        org = json.loads(path.read_bytes())
        field = org["elements"][0]["fields"]["owner"]
        field.update(src="stamped", by="reviewer", note="team contact")
        path.write_text(json.dumps(org), encoding="utf-8")
        path_world = self.figures / "world.json"
        world = json.loads(path_world.read_bytes())
        world["blocks"][0]["owner"] = "platform"
        path_world.write_text(json.dumps(world), encoding="utf-8")
        self.assertEqual(self.emit()[0], 0)
        updated = json.loads(path.read_bytes())["elements"][0]["fields"]["owner"]
        self.assertEqual(updated, {"src": "declared", "rule": "contract", "v": "platform", "note": "team contact"})

    def test_invalid_world_reference_leaves_existing_files_untouched(self):
        path = self.figures / "world.json"
        world = json.loads(path.read_bytes())
        world["tables"][0]["owner_block"] = "missing"
        path.write_text(json.dumps(world), encoding="utf-8")
        before = self.snapshot()
        self.assertNotEqual(self.emit()[0], 0)
        self.assertEqual(self.snapshot(), before)

    def test_second_writer_can_retry_after_first_releases_lock(self):
        before = self.snapshot()
        with emit._writer_lock(self.figures):
            self.assertEqual(self.emit()[0], 2)
        self.assertEqual(self.emit()[0], 0)
        self.assertEqual(self.snapshot(), before)

    def test_failed_second_write_rolls_back_first(self):
        org_path = self.figures / "org.json"
        org = json.loads(org_path.read_bytes())
        org["elements"] = [e for e in org["elements"] if e["type"] != "op"]
        org_path.write_text(json.dumps(org), encoding="utf-8")
        (self.figures / "relation.json").unlink()
        before = self.snapshot()
        original = Path.replace
        def fail_relation(path, target):
            if path.name == "relation.json":
                raise OSError("simulated write failure")
            return original(path, target)
        with patch.object(Path, "replace", fail_relation):
            self.assertEqual(self.emit()[0], 2)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.emit()[0], 0)
