(* ::Package:: *)
BeginPackage["BitacoraLab`"];
PLQYcalc::usage="PLQYcalc[Mx, Mr, PhiRef, Nx, Nr] adapta Bitacora-V2; valores heredados editables.";
CalcularPLQY::usage="CalcularPLQY[ParesMuestra, ParesReferencia, Opciones] ajusta area PL frente a absorbancia.";
TablaDiluciones::usage="TablaDiluciones[UV, PL, Mapeo, Opciones] exige un mapeo explicito UV-PL.";
AnalizarOptica::usage="AnalizarOptica[Archivos, Tipo, Opciones] detecta formato y genera graficas estandar.";
PanelOptica::usage="PanelOptica[Peticion] permite ejecutar la receta optica y PLQY mapeado.";
Begin["`Private`"];
(* Paso 1. Misma relacion de pendientes que Bitacora-V2; condiciones visibles. *)
PLQYcalc[Mx_?NumericQ,Mr_?NumericQ,Phi_:0.49,Nx_:1.375,Nr_:1.36] := (Validar[Mr>0&&Mx>0&&0<Phi<=1&&Nx>0&&Nr>0,"Pendientes y referencia fisicamente validas."];
 N[Phi (Mx/Mr) (Nx/Nr)^2]);
(* Paso 2. Cada fila del mapeo tiene UV, PL y nombre; no se empareja por orden del archivo. *)
TablaDiluciones[UV_List,PL_List,Mapeo_List,Opciones_:<||>] := Module[{Lambda=Lookup[Opciones,"ExcitacionNm",400.],Rango=Lookup[Opciones,"RangoPL",{400.,600.}],Modo=Lookup[Opciones,"Integracion","SumRange"],Pares,DatosUV,DatosPL,Absorbancia,Area,BlancoUV,BlancoPL},
 Validar[DuplicateFreeQ[Lookup[Mapeo,"UV"]]&&DuplicateFreeQ[Lookup[Mapeo,"PL"]],"No duplicar una misma dilucion para completar el ajuste."];
 Validar[Length[Mapeo]>=3,"Mapear al menos tres diluciones UV y PL de cada grupo."];
 Pares=Table[Validar[1<=Fila["UV"]<=Length[UV]&&1<=Fila["PL"]<=Length[PL],"Indice de mapeo fuera de rango."];
 DatosUV=UV[[Fila["UV"]]]["Datos"];
 DatosPL=PL[[Fila["PL"]]]["Datos"];
 Validar[First[DatosPL][[1]]<=First[Rango]<Last[Rango]<=Last[DatosPL][[1]],"El rango PL queda fuera de una dilucion."];
 Validar[First[DatosUV][[1]]<=Lambda<=Last[DatosUV][[1]],"La excitacion esta fuera de UV-Vis."];
 BlancoUV=Lookup[Fila,"BlancoUV",0.];
 BlancoPL=Lookup[Fila,"BlancoPL",0.];
 Absorbancia=Interpolation[DatosUV,InterpolationOrder->1][Lambda]-BlancoUV;
 DatosPL=({#[[1]],#[[2]]-BlancoPL}&/@DatosPL);
 Area=If[Modo=="SumRange",SumRange[DatosPL,Sequence@@Rango],AreaTrapecios[DatosPL,Sequence@@Rango]];
 {N[Absorbancia],N[Area]},{Fila,Mapeo}];
 Validar[Min[Pares[[All,1]]]>0&&Max[Pares[[All,1]]]<=.10,"PLQY requiere absorbancias >0 y <=0.10; revisar blancos y diluciones."];
 Validar[Min[Pares[[All,2]]]>0,"Las areas PL corregidas deben ser positivas."];
 Pares];
(* Paso 3. Intercepto libre, residuos y rendimiento relativo sin recortar porcentajes. *)
CalcularPLQY[Muestra_List,Referencia_List,Opciones_:<||>] := Module[{FitMuestra,FitReferencia,VariableA,PendienteM,PendienteR,Phi,PhiRef,Nx,Nr,Tabla,Curvas,Advertencias={},Interpoladores},
 Validar[Length[Muestra]>=3&&Length[Referencia]>=3&&Length[Union[Muestra[[All,1]]]]>=3&&Length[Union[Referencia[[All,1]]]]>=3,"Se requieren tres absorbancias distintas por grupo."];
 Validar[Min[Join[Muestra[[All,1]],Referencia[[All,1]]]]>0&&Max[Join[Muestra[[All,1]],Referencia[[All,1]]]]<=.10,"Absorbancias fuera de 0<A<=0.10."];
 PhiRef=Lookup[Opciones,"PhiReferencia",0.49];
 Nx=Lookup[Opciones,"IndiceMuestra",1.375];
 Nr=Lookup[Opciones,"IndiceReferencia",1.36];
 FitMuestra=LinearModelFit[Muestra,VariableA,VariableA];
 FitReferencia=LinearModelFit[Referencia,VariableA,VariableA];
 PendienteM=Coefficient[Normal[FitMuestra],VariableA];
 PendienteR=Coefficient[Normal[FitReferencia],VariableA];
 Phi=PLQYcalc[PendienteM,PendienteR,PhiRef,Nx,Nr];
 If[Phi>1,AppendTo[Advertencias,"PLQY supera 100 %: revisar referencia, respuesta instrumental, integraciones y condiciones; el resultado no se recorta."]];
 If[Min[FitMuestra["RSquared"],FitReferencia["RSquared"]]<.98,AppendTo[Advertencias,"Revisar linealidad y residuos antes de aceptar el resultado."]];
 Tabla=Join[{{"Grupo","Absorbancia","PL integrada"}},Prepend[#,"Muestra"]&/@Muestra,Prepend[#,"Rodamina B"]&/@Referencia];
 Curvas={SortBy[Muestra,First],SortBy[Referencia,First],Table[{Valor,FitMuestra[Valor]},{Valor,Subdivide[Min[Muestra[[All,1]]],Max[Muestra[[All,1]]],30]}],Table[{Valor,FitReferencia[Valor]},{Valor,Subdivide[Min[Referencia[[All,1]]],Max[Referencia[[All,1]]],30]}]};
 <|"Tipo"->"PLQY","Porcentaje"->100 Phi,"Fraccion"->Phi,"PhiReferencia"->PhiRef,"IndiceMuestra"->Nx,"IndiceReferencia"->Nr,"PendienteMuestra"->N[PendienteM],"PendienteReferencia"->N[PendienteR],"InterceptoMuestra"->N[FitMuestra[0]],"InterceptoReferencia"->N[FitReferencia[0]],"R2Muestra"->N[FitMuestra["RSquared"]],"R2Referencia"->N[FitReferencia["RSquared"]],"ResiduosMuestra"->N[FitMuestra["FitResiduals"]],"ResiduosReferencia"->N[FitReferencia["FitResiduals"]],"Referencia"->Lookup[Opciones,"Referencia","Rodamina B-21ago26-27ago (20 scans), Bitacora-V2.nb"],"Condiciones"->Opciones,"Tabla"->Tabla,"Advertencias"->Join[Advertencias,{"Confirmar blancos, respuesta espectral, excitacion y comparabilidad de adquisicion de muestra/referencia.","Phi=0.49 e indices 1.375/1.36 son valores heredados de Bitacora-V2, editables y ligados a las condiciones declaradas."}],"Figuras"-><|"PLQY"->GraficaComun[Curvas,{"Muestra","Rodamina B","Ajuste muestra","Ajuste referencia"},{"Absorbancia en excitacion","PL integrada"}]|>|>];
(* Paso 4. UV-Vis y PL: formato instrumental detectado, datos sin suavizado automatico. *)
AnalizarOptica[Archivos_List,"UV-Vis+PL",Opciones_:<||>] := Module[{UV=Select[Archivos,ToLowerCase[FileExtension[#]]!="ssm"&],PL=Select[Archivos,ToLowerCase[FileExtension[#]]=="ssm"&],A,B},Validar[UV=!={}&&PL=!={},"El combinado requiere UV tabular y PL SSM, o separar las asignaciones de archivos."];
 A=AnalizarOptica[UV,"UV-Vis",Opciones];
 B=AnalizarOptica[PL,"PL",Opciones];
 <|"Tipo"->"UV-Vis+PL","Tabla"->Join[A["Tabla"],Rest[B["Tabla"]]],"Figuras"->Join[A["Figuras"],B["Figuras"]],"Advertencias"->A["Advertencias"]|>];
AnalizarOptica[Archivos_List,Tipo_String,Opciones_:<||>] := Module[{Series=Flatten[LeerSeries[#,Lookup[Opciones,"Formato","Automatic"]]&/@Archivos],Figuras,Tabla},Validar[Length[Series]<=80,"Seleccionar hasta 80 series por analisis."];
 Tabla=Prepend[({#["Archivo"],#["Nombre"],Length[#["Datos"]],#["Formato"]}&/@Series),{"Fuente","Serie","Puntos","Formato"}];
 Figuras=<|Tipo->GraficaComun[Lookup[Series,"Datos"],Lookup[Series,"Nombre"],{"Longitud de onda (nm)",If[Tipo=="UV-Vis","Absorbancia","Intensidad PL (u. a.)"]}]|>;
 <|"Tipo"->Tipo,"Series"->KeyDrop[#,"Datos"]&/@Series,"Tabla"->Tabla,"Advertencias"->{"Revisar nombres y asignacion de blancos. Los datos no se normalizan ni se suavizan automaticamente."},"Figuras"->Figuras|>];
PanelOptica[Peticion_Association] := If[Peticion["Tipo"]=="PLQY",PanelMapeoPLQY[Peticion],DynamicModule[{Config=Peticion,Resultado=<||>,Mensaje="",Tipo=Lookup[Peticion,"Tipo","UV-Vis"],Opciones=Lookup[Peticion,"Opciones",<||>]},Column[{Style["Analisis optico - Bitacora-V2",Bold,18],"Paso 1. Confirmar importaciones y nombres. Paso 2. Ajustar parametros de la celda OpcionesPaso2.",Button["Calcular y guardar",Resultado=Catch[AnalizarOptica[Config["Fuentes"],Tipo,Opciones],"BitacoraLab"];
 If[AssociationQ[Resultado],GuardarResultado[Resultado,Lookup[Config,"Salida",NotebookDirectory[]]];
 Mensaje="Guardado.",Mensaje=ToString[Resultado]]],Dynamic[Mensaje],Dynamic[If[KeyExistsQ[Resultado,"Figuras"],Column[Values[Resultado["Figuras"]]],""]]}]]];
PanelMapeoPLQY[Peticion_Association] := DynamicModule[{UVMuestra=Flatten[LeerSeries/@Peticion["UVMuestra"]],PLMuestra=Flatten[LeerSeries/@Peticion["PLMuestra"]],UVReferencia=Flatten[LeerSeries/@Peticion["UVReferencia"]],PLReferencia=Flatten[LeerSeries/@Peticion["PLReferencia"]],MapaM,MapaR,Confirmado=False,Resultado=<||>,Mensaje="",Opciones=Peticion["Opciones"]},
 MapaM=Lookup[Peticion,"MapeoMuestra",{}];
 MapaR=Lookup[Peticion,"MapeoReferencia",{}];
 If[MapaM==={},MapaM=Table[<|"UV"->0,"PL"->i|>,{i,Length[PLMuestra]}]];
 If[MapaR==={},MapaR=Table[<|"UV"->0,"PL"->i|>,{i,Length[PLReferencia]}]];
 Column[{Style["PLQY - correspondencia de diluciones",Bold,18],"Mapear cada espectro PL a su absorbancia. Los blancos no son diluciones. Blanco UV es una absorbancia constante y fondo PL una intensidad constante; para blancos espectrales variables, corregir los datos antes y documentarlo.","Muestra",Dynamic[Grid[Prepend[Table[With[{Indice=i},{i,PopupMenu[Dynamic[MapaM[[Indice]]["UV"],(MapaM[[Indice]]=Append[MapaM[[Indice]],"UV"->#])&],Join[{0->"Seleccionar"},Thread[Range[Length[UVMuestra]]->Lookup[UVMuestra,"Nombre"]]]],PopupMenu[Dynamic[MapaM[[Indice]]["PL"],(MapaM[[Indice]]=Append[MapaM[[Indice]],"PL"->#])&],Thread[Range[Length[PLMuestra]]->Lookup[PLMuestra,"Nombre"]]],InputField[Dynamic[Lookup[MapaM[[Indice]],"BlancoUV",0.],(MapaM[[Indice]]=Append[MapaM[[Indice]],"BlancoUV"->#])&],Number,FieldSize->6],InputField[Dynamic[Lookup[MapaM[[Indice]],"BlancoPL",0.],(MapaM[[Indice]]=Append[MapaM[[Indice]],"BlancoPL"->#])&],Number,FieldSize->6]}],{i,Length[MapaM]}],{"Dilucion","UV-Vis","PL","Blanco UV (A)","Fondo PL constante"}],Frame->All]],
 "Rodamina B-21ago26-27ago (20 scans)",Dynamic[Grid[Prepend[Table[With[{Indice=i},{i,PopupMenu[Dynamic[MapaR[[Indice]]["UV"],(MapaR[[Indice]]=Append[MapaR[[Indice]],"UV"->#])&],Join[{0->"Seleccionar"},Thread[Range[Length[UVReferencia]]->Lookup[UVReferencia,"Nombre"]]]],PopupMenu[Dynamic[MapaR[[Indice]]["PL"],(MapaR[[Indice]]=Append[MapaR[[Indice]],"PL"->#])&],Thread[Range[Length[PLReferencia]]->Lookup[PLReferencia,"Nombre"]]],InputField[Dynamic[Lookup[MapaR[[Indice]],"BlancoUV",0.],(MapaR[[Indice]]=Append[MapaR[[Indice]],"BlancoUV"->#])&],Number,FieldSize->6],InputField[Dynamic[Lookup[MapaR[[Indice]],"BlancoPL",0.],(MapaR[[Indice]]=Append[MapaR[[Indice]],"BlancoPL"->#])&],Number,FieldSize->6]}],{i,Length[MapaR]}],{"Dilucion","UV-Vis","PL","Blanco UV (A)","Fondo PL constante"}],Frame->All]],
 Row[{Checkbox[Dynamic[Confirmado]],"Mapeo, blancos, excitacion y condiciones de adquisicion contrastados"}],
 Button["Calcular, graficar y guardar",If[!Confirmado,Mensaje="Confirmar las correspondencias y condiciones.",Resultado=Catch[CalcularPLQY[TablaDiluciones[UVMuestra,PLMuestra,MapaM,Opciones],TablaDiluciones[UVReferencia,PLReferencia,MapaR,Opciones],Opciones],"BitacoraLab"];
 If[AssociationQ[Resultado],AssociateTo[Resultado,{"MapeoMuestra"->MapaM,"MapeoReferencia"->MapaR}];
 GuardarResultado[Resultado,Lookup[Peticion,"Salida",NotebookDirectory[]]];
 Mensaje="PLQY guardado.",Mensaje=ToString[Resultado]]]],Dynamic[Mensaje],Dynamic[If[KeyExistsQ[Resultado,"Figuras"],Column[Values[Resultado["Figuras"]]],""]]}]];
End[];
 EndPackage[];
