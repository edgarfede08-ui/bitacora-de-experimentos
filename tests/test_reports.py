import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Store
from reports import tex, generate, figure, path_for, list_reports
from journals import state


class Reports(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.store = Store(self.root / "B")
        self.d = self.store.create(
            dict(
                name="Prueba_&_0",
                date="2026-11-05",
                observations="Literal \\input{secreto} y 50%",
                parameters={"inyeccion_s": 0},
            )
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_tex_is_literal_and_keeps_zero(self):
        self.assertEqual(tex(0), "0")
        self.assertNotIn("\\input{", tex("\\input{secreto}"))
        self.assertIn(r"\%", tex("5%"))

    def test_real_xelatex_pdf_selection_and_source(self):
        other = self.store.create(dict(name="NO INCLUIR", date="2026-11-05"))
        r = generate(
            self.store,
            dict(
                records=[self.d["id"]], events=[], figures=[], title="Reporte de prueba"
            ),
        )
        self.assertTrue(path_for(self.store, r["id"]).read_bytes().startswith(b"%PDF"))
        source = path_for(self.store, r["id"], "tex").read_text()
        self.assertNotIn("NO INCLUIR", source)
        self.assertNotIn("\\input{secreto}", source)
        self.assertTrue(path_for(self.store, r["id"], "zip").exists())
        self.assertEqual(len(list_reports(self.store, state(self.store)["active"])), 1)

    def test_multiple_event_tickets_and_method_results_compile(self):
        chosen = []
        figures = []
        for day in ("2026-11-05", "2026-11-06"):
            d = self.store.event(
                self.d["id"],
                dict(kind="UV-Vis", date=day, sample=self.d["samples"][0]["id"]),
            )
            eid = d["events"][-1]["id"]
            bundle = "bundle-" + day
            files = self.store.add_files(
                d["id"],
                eid,
                [
                    dict(
                        name="Grafica.svg",
                        content=b'<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><path d="M0 0L100 50" stroke="black"/></svg>',
                        role="preview",
                        bundle=bundle,
                    ),
                    dict(
                        name="Resultado.json",
                        content=json.dumps(
                            dict(kind="uv", conditions="Condiciones verificadas " + day)
                        ).encode(),
                        role="analysis",
                        bundle=bundle,
                    ),
                ],
            )
            chosen.append(dict(record_id=d["id"], event_id=eid))
            figures.append(dict(record_id=d["id"], file_id=files[0]["id"]))
        report = generate(
            self.store,
            dict(
                records=[self.d["id"]],
                events=chosen,
                figures=figures,
                title="Dos fechas",
            ),
        )
        source = path_for(self.store, report["id"], "tex").read_text()
        self.assertIn("UV-Vis-05nov-05nov26", source)
        self.assertIn("UV-Vis-05nov-06nov26", source)
        self.assertIn("Condiciones verificadas 2026-11-05", source)
        self.assertIn("Condiciones verificadas 2026-11-06", source)

    def test_unselected_event_figure_rejected(self):
        d = self.store.event(
            self.d["id"],
            dict(kind="UV-Vis", date="2026-11-05", sample=self.d["samples"][0]["id"]),
        )
        f = self.store.file(d["id"], d["events"][-1]["id"], "image.png", content=b"bad")
        with self.assertRaises(ValueError):
            generate(
                self.store,
                dict(
                    records=[d["id"]],
                    events=[],
                    figures=[dict(record_id=d["id"], file_id=f["id"])],
                ),
            )

    def test_external_svg_and_entities_rejected(self):
        for content in [
            '<svg xmlns="http://www.w3.org/2000/svg"><image href="file:///etc/passwd"/></svg>',
            '<!DOCTYPE svg [<!ENTITY e SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg">&e;</svg>',
        ]:
            p = self.root / "bad.svg"
            p.write_text(content)
            with self.assertRaises(Exception):
                figure(p, self.root / "out")

    def test_internal_svg_clip_references_supported(self):
        p = self.root / "ok.svg"
        p.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="30"><defs><clipPath id="p"><rect width="20" height="20"/></clipPath></defs><rect width="30" height="30" style="clip-path:url(\'#p\');fill:green"/></svg>'
        )
        result = figure(p, self.root / "out")
        self.assertTrue(result.read_bytes().startswith(b"%PDF"))

    def test_copy_failure_leaves_no_partial_report_folder(self):
        from unittest.mock import patch

        def fail_copy(source, target):
            target.mkdir()
            (target / "parcial.tmp").write_text("copia interrumpida")
            raise OSError("Fallo simulado al copiar el reporte")

        with patch("reports.shutil.copytree", side_effect=fail_copy):
            with self.assertRaises(OSError):
                generate(
                    self.store, dict(records=[self.d["id"]], events=[], figures=[])
                )
        self.assertEqual(list((self.store.root / "04_Reportes").iterdir()), [])
        self.assertEqual(list_reports(self.store, state(self.store)["active"]), [])

    def test_unknown_report_does_not_open_paths(self):
        with self.assertRaises(ValueError):
            path_for(self.store, "../../etc/passwd")


if __name__ == "__main__":
    unittest.main()
