"""Programas accesibles con/sin fuentes y recogida trazable de sesiones."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store, sha
from laboratory_service import open_program
from extension_service import collect


class Laboratory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "Biblioteca")
        self.d = self.store.create(dict(name="Ensayo", date="2026-07-23"))
        self.d = self.store.event(
            self.d["id"],
            dict(kind="XPS", date="2026-08-28", sample=self.d["samples"][0]["id"]),
        )
        self.event = self.d["events"][0]["id"]

    def tearDown(self):
        self.tmp.cleanup()

    def linked(self):
        return open_program(
            self.store,
            dict(kind="XPS", experiment=self.d["id"], event=self.event),
            launch=False,
        )

    def test_source_less_xps_opens_with_start_button_and_reuses_edited_copy(self):
        result = self.linked()
        path = Path(result["path"])
        self.assertIn("Iniciar deconvolución XPS", path.read_text())
        self.assertTrue((path.parent / "Laboratorio.wl").is_file())
        path.write_text(path.read_text() + "\n(* ajuste personal *)\n")
        again = self.linked()
        self.assertEqual(again["notebook"]["id"], result["notebook"]["id"])
        self.assertIn("ajuste personal", Path(again["path"]).read_text())
        self.assertEqual(len(self.store.get(self.d["id"])["events"]), 1)

    def test_standalone_does_not_create_synthesis_and_preserves_work(self):
        before = self.store.get(self.d["id"])
        out = open_program(self.store, dict(kind="SAED"), launch=False)
        path = Path(out["path"])
        self.assertEqual(out["mode"], "standalone")
        self.assertIn("selección de anillos", path.read_text())
        self.assertTrue((path.parent / "PCPDF-Base.json").exists())
        self.assertEqual(before, self.store.get(self.d["id"]))

    def test_only_fixed_program_types_and_matching_measurements_can_open(self):
        with self.assertRaises(ValueError):
            open_program(self.store, dict(kind="../XPS"), launch=False)
        with self.assertRaises(ValueError):
            open_program(
                self.store,
                dict(kind="SAED", experiment=self.d["id"], event=self.event),
                launch=False,
            )

    def test_open_calls_native_association_with_generated_notebook(self):
        with patch("file_actions.open_path") as opening:
            out = open_program(self.store, dict(kind="XPS"))
            self.assertEqual(opening.call_args.args[0], Path(out["path"]))

    def session(self):
        out = self.linked()
        working = Path(out["path"]).parent
        inputs = working / "Entradas/sesion"
        inputs.mkdir(parents=True)
        source = inputs / "Fuente-0001.csv"
        source.write_text("x,A\n134,1\n135,2\n136,1\n")
        results = working / "Resultados/sesion"
        results.mkdir(parents=True)
        (results / "Fuentes-Analisis.json").write_text(
            json.dumps(
                dict(
                    sources=[
                        dict(
                            path=str(source.relative_to(working)),
                            name="Pb4f.csv",
                            sha256=sha(source),
                        )
                    ]
                )
            )
        )
        (results / "Resultado-Wolfram.json").write_text(
            json.dumps(
                dict(Tipo="XPS", Tabla=[["Componente", "Centro"], ["Pb", 138.3]])
            )
        )
        return out, working, source, results

    def test_collect_imports_selected_numeric_sources_once_and_keeps_provenance(self):
        out, working, source, results = self.session()
        payload = dict(experiment=self.d["id"], notebook=out["notebook"]["id"])
        added = collect(self.store, payload)["files"]
        raw = next(f for f in added if f["name"] == "Pb4f.csv")
        result = next(f for f in added if f["name"].endswith("Resultado-Wolfram.json"))
        self.assertIn(raw["id"], result["source_ids"])
        self.assertEqual(collect(self.store, payload)["files"], [])

    def test_modified_source_rejected_without_registering_data(self):
        out, working, source, results = self.session()
        source.write_text("cambió")
        before = self.store.get(self.d["id"])
        with self.assertRaises(ValueError):
            collect(
                self.store,
                dict(experiment=self.d["id"], notebook=out["notebook"]["id"]),
            )
        self.assertEqual(before, self.store.get(self.d["id"]))

    def test_redirected_inputs_folder_is_rejected(self):
        out, working, source, results = self.session()
        moved = working.parent / "fuera-del-programa"
        (working / "Entradas").rename(moved)
        (working / "Entradas").symlink_to(moved, target_is_directory=True)
        with self.assertRaises(ValueError):
            collect(
                self.store,
                dict(experiment=self.d["id"], notebook=out["notebook"]["id"]),
            )

    def test_source_outside_inputs_is_rejected(self):
        out, working, source, results = self.session()
        (results / "Fuentes-Analisis.json").write_text(
            json.dumps(
                dict(
                    sources=[
                        dict(
                            path="Peticion-Wolfram.json",
                            name="datos.csv",
                            sha256=sha(working / "Peticion-Wolfram.json"),
                        )
                    ]
                )
            )
        )
        with self.assertRaises(ValueError):
            collect(
                self.store,
                dict(experiment=self.d["id"], notebook=out["notebook"]["id"]),
            )


if __name__ == "__main__":
    unittest.main()
