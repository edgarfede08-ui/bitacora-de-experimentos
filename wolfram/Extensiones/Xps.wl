(* ::Package:: *)
BeginPackage["BitacoraLab`"];
PicoCarbono::usage="PicoCarbono[Datos] sugiere el maximo de una region C1s seleccionada; requiere confirmacion.";
CorregirCarbono::usage="CorregirCarbono[Series, PicoMedido, Referencia, YaCorregido] aplica un shift comun medido.";
FondoShirley::usage="FondoShirley[Datos] calcula el fondo integral sobre X ordenada.";
PerfilXPS::usage="PerfilXPS[x, Centro, Ancho, Eta, Tipo] perfil de area unitaria; Ancho=FWHM para PseudoVoigt/Gaussiano.";
AjustarXPS::usage="AjustarXPS[Datos, Componentes, Opciones] ajusta dobletes enlazados con cotas y multiples inicios.";
PanelXPS::usage="PanelXPS[Peticion] abre el flujo de ajuste fino en Mathematica.";
Begin["`Private`"];
(* Paso 1. Correccion de carga, equivalente al notebook XPS_Carbon_correction. *)
PicoCarbono[Datos_List] := (Validar[Length[Datos]>=3&&MatrixQ[Datos,NumericQ],"Seleccionar una region C1s numerica."];
 First[First[MaximalBy[Datos,Last]]]);
