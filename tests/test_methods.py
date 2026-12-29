"""Recuperación de señales sintéticas y rechazo de análisis mal especificados."""

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from metodos.xps import profile, fit, background
from metodos.ftir import analyze, als
from metodos.__main__ import calculate
from methods_service import run, history
from core import Store


class XPS(unittest.TestCase):
    def setUp(self):
        self.x = np.linspace(133, 149, 641)
        self.y = 600 * profile(self.x, 137.6, 0.85, 0.3, "voigt") + 450 * profile(
            self.x, 142.47, 0.85, 0.3, "voigt"
        )
        self.options = dict(
            background="none",
            region="Pb 4f",
            calibration_note="Señal sintética, escala exacta",
            material="PbS QDs",
            starts=2,
            components=[
                dict(
                    label="PbS propuesto",
                    center=137.5,
                    center_min=137,
                    center_max=138.2,
                    fwhm=0.95,
                    fwhm_min=0.3,
                    fwhm_max=1.5,
                )
            ],
        )

    def test_true_voigt_fwhm_parameter_has_requested_width(self):
        for eta in (0, 0.2, 0.5, 0.9, 1):
            peak = profile(np.array([0, 0.6]), 0, 1.2, eta, "voigt")
            self.assertAlmostEqual(peak[1] / peak[0], 0.5, places=9)

    def test_recovers_doublet_area_fwhm_and_center(self):
        r = fit(np.c_[self.x, self.y], self.options)
        c = r["components"][0]
        self.assertAlmostEqual(c["center"], 137.6, places=5)
        self.assertAlmostEqual(c["fwhm"], 0.85, places=5)
        self.assertAlmostEqual(c["area"], 1050, places=3)
        self.assertAlmostEqual(c["weak_to_strong_area"], 0.75)
        self.assertLess(r["metrics"]["rmse"], 1e-6)

    def test_descending_be_produces_same_fit(self):
        a = fit(np.c_[self.x, self.y], self.options)
        b = fit(np.c_[self.x[::-1], self.y[::-1]], self.options)
        self.assertEqual(a["components"], b["components"])

    def test_noisy_two_phase_model_recovers_separated_components(self):
        x = self.x
        y = (
            700 * profile(x, 137.5, 0.7, 0.25, "pseudo_voigt")
            + 525 * profile(x, 142.37, 0.7, 0.25, "pseudo_voigt")
            + 300 * profile(x, 138.4, 0.8, 0.25, "pseudo_voigt")
            + 225 * profile(x, 143.27, 0.8, 0.25, "pseudo_voigt")
        )
        y += np.random.default_rng(12).normal(0, 0.6, len(x))
        o = copy.deepcopy(self.options)
        o.update(shape="pseudo_voigt", material="CsPbBr3/PbS", starts=4)
        o["components"] = [
            dict(
                label="PbS propuesto",
                center=137.45,
                center_min=137.2,
                center_max=137.8,
                fwhm=0.8,
            ),
            dict(
                label="Perovskita propuesta",
                center=138.45,
                center_min=138.1,
                center_max=138.7,
                fwhm=0.8,
            ),
        ]
        r = fit(np.c_[x, y], o)
        self.assertAlmostEqual(r["components"][0]["center"], 137.5, delta=0.02)
        self.assertAlmostEqual(r["components"][1]["center"], 138.4, delta=0.03)
        self.assertAlmostEqual(sum(c["area_fraction"] for c in r["components"]), 1)
        self.assertTrue(any("core–shell" in w for w in r["warnings"]))

    def test_shirley_keeps_endpoint_means(self):
        x = np.linspace(0, 10, 300)
        y = 20 + 2 * x + 200 * np.exp(-((x - 5) ** 2))
        bg, info = background(x, y, "shirley", 3)
        self.assertTrue(info["converged"])
        self.assertAlmostEqual(bg[0], np.mean(y[:3]))
        self.assertAlmostEqual(bg[-1], np.mean(y[-3:]))
        self.assertTrue(np.all(np.isfinite(bg)))

    def test_invalid_calibration_duplicate_axis_and_poisson_cps_rejected(self):
        for patch_value in [
            dict(calibration_note=""),
            dict(weighting="poisson", intensity_unit="cps"),
            dict(instrument_fwhm=2),
        ]:
            with self.assertRaises(ValueError):
                fit(np.c_[self.x, self.y], dict(self.options, **patch_value))
        with self.assertRaises(ValueError):
            fit(np.c_[np.zeros(641), self.y], self.options)

    def test_doublet_outside_window_rejected(self):
        o = copy.deepcopy(self.options)
        o["components"][0].update(center=145, center_min=144, center_max=146)
        with self.assertRaises(ValueError):
            fit(np.c_[self.x, self.y], o)

    def test_robust_fit_does_not_publish_naive_standard_errors(self):
        r = fit(np.c_[self.x, self.y], dict(self.options, loss="soft_l1"))
        self.assertIsNone(r["components"][0]["center_se"])
        self.assertIsNone(r["metrics"]["aic"])

    def test_fixed_center_is_exact(self):
        o = copy.deepcopy(self.options)
        o["components"][0].update(center=137.6, center_min=137.6, center_max=137.6)
        r = fit(np.c_[self.x, self.y], o)
        self.assertEqual(r["components"][0]["center"], 137.6)


