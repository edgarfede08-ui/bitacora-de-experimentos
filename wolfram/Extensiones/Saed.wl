(* ::Package:: *)
BeginPackage["BitacoraLab`"];
CentroSAED::usage="CentroSAED[Imagen] sugiere el punto mas brillante en la zona central.";
PatronSAED::usage="PatronSAED[Imagen, Centro] sugiere anillos o puntos; revisar manualmente.";
MedirDifraccion::usage="MedirDifraccion[Punto, Centro, {EscalaX, EscalaY}] usa g=1/d en nm^-1.";
MedirLineaSAED::usage="MedirLineaSAED[{P1,P2}, {EscalaX,EscalaY}] mide el segmento entre dos puntos en coordenadas reciprocas fisicas.";
CoincidenciasPCPDF::usage="CoincidenciasPCPDF[dAngstrom, Base, Tolerancia] ordena coincidencias sin asignarlas.";
DetectarPuntosSAED::usage="DetectarPuntosSAED[Imagen, Centro] devuelve candidatos de maximos; el usuario acepta la indexacion.";
AjustarCirculoSAED::usage="AjustarCirculoSAED[Puntos, Centro000, Escalas, FijarCentro] ajusta en coordenadas fisicas y conserva el 000.";
PanelSAED::usage="PanelSAED[Peticion] permite centro, escala, seleccion, edicion y exportacion de planos.";
Begin["`Private`"];
(* Paso 1. Origen sugerido en coordenadas Wolfram, editable con el raton. *)
CentroSAED[Imagen_?ImageQ] := Module[{Datos=ImageData[ColorConvert[Imagen,"Grayscale"]],Alto,Ancho,Subimagen,Posicion,Izq,Arriba}, {Alto,Ancho}=Dimensions[Datos];
 Izq=Floor[Ancho*.2];
 Arriba=Floor[Alto*.2];
 Subimagen=Datos[[Arriba+1;;Ceiling[Alto*.8],Izq+1;;Ceiling[Ancho*.8]]];
 Posicion=First[Position[Subimagen,Max[Subimagen]]];
 {N[Izq+Posicion[[2]]-.5],N[Alto-Arriba-Posicion[[1]]+.5]}];
(* Paso 2. Calibracion fisica como Dimensions and Units de Gwyddion. No asumir unidades de TIFF. *)
MedirDifraccion[Punto_List,Centro_List,Escalas_List] := Module[{Radio,Reciproco},Validar[Length[Escalas]==2&&VectorQ[Escalas,NumberQ]&&Min[Escalas]>0,"Calibrar los ejes en nm^-1 por pixel."];
 Radio=Norm[N[Punto-Centro]];
 Validar[Radio>0,"Seleccionar un punto distinto de 000."];
 Reciproco=Norm[(Punto-Centro) Escalas];
 <|"Punto"->N[Punto],"Centro"->N[Centro],"RadioPx"->N[Radio],"gNmInverso"->N[Reciproco],"dAngstrom"->N[10/Reciproco],"Convencion"->"g=1/d; d[A]=10/g[nm^-1]"|>];
MedirLineaSAED[Puntos_List,Escalas_List] := Module[{XY,LongitudPx,G},Validar[Length[Puntos]==2&&MatrixQ[Puntos,NumberQ]&&Length[First[Puntos]]==2,"Una linea requiere exactamente dos puntos." ];
 Validar[Length[Escalas]==2&&VectorQ[Escalas,NumberQ]&&Min[Escalas]>0,"Confirmar escalas X/Y positivas en nm^-1 por pixel."];
 XY=N[Puntos];Validar[Norm[XY[[2]]-XY[[1]]]>0,"Los extremos de la linea deben ser distintos."];
 LongitudPx=Norm[XY[[2]]-XY[[1]]];G=Norm[(XY[[2]]-XY[[1]]) Escalas];
 <|"Tipo"->"Linea","Puntos"->XY,"LongitudPx"->N[LongitudPx],"gNmInverso"->N[G],"dAngstrom"->N[10/G],"Metodo"->"Segmento definido por dos puntos","Convencion"->"La longitud fisica del segmento se interpreta como g en nm^-1."|>];
