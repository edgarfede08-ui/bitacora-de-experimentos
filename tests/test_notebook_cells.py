"""Las celdas deben conservar el significado al evaluarlas en Mathematica."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from notebooks import input_cell, wl
from extension_service import _notebook


class NotebookCells(unittest.TestCase):
    @unittest.skipUnless(shutil.which("WolframKernel"), "Mathematica no instalado")
    def test_roundtrip_operators_patterns_strings_and_extension_cells(self):
        cases = [
            "MiFuncion[x_,y_?NumericQ] := x[[1]]+y",
            "f[_Association] := #Nombre&",
            '<|"a"->1,"b"-><|"c"->2|>|>',
            "f[g[x[[h[y]]]]]",
            'a="literal (* conservar *)"; 1<=2 && True',
        ]
        script = []
        for code in cases:
            script.append(
                "Celda="
                + input_cell(code)
                + "; If[ToExpression[Celda[[1,1]],StandardForm,HoldComplete]=!=ToExpression["
                + wl(code)
                + ',InputForm,HoldComplete],Print["FALLO significado"];Quit[2]];'
            )
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for kind in ("TEM", "SAED", "XPS", "PLQY", "UV-Vis", "PL"):
                _notebook(
                    folder,
                    dict(
                        Tipo=kind,
                        Nombre="Control",
                        Fuentes=["datos.csv"],
                        Opciones=dict(Formato="Automatic", NmPorPixel=0.5),
                        Componentes=[
                            dict(Nombre="Pb", CentroMin=138.0, CentroMax=139.0)
                        ],
                    ),
                )
                script.append(
                    "Nb=Get["
                    + wl(str(folder / ("Extension-" + kind + ".nb")))
                    + ']; Celdas=Cases[Nb,Cell[BoxData[B_],"Input",___]:>ToExpression[B,StandardForm,HoldComplete],Infinity]; If[Length[Celdas]<4||!And@@(Head[#]===HoldComplete&/@Celdas),Print["FALLO celdas '
                    + kind
                    + '"];Quit[3]];'
                )
            script.append('Print["CELDAS_OK"];')
            path = folder / "Prueba.wls"
            path.write_text("\n".join(script))
            process = subprocess.run(
                [shutil.which("WolframKernel"), "-script", str(path)],
                cwd=folder,
                capture_output=True,
                text=True,
                timeout=45,
            )
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            self.assertIn("CELDAS_OK", process.stdout)
