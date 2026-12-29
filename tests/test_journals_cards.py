"""Separación de bitácoras y proyección de tarjetas sin alterar genealogía."""

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store
from journals import state, save, records, DEFAULT_ID
from registration import register
from tracking_map import model, render, candidate


class JournalsCards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "Biblioteca")
        self.mother = self.store.create(
            dict(
                name="Madre",
                date="2026-11-01",
                compound="CsPbBr3",
                synthesis_type="general",
            )
        )

    def tearDown(self):
        self.tmp.cleanup()

    def new_journal(self):
        return save(
            self.store,
            dict(
                name="Ensayos 2027",
                palette=["#112233", "#445566", "#778899"],
                background="#fafafa",
                card_style="recto",
            ),
        )

    def test_default_and_existing_records_without_rewrite(self):
        original = copy.deepcopy(self.mother)
        self.assertEqual(state(self.store)["entries"][0]["name"], "Mi Bitácora 2026")
        self.assertEqual(state(self.store)["members"][original["id"]], DEFAULT_ID)
        Store(self.store.root)
        self.assertEqual(original, self.store.get(original["id"]))

    def test_new_record_belongs_to_active_journal(self):
        j = self.new_journal()
        save(self.store, dict(action="activate", id=j["id"]))
        d = self.store.create(dict(name="Nueva", date="2026-01-01"))
        self.assertEqual([r["id"] for r in records(self.store, j["id"])], [d["id"]])
        self.assertEqual(len(records(self.store, DEFAULT_ID)), 1)

    def test_move_keeps_record_and_files_unchanged(self):
        j = self.new_journal()
        original = self.store.get(self.mother["id"])
        save(self.store, dict(action="assign", id=j["id"], records=[original["id"]]))
        self.assertEqual(original, self.store.get(original["id"]))
        self.assertEqual(records(self.store, DEFAULT_ID), [])

    def test_invalid_palette_style_or_duplicate_rejected(self):
        for patch_value in [
            dict(palette=["red"] * 3),
            dict(card_style="unknown"),
            dict(background="url(bad)"),
            dict(name="Mi Bitácora 2026"),
        ]:
            with self.assertRaises(ValueError):
                save(
                    self.store,
                    (
                        dict(name="Test", **patch_value)
                        if "name" not in patch_value
                        else patch_value
                    ),
                )
        self.assertEqual(len(state(self.store)["entries"]), 1)

    def test_stale_revision_preserves_latest_style(self):
        j = self.new_journal()
        save(self.store, dict(j, card_style="redondeado"))
        with self.assertRaises(ValueError):
            save(self.store, j)
        self.assertEqual(state(self.store)["entries"][-1]["card_style"], "redondeado")

    def test_assign_batch_rolls_back_if_record_missing(self):
        j = self.new_journal()
        with self.assertRaises(ValueError):
            save(
                self.store,
                dict(
                    action="assign", id=j["id"], records=[self.mother["id"], "missing"]
                ),
            )
        self.assertEqual(state(self.store)["members"][self.mother["id"]], DEFAULT_ID)

    def test_empty_journal_renders_without_library_node(self):
        out = render([], scope="branch")
        self.assertEqual(out["model"]["record_count"], 0)
        self.assertNotIn('data-node-id="biblioteca"', out["html"])
        self.assertIn("Añade tu primera síntesis", out["html"])

    def test_branch_excludes_parent_and_unrelated_records(self):
        child = self.store.create(
            dict(
                name="Core shell",
                date="2026-11-02",
                precursor_links=[dict(record_id=self.mother["id"])],
            )
        )
        self.store.create(dict(name="Otra", date="2026-11-03"))
        branch = model(self.store.all(), child["id"], scope="branch")
        self.assertEqual(branch["record_count"], 1)
        self.assertEqual(len(branch["nodes"]), 2)
        self.assertIsNone(branch["nodes"][0]["parent"])
        branch = model(self.store.all(), self.mother["id"], scope="branch")
        self.assertEqual(branch["record_count"], 2)
        spec = candidate(branch)
        self.assertEqual(sum(not n.get("parent") for n in spec["nodes"]), 1)
        self.assertNotIn("biblioteca", {n["id"] for n in spec["nodes"]})

    def test_visible_product_keeps_purification_to_characterization_relationship(self):
        origin = dict(
            mode="registered",
            record_id=self.mother["id"],
            sample_id=self.mother["samples"][0]["id"],
        )
        wash = register(
            self.store,
            dict(
                request_id="QA-cards-wash-000001",
                activity="purificacion",
                mode="new",
                origin=origin,
                fields=dict(name="Lavado 1", date="2026-11-02", kind="Lavado"),
            ),
        )
        origin["sample_id"] = wash["sample_id"]
        uv = register(
            self.store,
            dict(
                request_id="QA-cards-uv-00000001",
                activity="caracterizacion",
                mode="new",
                origin=origin,
                fields=dict(name="UV 1", date="2026-11-03", kind="UV-Vis"),
            ),
        )
        before = copy.deepcopy(self.store.get(self.mother["id"]))
        nodes = {
            n["id"]: n
            for n in model(self.store.all(), self.mother["id"], scope="branch")["nodes"]
        }
        event = nodes["e_" + self.mother["id"] + "_" + uv["event_id"]]
        self.assertEqual(
            event["parent"], "s_" + self.mother["id"] + "_" + wash["sample_id"]
        )
        self.assertEqual(event["caption"], "Lavado 1")
        self.assertEqual(sum(n["kind"] == "sample" for n in nodes.values()), 2)
        self.assertEqual(before, self.store.get(before["id"]))

    def test_branch_from_secondary_precursor_has_one_visible_root(self):
        other = self.store.create(dict(name="Otro precursor", date="2026-11-01"))
        child = self.store.create(
            dict(
                name="Dos precursores",
                date="2026-11-02",
                precursor_links=[
                    dict(record_id=other["id"]),
                    dict(record_id=self.mother["id"]),
                ],
            )
        )
        data = model(self.store.all(), self.mother["id"], scope="branch")
        spec = candidate(data)
        self.assertEqual(sum(not n.get("parent") for n in spec["nodes"]), 1)
        self.assertEqual(
            next(n for n in data["nodes"] if n["record_id"] == child["id"])["parent"],
            "r_" + self.mother["id"],
        )
        render(self.store.all(), self.mother["id"], scope="branch")

    def test_data_and_notebook_ids_exclude_generated_metadata(self):
        d = self.store.event(
            self.mother["id"],
            dict(
                kind="UV-Vis", date="2026-11-02", sample=self.mother["samples"][0]["id"]
            ),
        )
        e = d["events"][-1]["id"]
        raw = self.store.file(d["id"], e, "datos.csv", content=b"x,A\n1,2\n2,3")
        nb = self.store.file(d["id"], e, "Grafica.nb", content=b"Notebook[{}]")
        self.store.add_files(
            d["id"], e, [dict(name="Manifest.json", content=b"{}", role="manifest")]
        )
        n = next(
            n
            for n in model(self.store.all(), d["id"], scope="branch")["nodes"]
            if n["kind"] == "event"
        )
        self.assertEqual(n["data_ids"], [raw["id"]])
        self.assertEqual(n["notebook_ids"], [nb["id"]])

    def test_stale_active_journal_rejects_registration(self):
        j = self.new_journal()
        save(self.store, dict(action="activate", id=j["id"]))
        with self.assertRaises(ValueError):
            register(
                self.store,
                dict(journal_id=DEFAULT_ID, request_id="QA-stale-journal-001"),
            )

    def test_card_dimensions_and_escaped_metadata_both_modes(self):
        journal = dict(state(self.store)["entries"][0], name="Texto <img src=x>")
        for mode in ("tree", "timeline"):
            out = render(
                self.store.all(),
                self.mother["id"],
                scope="branch",
                mode=mode,
                journal=journal,
            )
            self.assertIn('height="176"', out["html"])
            self.assertNotIn("Texto <img", out["html"])
            self.assertIn("experiment-card", out["html"])
            self.assertNotIn("'unsafe-eval'", out["html"])


if __name__ == "__main__":
    unittest.main()