(* Paso 3. Porcentaje de diferencia respecto de cada d de referencia. *)
CoincidenciasPCPDF[Distancia_?NumericQ,Base_List,Tolerancia_:5.] := Module[{Filas},Validar[Distancia>0&&Tolerancia>0,"Distancia y tolerancia positivas."];
 Filas=Select[Base,AssociationQ[#]&&NumberQ[Lookup[#,"dAngstrom",Null]]&&#["dAngstrom"]>0&&TrueQ[Lookup[#,"Valido",True]]&];
 Filas=Map[Join[#,<|"ErrorPorcentaje"->N[100 Abs[Distancia-#["dAngstrom"]]/#["dAngstrom"]]|>]&,Filas];
 Take[SortBy[Select[Filas,#["ErrorPorcentaje"]<=Tolerancia&],#ErrorPorcentaje&],UpTo[30]]];
PatronSAED[Imagen_?ImageQ,Centro_List] := Module[{Datos=ImageData[ColorConvert[Imagen,"Grayscale"]],Dim=ImageDimensions[Imagen],Radios,Variaciones,Valores,Coordenadas,Promedios,Score},Radios=Range[Max[5,Round[Min[Dim]/20]],Round[Min[Dim]/2.5],Max[1,Round[Min[Dim]/80]]];
 Variaciones=Table[Coordenadas=Round[(Centro+Radio {Cos[#],Sin[#]})]&/@Subdivide[0,2 Pi,96];
 Coordenadas=Select[Coordenadas,1<=#[[1]]<=Dim[[1]]&&1<=#[[2]]<=Dim[[2]]&];
 Valores=(Datos[[Dim[[2]]-#[[2]]+1,#[[1]]]]&/@Coordenadas);
 If[Length[Valores]>3,{Mean[Valores],StandardDeviation[Valores]/Max[Mean[Valores],.00001]},{0.,0.}],{Radio,Radios}];
 Score=Median[Last/@Take[Reverse[SortBy[Variaciones,First]],UpTo[Max[3,Round[Length[Variaciones]/4]]]]];
 <|"Sugerencia"->If[Score<0.7,"Anillos","Puntos / mixto"],"VariacionAzimutal"->N[Score],"Criterio"->"Heuristica de variacion azimutal; confirmar visualmente.","Centro"->Centro|>];
AjustarRadio[Imagen_?ImageQ,Centro_List,Radio_?NumericQ] := Module[{Datos=ImageData[ColorConvert[Imagen,"Grayscale"]],Dim=ImageDimensions[Imagen],Radios,Promedios,Puntos},Radios=Range[Max[1.,Radio-5.],Radio+5.,.5];
 Promedios=Table[Puntos=Round[Centro+R {Cos[#],Sin[#]}]&/@Subdivide[0,2 Pi,180];
 Puntos=Select[Puntos,1<=#[[1]]<=Dim[[1]]&&1<=#[[2]]<=Dim[[2]]&];
 {R,If[Length[Puntos]>0,Mean[Datos[[Dim[[2]]-#[[2]]+1,#[[1]]]]&/@Puntos],-Infinity]},{R,Radios}];
 First[First[MaximalBy[Promedios,Last]]]];
DetectarPuntosSAED[Imagen_?ImageQ,Centro_List] := Module[{Gris=ImageAdjust[ColorConvert[Imagen,"Grayscale"]],Maximos,Mascara,Medidas,Puntos},Maximos=MaxDetect[GaussianFilter[Gris,1.2],.025];
 Mascara=ImageMultiply[Maximos,Binarize[Gris,Max[.10,FindThreshold[Gris]]]];
 Medidas=ComponentMeasurements[Mascara,"Centroid"];
 Puntos=Last/@Medidas;
 Take[Select[Puntos,Norm[#-Centro]>10&],UpTo[300]]];
(* Paso 4. Circulo por N puntos en espacio reciproco fisico. Centro libre no cambia 000. *)
AjustarCirculoSAED[Puntos_List,Centro_List,Escalas_List,Fijar_:True] := Module[{XY,Z,Ancla,A,B,Sol,C={0.,0.},Radios,R,Residuos,Angulos,Cobertura,Condicion=1.,Avisos={},CentroAjustado,P,Distancias},
 Validar[Length[Puntos]>=If[TrueQ[Fijar],1,3]&&MatrixQ[Puntos,NumberQ]&&Length[First[Puntos]]==2,"Seleccionar un punto con centro fijo, o tres puntos con centro libre."];
 Validar[Length[Centro]==2&&VectorQ[Centro,NumberQ]&&Length[Escalas]==2&&VectorQ[Escalas,NumberQ]&&Min[Escalas]>0,"Confirmar origen y calibracion."];
 XY=DeleteDuplicates[N[Puntos]];Validar[Length[XY]>=If[TrueQ[Fijar],1,3],"Seleccionar puntos distintos."];
 Z=(#-Centro) Escalas&/@XY;
 If[!TrueQ[Fijar],Ancla=Mean[Z];Z=#-Ancla&/@Z;A=({2 #[[1]],2 #[[2]],1.}&/@Z);B=(#.#&/@Z);
 Validar[MatrixRank[A]==3,"Puntos colineales: no definen un circulo de centro libre."];
 With[{Valores=SingularValueList[A]},Condicion=First[Valores]/Last[Valores]];
 Validar[Condicion<10^8,"Ajuste mal condicionado: distribuye los puntos en un arco mas amplio."];
 Sol=LeastSquares[A,B];C=Take[Sol,2]+Ancla;Z=(#-Centro) Escalas&/@XY];
 Radios=Norm[#-C]&/@Z;R=Mean[Radios];Validar[R>0,"El radio debe ser positivo."];
 Residuos=Radios-R;CentroAjustado=Centro+C/Escalas;
 Distancias=Norm[#-CentroAjustado]&/@XY;P=XY[[First[Ordering[Distancias,-1]]]];
 Angulos=Sort[Mod[ArcTan@@(#-C),2 Pi]&/@Z];Cobertura=If[Length[Angulos]>1,2 Pi-Max[Differences[Append[Angulos,First[Angulos]+2 Pi]]],0.];
 If[!TrueQ[Fijar]&&(Cobertura<Pi/4||Condicion>10^5),AppendTo[Avisos,"Arco corto o ajuste sensible; ampliar la distribucion de puntos antes de asignar."]];
 <|"Punto"->P,"Centro"->N[CentroAjustado],"OrigenReferencia000"->N[Centro],"CentroFijo"->TrueQ[Fijar],"PuntosAjuste"->XY,"NumeroPuntos"->Length[XY],"RadioPx"->N[Norm[(P-CentroAjustado)] R/Norm[(P-CentroAjustado) Escalas]],"RadiosEjesPx"->N[R/Escalas],"gNmInverso"->N[R],"dAngstrom"->N[10/R],"ResiduoRMSNmInverso"->N[Sqrt[Mean[Residuos^2]]],"CoberturaAngularGrados"->N[Cobertura 180/Pi],"CondicionAjuste"->N[Condicion],"Advertencias"->Avisos,"Metodo"->If[TrueQ[Fijar],"Radio medio con centro fijo","Circulo algebraico de centro libre"],"Convencion"->"g=1/d; ajuste en coordenadas fisicas"|>];

GraficosGeometriasSAED[Geometrias_List,Escalas_List] := Flatten[
 MapIndexed[
  Function[{G,I},With[{Nro=First[I]},
   Switch[G["Tipo"],
    "Linea",{Cyan,AbsoluteThickness[2],Line[G["Puntos"]],PointSize[.012],Point[G["Puntos"]],Text[Style["L"<>ToString[Nro]<>"  g="<>ToString[NumberForm[G["gNmInverso"],{6,3}]],Black,Bold,11,Background->White],Mean[G["Puntos"]]]},
    "Circulo",{Cyan,AbsoluteThickness[2],Circle[G["Centro"],G["RadiosEjesPx"]],PointSize[.012],Point[G["Puntos"]],Text[Style["C"<>ToString[Nro]<>"  RMS="<>ToString[NumberForm[G["ResiduoRMSNmInverso"],{5,3}]],Black,Bold,11,Background->White],G["Centro"]+G["RadiosEjesPx"]]},
    _,{}
   ]
  ]],Geometrias],1];
DibujarPlanos[Imagen_?ImageQ,Centro_List,Planos_List,Escalas_List,Geometrias_List:{}] := Module[{MarcasPlanos},
 MarcasPlanos=Flatten[
  Table[
   With[{G=Plano["gNmInverso"],P=Plano["Punto"],CentroPlano=Lookup[Plano,"Centro",Centro],Coinc=Lookup[Plano,"Coincidencia",<||>]},
    {Yellow,AbsoluteThickness[1.5],If[Lookup[Plano,"Patron","Anillos"]=="Anillos",Circle[CentroPlano,{G/Escalas[[1]],G/Escalas[[2]]}],{PointSize[.008],Point[P],Line[{CentroPlano,P}]}],Text[Style[ToString[Index]<>" "<>ToString[Lookup[Coinc,"hkl",""]],Black,Bold,12,Background->White],P+{12,12}]}
   ],{Index,Length[Planos]},{Plano,{Planos}}],1];
 Show[Imagen,Graphics[Join[{{Red,PointSize[.008],Point[Centro],Text[Style["000",Black,Bold,Background->White],Centro+{12,12}]}},MarcasPlanos,GraficosGeometriasSAED[Geometrias,Escalas]]],ImageSize->1000]
];
ExportarPlanos[Imagen_,Centro_,Planos_,Escalas_,Salida_,Gamma_:1.,Geometrias_List:{}] := Module[{Tabla,Resultado},Tabla=Prepend[MapIndexed[Function[{P,I},{First[I],P["RadioPx"],P["gNmInverso"],P["dAngstrom"],Lookup[P["Coincidencia"],"Formula",""],Lookup[P["Coincidencia"],"Tarjeta",""],Lookup[P["Coincidencia"],"hkl",""],Lookup[P["Coincidencia"],"dAngstrom",Null],Lookup[P["Coincidencia"],"ErrorPorcentaje",Null],P["Centro"][[1]],P["Centro"][[2]],Lookup[P,"NumeroPuntos",1],Lookup[P,"ResiduoRMSNmInverso",Null],Lookup[P,"CentroFijo",True]}],Planos],{"Indice","Radio px","g nm^-1","d A","Formula","Tarjeta","hkl","d ref A","Error %","Centro X px","Centro Y px","N puntos","Residuo RMS nm^-1","Centro fijo"}];
 Resultado=<|"Tipo"->"SAED","GammaVisualizacion"->Gamma,"Centro"->Centro,"EscalaNmInversoPorPixel"->Escalas,"Planos"->Planos,"Geometrias"->Geometrias,"Tabla"->Tabla,"Advertencias"->{"Cada coincidencia fue seleccionada por el usuario. d solo no determina una fase ni un eje de zona."},"Figuras"-><|"SAED-indexado"->DibujarPlanos[ImageAdjust[Imagen],Centro,Planos,Escalas,Geometrias]|>|>;
 GuardarResultado[Resultado,Salida]];
(* Paso 5. Panel interactivo: planos indexados y geometria auxiliar de linea/circulo. *)
PanelSAED[Peticion_Association] := DynamicModule[
 {Imagen=Import[First[Peticion["Fuentes"]]],Base=Import[Peticion["BasePCPDF"],"RawJSON"]["Reflexiones"],Centro,EscalaX=First[Lookup[Lookup[Peticion,"Opciones",<||>],"EscalaNmInversoPorPixel",{0.,0.}]],EscalaY=Last[Lookup[Lookup[Peticion,"Opciones",<||>],"EscalaNmInversoPorPixel",{0.,0.}]],Tipo="Anillos",Modo="Origen",Metodo="Clic",CentroFijo=True,PuntosAjuste={},Punto={0.,0.},Medida=<||>,Matches={},Elegida=1,Planos={},Editar=0,Tolerancia=5.,TamanoVista=700,GammaVista=1.,ImagenVista,Mensaje="",Barra={},ValorBarra=1.,Ajustar=False,OrigenConfirmado=False,CalibracionConfirmada=False,Candidatos={},HerramientaGeometria="Linea",PuntosGeometria={},Geometrias={},GeometriaActiva=<||>,MensajeGeometria="",CarpetaImagen="",GuardarCopiaImagen=False,ActualizarGeometria,ReiniciarGeometria,GuardarResultadosSAED,Actualizar,Reiniciar},
 ImagenVista=ImageAdjust[Imagen]; Centro=CentroSAED[Imagen];
 CarpetaImagen=Lookup[Peticion,"Salida",NotebookDirectory[]];
 Tipo=If[PatronSAED[Imagen,Centro]["Sugerencia"]=="Anillos","Anillos","Puntos"];
 Reiniciar[] := (Medida=<||>;Matches={};PuntosAjuste={};Editar=0;);
 ReiniciarGeometria[] := (PuntosGeometria={};GeometriaActiva=<||>;);
 ActualizarGeometria[] := Module[{R},
  GeometriaActiva=<||>;
  If[HerramientaGeometria=="Linea",
   If[Length[PuntosGeometria]<2,
    MensajeGeometria="Selecciona dos puntos para definir la linea.",
    R=Catch[MedirLineaSAED[Take[PuntosGeometria,2],{EscalaX,EscalaY}],"BitacoraLab"];
    If[FailureQ[R],MensajeGeometria=ToString[R["MessageTemplate"]],
     GeometriaActiva=R;
     MensajeGeometria="Linea: "<>ToString[NumberForm[R["LongitudPx"],{7,2}]]<>" px · g="<>ToString[NumberForm[R["gNmInverso"],{7,4}]]<>" nm^-1 · d="<>ToString[NumberForm[R["dAngstrom"],{7,3}]]<>" A."]],
   If[Length[PuntosGeometria]<3,
    MensajeGeometria="Selecciona al menos tres puntos distintos sobre el circulo.",
    R=Catch[AjustarCirculoSAED[PuntosGeometria,Centro,{EscalaX,EscalaY},False],"BitacoraLab"];
    If[FailureQ[R],MensajeGeometria=ToString[R["MessageTemplate"]],
     GeometriaActiva=Join[R,<|"Tipo"->"Circulo","RadiosEjesPx"->R["gNmInverso"]/{EscalaX,EscalaY}|>];
     MensajeGeometria="Circulo ajustado con "<>ToString[R["NumeroPuntos"]]<>" puntos · g="<>ToString[NumberForm[R["gNmInverso"],{7,4}]]<>" nm^-1 · residuo RMS="<>ToString[NumberForm[R["ResiduoRMSNmInverso"],{7,5}]]<>" nm^-1. "<>StringRiffle[R["Advertencias"]," "]]]]];
 GuardarResultadosSAED[] := Module[{RutaImagen},
  If[Planos==={}&&Geometrias==={},Mensaje="Añade al menos un plano o una geometria antes de guardar.",
   If[!OrigenConfirmado||!CalibracionConfirmada,Mensaje="Confirmar origen y escala antes de guardar.",
    ExportarPlanos[ImagenVista,Centro,Planos,{EscalaX,EscalaY},Lookup[Peticion,"Salida",NotebookDirectory[]],GammaVista,Geometrias];
    If[TrueQ[GuardarCopiaImagen],
     If[DirectoryQ[CarpetaImagen],
      RutaImagen=FileNameJoin[{CarpetaImagen,"SAED-anotado-"<>DateString[{"Year","Month","Day","-","Hour","Minute","Second"}]<>".png"}];
      If[Quiet[Check[Export[RutaImagen,DibujarPlanos[ImagenVista,Centro,Planos,{EscalaX,EscalaY},Geometrias],"PNG"],$Failed]]===$Failed,Mensaje="Resultados guardados, pero no se pudo escribir la copia PNG en la carpeta elegida.",Mensaje="Resultados guardados; copia PNG: "<>RutaImagen],
      Mensaje="Resultados guardados; la carpeta elegida ya no está disponible."],
     Mensaje="Tabla e imagen indexada guardadas."]]]];
 Actualizar[] := Module[{R},
  Matches={};
  If[!OrigenConfirmado||!CalibracionConfirmada,Medida=<||>;Mensaje="Confirmar 000 y escala; la seleccion se conserva como guia visual.";Return[]];
  If[Tipo=="Anillos"&&Metodo=="NPuntos"&&Length[PuntosAjuste]<If[CentroFijo,1,3],Medida=<||>;Mensaje=If[CentroFijo,"Seleccionar al menos un punto.","Seleccionar al menos tres puntos para centro libre."];Return[]];
  R=Catch[If[Tipo=="Anillos",AjustarCirculoSAED[If[Metodo=="NPuntos",PuntosAjuste,{Punto}],Centro,{EscalaX,EscalaY},If[Metodo=="NPuntos",CentroFijo,True]],MedirDifraccion[Punto,Centro,{EscalaX,EscalaY}]],"BitacoraLab"];
  If[FailureQ[R],Medida=<||>;Mensaje=ToString[R["MessageTemplate"]];Return[]];
  Medida=R;Matches=CoincidenciasPCPDF[R["dAngstrom"],Base,Tolerancia];Elegida=1;
  Mensaje="Radio "<>ToString[NumberForm[R["RadioPx"],{8,2}]]<>" px; g "<>ToString[NumberForm[R["gNmInverso"],{8,4}]]<>" nm^-1; d "<>ToString[NumberForm[R["dAngstrom"],{8,4}]]<>" A. "<>StringRiffle[Lookup[R,"Advertencias",{}]," "]];
 Column[{
  Style["SAED - seleccion interactiva de anillos y planos",Bold,18],
  "Confirma 000 y la escala. El análisis de planos sigue disponible; los trazos de línea y círculo se guardan aparte como mediciones geométricas.",
  Row[{Button["Definir 000",Modo="Origen"],Button["Marcar barra",Modo="Barra";Barra={}]," Longitud nm^-1: ",InputField[Dynamic[ValorBarra],Number,FieldSize->6]}],
  Row[{"Escala X: ",InputField[Dynamic[EscalaX,(EscalaX=#;CalibracionConfirmada=False;Geometrias={};ReiniciarGeometria[];Reiniciar[];MensajeGeometria="Se limpiaron las geometrías porque cambió la calibración.")&],Number,FieldSize->8]," Y: ",InputField[Dynamic[EscalaY,(EscalaY=#;CalibracionConfirmada=False;Geometrias={};ReiniciarGeometria[];Reiniciar[];MensajeGeometria="Se limpiaron las geometrías porque cambió la calibración.")&],Number,FieldSize->8],Button["Confirmar escala",If[And@@(NumberQ/@{EscalaX,EscalaY})&&Min[EscalaX,EscalaY]>0,CalibracionConfirmada=True;Planos={};Geometrias={};ReiniciarGeometria[];Reiniciar[];Modo="Plano";Mensaje="Escala confirmada. Haz clic en un anillo o selecciona N puntos.",Mensaje="Indicar escalas positivas."]]}],
  Row[{"Patron: ",PopupMenu[Dynamic[Tipo,(Tipo=#;Reiniciar[])&],{"Anillos","Puntos"}],Button["Seleccionar anillo / punto",Modo="Plano";Metodo="Clic";Reiniciar[]],Button["Seleccionar N puntos",Modo="Plano";Tipo="Anillos";Metodo="NPuntos";Reiniciar[]]}],
  Row[{"Herramienta de trazo: ",PopupMenu[Dynamic[HerramientaGeometria,(HerramientaGeometria=#;ReiniciarGeometria[])&],{"Linea"->"Línea · 2 puntos","Circulo"->"Círculo ajustado · 3 o más puntos"}],Button["Trazar geometría",If[OrigenConfirmado&&CalibracionConfirmada,Modo="Geometria";ReiniciarGeometria[];MensajeGeometria=If[HerramientaGeometria=="Linea","Haz clic en los dos extremos de la línea.","Marca tres o más puntos sobre el anillo; el ajuste se actualiza al agregarlos."],Mensaje="Confirma 000 y escala antes de trazar."]],Button["Aceptar trazo",If[KeyExistsQ[GeometriaActiva,"Tipo"],AppendTo[Geometrias,GeometriaActiva];ReiniciarGeometria[];Modo="Plano";MensajeGeometria="Geometría guardada para la imagen.";Mensaje="Trazado aceptado.",MensajeGeometria="Completa los puntos y revisa el ajuste antes de aceptar."]],Button["Cancelar trazo",ReiniciarGeometria[];Modo="Plano";MensajeGeometria=""]}],
  Row[{Checkbox[Dynamic[CentroFijo,(CentroFijo=#;Actualizar[])&]]," Fijar centro en 000 (desmarcar: centro libre)",Button["Deshacer punto",If[Modo=="Geometria",If[PuntosGeometria=!={},PuntosGeometria=Most[PuntosGeometria];ActualizarGeometria[]],If[PuntosAjuste=!={},PuntosAjuste=Most[PuntosAjuste];Actualizar[]]]],Button["Limpiar seleccion",If[Modo=="Geometria",ReiniciarGeometria[],Reiniciar[]]]}],
  Row[{"Tamano: ",Slider[Dynamic[TamanoVista],{400,1200,50}]," Contraste gamma: ",Slider[Dynamic[GammaVista,(GammaVista=#;ImagenVista=ImageApply[#^GammaVista&,ImageAdjust[Imagen]])&],{.2,2.,.05}]}],
  EventHandler[Dynamic[Show[
   DibujarPlanos[ImagenVista,Centro,Join[Planos,If[KeyExistsQ[Medida,"RadioPx"],{Join[Medida,<|"Patron"->Tipo,"Coincidencia"-><|"hkl"->"candidato"|>|>]},{}]],If[And@@(NumberQ/@{EscalaX,EscalaY})&&Min[EscalaX,EscalaY]>0,{EscalaX,EscalaY},{1.,1.}],Join[Geometrias,If[KeyExistsQ[GeometriaActiva,"Tipo"],{GeometriaActiva},{}]]],
   Graphics[{Cyan,PointSize[.008],Point[Join[Candidatos,PuntosAjuste,PuntosGeometria]],If[!KeyExistsQ[Medida,"RadioPx"]&&Modo=="Plano"&&Metodo=="Clic"&&Tipo=="Anillos"&&Norm[Punto-Centro]>0,{Yellow,AbsoluteThickness[1.4],Circle[Centro,Norm[Punto-Centro]]},{}]}],ImageSize->TamanoVista,PlotRange->{{0,ImageDimensions[Imagen][[1]]},{0,ImageDimensions[Imagen][[2]]}},PlotRangePadding->None,ImagePadding->0]],
   {"MouseDown":>Module[{Pos=Quiet@Check[MousePosition["Graphics"],$Failed],Dim=ImageDimensions[Imagen]},If[!VectorQ[Pos,NumericQ]||Length[Pos]!=2,Mensaje="No se obtuvo un punto dentro de la imagen; vuelve a hacer clic sobre la micrografia.",If[!And@@MapThread[0<=#1<=#2&,{Pos,Dim}],Mensaje="El punto quedó fuera de la imagen; vuelve a seleccionar dentro de la micrografia.",
     Switch[Modo,"Origen",Centro=N[Pos];OrigenConfirmado=True;Planos={};Reiniciar[];Modo="Plano";Mensaje="000 confirmado. Selecciona un anillo; cambiar 000 reinicia los planos anteriores.",
      "Barra",AppendTo[Barra,N[Pos]];If[Length[Barra]==2&&Norm[Subtract@@Barra]>0&&NumberQ[ValorBarra]&&ValorBarra>0,EscalaX=EscalaY=ValorBarra/Norm[Subtract@@Barra];CalibracionConfirmada=False;Planos={};Geometrias={};ReiniciarGeometria[];Reiniciar[];Modo="Plano";Mensaje="Escala calculada; pulsar Confirmar escala."],
      "Geometria",If[HerramientaGeometria=="Linea"&&Length[PuntosGeometria]>=2,MensajeGeometria="La linea ya tiene dos puntos; acepta o cancela este trazo.",AppendTo[PuntosGeometria,N[Pos]];ActualizarGeometria[]],
      _,Punto=N[Pos];If[Metodo=="NPuntos",AppendTo[PuntosAjuste,Punto]];Actualizar[]]]]]}],
  Dynamic[If[Modo=="Geometria",Column[{Style[MensajeGeometria,Darker[Blue]],If[KeyExistsQ[GeometriaActiva,"Tipo"],If[HerramientaGeometria=="Circulo",Row[{"Centro ajustado (px): ",NumberForm[GeometriaActiva["Centro"],{7,2}]," · N=",GeometriaActiva["NumeroPuntos"]," · RMS ",NumberForm[GeometriaActiva["ResiduoRMSNmInverso"],{6,4}]," nm^-1"}],Row[{"Extremos (px): ",NumberForm[GeometriaActiva["Puntos"],{7,2}]}]],""]}],""]],
  Dynamic[If[Metodo=="NPuntos",Column[MapIndexed[Function[{P,I},With[{J=First[I]},Row[{"Punto "<>ToString[J]<>"  "<>ToString[NumberForm[P,{7,2}]],Button["Quitar",PuntosAjuste=Delete[PuntosAjuste,J];Actualizar[]]}]]],PuntosAjuste]],""]],
  Row[{Checkbox[Dynamic[Ajustar]]," Refinar clic en maximo radial local (isotropo)"," Tolerancia %: ",InputField[Dynamic[Tolerancia],Number,FieldSize->4]}],
  Row[{Button["Detectar puntos",Candidatos=DetectarPuntosSAED[Imagen,Centro];Mensaje=ToString[Length[Candidatos]]<>" puntos candidatos; seleccionar y confirmar."],
   Button["Calcular",If[Tipo=="Anillos"&&Metodo=="Clic"&&Ajustar&&OrigenConfirmado&&CalibracionConfirmada&&Abs[EscalaX-EscalaY]<10^-8&&Norm[Punto-Centro]>0,With[{R=AjustarRadio[Imagen,Centro,Norm[Punto-Centro]]},Punto=Centro+Normalize[Punto-Centro] R]];Actualizar[]],
   Button["Adoptar centro ajustado como 000",If[KeyExistsQ[Medida,"Centro"]&&Lookup[Medida,"CentroFijo",True]===False,Centro=Medida["Centro"];OrigenConfirmado=True;Planos={};Reiniciar[];Mensaje="Centro libre adoptado explicitamente como 000; volver a seleccionar los planos."]]}],
  Dynamic[Mensaje],
  Dynamic[If[KeyExistsQ[Medida,"Centro"],Row[{"Centro ajustado px: ",NumberForm[Medida["Centro"],{8,3}],"  N puntos: ",Lookup[Medida,"NumeroPuntos",1],"  Residuo RMS nm^-1: ",NumberForm[Lookup[Medida,"ResiduoRMSNmInverso",0.],{8,5}]}],""]],
  Dynamic[If[Matches==={},"Sin coincidencias aceptables; revisar escala, seleccion y tolerancia.",PopupMenu[Dynamic[Elegida],Thread[Range[Length[Matches]]->(StringRiffle[{#["Formula"],ToString[#["hkl"]],#["Tarjeta"],ToString[NumberForm[#["ErrorPorcentaje"],{5,2}]]<>" %"},"  "]&/@Matches)]]]],
  Button["Aceptar plano",If[Matches=!={}&&KeyExistsQ[Medida,"RadioPx"]&&CalibracionConfirmada&&OrigenConfirmado,With[{Nuevo=Join[Medida,<|"Patron"->Tipo,"Coincidencia"->Matches[[Elegida]]|>]},If[Editar>0,Planos[[Editar]]=Nuevo,AppendTo[Planos,Nuevo]]];Reiniciar[];Mensaje="Plano aceptado; selecciona otro anillo."]],
  Dynamic[Column[MapIndexed[Function[{P,I},With[{J=First[I]},Row[{ToString[J]<>"  "<>P["Coincidencia"]["Formula"]<>" "<>ToString[P["Coincidencia"]["hkl"]],Button["Editar",Editar=J;Medida=Planos[[J]];Punto=Medida["Punto"];PuntosAjuste=Lookup[Medida,"PuntosAjuste",{}];Metodo=If[Length[PuntosAjuste]>1,"NPuntos","Clic"];CentroFijo=Lookup[Medida,"CentroFijo",True];Tipo=Lookup[Medida,"Patron","Anillos"];Modo="Plano";Actualizar[]],Button["Eliminar",Planos=Delete[Planos,J];Reiniciar[]]}]]],Planos]]],
  Dynamic[Column[MapIndexed[Function[{G,I},With[{J=First[I]},Row[{If[G["Tipo"]=="Linea","Linea ","Circulo "]<>ToString[J]<>" · "<>ToString[NumberForm[G["gNmInverso"],{7,4}]]<>" nm^-1",Button["Quitar",Geometrias=Delete[Geometrias,J]]}]]],Geometrias]]],
  Row[{Checkbox[Dynamic[GuardarCopiaImagen]]," Guardar una copia PNG en otra carpeta ",Button["Elegir carpeta…",Module[{Elegida=SystemDialogInput["Directory"]},If[StringQ[Elegida],CarpetaImagen=Elegida]]],Dynamic[Style[CarpetaImagen,8,Gray]]}],
  Button["Guardar tabla e imagen indexada",GuardarResultadosSAED[]]
 },Spacings->1.1],SaveDefinitions->True,IncludedContexts->{"BitacoraLab`","BitacoraLab`Private`"}];

End[];
EndPackage[];
