"""Ensure partial target evidence cannot establish a three-way match."""
from copy import deepcopy
import json
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


REPRO = Path(__file__).resolve().parents[1] / "repro"
sys.path.insert(0, str(REPRO))
import layer3_alternate_sources as alternate
from layer1 import cases
from layer3_evidence import variants


class PendingSources(unittest.TestCase):
    def setUp(self):
        # Use the dependency-free Python reader and published target hashes.
        # Mask the Python runtime within this test to exercise the missing-source path.
        languages = {"python", "javascript", "vba"}
        self.rows = [row for row in cases() if row["id"] in languages]
        self.cells = {src: {dest: "–" for dest in languages} for src in languages}
        python = next(row for row in self.rows if row["id"] == "python")
        self.fixture = dict(language="python", kind="predicate", sources=variants(python))
        records = json.loads((REPRO / "layer3-evidence.json").read_text(encoding="utf8"))
        self.primary = {row["id"]: row for row in records if row["id"] in languages}
        self.primary["python"]["source_status"] = "ENV"
        self.primary["python"]["reason"] = "test host has no source runtime"
        for key in ("source_runtime", "source_values", "output_runtime", "output_values", "method"):
            self.primary["python"].pop(key)

    def replay(self):
        with patch.object(alternate, "cases", return_value=self.rows):
            return alternate.apply_pending(self.cells, [self.fixture], list(self.primary.values()), [], [])

    def test_eligible_target_run_is_partial_and_other_cells_keep_their_evidence(self):
        updated, (stats,) = self.replay()
        self.assertEqual(updated["python"], {"python": "B", "javascript": "S", "vba": "B"})
        self.assertEqual(stats["observed_targets"], ["javascript"])
        self.assertCountEqual(stats["emitted_targets"], self.cells)
        self.assertCountEqual(stats["unmeasured_targets"], ["python", "vba"])
        self.assertEqual(stats["new_observed_targets"], ["javascript"])
        self.assertEqual(self.cells["python"]["javascript"], "–")
        for prior, wanted in (("B", "S"), ("S", "S"), ("T", "T"), ("✓", "✓")):
            self.cells["python"]["javascript"] = prior
            self.cells["python"]["vba"] = "T"
            updated, _ = self.replay()
            self.assertEqual(updated["python"]["javascript"], wanted)
            self.assertEqual(updated["python"]["vba"], "T")

    def test_rejects_wrong_target_bytes_inputs_observations_or_execution_method(self):
        target = self.primary["javascript"]
        for field, bad in (("output", list(reversed(target["output"]))),
                           ("inputs_sha256", "a" * 64), ("output_values", [[True], [False]]),
                           ("method", "source-only"), ("output_runtime", "")):
            with self.subTest(field=field), patch.dict(target, {field: bad}):
                with self.assertRaises(ValueError):
                    self.replay()

    def test_rejects_missing_evidence_or_partial_variants(self):
        target = self.primary["javascript"]
        with patch.dict(target, {"source_status": "ERROR"}), self.assertRaisesRegex(ValueError, "missing execution record"):
            self.replay()
        vba = self.primary["vba"]
        with patch.dict(vba, {"output": list(reversed(vba["output"]))}), self.assertRaisesRegex(ValueError, "missing execution record"):
            self.replay()
        self.fixture["sources"] = [self.fixture["sources"][0]] * 2
        with self.assertRaisesRegex(ValueError, "two distinct concrete source variants"):
            self.replay()

    def test_requires_unavailable_source_and_diagnostic(self):
        source = self.primary["python"]
        for changed in ({"reason": " "}, {"source_status": "ERROR"}):
            with patch.dict(source, changed), self.assertRaisesRegex(ValueError, "unavailable source runtime"):
                self.replay()
        passed = deepcopy(self.primary["javascript"])
        passed["id"] = "python"
        self.primary["python"] = passed
        with self.assertRaisesRegex(ValueError, "unavailable source runtime"):
            self.replay()


class PendingNetTargets(unittest.TestCase):
    def setUp(self):
        records = json.loads((REPRO / "layer3-evidence.json").read_text(encoding="utf8"))
        ids = {"plsql", "rpg", "pli", "sas"}
        self.records = [record for record in records if record["id"] in ids]
        self.rows = [row for row in cases() if row["id"] in ids]
        self.cells = {src: {dest: "–" for dest in ids} for src in ids}

    def test_missing_runtime_diagnostic_must_be_unique_current_and_explicit(self):
        record = next(r for r in self.records if r["id"] == "rpg")
        for changed in ({"reason": " "}, {"source_status": "ERROR"}, {"source_status": "PASS"}):
            with patch.dict(record, changed), self.assertRaisesRegex(ValueError, "one unavailable runtime"):
                alternate.unavailable_net_target_keys(self.records)
        with self.assertRaisesRegex(ValueError, "one unavailable runtime"):
            alternate.unavailable_net_target_keys(self.records + [record])

    @unittest.skipUnless(find_spec("lark"), "requires optional bounded fragment parser")
    def test_reimport_without_native_target_run_can_only_add_t_or_b(self):
        from layer3_sas_net_input import examples as sas_examples
        row = next(r for r in self.rows if r["id"] == "plsql")
        fixture = dict(language="plsql", kind="subtract", sources=variants(row))
        primary = next(r for r in self.records if r["id"] == "plsql")
        receipt = dict(language="plsql", kind="subtract", source_sha256=primary["source"],
                       unit_sha256=[alternate.input_digest(alternate.ingest.read("plsql", s)) for s in fixture["sources"]],
                       inputs_sha256=primary["inputs_sha256"], source_runtime=primary["source_runtime"],
                       source_values=primary["source_values"])
        self.cells["plsql"]["rpg"] = "S"
        self.cells["plsql"]["pli"] = "✓"
        with patch.object(alternate, "cases", return_value=self.rows):
            keys = alternate.unavailable_net_target_keys(self.records)
            self.assertEqual({key[0] for key in keys}, {"rpg", "pli", "sas"})
            updated, (stats,) = alternate.apply(self.cells, [fixture], [receipt], self.records, [], [], keys)
            self.assertEqual(updated["plsql"], {"rpg": "S", "pli": "✓", "sas": "T", "plsql": "✓"})
            self.assertCountEqual(stats["unmeasured_targets"], ["rpg", "pli", "sas"])
            final, (partial,) = alternate.apply_pending(updated, sas_examples(), self.records, [], [], keys)
            self.assertEqual(final["sas"], {"rpg": "B", "pli": "B", "sas": "B", "plsql": "S"})
            self.assertEqual(partial["observed_targets"], ["plsql"])
            with self.assertRaisesRegex(ValueError, "missing execution record"):
                alternate.apply_pending(updated, sas_examples(), self.records, [], [])

    @unittest.skipUnless(find_spec("lark"), "requires optional bounded fragment parser")
    def test_rejects_unpinned_bytes_and_keys_from_another_program(self):
        export = alternate.export_unit
        with patch.object(alternate, "export_unit", side_effect=lambda u, d: export(u, d) + " "):
            with self.assertRaisesRegex(ValueError, "differs from its target fixture"):
                alternate.unavailable_net_target_keys(self.records)
        keys = alternate.unavailable_net_target_keys(self.records)
        dest, kind, inputs, hashes = next(iter(keys))
        with self.assertRaisesRegex(ValueError, "unexpected unmeasured"):
            alternate._unavailable_targets(self.records, {(dest, kind, inputs, hashes[::-1])})
