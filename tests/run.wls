(* Ejecutar con WolframKernel -noprompt -script Organizador/tests/run.wls *)
testsDir = DirectoryName[$InputFileName];
report = TestReport[FileNameJoin[{testsDir, "metodos.wlt"}]];
Print["Correctas: ", report["TestsSucceededCount"], "; fallidas: ", report["TestsFailedCount"]];
If[report["TestsFailedCount"] > 0, Print[report["TestsFailed"]]];
biblioteca = FileNameJoin[{testsDir, "..", "..", "Biblioteca"}];
nbFiles = FileNames["Seguimiento.nb", biblioteca, Infinity];
valid = AllTrue[nbFiles, Function[file, With[{nb = Get[file]},
 MatchQ[nb, _Notebook] && FreeQ[Cases[nb,
  Cell[BoxData[b_], "Input", ___] :> Quiet[ToExpression[b, StandardForm, HoldComplete]], Infinity], $Failed]]]];
Print["Notebooks válidos: ", Length[nbFiles], "; ", valid];
Exit[If[report["TestsFailedCount"] == 0 && valid, 0, 1]];