class FTIR(unittest.TestCase):
    def setUp(self):
        self.x = np.linspace(600, 3600, 1501)
        self.y = 0.3 * np.exp(-(((self.x - 1700) / 30) ** 2)) + 0.15 * np.exp(
            -(((self.x - 2900) / 50) ** 2)
        )

    def test_detects_synthetic_absorption_bands(self):
        r = analyze(np.c_[self.x, self.y], dict(prominence=0.04, min_distance=30))
        positions = [b["wavenumber"] for b in r["bands"]]
        self.assertTrue(any(abs(p - 1700) < 4 for p in positions))
        self.assertTrue(any(abs(p - 2900) < 4 for p in positions))

    def test_transmittance_conversion_is_explicit(self):
        trans = 100 * 10 ** (-self.y)
        r = analyze(np.c_[self.x, trans], dict(signal_unit="percent_transmittance"))
        np.testing.assert_allclose(r["table"]["absorbance"], self.y, atol=1e-12)

    def test_nonpositive_transmittance_rejected(self):
        with self.assertRaises(ValueError):
            analyze(
                np.c_[self.x, -np.ones(len(self.x))], dict(signal_unit="transmittance")
            )

    def test_als_preserves_original_signal_and_removes_curved_background(self):
        baseline = 0.05 + 1e-8 * (self.x - 2100) ** 2
        y = self.y + baseline
        r = analyze(np.c_[self.x, y], dict(baseline="als", prominence=0.04))
        np.testing.assert_allclose(r["table"]["original"], y)
        self.assertLess(
            np.mean(np.abs(np.asarray(r["table"]["baseline"]) - baseline)), 0.015
        )

    def test_smoothing_changes_only_detection_copy(self):
        r = analyze(np.c_[self.x, self.y], dict(smooth_window=9))
        np.testing.assert_allclose(r["table"]["corrected"], self.y)
        with self.assertRaises(ValueError):
            analyze(np.c_[self.x, self.y], dict(smooth_window=8))

    def test_irregular_als_rejected(self):
        x = self.x.copy()
        x[30] += 0.3
        with self.assertRaises(ValueError):
            analyze(np.c_[x, self.y], dict(baseline="als"))


