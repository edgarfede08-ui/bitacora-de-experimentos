"""Regresiones de organización, conjuntos y pendientes con datos sintéticos."""

import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store, sha
import organization as org
import acquisitions as acq
import pending
from branch_projection import project
from collection_notebooks import build
from measurement_summary import features, summary


class Organization(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "Biblioteca")
        self.d = self.store.create(
            dict(name="CsPbBr3-TMS2S-23jul26-TMS-6s-5s", date="2026-07-23")
        )

    def tearDown(self):
        self.tmp.cleanup()

    def sample(self, name):
        self.d = self.store.sample(
            self.d["id"],
            dict(name=name, parent=self.d["samples"][0]["id"], date="2026-07-23"),
        )
        return self.d["samples"][-1]["id"]

    def event(self, sample=None, kind="XPS", date=""):
        self.d = self.store.event(
            self.d["id"],
            dict(
                kind=kind,
                date=date,
                legacy=not bool(date),
                sample=sample or self.d["samples"][0]["id"],
            ),
        )
        return self.d["events"][-1]["id"]

    def projected(self):
        return org.projected_records(self.store, [self.store.get(self.d["id"])])[0]

    def test_protocol_products_washes_and_unwashed_alias(self):
        alias = self.sample("TMS2S")
        wash = self.sample("Et-1--AC-2")
        other = self.sample("Et-15--AC-15")
        ref = self.sample("Ref_CsPbBr3")
        e = self.event(alias)
        a = self.event(wash)
        b = self.event(other)
        self.event(ref)
        raw = copy.deepcopy(self.store.get(self.d["id"]))
        nodes = project([self.projected()], self.d["id"])["nodes"]
        by = {n["id"]: n for n in nodes}
        rid = self.d["id"]
        mother = "s_" + rid + "_" + self.d["samples"][0]["id"]
        self.assertEqual(sum(n["kind"] == "sample" for n in nodes), 3)
        self.assertEqual(by[mother]["parent"], "r_" + rid)
        self.assertEqual(by["e_" + rid + "_" + e]["parent"], mother)
        self.assertEqual(by["s_" + rid + "_" + wash]["parent"], mother)
        self.assertEqual(by["e_" + rid + "_" + a]["parent"], "s_" + rid + "_" + wash)
        self.assertFalse(any(n.get("sample_id") == ref for n in nodes))
        self.assertEqual(raw, self.store.get(rid))

    def test_ambiguous_label_does_not_count_as_a_confirmed_wash(self):
        sample = self.sample("Et-1--AC-2 #2")
        d = self.projected()
        self.assertEqual(org.sample_rule(d, sample)["role"], "unconfirmed")
        self.assertTrue(
            any("3 lavado" in p["title"] for p in pending.list_items(self.store))
        )

    def test_coherent_filename_date_and_no_mtime_inference(self):
        e = self.event()
        self.store.file(self.d["id"], e, "XPS-28-08-2026.vgd", content=b"binary")
        info = acq.measurement_date(self.projected(), self.d["events"][-1])
        self.assertEqual(info["date"], "2026-08-28")
        self.assertFalse(info["confirmed"])
        e2 = self.event(kind="TEM")
        self.store.file(self.d["id"], e2, "TEM-22jul2026.tiff", content=b"image")
        self.assertEqual(
            acq.measurement_date(self.projected(), self.d["events"][-1])["date"], ""
        )
        e3 = self.event(kind="PLQY")
        self.store.file(
            self.d["id"], e3, "PL-23jul26-a-21ago26.csv", content=b"x,A\n1,2\n2,3\n3,4"
        )
        self.assertEqual(
            acq.measurement_date(self.projected(), self.d["events"][-1])["date"],
            "2026-08-21",
        )

    def test_later_dates_chain_same_day_replicas_and_no_date(self):
        e = self.event(date="2026-08-01")
        rep = self.event(date="2026-08-01")
        later = self.event(date="2026-08-03")
        unknown = self.event(kind="FTIR")
        nodes = project([self.projected()], self.d["id"])["nodes"]
        n = next(n for n in nodes if n.get("event_id") == e)
        self.assertEqual(n["replicates"], 2)
        self.assertEqual(n["event_ids"], [e, rep])
        self.assertEqual(
            next(n for n in nodes if n.get("event_id") == later)["parent"], n["id"]
        )
        self.assertEqual(
            next(n for n in nodes if n.get("event_id") == unknown)["title"],
            "FTIR-23jul-NoDate",
        )

    def test_organization_revision_cycles_and_raw_preservation(self):
        wash = self.sample("Et-1--AC-2")
        old = self.projected()
        config = copy.deepcopy(old["_organization"])
        raw = self.store.get(self.d["id"])
        result = org.save(self.store, dict(config, id=self.d["id"], expected_washes=1))
        self.assertEqual(result["_revision"], 1)
        self.assertEqual(raw, self.store.get(self.d["id"]))
        with self.assertRaises(ValueError):
            org.save(self.store, dict(config, id=self.d["id"]))
        config = result
        config["sample_rules"][self.d["samples"][0]["id"]] = {"canonical": wash}
        config["sample_rules"][wash] = {"canonical": self.d["samples"][0]["id"]}
        with self.assertRaises(ValueError):
            org.save(self.store, dict(config, id=self.d["id"]))

    def test_combined_alias_and_parent_cycle_rejected(self):
        child = self.sample("Hija")
        mother = self.d["samples"][0]["id"]
        config = org.read(self.store, self.d)
        config["sample_rules"][mother] = {"canonical": child}
        with self.assertRaises(ValueError):
            org.save(self.store, dict(config, id=self.d["id"]))

    def test_group_confirmation_requires_all_acquisitions(self):
        self.event(date="2026-08-28")
        e = self.event()
        self.store.file(
            self.d["id"], e, "XPS-28-08-2026.csv", content=b"x,A\n1,2\n2,3\n3,4"
        )
        group = acq.groups(self.projected())[0]
        self.assertEqual(group["replicates"], 2)
        self.assertFalse(group["date_confirmed"])
        self.assertIn("confirmar", group["date_basis"])

    def test_confirm_date_does_not_rewrite_original_event(self):
        e = self.event()
        config = org.read(self.store, self.d)
        config["event_rules"][e] = dict(date="2026-08-28", date_confirmed=True)
        org.save(self.store, dict(config, id=self.d["id"]))
        d = self.projected()
        self.assertTrue(acq.groups(d)[0]["date_confirmed"])
        self.assertEqual(self.store.get(d["id"])["events"][0]["date"], "")
        config = org.read(self.store, self.d)
        config["event_rules"][e]["date"] = "2026-07-22"
        with self.assertRaises(ValueError):
            org.save(self.store, dict(config, id=self.d["id"]))

    def test_pending_missing_data_notebook_and_manual_resolution(self):
        e = self.event()
        items = pending.list_items(self.store)
        task = next(i for i in items if i["id"].startswith("data:"))
        self.assertTrue(task["steps"])
        self.assertEqual(task["action"], "attach")
        with self.assertRaises(ValueError):
            pending.save(
                self.store, dict(action="resolve", id=task["id"], status="done")
            )
        pending.save(
            self.store,
            dict(
                action="resolve",
                id=task["id"],
                status="blocked",
                resolution="Esperar exportación del instrumento",
            ),
        )
        self.assertEqual(
            next(i for i in pending.list_items(self.store) if i["id"] == task["id"])[
                "status"
            ],
            "blocked",
        )
        self.store.file(self.d["id"], e, "Pb4f.vgd", content=b"\0binary")
        items = pending.list_items(self.store)
        self.assertFalse(any(i["id"] == task["id"] for i in items))
        self.assertTrue(any(i["id"].startswith("format:") for i in items))
        manual = pending.save(
            self.store,
            dict(
                title="Repetir medida",
                category="experimento",
                steps=["Preparar rejilla", "Medir"],
                record_id=self.d["id"],
            ),
        )
        pending.save(
            self.store,
            dict(
                action="resolve",
                id=manual["id"],
                status="done",
                resolution="Adquisición registrada",
            ),
        )
        self.assertEqual(
            next(i for i in pending.list_items(self.store) if i["id"] == manual["id"])[
                "status"
            ],
            "done",
        )

    def test_manual_edit_keeps_resolution_and_status(self):
        item = pending.save(
            self.store,
            dict(title="Revisar", steps=["Contrastar"], category="documento"),
        )
        pending.save(
            self.store,
            dict(
                action="resolve", id=item["id"], status="done", resolution="Verificado"
            ),
        )
        pending.save(
            self.store,
            dict(
                id=item["id"],
                title="Revisado",
                steps=["Conservar"],
                category="documento",
            ),
        )
        result = next(
            i for i in pending.list_items(self.store) if i["id"] == item["id"]
        )
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["resolution"], "Verificado")

    def test_expected_wash_missing_is_pending_without_fake_sample(self):
        self.sample("Et-1--AC-2")
        before = self.store.get(self.d["id"])
        items = pending.list_items(self.store)
        self.assertTrue(any("2 lavado" in i["title"] for i in items))
        self.assertEqual(before, self.store.get(before["id"]))

    def test_manual_pending_isolated_by_journal(self):
        import journals

        task = pending.save(
            self.store,
            dict(title="Pendiente", steps=["Comprobar"], category="documento"),
        )
        j = journals.save(self.store, dict(name="Otra"))
        journals.save(self.store, dict(action="activate", id=j["id"]))
        self.assertFalse(
            any(i["id"] == task["id"] for i in pending.list_items(self.store))
        )
        with self.assertRaises(ValueError):
            pending.save(
                self.store,
                dict(
                    action="resolve",
                    id=task["id"],
                    status="done",
                    resolution="No pertenece",
                ),
            )

    def test_collection_unifies_replicas_preserves_sources_and_working_edits(self):
        e = self.event(date="2026-08-01")
        e2 = self.event(date="2026-08-01")
        raw = self.store.file(
            self.d["id"], e, "Pb4f.csv", content=b"x,Pb\n135,10\n136,15\n137,12"
        )
        vgd = self.store.file(self.d["id"], e2, "Survey.vgd", content=b"\0binary")
        manual = self.store.file(self.d["id"], e, "Manual.nb", content=b"Notebook[{}]")
        with patch("collection_notebooks.shutil.which", return_value=None):
            out = build(self.store, self.d["id"], [e2])
        self.assertEqual(out["notebook"]["name"], "Conjunto.nb")
        self.assertEqual(set(out["notebook"]["source_ids"]), {raw["id"], vgd["id"]})
        path = self.store.working_notebook(self.d["id"], out["notebook"]["id"])
        self.assertEqual(
            (path.parent / "Fuente-0001.csv").read_bytes(),
            self.store.filepath(self.d["id"], raw["id"]).read_bytes(),
        )
        (path.parent / "Fuente-0001.csv").write_text("edición de trabajo")
        self.store.working_notebook(self.d["id"], out["notebook"]["id"])
        self.assertEqual(
            (path.parent / "Fuente-0001.csv").read_text(), "edición de trabajo"
        )
        self.assertEqual(
            sha(self.store.filepath(self.d["id"], manual["id"])), manual["sha256"]
        )
        again = build(self.store, self.d["id"], [e])
        self.assertTrue(again["reused"])
        self.assertEqual(again["notebook"]["id"], out["notebook"]["id"])
        self.assertFalse(
            any(i["id"].startswith("notebook:") for i in pending.list_items(self.store))
        )
        self.store.file(self.d["id"], e, "Br3d.csv", content=b"x,Br\n68,1\n69,4\n70,3")
        self.assertTrue(
            any(i["id"].startswith("notebook:") for i in pending.list_items(self.store))
        )

    def test_cached_notebook_rejects_modified_original(self):
        e = self.event(date="2026-08-01")
        f = self.store.file(self.d["id"], e, "data.csv", content=b"x,A\n1,2\n2,3\n3,4")
        with patch("collection_notebooks.shutil.which", return_value=None):
            build(self.store, self.d["id"], [e])
        self.store.filepath(self.d["id"], f["id"]).write_text(
            "dato alterado fuera del programa"
        )
        with self.assertRaises(ValueError):
            build(self.store, self.d["id"], [e])

    def test_collection_image_inventory_no_false_particle_size(self):
        e = self.event(kind="TEM")
        self.store.file(self.d["id"], e, "one.tiff", content=b"image")
        self.store.file(self.d["id"], e, "two.tiff", content=b"image")
        d = self.projected()
        ticket = summary(self.store, d, acq.groups(d)[0])
        self.assertIn(["Imágenes", "2"], ticket["rows"])
        self.assertIn(["Imágenes únicas por hash", "1"], ticket["rows"])
        self.assertFalse(any("Tamaño" in r[0] for r in ticket["rows"]))
        with patch("collection_notebooks.shutil.which", return_value=None):
            result = build(self.store, d["id"], [e])
        self.assertIn(
            "Fuente-0002.tiff",
            self.store.filepath(d["id"], result["notebook"]["id"]).read_text(),
        )

    def test_collection_includes_saved_analysis_graph_recipe(self):
        e = self.event(kind="PL", date="2026-08-01")
        self.store.file(self.d["id"], e, "raw.csv", content=b"x,A\n400,1\n410,3\n420,2")
        result = dict(
            kind="pl",
            plot_series=[
                dict(
                    label="Resultado conservado", points=[[400, 1], [410, 3], [420, 2]]
                )
            ],
            summary=dict(kind="pl", normalization="none"),
        )
        added = self.store.add_files(
            self.d["id"],
            e,
            [
                dict(
                    name="Resultado.json",
                    content=json.dumps(result).encode(),
                    role="analysis",
                    bundle="analysis-test",
                )
            ],
        )[0]
        with patch("collection_notebooks.shutil.which", return_value=None):
            out = build(self.store, self.d["id"], [e])
        text = self.store.filepath(self.d["id"], out["notebook"]["id"]).read_text()
        self.assertIn("Análisis guardado", text)
        self.assertIn("Resultado conservado", text)
        manifest = json.loads(
            self.store.filepath(
                self.d["id"],
                next(f["id"] for f in out["files"] if f["name"] == "Conjunto.json"),
            ).read_text()
        )
        self.assertEqual(manifest["analyses"][0]["id"], added["id"])

    @unittest.skipUnless(shutil.which("WolframKernel"), "Wolfram opcional")
    def test_collection_kernel_evaluates_notebook_input_and_outputs(self):
        e = self.event(kind="PL", date="2026-08-01")
        self.store.file(
            self.d["id"], e, "data.csv", content=b"x,A,B\n400,1,2\n410,3,4\n420,2,3"
        )
        result = build(self.store, self.d["id"], [e])
        self.assertEqual(result["plot_engine"], "Wolfram")
        path = self.store.filepath(self.d["id"], result["notebook"]["id"])
        script = Path(self.tmp.name) / "check.wls"
        script.write_text(
            "n=Get["
            + json.dumps(str(path))
            + '];Print[Head[n]];Print[Count[n,Cell[_,"Output",___],Infinity]];'
        )
        run = subprocess.run(
            [shutil.which("WolframKernel"), "-script", str(script)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(run.returncode, 0)
        self.assertIn("Notebook\n1", run.stdout)


class SpectralTickets(unittest.TestCase):
    def test_gaussian_peak_width_and_truncated_band(self):
        points = [
            [x, 2 + 3 * math.exp(-0.5 * ((x - 520) / 10) ** 2)] for x in range(450, 591)
        ]
        out = features(points, "PL")
        self.assertAlmostEqual(out["peak_nm"], 520)
        self.assertAlmostEqual(out["fwhm_nm"], 23.55, delta=0.1)
        # Una banda demasiado recortada no debe producir un FWHM inventado.
        self.assertEqual(
            features([[x, 1] for x in range(10, 30)], "PL").get("status"),
            "banda no resuelta",
        )

    def test_uv_candidate_longest_wavelength_not_biggest_peak(self):
        points = [
            [
                x,
                5 * math.exp(-0.5 * ((x - 350) / 12) ** 2)
                + math.exp(-0.5 * ((x - 510) / 10) ** 2),
            ]
            for x in range(280, 601)
        ]
        out = features(points, "UV-Vis")
        self.assertAlmostEqual(out["absorption_candidate_nm"], 510)
        self.assertIn("confirmar", out["status"])

    def test_invalid_nonfinite_or_repeated_x_not_summarized(self):
        self.assertEqual(features([[500, 1]] * 10, "PL"), {})
        self.assertEqual(features([[x, float("nan")] for x in range(10)], "PL"), {})


if __name__ == "__main__":
    unittest.main()