CorregirCarbono[Series_List,Pico_?NumericQ,Referencia_:284.6,YaCorregido_:False] := Module[{Desplazamiento=If[TrueQ[YaCorregido],0.,Referencia-Pico]},<|"DeltaEV"->N[Desplazamiento],"C1sMedidoEV"->N[Pico],"ReferenciaEV"->N[Referencia],"YaCorregido"->TrueQ[YaCorregido],"Series"->(Join[#,<|"Datos"->({#[[1]]+Desplazamiento,#[[2]]}&/@#["Datos"])|>]&/@Series)|>];
(* Paso 2. Fondo de extremos y Shirley fijo antes del ajuste. *)
FondoShirley[Datos_List] := Module[{Ordenados=SortBy[Datos,First],X,Y,Extremos,Base,Anterior,Senal,Integral,TotalArea,Iteracion=0,Converge=False},
 X=Ordenados[[All,1]];
 Y=Ordenados[[All,2]];
 Extremos={Median[Take[Y,UpTo[5]]],Median[Take[Y,-Min[5,Length[Y]]]]};
 Base=Subdivide[Extremos[[1]],Extremos[[2]],Length[Y]-1];
 While[Iteracion<250&&!Converge,Anterior=Base;
 Senal=Clip[Y-Base,{0,Infinity}];
 Integral=Join[{0.},Accumulate[Differences[X](Most[Senal]+Rest[Senal])/2]];
 TotalArea=Last[Integral];
 If[TotalArea<=0,Break[]];
 Base=Extremos[[1]]+(Extremos[[2]]-Extremos[[1]])Integral/TotalArea;
 Base=(Base+Anterior)/2;
 Converge=Max[Abs[Base-Anterior]]<10^-6 Max[1,Max[Abs[Y]]];
 Iteracion++];
 <|"Valores"->N[Base],"Iteraciones"->Iteracion,"Converge"->Converge|>];
(* Voigt exacto por funcion compleja de error; evaluacion vectorial para el optimizador. *)
EvaluarVoigt[Z_?NumericQ] := If[Abs[Re[Z]]>25,Re[N[Exp[-SetPrecision[Z,40]^2] Erfc[-I SetPrecision[Z,40]],MachinePrecision]],Re[Exp[-Z^2] Erfc[-I Z]]];
PerfilVoigtLista[X_List,Centro_?NumericQ,Ancho_?NumericQ,Eta_?NumericQ] := Module[{Sigma=Ancho/(2 Sqrt[2 Log[2]]),Z},Z=(X-Centro+I Eta Ancho/2)/(Sigma Sqrt[2]);
 (EvaluarVoigt/@Z)/(Sigma Sqrt[2 Pi])];
PerfilVoigtNumerico[X_?NumericQ,Centro_?NumericQ,Ancho_?NumericQ,Eta_?NumericQ] := First[PerfilVoigtLista[{X},Centro,Ancho,Eta]];
(* Paso 3. Perfiles normalizados. Voigt: FWHM Gaussiana=Ancho y Lorentziana=Eta*Ancho; Eta>0. *)
PerfilXPS[X_,Centro_,Ancho_,Eta_,Tipo_:"PseudoVoigt"] := Switch[Tipo,"Gaussiano",Sqrt[4 Log[2]/Pi]/Ancho Exp[-4 Log[2]((X-Centro)/Ancho)^2],"Voigt",PerfilVoigtNumerico[X,Centro,Ancho,Eta],_,Eta (Ancho/(2 Pi))/((X-Centro)^2+(Ancho/2)^2)+(1-Eta) Sqrt[4 Log[2]/Pi]/Ancho Exp[-4 Log[2]((X-Centro)/Ancho)^2]];
FWHMVoigt[Ancho_?NumericQ,Eta_?NumericQ] := Module[{Mitad,Raiz},Mitad=PerfilVoigtNumerico[0.,0.,Ancho,Eta]/2;
 Raiz=FindRoot[PerfilVoigtNumerico[Valor,0.,Ancho,Eta]==Mitad,{Valor,Ancho/2,.000001,10 Ancho}];
 2 Valor/.Raiz];
(* Paso 4. Ajuste con area total de doblete, ratio debil/fuerte y anchura comun. *)
AjustarXPS[Datos_List,Componentes_List,Opciones_:<||>] := Module[{Puntos,X,Y,BaseInfo,Base,Escala,XY,VariableX,Areas,Centros,Anchos,Etas,Variables,Modelo,Cotas,Parametros,Intentos,Ajustes,Mejor,Reglas,Curvas,Prediccion,Residuo,SSE,AIC,Tabla,Tipo,Fondo,Pesos,AnchoMin,Resultados,ConLimite,Candidato,ErrorNumerico,ValoresNumericos,PesosNumericos,ModeloVoigtVector,LimitesVoigt,VariablesLibres,TransformarVoigt,ErrorLibre,ParametrosLibres},
 Validar[And@@Table[AssociationQ[C]&&StringQ[Lookup[C,"Nombre",Null]]&&And@@(NumberQ[Lookup[C,#,Null]]&/@{"CentroMin","CentroMax","FWHMMin","FWHMMax","Separacion","Ratio"})&&0<Lookup[C,"FWHMMin",0]<Lookup[C,"FWHMMax",0]&&0<=Lookup[C,"Ratio",-1]<=1&&Lookup[C,"Separacion",-1]>=0,{C,Componentes}],"Revisar los valores numericos, anchuras y razones de los componentes."];
 Validar[1<=Length[Componentes]<=8,"Indicar entre uno y ocho componentes quimicos."];
 Puntos=SortBy[N[Datos],First];
 Validar[Length[Puntos]>=20&&DuplicateFreeQ[Puntos[[All,1]]],"XPS requiere 20 puntos unicos o mas."];
 X=Puntos[[All,1]];
 Y=Puntos[[All,2]];
 Tipo=Lookup[Opciones,"Perfil","PseudoVoigt"];
 Fondo=Lookup[Opciones,"Fondo","Shirley"];
 BaseInfo=If[Fondo=="Shirley",FondoShirley[Puntos],<|"Valores"->If[Fondo=="Ninguno",ConstantArray[0.,Length[Y]],Interpolation[{{First[X],Median[Take[Y,UpTo[5]] ]},{Last[X],Median[Take[Y,-Min[5,Length[Y]]]]}},InterpolationOrder->1]/@X],"Converge"->True|>];
 Base=BaseInfo["Valores"];
 Escala=Max[1.,Max[Y-Base]];
 XY=Transpose[{X,(Y-Base)/Escala}];
 AnchoMin=Max[0.05,2 Median[Differences[X]]];
 Validar[And@@Table[Max[First[X],C["CentroMin"]]<Min[Last[X],C["CentroMax"]]&&Max[AnchoMin,Lookup[C,"FWHMMin",AnchoMin]]<Lookup[C,"FWHMMax",3.],{C,Componentes}],"Las cotas del centro o anchura no son compatibles con la region y el paso de energia."];
 Areas=Table[Unique["Area"],{Length[Componentes]}];
 Centros=Table[Unique["Centro"],{Length[Componentes]}];
 Anchos=Table[Unique["Ancho"],{Length[Componentes]}];
 Etas=Table[Unique["Eta"],{Length[Componentes]}];
 Variables=Flatten[Transpose[If[Tipo=="Gaussiano",{Areas,Centros,Anchos},{Areas,Centros,Anchos,Etas}]]];
 VariableX=Unique["Energia"];
 Modelo=Total[Table[With[{Componente=Componentes[[i]],A=Areas[[i]],Cen=Centros[[i]],W=Anchos[[i]],E=Etas[[i]]},A/(1+Lookup[Componente,"Ratio",0.]) (PerfilXPS[VariableX,Cen,W,E,Tipo]+Lookup[Componente,"Ratio",0.] PerfilXPS[VariableX,Cen+Lookup[Componente,"Separacion",0.],W,E,Tipo])],{i,Length[Componentes]}]];
 Cotas=Flatten[Table[With[{Componente=Componentes[[i]],MinW=Max[AnchoMin,Lookup[Componentes[[i]],"FWHMMin",AnchoMin]],MaxW=Lookup[Componentes[[i]],"FWHMMax",3.]},{0<=Areas[[i]]<=10 (Last[X]-First[X]),Max[First[X],Componente["CentroMin"]]<=Centros[[i]]<=Min[Last[X],Componente["CentroMax"]],MinW<=Anchos[[i]]<=MaxW,If[Tipo=="Gaussiano",True,If[Tipo=="Voigt",0.005<=Etas[[i]]<=2.,0.001<=Etas[[i]]<=0.999]]}],{i,Length[Componentes]}]];
 Intentos=Clip[Round[Lookup[Opciones,"Inicios",3]],{1,12}];
 Pesos=If[Lookup[Opciones,"Pesos","Uniformes"]=="Poisson",1/(Clip[Y,{1.,Infinity}]),Automatic];
 PesosNumericos=If[Pesos===Automatic,ConstantArray[1.,Length[X]],Pesos];
 ModeloVoigtVector[ValoresNumericos_List] := Total[MapThread[Function[{Valores,Componente},Valores[[1]]/(1+Lookup[Componente,"Ratio",0.]) (PerfilVoigtLista[X,Valores[[2]],Valores[[3]],Valores[[4]]]+Lookup[Componente,"Ratio",0.] PerfilVoigtLista[X,Valores[[2]]+Lookup[Componente,"Separacion",0.],Valores[[3]],Valores[[4]]])],{Partition[ValoresNumericos,4],Componentes}]];
 ErrorNumerico[ValoresNumericos_List /;
  VectorQ[ValoresNumericos,NumericQ]] := Total[PesosNumericos (XY[[All,2]]-ModeloVoigtVector[ValoresNumericos])^2];
 LimitesVoigt=Flatten[Table[{{0.,10. (Last[X]-First[X])},{Max[First[X],C["CentroMin"]],Min[Last[X],C["CentroMax"]]},{Max[AnchoMin,Lookup[C,"FWHMMin",AnchoMin]],Lookup[C,"FWHMMax",3.]},{.005,2.}},{C,Componentes}],1];
 VariablesLibres=Table[Unique["Libre"],{Length[Variables]}];
 TransformarVoigt[V_List] := MapThread[#1[[1]]+(#1[[2]]-#1[[1]])/(1+Exp[-Clip[#2,{-700.,700.}]])&,{LimitesVoigt,V}];
 ErrorLibre[V_List /;
  VectorQ[V,NumericQ]] := ErrorNumerico[TransformarVoigt[V]];
 Ajustes=Table[Parametros=Flatten[(If[Tipo=="Gaussiano",Most[#],#]&/@Table[{{Areas[[i]],Max[0.01,AreaTrapecios[XY,First[X],Last[X]]]/Length[Componentes]},{Centros[[i]],Clip[Mean[{Componentes[[i]]["CentroMin"],Componentes[[i]]["CentroMax"]}]+If[Intento==1,0,RandomReal[{-0.05,0.05}]],{Max[First[X],Componentes[[i]]["CentroMin"]]+.000001,Min[Last[X],Componentes[[i]]["CentroMax"]]-.000001}]},{Anchos[[i]],Clip[Lookup[Componentes[[i]],"FWHM",1.],{Max[AnchoMin,Lookup[Componentes[[i]],"FWHMMin",AnchoMin]],Lookup[Componentes[[i]],"FWHMMax",3.]}]},{Etas[[i]],If[Tipo=="Gaussiano",0.5,0.3+0.1 Mod[Intento,3]]}}, {i,Length[Componentes]}]),1];
 If[Tipo=="Voigt",ParametrosLibres=MapThread[{#1,Log[#2/(1-#2)]}&,{VariablesLibres,MapThread[Clip[(#1-#2[[1]])/(#2[[2]]-#2[[1]]),{.0001,.9999}]&,{Parametros[[All,2]],LimitesVoigt}]}];
 Candidato=Quiet[TimeConstrained[FindMinimum[ErrorLibre[VariablesLibres],ParametrosLibres,Method->"QuasiNewton",AccuracyGoal->7,PrecisionGoal->7,MaxIterations->350],65,$Failed]];
 If[ListQ[Candidato]&&Length[Candidato]==2,Candidato={First[Candidato],Thread[Variables->TransformarVoigt[VariablesLibres/.Last[Candidato]]]}];
 If[ListQ[Candidato]&&Length[Candidato]==2&&NumberQ[First[Candidato]]&&VectorQ[Last[Candidato][[All,2]],NumericQ],<|"Reglas"->Last[Candidato],"Error"->First[Candidato]|>,$Failed],Candidato=Quiet[TimeConstrained[NonlinearModelFit[XY,{Modelo,And@@Cotas},Parametros,VariableX,Weights->Pesos,MaxIterations->600],45,$Failed]];
 If[Head[Candidato]===FittedModel,<|"Reglas"->Candidato["BestFitParameters"],"Error"->Total[Candidato["FitResiduals"]^2]|>,$Failed]],{Intento,Intentos}];
 Ajustes=Select[Ajustes,AssociationQ];
 Validar[Ajustes=!={},"El ajuste no convergio. Revisar region, carga, cotas y numero de componentes."];
 Mejor=First[MinimalBy[Ajustes,#["Error"]&]];
 Reglas=Mejor["Reglas"];
 Prediccion=Escala ((Modelo/.Reglas)/.VariableX->#&/@X)+Base;
 Residuo=Y-Prediccion;
 SSE=Total[Residuo^2];
 AIC=Length[X] Log[Max[SSE/Length[X],10^-30]]+2 Length[Variables];
 Curvas=Table[Escala ((Areas[[i]]/(1+Lookup[Componentes[[i]],"Ratio",0.]) (PerfilXPS[#,Centros[[i]],Anchos[[i]],Etas[[i]],Tipo]+Lookup[Componentes[[i]],"Ratio",0.] PerfilXPS[#,Centros[[i]]+Lookup[Componentes[[i]],"Separacion",0.],Anchos[[i]],Etas[[i]],Tipo]))/.Reglas)&/@X,{i,Length[Componentes]}];
 Tabla=Prepend[Table[{Componentes[[i]]["Nombre"],N[Centros[[i]]/.Reglas],N[Anchos[[i]]/.Reglas],If[Tipo=="Gaussiano",0.,N[Etas[[i]]/.Reglas]],N[Escala Areas[[i]]/.Reglas],Lookup[Componentes[[i]],"Separacion",0.],Lookup[Componentes[[i]],"Ratio",0.],If[Tipo=="Voigt",FWHMVoigt[N[Anchos[[i]]/.Reglas],N[Etas[[i]]/.Reglas]],N[Anchos[[i]]/.Reglas]]},{i,Length[Componentes]}],{"Componente","Centro eV","FWHM parametro eV","Eta","Area total doblete","Separacion eV","Ratio areas debil/fuerte","FWHM perfil elemental eV"}];
 <|"Tipo"->"XPS","Tabla"->Tabla,"SSE"->N[SSE],"AIC"->N[AIC],"CriterioAIC"->"n Log[SSE/n]+2k; varianza gaussiana comun. No es una likelihood Poisson.","Fondo"->Fondo,"ShirleyConverge"->BaseInfo["Converge"],"Perfil"->Tipo,"Puntos"->Length[X],"IntentosValidos"->Length[Ajustes],"Advertencias"->{"Revisar residuos, limites y correlacion. Las areas son de esta region y modelo, no porcentajes atomicos.","PbBr2, perovskita y especies oxidadas pueden solaparse. Confirmar con Br, Cs, S y O.",If[Tipo=="Voigt","La columna final da FWHM Voigt total calculada; Ancho es FWHM Gaussiana y Eta*Ancho es FWHM Lorentziana.","FWHM corresponde al perfil elemental enlazado."]},"Figuras"-><|"XPS"->GraficaComun[Join[{Puntos,Transpose[{X,Prediccion}],Transpose[{X,Base}]},Transpose[{X,# + Base}]&/@Curvas],Join[{"Datos","Ajuste total","Fondo"},Lookup[Componentes,"Nombre"]],{"Energia de enlace (eV)","Intensidad"},True],"Residuo-XPS"->GraficaComun[{Transpose[{X,Residuo}]},{"Residuo"},{"Energia de enlace (eV)","Dato - ajuste"},True]|>|>];
(* Paso 5. Controles de deconvolucion; ningun parametro exige editar codigo. *)
PanelXPS[Peticion_Association] := DynamicModule[
 {Config=Peticion,Opciones=Lookup[Peticion,"Opciones",<||>],Resultado=<||>,Mensaje="",Region=1,RegionCarbono=1,Pico=0.,Confirmado=False,Ya=False,Referencia=284.6,Perfil="PseudoVoigt",Fondo="Shirley",Pesos="Uniformes",Inicios=3,Componentes={},Series,Catalogo,ClaseRegion="Pb 4f",Minimo=134.,Maximo=148.,Preset=1,Correccion,DatosRegion},
 Catalogo=If[KeyExistsQ[Peticion,"CatalogoXPS"]&&FileExistsQ[Peticion["CatalogoXPS"]],Import[Peticion["CatalogoXPS"],"RawJSON"],<|"Presets"-><|"Pb 4f"->Lookup[Peticion,"Componentes",{}]|>,"Ventanas"-><|"Pb 4f"->{134.,148.}|>|>];
 Componentes=Lookup[Peticion,"Componentes",{}];
 If[Componentes==={},Componentes=Take[Lookup[Catalogo["Presets"],ClaseRegion,{}],UpTo[1]]];
 Referencia=Lookup[Opciones,"ReferenciaCarbono",284.6];
 Pico=If[NumberQ[Lookup[Opciones,"PicoCarbonoMedido",Null]],Opciones["PicoCarbonoMedido"],0.];
 Ya=Lookup[Opciones,"YaCorregido",False];
 Perfil=Lookup[Opciones,"Perfil","PseudoVoigt"];
 Fondo=Lookup[Opciones,"Fondo","Shirley"];
 Series=Flatten[LeerSeries[#,Lookup[Opciones,"Formato","Automatic"]]&/@Peticion["Fuentes"]];
 Region=First[Join[Select[Range[Length[Series]],StringContainsQ[StringReplace[ToLowerCase[Series[[#]]["Archivo"]]," "->""],"pb4f"]&,1],{1}]];
 Region=First[FirstPosition[Lookup[Series,If[KeyExistsQ[Peticion,"ArchivoAjusteAlias"],"Alias","Archivo"]],Lookup[Peticion,"ArchivoAjusteAlias",Lookup[Peticion,"ArchivoAjuste",""]],{Region}]];
 ClaseRegion=First[Join[Select[Keys[Catalogo["Presets"]],StringContainsQ[StringReplace[ToLowerCase[Series[[Region]]["Archivo"]]," "->""],StringReplace[ToLowerCase[#]," "->""]]&,1],{"Pb 4f"}]];
 {Minimo,Maximo}=Catalogo["Ventanas"][ClaseRegion];
 If[!And@@(Minimo<=#["CentroMin"]<#["CentroMax"]<=Maximo&/@Componentes),Componentes=Take[Catalogo["Presets"][ClaseRegion],UpTo[1]]];
 RegionCarbono=First[Join[Select[Range[Length[Series]],StringContainsQ[ToLowerCase[Series[[#]]["Archivo"]],"c1s"|"c 1s"]&,1],{1}]];
 Column[{
  Style["XPS - deconvolucion y ajustes finos",Bold,20,Darker[Green]],
  Style["1. Carbono: seleccionar C1s, revisar el maximo y confirmar",Bold,15],
  Row[{"Fuente C1s: ",PopupMenu[Dynamic[RegionCarbono],Thread[Range[Length[Series]]->((#["Alias"]<>" - "<>#["Archivo"])&/@Series)]],Button["Sugerir maximo C1s",Pico=PicoCarbono[Series[[RegionCarbono]]["Datos"]];
 Confirmado=False;
 Resultado=<||>]}],
  Dynamic[GraficaComun[{Series[[RegionCarbono]]["Datos"]},{"C1s para confirmar"},{"Energia original (eV)","Intensidad"},True]],
  Row[{"C1s medido eV: ",InputField[Dynamic[Pico,(Pico=#;
 Confirmado=False;
 Resultado=<||>)&],Number,FieldSize->7]," Referencia eV: ",InputField[Dynamic[Referencia,(Referencia=#;
 Confirmado=False;
 Resultado=<||>)&],Number,FieldSize->7],Checkbox[Dynamic[Ya,(Ya=#;
 Confirmado=False;
 Resultado=<||>)&]],"Ya corregido",Checkbox[Dynamic[Confirmado]],"Confirmo la calibracion"}],
  Style["2. Region de ajuste y componentes",Bold,15],
  Row[{"Region: ",PopupMenu[Dynamic[ClaseRegion,(ClaseRegion=#;
 {Minimo,Maximo}=Catalogo["Ventanas"][ClaseRegion];
 Componentes=Take[Catalogo["Presets"][ClaseRegion],UpTo[1]];
 Preset=1;
 Resultado=<||>;
 Region=First[Join[Select[Range[Length[Series]],StringContainsQ[StringReplace[ToLowerCase[Series[[#]]["Archivo"]]," "->""],StringReplace[ToLowerCase[ClaseRegion]," "->""]]&,1],{Region}]])&],Keys[Catalogo["Presets"]]],"Archivo: ",PopupMenu[Dynamic[Region,(Region=#;
 Resultado=<||>)&],Thread[Range[Length[Series]]->((#["Alias"]<>" - "<>#["Archivo"])&/@Series)]]}],
  Row[{"BE corregida min/max eV: ",InputField[Dynamic[Minimo,(Minimo=#;
 Resultado=<||>)&],Number,FieldSize->7],InputField[Dynamic[Maximo,(Maximo=#;
 Resultado=<||>)&],Number,FieldSize->7]}],
  "Los componentes son hipotesis. Elegir fases segun evidencia; XPS solo no prueba core-shell. Revisar resolucion de adquisicion y cubrir ambos miembros del doblete.",
  Dynamic[Row[{PopupMenu[Dynamic[Preset],Thread[Range[Length[Catalogo["Presets"][ClaseRegion]]]->Lookup[Catalogo["Presets"][ClaseRegion],"Nombre"]]],Button["Anadir componente",If[Length[Componentes]<8,AppendTo[Componentes,Catalogo["Presets"][ClaseRegion][[Preset]]];
 Resultado=<||>]]}]],
  Dynamic[Grid[Prepend[Table[With[{Indice=i},Join[Table[With[{Clave=k},InputField[Dynamic[Lookup[Componentes[[Indice]],Clave,If[Clave=="Nombre","Componente",1.]],(Componentes[[Indice]]=Append[Componentes[[Indice]],Clave->#];
 Resultado=<||>)&],If[Clave=="Nombre",String,Number],FieldSize->If[Clave=="Nombre",14,5]]],{k,{"Nombre","CentroMin","CentroMax","FWHM","FWHMMin","FWHMMax","Separacion","Ratio"}}],{Button["Quitar",Componentes=Delete[Componentes,Indice];
 Resultado=<||>]}]],{i,Length[Componentes]}],{"Componente","Centro min","Centro max","Ancho inicial","Ancho min","Ancho max","ΔE","A debil/fuerte",""}],Frame->All,Alignment->Left,BaseStyle->{FontSize->11},Spacings->{.6,.6}]],
  "En Voigt: Ancho es la FWHM gaussiana. La tabla final incluye la FWHM total del perfil; las dos lineas de un doblete comparten anchura y forma.",
  Row[{"Perfil: ",PopupMenu[Dynamic[Perfil,(Perfil=#;
 Resultado=<||>)&],{"PseudoVoigt","Voigt","Gaussiano"}]," Fondo: ",PopupMenu[Dynamic[Fondo,(Fondo=#;
 Resultado=<||>)&],{"Shirley","Lineal","Ninguno"}]," Pesos: ",PopupMenu[Dynamic[Pesos],{"Uniformes","Poisson"}]," Inicios: ",InputField[Dynamic[Inicios],Number,FieldSize->4]}],
  Button["Ajustar region y guardar",Resultado=Catch[
   Validar[Confirmado&&NumberQ[Referencia]&&Referencia>0&&(Ya||NumberQ[Pico]&&Pico>0),"Seleccionar C1s y confirmar una calibracion valida."];
   Validar[NumberQ[Minimo]&&NumberQ[Maximo]&&Minimo<Maximo,"Indicar los limites de la region corregida."];
   Correccion=CorregirCarbono[Series,If[Ya,Referencia,Pico],Referencia,Ya];
 DatosRegion=Select[Correccion["Series"][[Region]]["Datos"],Minimo<=#[[1]]<=Maximo&];
   Join[AjustarXPS[DatosRegion,Componentes,<|"Perfil"->Perfil,"Fondo"->Fondo,"Pesos"->Pesos,"Inicios"->Inicios|>],<|"CorreccionCarbono"->KeyDrop[Correccion,"Series"],"EspectrosCorregidos"->Correccion["Series"],"ComponentesIniciales"->Componentes,"Region"->ClaseRegion,"FuenteRegion"->Series[[Region]]["Archivo"],"IntervaloEV"->{Minimo,Maximo}|>],"BitacoraLab"];
   If[AssociationQ[Resultado],GuardarResultado[Resultado,Config["Salida"]];
 Mensaje="Ajuste, residuos, tabla y notebook guardados. Revisar y recoger resultados en la bitacora.",Mensaje=ToString[Resultado["MessageTemplate"]]],Method->"Queued"],
  Dynamic[Style[Mensaje,Darker[Green],Bold]],
  Dynamic[If[AssociationQ[Resultado]&&KeyExistsQ[Resultado,"Tabla"],Grid[Resultado["Tabla"],Frame->All],""]],
  Dynamic[If[AssociationQ[Resultado]&&KeyExistsQ[Resultado,"Figuras"],Column[Values[Resultado["Figuras"]]],""]]
 },Spacings->1.2],SaveDefinitions->True,IncludedContexts->{"BitacoraLab`","BitacoraLab`Private`"}];

End[];
 EndPackage[];
