(* ::Package:: *)
BeginPackage["BitacoraLab`"];
ProponerPicosSurvey::usage="ProponerPicosSurvey[Datos, Referencias] propone familias presentes, sin asignar estados quimicos.";
AreasNoNegativasSurvey::usage="AreasNoNegativasSurvey[Matriz, Senal] resuelve el registro visual con areas no negativas.";
GraficarSurvey::usage="GraficarSurvey[Datos, Componentes, Opciones] genera una descomposicion preliminar y un refinamiento acotado opcional.";
PanelSurvey::usage="PanelSurvey[Peticion] abre la vista rapida Survey y sus picos editables.";
Begin["`Private`"];

(* Paso 1. Fondo exploratorio local. No representa una sustraccion cuantitativa universal. *)
BaseSurvey[Datos_List] := Module[{Y=Datos[[All,2]],Paso=Median[Differences[Datos[[All,1]]]],Radio},Radio=Max[4,Round[20/Max[Paso,.001]]];
 Table[Quantile[Take[Y,{Max[1,i-Radio],Min[Length[Y],i+Radio]}],.2],{i,Length[Y]}]];
ProponerPicosSurvey[Datos_List,Referencias_List] := Module[{XY=SortBy[N[Datos],First],Base,X,Y,Senal,Paso,Ruido,Propuestas={},Indices,Maximos,Indice,Ancho,Izquierda,Derecha,Mitad,Centro,Delta,PerfilPrueba,Ref},
 Validar[MatrixQ[XY,NumberQ]&&Length[XY]>=20&&DuplicateFreeQ[XY[[All,1]]],"Survey requiere una tabla numerica con 20 puntos unicos o mas."];
 X=XY[[All,1]];
 Y=XY[[All,2]];
 Base=BaseSurvey[XY];
 Senal=Y-Base;
 Paso=Median[Differences[X]];
 Ruido=Median[Abs[Differences[Senal]-Median[Differences[Senal]]]]/.67449/Sqrt[2];
 Do[Ref=Referencia;
 Indices=Select[Range[2,Length[X]-1],First[Ref["Buscar"]]<=X[[#]]<=Last[Ref["Buscar"]]&];
  Maximos=Select[Indices,Senal[[#]]>=Senal[[#-1]]&&Senal[[#]]>=Senal[[#+1]]&&(Senal[[#]]>Senal[[#-1]]||Senal[[#]]>Senal[[#+1]])&];
  If[Maximos==={},Continue[]];
 Indice=First[MaximalBy[Maximos,Senal[[#]]&]];
  If[Senal[[Indice]]<=Max[3 Ruido,.005 Max[Senal],10^-10],Continue[]];
  Mitad=Senal[[Indice]]/2;
 Izquierda=Indice;
 Derecha=Indice;
  While[Izquierda>1&&Senal[[Izquierda]]>Mitad,Izquierda--];
 While[Derecha<Length[X]&&Senal[[Derecha]]>Mitad,Derecha++];
  Ancho=Clip[X[[Derecha]]-X[[Izquierda]],{Max[.4,2 Paso],Max[12.,2 Paso]}];
  (* Corrige aproximadamente el maximo de una envolvente de doblete respecto de su linea fuerte. *)
  PerfilPrueba=Table[{d,PerfilXPS[d,0.,Ancho,.3,"Gaussiano"]+Ref["Ratio"] PerfilXPS[d,Ref["Separacion"],Ancho,.3,"Gaussiano"]},{d,0.,Max[.01,Ref["Separacion"]],Max[.01,Ref["Separacion"]/80.]}];
  Delta=First[First[MaximalBy[PerfilPrueba,Last]]];
 Centro=X[[Indice]]-Delta;
  AppendTo[Propuestas,<|"Nombre"->Ref["Nombre"],"Centro"->N[Centro],"FWHM"->N[Ancho],"Separacion"->Ref["Separacion"],"Ratio"->Ref["Ratio"],"Usar"->True,"Origen"->"Maximo observado; familia orientativa","Nota"->Lookup[Ref,"Nota",""]|>],
 {Referencia,Referencias}];
 Propuestas];

(* Paso 2. NNLS por conjunto activo: ancho/centro editables, areas no negativas y respuesta rapida. *)
AreasNoNegativasSurvey[Matriz_List,Senal_List] := Module[{NColumnas=Length[First[Matriz]],Solucion,Pasivas={},Inactivas,Gradiente,Propuesta,Alpha,Malas,Iteraciones=0,Tol},
 Solucion=ConstantArray[0.,NColumnas];
 Tol=10^-9 Max[1.,Norm[Transpose[Matriz].Senal]];
 While[Iteraciones<500,
  Gradiente=Transpose[Matriz].(Senal-Matriz.Solucion);
 Inactivas=Complement[Range[NColumnas],Pasivas];
  If[Inactivas==={}||Max[Gradiente[[Inactivas]]]<=Tol,Break[]];
 AppendTo[Pasivas,First[MaximalBy[Inactivas,Gradiente[[#]]&]]];
  While[True,
   Propuesta=ConstantArray[0.,NColumnas];
 If[Pasivas=!={},Propuesta[[Pasivas]]=LeastSquares[Matriz[[All,Pasivas]],Senal]];
   Malas=Select[Pasivas,Propuesta[[#]]<=0&];
 If[Malas==={},Solucion=Propuesta;
 Break[]];
   Alpha=Min[Table[If[Solucion[[j]]-Propuesta[[j]]>0,Solucion[[j]]/(Solucion[[j]]-Propuesta[[j]]),0.],{j,Malas}]];
   Solucion=Solucion+Alpha (Propuesta-Solucion);
 Pasivas=Select[Pasivas,Solucion[[#]]>Tol&];
 Iteraciones++;
 If[Iteraciones>=500,Break[]]
  ];
 Iteraciones++
 ];
 Clip[N[Solucion],{0,Infinity}]];

(* Paso 3. Vista inicial y refinamiento opcional, centro limitado a +/-0.2 eV alrededor de la propuesta editada. *)
GraficarSurvey[Datos_List,Componentes_List,Opciones_:<||>] := Module[
 {XY=SortBy[N[Datos],First],Activas=Select[Componentes,TrueQ[Lookup[#,"Usar",True]]&],X,Y,Base,Paso,Escala,Matriz,Areas,Curvas,TotalModelo,Tabla,Residuos,Refinado=False,Advertencias={},Modelo,VariablesA,VariablesC,VariablesW,Variables,Parametros,Cotas,VariableX,Ajuste,Reglas,Valores,C,K,Indices,AjustarAnchura=Lookup[Opciones,"AjustarFWHM",True],Margen=.2},
 Validar[MatrixQ[XY,NumberQ]&&Length[XY]>=20&&DuplicateFreeQ[XY[[All,1]]],"Revisar la tabla Survey."];
 If[Activas==={},Return[<|"Tipo"->"XPS","Modo"->"Survey preliminar","Refinado"->False,"ComponentesSurvey"->{},"Tabla"->{{"Familia candidata","Centro eV","FWHM eV"}},"Advertencias"->{"Sin componentes seleccionados; se conserva la vista del Survey."},"Figuras"-><|"Survey-preliminar"->GraficaComun[{XY},{"Survey"},{"Energia de enlace (eV)","Intensidad"},True]|>|>]];
 Validar[1<=Length[Activas]<=24,"Seleccionar entre 1 y 24 familias de picos."];
 X=XY[[All,1]];
 Y=XY[[All,2]];
 Paso=Median[Differences[X]];
 Base=BaseSurvey[XY];
 Escala=Max[1.,Max[Abs[Y-Base]]];
 Validar[And@@Table[StringQ[C["Nombre"]]&&And@@(NumberQ[Lookup[C,#,Null]]&/@{"Centro","FWHM","Separacion","Ratio"})&&C["FWHM"]>0&&C["Separacion"]>=0&&0<=C["Ratio"]<=1&&First[X]<=C["Centro"]<=Last[X],{C,Activas}],"Revisar centros, FWHM y dobletes del Survey."];
 Matriz=Quiet[Transpose[Table[(PerfilXPS[X,C["Centro"],C["FWHM"],.3,"Gaussiano"]+C["Ratio"] PerfilXPS[X,C["Centro"]+C["Separacion"],C["FWHM"],.3,"Gaussiano"])/(1+C["Ratio"]),{C,Activas}]],General::munfl];
 Areas=Escala AreasNoNegativasSurvey[Matriz,(Y-Base)/Escala];
 If[TrueQ[Lookup[Opciones,"Refinar",False]],
  VariablesA=Table[Unique["Area"],{Length[Activas]}];
 VariablesC=Table[Unique["Centro"],{Length[Activas]}];
 VariablesW=Table[Unique["Ancho"],{Length[Activas]}];
 VariableX=Unique["Energia"];
  Variables=Flatten[Transpose[If[AjustarAnchura,{VariablesA,VariablesC,VariablesW},{VariablesA,VariablesC}]]];
  Modelo=Total[Table[C=Activas[[i]];
 VariablesA[[i]]/(1+C["Ratio"]) (PerfilXPS[VariableX,VariablesC[[i]],If[AjustarAnchura,VariablesW[[i]],C["FWHM"]],.3,"Gaussiano"]+C["Ratio"] PerfilXPS[VariableX,VariablesC[[i]]+C["Separacion"],If[AjustarAnchura,VariablesW[[i]],C["FWHM"]],.3,"Gaussiano"]),{i,Length[Activas]}]];
  Parametros=Flatten[Table[Join[{{VariablesA[[i]],Max[.00001,Areas[[i]]/Escala]},{VariablesC[[i]],Activas[[i]]["Centro"]}},If[AjustarAnchura,{{VariablesW[[i]],Max[2 Paso,Activas[[i]]["FWHM"]]}},{}]],{i,Length[Activas]}],1];
  Cotas=Flatten[Table[Join[{0<=VariablesA[[i]]<=10 (Last[X]-First[X]),Activas[[i]]["Centro"]-Margen<=VariablesC[[i]]<=Activas[[i]]["Centro"]+Margen},If[AjustarAnchura,{Max[.2,2 Paso]<=VariablesW[[i]]<=Max[2.5 Activas[[i]]["FWHM"],2.1 Paso]},{}]],{i,Length[Activas]}]];
  Indices=Range[1,Length[X],Max[1,Ceiling[Length[X]/2500]]];
  Ajuste=Quiet[TimeConstrained[NonlinearModelFit[Transpose[{X[[Indices]],((Y-Base)/Escala)[[Indices]]}],{Modelo,And@@Cotas},Parametros,VariableX,MaxIterations->200,AccuracyGoal->4,PrecisionGoal->4],20,$Failed]];
  If[Head[Ajuste]===FittedModel,
   Reglas=Ajuste["BestFitParameters"];
 Valores=Escala ((Modelo/.Reglas)/.VariableX->#&/@X);
   If[VectorQ[Valores,NumberQ]&&Total[(Y-Base-Valores)^2]<=1.01 Total[(Y-Base-Matriz.Areas)^2]+10^-8,
    Do[Activas[[i]]=Join[Activas[[i]],<|"CentroPropuesto"->Activas[[i]]["Centro"],"Centro"->N[VariablesC[[i]]/.Reglas],"FWHM"->If[AjustarAnchura,N[VariablesW[[i]]/.Reglas],Activas[[i]]["FWHM"]]|>],{i,Length[Activas]}];
 Areas=Escala (VariablesA/.Reglas);
 Refinado=True
   ]
  ];
 If[!Refinado,AppendTo[Advertencias,"No se obtuvo un refinamiento mejor dentro del tiempo limite; se conserva la previsualizacion."]]
 ];
 Curvas=Quiet[Table[Areas[[i]]/(1+Activas[[i]]["Ratio"]) (PerfilXPS[X,Activas[[i]]["Centro"],Activas[[i]]["FWHM"],.3,"Gaussiano"]+Activas[[i]]["Ratio"] PerfilXPS[X,Activas[[i]]["Centro"]+Activas[[i]]["Separacion"],Activas[[i]]["FWHM"],.3,"Gaussiano"]),{i,Length[Activas]}],General::munfl];
 TotalModelo=Total[Curvas]+Base;
 Residuos=Y-TotalModelo;
 Tabla=Prepend[Table[{Activas[[i]]["Nombre"],Activas[[i]]["Centro"],Activas[[i]]["FWHM"],Areas[[i]],Margen,If[Refinado&&Abs[Activas[[i]]["Centro"]-Lookup[Activas[[i]],"CentroPropuesto",Activas[[i]]["Centro"]]]>.199,"Centro en limite; revisar","Preliminar"]},{i,Length[Activas]}],{"Familia candidata","Centro eV","FWHM eV","Area visual","Margen centro eV","Estado"}];
 If[Min[Lookup[Activas,"FWHM"]]<2 Paso,AppendTo[Advertencias,"Hay anchuras menores que dos pasos de energia; el Survey no resuelve esos detalles."]];
 <|"Tipo"->"XPS","Modo"->"Survey preliminar","Refinado"->Refinado,"ComponentesSurvey"->Activas,"PasoEV"->Paso,"MargenCentroEV"->Margen,"Fondo"->"Percentil 20 local, ventana aproximada de 40 eV","Tabla"->Tabla,"Advertencias"->Join[Advertencias,{"Registro exploratorio. Las familias son propuestas, no estados quimicos ni porcentajes atomicos.","El Survey puede contener solapamientos y Auger no modelados. No se fuerza una fase a partir de estas envolventes."}],"Figuras"-><|"Survey-preliminar"->GraficaComun[Join[{XY,Transpose[{X,TotalModelo}],Transpose[{X,Base}]},Transpose[{X,# + Base}]&/@Curvas],Join[{"Survey","Descomposicion preliminar","Fondo visual"},Lookup[Activas,"Nombre"]],{"Energia de enlace (eV)","Intensidad"},True],"Residuo-Survey"->GraficaComun[{Transpose[{X,Residuos}]},{"Dato - modelo preliminar"},{"Energia de enlace (eV)","Residuo"},True]|>|>];

(* Paso 4. Controles para el registro rapido. Los estados quimicos se ajustan en el modo de alta resolucion. *)
PanelSurvey[Peticion_Association] := DynamicModule[
 {Series=Flatten[LeerSeries[#,Lookup[Lookup[Peticion,"Opciones",<||>],"Formato","Automatic"]]&/@Peticion["Fuentes"]],Indice=1,Carbono=1,Pico=0.,Referencia=284.6,Ya=False,Confirmado=False,Candidatas={},Resultado=<||>,Mensaje="",Datos={},Catalogo=Import[Peticion["CatalogoXPS"],"RawJSON"]["Survey"],NuevoNombre="Otro",NuevoCentro=300.,NuevoAncho=3.,AjustarAnchura=True,UltimasCandidatas={},CalibracionDatos={}},
 Indice=First[Join[Select[Range[Length[Series]],StringContainsQ[ToLowerCase[Series[[#]]["Archivo"]],"survey"]&,1],{First[MaximalBy[Range[Length[Series]],Last[Series[[#]]["Datos"]][[1]]-First[Series[[#]]["Datos"]][[1]]&]]}]];
 Carbono=First[Join[Select[Range[Length[Series]],StringContainsQ[ToLowerCase[Series[[#]]["Archivo"]],"c1s"|"c 1s"]&,1],{Indice}]];
 Column[{
  Style["Survey XPS - registro preliminar",Bold,20,Darker[Green]],"Vista rapida para decidir siguientes medidas. Las asignaciones se pueden cambiar; no se infieren fases ni composicion cuantitativa.",
  Row[{"Survey: ",PopupMenu[Dynamic[Indice,(Indice=#;
 Candidatas={};
 Resultado=<||>;
 Confirmado=False)&],Thread[Range[Length[Series]]->Lookup[Series,"Archivo"]]]}],
  Dynamic[If[!AssociationQ[Resultado]||!KeyExistsQ[Resultado,"Figuras"],GraficaComun[{Series[[Indice]]["Datos"]},{"Survey original"},{"Energia original (eV)","Intensidad"},True],Column[Values[Resultado["Figuras"]]]]],
  Row[{"Fuente C1s: ",PopupMenu[Dynamic[Carbono],Thread[Range[Length[Series]]->Lookup[Series,"Archivo"]]],Button["Sugerir C1s (280-310 eV)",With[{Zona=Select[Series[[Carbono]]["Datos"],280<=#[[1]]<=310&]},If[Length[Zona]>=3,Pico=PicoCarbono[Zona];
 Confirmado=False,Mensaje="Revisar manualmente la posicion C1s y su ventana."]]]}],
  Row[{"C1s medido: ",InputField[Dynamic[Pico,(Pico=#;
 Confirmado=False;
 Candidatas={};
 Resultado=<||>)&],Number,FieldSize->7]," Referencia: ",InputField[Dynamic[Referencia,(Referencia=#;
 Confirmado=False;
 Candidatas={};
 Resultado=<||>)&],Number,FieldSize->7],Checkbox[Dynamic[Ya,(Ya=#;
 Confirmado=False;
 Candidatas={};
 Resultado=<||>)&]],"Ya corregido",Checkbox[Dynamic[Confirmado]],"Confirmo calibracion"}],
  Button["Proponer picos y crear vista preliminar",Resultado=Catch[Validar[Confirmado&&NumberQ[Referencia]&&Referencia>0&&(Ya||NumberQ[Pico]&&Pico>0),"Confirmar C1s antes de proponer familias."];
 Datos=CorregirCarbono[{Series[[Indice]]},If[Ya,Referencia,Pico],Referencia,Ya]["Series"][[1]]["Datos"];
 CalibracionDatos={Indice,Pico,Referencia,Ya};
 Candidatas=ProponerPicosSurvey[Datos,Catalogo];
 GraficarSurvey[Datos,Candidatas],"BitacoraLab"];
 Mensaje=If[FailureQ[Resultado],ToString[Resultado["MessageTemplate"]],"Propuesta editable. Cambiar, desactivar o quitar picos antes de guardar."];
 If[FailureQ[Resultado],Resultado=<||>,UltimasCandidatas=Candidatas],Method->"Queued"],
  Dynamic[Grid[Prepend[Table[With[{Fila=i},{Checkbox[Dynamic[Candidatas[[Fila]]["Usar"],(Candidatas[[Fila]]=Append[Candidatas[[Fila]],"Usar"->#])&]],InputField[Dynamic[Candidatas[[Fila]]["Nombre"],(Candidatas[[Fila]]=Append[Candidatas[[Fila]],"Nombre"->#])&],String,FieldSize->16],InputField[Dynamic[Candidatas[[Fila]]["Centro"],(Candidatas[[Fila]]=Append[Candidatas[[Fila]],"Centro"->#])&],Number,FieldSize->7],InputField[Dynamic[Candidatas[[Fila]]["FWHM"],(Candidatas[[Fila]]=Append[Candidatas[[Fila]],"FWHM"->#])&],Number,FieldSize->6],"+/- 0.2 eV",Button["Quitar",Candidatas=Delete[Candidatas,Fila]]}],{i,Length[Candidatas]}],{"Usar","Familia propuesta","Centro eV","FWHM eV","Margen de ajuste",""}],Frame->All,BaseStyle->{FontSize->11}]],
  Row[{InputField[Dynamic[NuevoNombre],String,FieldSize->15]," Centro: ",InputField[Dynamic[NuevoCentro],Number,FieldSize->7]," FWHM: ",InputField[Dynamic[NuevoAncho],Number,FieldSize->6],Button["Anadir pico",AppendTo[Candidatas,<|"Nombre"->NuevoNombre,"Centro"->NuevoCentro,"FWHM"->NuevoAncho,"Separacion"->0.,"Ratio"->0.,"Usar"->True,"Origen"->"Anadido por usuario"|>]]}],
  Row[{Checkbox[Dynamic[AjustarAnchura]],"Refinar tambien FWHM (si no, queda fija)",Button["Actualizar vista",Resultado=Catch[Validar[Confirmado&&CalibracionDatos==={Indice,Pico,Referencia,Ya},"Actualizar la propuesta despues de confirmar la calibracion."];GraficarSurvey[Datos,Candidatas],"BitacoraLab"];
 UltimasCandidatas=Candidatas;
 Mensaje=If[AssociationQ[Resultado],"Vista actualizada.",ToString[Resultado["MessageTemplate"]]],Method->"Queued"],Button["Refinar centros +/-0.2 eV",Resultado=Catch[Validar[Confirmado&&CalibracionDatos==={Indice,Pico,Referencia,Ya},"Actualizar la propuesta despues de confirmar la calibracion."];GraficarSurvey[Datos,Candidatas,<|"Refinar"->True,"AjustarFWHM"->AjustarAnchura|>],"BitacoraLab"];
 If[AssociationQ[Resultado],With[{IndicesActivas=Select[Range[Length[Candidatas]],TrueQ[Lookup[Candidatas[[#]],"Usar",True]]&]},Do[Candidatas[[IndicesActivas[[j]]]]=Resultado["ComponentesSurvey"][[j]],{j,Length[IndicesActivas]}]];
 UltimasCandidatas=Candidatas];
 Mensaje=If[AssociationQ[Resultado],"Refinamiento preliminar; revisar limites y residuos.",ToString[Resultado["MessageTemplate"]]],Method->"Queued"]}],
  Button["Guardar registro preliminar",If[!Confirmado||CalibracionDatos=!={Indice,Pico,Referencia,Ya},Mensaje="Confirmar calibracion y volver a proponer los picos antes de guardar.",If[!AssociationQ[Resultado]||!KeyExistsQ[Resultado,"Figuras"]||Candidatas=!=UltimasCandidatas,Resultado=Catch[Validar[Confirmado&&CalibracionDatos==={Indice,Pico,Referencia,Ya},"Actualizar la propuesta despues de confirmar la calibracion."];GraficarSurvey[Datos,Candidatas],"BitacoraLab"]];
 If[AssociationQ[Resultado],AssociateTo[Resultado,"CorreccionCarbono"-><|"ReferenciaEV"->Referencia,"C1sMedidoEV"->Pico,"DeltaEV"->If[Ya,0.,Referencia-Pico],"YaCorregido"->Ya|>];
 GuardarResultado[Resultado,Peticion["Salida"]];
 Mensaje="Registro guardado. Recoger resultados desde la bitacora.",Mensaje=ToString[Resultado["MessageTemplate"]]]],Method->"Queued"],
  Dynamic[Mensaje],Dynamic[If[AssociationQ[Resultado]&&KeyExistsQ[Resultado,"Advertencias"],Column[Resultado["Advertencias"]],""]]
 },Spacings->1.2],SaveDefinitions->True,IncludedContexts->{"BitacoraLab`","BitacoraLab`Private`"}];
End[];
 EndPackage[];