class Packages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_uv_keeps_replicates_and_no_implicit_normalization(self):
        f = self.root / "uv.csv"
        f.write_text("x,A,B\n400,1,2\n410,3,4\n420,2,3")
        out = self.root / "out"
        calculate(
            dict(kind="uv", inputs=[str(f)], options=dict(evaluate_wolfram=False)), out
        )
        result = json.loads((out / "Resultado.json").read_text())
        self.assertEqual(result["plot_series"][0]["points"][1][1], 3)
        self.assertEqual(len(result["plot_series"]), 2)
        self.assertTrue((out / "Grafica.nb").exists())
        self.assertTrue((out / "Motor-reproducible.zip").exists())
        self.assertEqual(
            json.loads((out / "Peticion.json").read_text())["inputs"],
            ["Entrada-01.csv"],
        )

    def test_xps_and_ftir_notebooks_include_numeric_curves(self):
        x = np.linspace(134, 147, 301)
        y = 600 * profile(x, 137.6, 0.85, 0.3, "voigt") + 450 * profile(
            x, 142.47, 0.85, 0.3, "voigt"
        )
        f = self.root / "xps.csv"
        f.write_text("x,A\n" + "\n".join(str(a) + "," + str(b) for a, b in zip(x, y)))
        calculate(
            dict(
                kind="xps",
                inputs=[str(f)],
                options=dict(
                    evaluate_wolfram=False,
                    background="none",
                    calibration_note="Sintético",
                    starts=1,
                    components=[dict(label="Simulación", center=137.5)],
                ),
            ),
            self.root / "xps-out",
        )
        self.assertIn("GraphicsColumn", (self.root / "xps-out/Metodo.wl").read_text())
        self.assertIn("ScalingFunctions", (self.root / "xps-out/Metodo.wl").read_text())
        x = np.linspace(600, 3600, 601)
        y = 0.2 + np.exp(-(((x - 1700) / 40) ** 2))
        f = self.root / "ir.csv"
        f.write_text("x,A\n" + "\n".join(str(a) + "," + str(b) for a, b in zip(x, y)))
        calculate(
            dict(
                kind="ftir",
                inputs=[str(f)],
                options=dict(evaluate_wolfram=False, baseline="linear"),
            ),
            self.root / "ir-out",
        )
        self.assertTrue((self.root / "ir-out/Bandas.csv").exists())
        self.assertIn("Absorbancia", (self.root / "ir-out/Metodo.wl").read_text())

    def test_plqy_recovers_known_ratio_and_requires_reference(self):
        f = self.root / "qy.csv"
        f.write_text("x,A,B\n0.01,2,4\n0.02,4,8\n0.03,6,12\n0.04,8,16")
        o = dict(
            evaluate_wolfram=False,
            phi_reference=0.6,
            n_sample=1.4,
            n_reference=1.4,
            reference_source="Φ sintético para prueba, no valor recomendado",
            conditions="Prueba sintética",
        )
        calculate(dict(kind="plqy", inputs=[str(f)], options=o), self.root / "out")
        result = json.loads((self.root / "out/Resultado.json").read_text())
        self.assertAlmostEqual(result["quantum_yield"]["phi"], 0.3)
        with self.assertRaises(ValueError):
            calculate(
                dict(
                    kind="plqy", inputs=[str(f)], options=dict(o, reference_source="")
                ),
                self.root / "bad",
            )

    def test_service_attaches_output_atomically_and_preserves_input(self):
        s = Store(self.root / "B")
        d = s.create(dict(name="QA", date="2026-11-05"))
        d = s.event(
            d["id"],
            dict(kind="UV-Vis", date="2026-11-05", sample=d["samples"][0]["id"]),
        )
        eid = d["events"][-1]["id"]
        f = s.file(d["id"], eid, "data.csv", content=b"x,A\n400,1\n410,2\n420,3")
        before = s.filepath(d["id"], f["id"]).read_bytes()
        r = run(
            s,
            dict(
                experiment=d["id"],
                event=eid,
                files=[f["id"]],
                kind="uv",
                options=dict(evaluate_wolfram=False),
            ),
        )
        self.assertTrue(any(f["role"] == "notebook" for f in r["files"]))
        versions = history(s, d["id"], eid)
        self.assertEqual(versions[0]["bundle"], r["bundle"])
        self.assertEqual(versions[0]["sources"][0]["id"], f["id"])
        self.assertEqual(s.filepath(d["id"], f["id"]).read_bytes(), before)
        with self.assertRaises(ValueError):
            run(
                s,
                dict(
                    experiment=d["id"],
                    event=eid,
                    files=[r["files"][0]["id"]],
                    kind="uv",
                    options={},
                ),
            )
        nb = next(f for f in r["files"] if f["role"] == "notebook")
        working = s.working_notebook(d["id"], nb["id"])
        self.assertTrue((working.parent / "Entrada-01.csv").exists())
        self.assertTrue((working.parent / "Peticion.json").exists())
        self.assertTrue((working.parent / "Motor-reproducible.zip").exists())
        working.write_text("Edición de trabajo")
        s.working_notebook(d["id"], nb["id"])
        self.assertEqual(working.read_text(), "Edición de trabajo")

    def test_failed_method_creates_no_attachment_or_partial_output(self):
        s = Store(self.root / "B")
        d = s.create(dict(name="QA", date="2026-11-05"))
        d = s.event(
            d["id"], dict(kind="XPS", date="2026-11-05", sample=d["samples"][0]["id"])
        )
        eid = d["events"][-1]["id"]
        f = s.file(d["id"], eid, "bad.csv", content=b"not,a,table")
        count = len(s.get(d["id"])["files"])
        with self.assertRaises(ValueError):
            run(
                s,
                dict(
                    experiment=d["id"],
                    event=eid,
                    files=[f["id"]],
                    kind="xps",
                    options={},
                ),
            )
        self.assertEqual(len(s.get(d["id"])["files"]), count)


if __name__ == "__main__":
    unittest.main()
