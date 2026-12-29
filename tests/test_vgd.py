"""Regresión con la pareja instrumental existente; se omite si no viene con el código."""
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import sha
from vgd_import import convert,is_spectrum

class Vgd(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).resolve().parents[2]/'XPS CsPbBr3-TMS-23jul26'
        candidates=list(self.root.rglob('Pb4f Scan.xlsx'))
        if not candidates:self.skipTest('Pareja VGD/XLSX instrumental no incluida')
        self.xlsx=candidates[0];self.source=self.xlsx.with_suffix('.VGD')

    def test_matches_instrument_export_and_preserves_original(self):
        from openpyxl import load_workbook
        import numpy as np
        digest=sha(self.source)
        with tempfile.TemporaryDirectory() as t:
            out=convert(self.source,Path(t));data=np.loadtxt(out['spectra'][0]['path'],delimiter=',',skiprows=1)
            w=load_workbook(self.xlsx,read_only=True,data_only=True)
            try:expected=np.array([[r[1],r[3]] for r in list(w.active.values)[1:]])
            finally:w.close()
            self.assertTrue(np.allclose(data,expected,atol=1e-8,rtol=1e-12))
        self.assertEqual(sha(self.source),digest)

    def test_vgd_images_are_not_energy_spectra(self):
        p=next(self.root.rglob('Et-1--AC-2.vgd'))
        self.assertFalse(is_spectrum(p))
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):convert(p,Path(t))

if __name__=='__main__':unittest.main()
