(* ::Title:: *)
(* Bitácora de nanocristales - Formatos y funciones comunes *)
(* Nombres tomados de Bitacora-V2.nb. Sin ClearAll["Global`*"]: cada experimento conserva su contexto. *)
BeginPackage["BitacoraNano`"];
StandardPlot::usage = "StandardPlot[series, nombres, etiquetaX, etiquetaY] grafica todas las series con marco y escalas negros, etiquetas en negrita y leyenda arriba a la derecha.";
uvSingleFormat::usage = "Opciones comunes para gráficos UV-Vis con marco y etiquetas en español.";
plSingleFormat::usage = "Opciones comunes para gráficos PL sin normalizar.";
DataSelectCol::usage = "DataSelectCol[data, colLambda, colSeñal] extrae pares numéricos; admite notación E y descarta cabeceras.";
ImportSpectrum::usage = "ImportSpectrum[ruta, colLambda:1, colSeñal:2] lee CSV, SSM, TXT o TSV y ordena por longitud de onda.";
SumRange::usage = "SumRange[data, lambdaMin, lambdaMax, blanco:0] integra por trapecios con Δλ y extremos interpolados; no extrapola.";
SubtractBlank::usage = "SubtractBlank[data, blank] resta el blanco espectral por interpolación lineal sin extrapolar.";
NormalizeSpectrum::usage = "NormalizeSpectrum[data] normaliza por el máximo sólo para comparar formas; no usar para PLQY.";
FitPLQY::usage = "FitPLQY[{{Aexc, areaPL},...}] devuelve pendiente, intercepto, R² y error estándar; requiere 3 o más puntos y 0 < A <= 0.10.";
PLQYcalc::usage = "PLQYcalc[paresX, paresR, phiRef, nX, nRef] calcula PLQY relativo con parámetros explícitos. PL debe estar corregida y sin normalizar.";
Begin["`Private`"];

