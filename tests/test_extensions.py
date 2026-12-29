"""Extensiones, calibración y documentación sin alterar datos de usuario."""

import copy
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store, sha
from extension_service import prepare, collect
from protocol_media import event_id, images
from organization import projected_records
from branch_projection import project
from diagram_export import svg
import acquisitions
import pcpdf


class Extensions(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "Biblioteca")
        self.d = self.store.create(dict(name="Prueba", date="2026-07-23"))
        self.d = self.store.event(
            self.d["id"],
            dict(kind="UV-Vis", date="2026-08-21", sample=self.d["samples"][0]["id"]),
        )
        self.e = self.d["events"][0]["id"]
        self.f = self.store.file(
            self.d["id"], self.e, "UV.csv", content=b"x,A\n400,1\n410,3\n420,2"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_protocol_documentation_is_optional_and_not_another_measurement(self):
        eid = event_id(self.store, self.d["id"], "bitacora")
        self.assertEqual(event_id(self.store, self.d["id"], "bitacora"), eid)
        self.store.file(self.d["id"], eid, "Foto.png", content=b"png")
        d = projected_records(self.store, [self.store.get(self.d["id"])])[0]
        nodes = project([d], d["id"])["nodes"]
        root = next(n for n in nodes if n["kind"] == "record")
        self.assertTrue(root["protocol_media"])
        self.assertEqual(root["notebook_ids"], [])
        self.assertEqual(len(root["data_ids"]), 1)
        self.assertFalse(any(n.get("event_id") == eid for n in nodes))
        self.assertEqual(len(acquisitions.groups(d)), 1)

    def test_packet_materializes_original_and_has_discrete_steps(self):
        original = sha(self.store.filepath(self.d["id"], self.f["id"]))
        out = prepare(
            self.store,
            dict(
                experiment=self.d["id"],
                event=self.e,
                kind="UV-Vis",
                files=[self.f["id"]],
            ),
        )
        working = self.store.working_notebook(self.d["id"], out["notebook"]["id"])
        text = working.read_text()
        self.assertIn("Paso 1.", text)
        self.assertIn("Paso 5.", text)
        self.assertTrue((working.parent / "Fuente-0001.csv").is_file())
        self.assertEqual(original, sha(self.store.filepath(self.d["id"], self.f["id"])))

    def test_collect_deduplicates_and_rejects_no_result(self):
        out = prepare(
            self.store,
            dict(
                experiment=self.d["id"],
                event=self.e,
                kind="UV-Vis",
                files=[self.f["id"]],
            ),
        )
        payload = dict(experiment=self.d["id"], notebook=out["notebook"]["id"])
        with self.assertRaises(ValueError):
            collect(self.store, payload)
        folder = (
            self.store.working_notebook(self.d["id"], out["notebook"]["id"]).parent
            / "Resultados"
        )
        folder.mkdir()
        (folder / "Resultado-Wolfram.json").write_text(
            json.dumps(dict(Tipo="UV-Vis", Tabla=[["x", "A"], [1, 2]]))
        )
        self.assertTrue(
            any(
                f["name"] == "Resultado-Wolfram.json"
                for f in collect(self.store, payload)["files"]
            )
        )
        self.assertEqual(collect(self.store, payload)["files"], [])

    def test_generated_packet_not_counted_as_original_data(self):
        prepare(
            self.store,
            dict(
                experiment=self.d["id"],
                event=self.e,
                kind="UV-Vis",
                files=[self.f["id"]],
            ),
        )
        self.assertEqual(
            [
                f["id"]
                for f in acquisitions.raw_files(self.store.get(self.d["id"]), [self.e])
            ],
            [self.f["id"]],
        )

    def test_cross_event_source_rejected(self):
        d = self.store.event(
            self.d["id"],
            dict(kind="PL", date="2026-08-22", sample=self.d["samples"][0]["id"]),
        )
        with self.assertRaises(ValueError):
            prepare(
                self.store,
                dict(
                    experiment=self.d["id"],
                    event=d["events"][-1]["id"],
                    kind="PL",
                    files=[self.f["id"]],
                ),
            )

    def test_dates_may_not_precede_sample(self):
        with self.assertRaises(ValueError):
            prepare(
                self.store,
                dict(
                    experiment=self.d["id"],
                    event=self.e,
                    kind="UV-Vis",
                    files=[self.f["id"]],
                    metadata=dict(date="2026-07-22"),
                ),
            )

    def test_diagram_escapes_labels_and_preserves_root(self):
        d = self.store.update(self.d["id"], dict(name="Muestra <script> & ensayo"))
        result = svg(projected_records(self.store), d["id"])
        self.assertIn("&lt;script&gt;", result)
        self.assertNotIn("<script>", result)
        self.assertIn("Protocolo de síntesis", result)

    def test_pcpdf_source_and_error_convention(self):
        p = Path(__file__).parents[2] / "PCPDF_Cards_Data.ods"
        before = sha(p)
        data = pcpdf.load(p)
        self.assertGreater(len(data["Reflexiones"]), 1900)
        self.assertEqual(sha(p), before)
        hit = pcpdf.nearest(
            dict(Reflexiones=[dict(Valido=True, dAngstrom=1.4821)]), 1.4687
        )[0]
        self.assertAlmostEqual(hit["ErrorPorcentaje"], 0.9041225288442127)
        self.assertTrue(any(not r["Valido"] for r in data["Reflexiones"]))

    def test_component_constraints_validated_before_running(self):
        with self.assertRaises(ValueError):
            prepare(
                self.store,
                dict(
                    experiment=self.d["id"],
                    event=self.e,
                    kind="XPS",
                    files=[self.f["id"]],
                    components=[dict(Nombre="Pb", CentroMin=140, CentroMax=138)],
                ),
            )


class DMCalibration(unittest.TestCase):
    def test_real_dm3_pixels_and_reciprocal_units(self):
        from dm_import import convert
        import tifffile

        path = (
            Path(__file__).parents[2]
            / "Mariana Verano (jul-ago 2026)/TEM-SAED-CsPbBr3-TMS-23-07-26/CsPbBr3-TMS-23-07-26_SAED_1.dm3"
        )
        if not path.is_file():
            self.skipTest("Archivo DM3 del investigador no disponible.")
        before = sha(path)
        with tempfile.TemporaryDirectory() as tmp:
            result = convert(path, tmp)
            info = result["info"]
            self.assertEqual(info["kind"], "SAED")
            self.assertEqual(info["normalized_unit"], "nm^-1/pixel")
            self.assertAlmostEqual(info["scale_yx"][0], 0.018641483038663864)
            self.assertTrue(info["tiff_pixel_equality"])
            self.assertEqual(sha(path), before)

    def test_filename_alone_does_not_define_saed(self):
        from dm_import import read

        path = (
            Path(__file__).parents[2]
            / "Mariana Verano (jul-ago 2026)/TEM-SAED-CsPbBr3-TMS-23-07-26/CsPbBr3-TMS-23-07-26_SAED.dm3"
        )
        if not path.is_file():
            self.skipTest("Archivo DM3 no disponible.")
        _, info = read(path)
        self.assertEqual(info["kind"], "TEM")
        self.assertEqual(info["normalized_unit"], "nm/pixel")


class InstrumentTable(unittest.TestCase):
    def test_double_header_keeps_each_measurement_and_name(self):
        from measurement_summary import read_spectra

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "Instrumento.csv"
            p.write_text(
                "hex,,Analito,,\nWavelength (nm),Abs,Wavelength (nm),Abs,\n400,0,400,1\n410,0,410,2\n420,0,420,1\n"
            )
            curves = read_spectra(p)
            self.assertEqual([c["label"] for c in curves], ["hex", "Analito"])
            self.assertEqual(curves[1]["points"][1], [410.0, 2.0])


if __name__ == "__main__":
    unittest.main()