(* ::Section:: *)
(* Formatos *)
uvSingleFormat = {Frame -> True, Axes -> False, FrameTicks -> All,
 FrameStyle -> Directive[Thick, Black, 12],
 FrameLabel -> (Style[#, Black, Bold] & /@ {"Longitud de onda (nm)", "Absorbancia (adimensional)"}),
 LabelStyle -> Directive[Black, Bold, 12], ImageSize -> 600, PlotRange -> All};
plSingleFormat = {Frame -> True, Axes -> False, FrameTicks -> All,
 FrameStyle -> Directive[Thick, Black, 12],
 FrameLabel -> (Style[#, Black, Bold] & /@ {"Longitud de onda (nm)", "Intensidad PL (u. a.)"}),
 LabelStyle -> Directive[Black, Bold, 12], ImageSize -> 600, PlotRange -> All};

StandardPlot[series_List, nombres_List, etiquetaX_String, etiquetaY_String] :=
 If[Length[series] != Length[nombres] || Length[series] == 0,
  Failure["Series", <|"MessageTemplate" -> "Usa un nombre por serie."|>],
  ListLinePlot[series, Frame -> True, Axes -> False, FrameTicks -> All,
   FrameStyle -> Directive[Black, 13], FrameLabel -> (Style[#, Black, Bold] & /@ {etiquetaX, etiquetaY}),
   LabelStyle -> Directive[Black, Bold], PlotLegends -> Placed[nombres, {Right, Top}],
   PlotRange -> All, Background -> White, ImageSize -> 900]];

(* ::Section:: *)
(* Funciones - importación *)
realQ[x_] := NumberQ[x] && TrueQ[Im[N[x]] == 0];
numberValue[x_?realQ] := N[x];
numberValue[x_String] := Module[{s = StringTrim[x]},
 If[StringMatchQ[s, RegularExpression["[+-]?(?:[0-9]+(?:\\.[0-9]*)?|\\.[0-9]+)(?:[Ee][+-]?[0-9]+)?"]],
  Quiet[Check[N[ToExpression[StringReplace[s, {"E" -> "*^", "e" -> "*^"}]]], Missing["NoNumerico"]]],
  Missing["NoNumerico"]]];
numberValue[_] := Missing["NoNumerico"];
validRowQ[row_, c1_, c2_] := ListQ[row] && Length[row] >= Max[c1, c2] && realQ[numberValue[row[[c1]]]] && realQ[numberValue[row[[c2]]]];
DataSelectCol[data_List, col1_Integer, col2_Integer] := Module[{rows, invalid},
 If[Min[col1,col2]<1, Return[Failure["Columnas",<|"MessageTemplate"->"Las columnas empiezan en 1."|>]]];
 invalid=AnyTrue[data, ListQ[#] && Length[#]>=col1 && realQ[numberValue[#[[col1]]]] && !validRowQ[#,col1,col2]&];
 If[invalid,Return[Failure["FilaInvalida",<|"MessageTemplate"->"Hay una longitud de onda sin señal numérica válida; no se descartó la fila."|>]]];
 rows=Select[data,validRowQ[#,col1,col2]&];
 (numberValue /@ #[[{col1,col2}]]&) /@ rows];
ImportSpectrum[file_String, col1_Integer:1, col2_Integer:2] := Module[{raw,data,ext,lines,semicolon,blocks},
 ext=ToLowerCase[FileExtension[file]];
 If[!MemberQ[{"csv","ssm","txt","tsv"},ext],Return[Failure["Formato",<|"MessageTemplate"->"Exporta el formato propietario a CSV o TXT; conserva el original."|>]]];
 raw=Quiet[Check[If[ext=="csv",
   lines=Import[file,"Lines"];semicolon=Length[lines]>0 && StringContainsQ[First[lines],";"];
   If[semicolon, (StringReplace[#,","->"."]& /@ StringSplit[#, ";", All]&) /@ lines, Import[file,"CSV"]],
   StringSplit[#,RegularExpression["[\\t ]+"]]& /@ Import[file,"Lines"]],$Failed]];
 If[raw===$Failed,Return[Failure["Importacion",<|"MessageTemplate"->"No se pudo leer el espectro."|>]]];
 data=DataSelectCol[raw,col1,col2];If[FailureQ[data],Return[data]];
 raw=Select[raw,ListQ[#] && AnyTrue[#,StringLength[StringTrim[ToString[#]]]>0&]&];
 blocks=Select[SplitBy[raw,validRowQ[#,col1,col2]&],Length[#]>=2 && AllTrue[#,validRowQ[#,col1,col2]&]&];
 If[Length[blocks]>1,Return[Failure["Bloques",<|"MessageTemplate"->"Hay varias adquisiciones en el mismo archivo; sepáralas antes de analizar."|>]]];
 data=SortBy[data,First];
 If[Length[data]<2 || !DuplicateFreeQ[data[[All,1]]],Failure["Datos",<|"MessageTemplate"->"Se requieren dos o más pares sin longitudes duplicadas."|>],data]];

(* ::Section:: *)
(* PL - blanco e integración *)
validSpectrumQ[data_] := MatrixQ[data, realQ] && Length[data] >= 2 && Dimensions[data][[2]] == 2 && DuplicateFreeQ[data[[All, 1]]];
SumRange[data_List, r1_?realQ, r2_?realQ, Optional[blanco_?realQ, 0]] := Module[{d, f, puntos},
 If[!validSpectrumQ[data], Return[Failure["Datos", <|"MessageTemplate" -> "Espectro no válido o longitudes duplicadas."|>]]];
 d = SortBy[N[data], First];
 If[!TrueQ[d[[1, 1]] <= r1 < r2 <= d[[-1, 1]]], Return[Failure["Rango", <|"MessageTemplate" -> "Los límites deben estar dentro del espectro y en orden creciente."|>]]];
 f = Interpolation[d, InterpolationOrder -> 1];
 puntos = Join[{{r1, f[r1]}}, Select[d, r1 < #[[1]] < r2 &], {{r2, f[r2]}}];
 Total[(#[[2, 1]] - #[[1, 1]]) (#[[1, 2]] + #[[2, 2]] - 2 blanco)/2 & /@ Partition[puntos, 2, 1]]];
SubtractBlank[data_List, blank_List] := Module[{d, b, f},
 If[!validSpectrumQ[data] || !validSpectrumQ[blank], Return[Failure["Datos", <|"MessageTemplate" -> "Espectro o blanco inválido."|>]]];
 d = SortBy[N[data], First]; b = SortBy[N[blank], First];
 If[d[[1, 1]] < b[[1, 1]] || d[[-1, 1]] > b[[-1, 1]], Return[Failure["Blanco", <|"MessageTemplate" -> "El blanco debe cubrir todo el rango del espectro."|>]]];
 f = Interpolation[b, InterpolationOrder -> 1]; {#[[1]], #[[2]] - f[#[[1]]]} & /@ d];
NormalizeSpectrum[data_List] := If[validSpectrumQ[data] && Max[data[[All, 2]]] > 0,
 {#[[1]], #[[2]]/Max[data[[All, 2]]]} & /@ data,
 Failure["Normalizacion", <|"MessageTemplate" -> "Se requiere un máximo positivo."|>]];

(* ::Section:: *)
(* PLQY - Rodamina B como referencia, con valores explícitos *)
FitPLQY[pares_List] := Module[{d = N[pares], x, ajuste, slope, intercept},
 If[!MatrixQ[d, realQ] || Length[d] < 3 || Dimensions[d][[2]] != 2,
  Return[Failure["Diluciones", <|"MessageTemplate" -> "Usa al menos tres pares {Aexc, áreaPL}."|>]]];
 If[Min[d[[All, 1]]] <= 0 || Max[d[[All, 1]]] > .1 || Min[d[[All, 2]]] <= 0 || Length[DeleteDuplicates[d[[All, 1]]]] < 2 || Length[DeleteDuplicates[d[[All, 2]]]] < 2,
  Return[Failure["Rango", <|"MessageTemplate" -> "Usa áreas positivas, absorbancias variadas y 0 < A <= 0.10."|>]]];
 ajuste = LinearModelFit[d, {1, x}, x];
 slope = Coefficient[Normal[ajuste], x]; intercept = Normal[ajuste] /. x -> 0;
 If[!TrueQ[slope > 0], Return[Failure["Pendiente", <|"MessageTemplate" -> "La pendiente debe ser positiva."|>]]];
 <|"slope" -> slope, "intercept" -> intercept, "r2" -> ajuste["RSquared"],
   "slopeSE" -> Last[ajuste["ParameterErrors"]], "n" -> Length[d], "model" -> ajuste|>];
PLQYcalc[paresX_List, paresR_List, phiRef_?realQ, nX_?realQ, nRef_?realQ] := Module[{mx, ms, phi, avisos = {}},
 If[!TrueQ[0 < phiRef <= 1 && nX > 0 && nRef > 0], Return[Failure["Referencia", <|"MessageTemplate" -> "Revisa Φref e índices de refracción."|>]]];
 mx = FitPLQY[paresX]; ms = FitPLQY[paresR];
 If[FailureQ[mx], Return[mx]]; If[FailureQ[ms], Return[ms]];
 phi = phiRef (mx["slope"]/ms["slope"]) (nX/nRef)^2;
 If[phi > 1, AppendTo[avisos, "Φ > 1: revisar condiciones, blanco y referencia."]];
 If[Min[mx["r2"], ms["r2"]] < .98, AppendTo[avisos, "Revisar linealidad: R² < 0.98."]];
 <|"phi" -> phi, "percent" -> 100 phi, "sample" -> mx, "reference" -> ms,
 "fitSEOnly" -> phi Sqrt[(mx["slopeSE"]/mx["slope"])^2 + (ms["slopeSE"]/ms["slope"])^2],
 "warnings" -> avisos|>];
End[];
EndPackage[];
