(* ::Package:: *)
BeginPackage["BitacoraLab`"];
AnalizarTEM::usage="AnalizarTEM[Archivo, Opciones] segmenta campo claro/oscuro y mide rectangulos orientados.";
HistogramaGaussiano::usage="HistogramaGaussiano[Valores, Etiqueta] conserva el formato y estima media/DE muestral.";
PrepararContrasteTEM::usage="PrepararContrasteTEM[Imagen, Opciones] aplica ajustes declarados sin cambiar el archivo original.";
PanelTEM::usage="PanelTEM[Peticion] permite ajustar escala, ROI y segmentacion.";
Begin["`Private`"];
(* Paso 1. Histograma en densidad y estimacion Gaussiana por momentos. *)
HistogramaGaussiano[Valores_List,Etiqueta_String] := Module[{Est=EstadisticaLista[Valores],Histograma,Curva},Validar[Length[Valores]>0,"No hay objetos para el histograma."];
 Histograma=Histogram[Valores,Automatic,"PDF",ChartStyle->RGBColor[0.62,0.80,0.65],Frame->True,Axes->False,FrameTicks->All,FrameStyle->Black,FrameLabel->(Style[#,Black,Bold,16]&/@{Etiqueta,"Densidad de probabilidad"}),LabelStyle->Directive[Black,14],ImageSize->900,Background->White];
 If[Length[Valores]>1&&Est["DE"]>0,Curva=Plot[PDF[NormalDistribution[Est["Media"],Est["DE"]],Valor],{Valor,Min[Valores]-2 Est["DE"],Max[Valores]+2 Est["DE"]},PlotStyle->Directive[Darker[Green],Thick],PlotLegends->Placed[{"Gaussiana (media y DE muestral)"},{Right,Top}]];
 Show[Histograma,Curva],Histograma]];
PrepararContrasteTEM[Imagen_?ImageQ,Opciones_:<||>] := Module[{Gris=ImageAdjust[ColorConvert[Imagen,"Grayscale"]],C=Lookup[Opciones,"Contraste",0.],B=Lookup[Opciones,"Brillo",0.],G=Lookup[Opciones,"Gamma",1.],Modo=Lookup[Opciones,"ModoContraste","Normal"]},
 Validar[And@@(NumberQ/@{C,B,G})&&-1<=C<=1&&-1<=B<=1&&.1<=G<=5,"Revisar contraste, brillo y gamma."];
 Validar[MemberQ[{"Normal","Histograma"},Modo],"Modo de contraste no reconocido."];
 If[Modo=="Histograma",Gris=HistogramTransform[Gris]];
 ImageAdjust[Gris,{C,B,G}]];
(* Paso 2. Importacion, ROI y mascara conservando intensidad original. *)
AnalizarTEM[Archivo_String,Opciones_:<||>] := Module[{Imagen,Gris,Dimensiones,ROI,Izquierda,Superior,AnchoROI,AltoROI,Recorte,Senal,Mascara,Etiquetas,Medidas,Particulas={},Excluidos={},AreaMin,AreaMax,Escala,RatioCubo,Vertices,Lados,Ancho,Largo,Area,Rectangularidad,Geometria,EsRectangulo,FraccionCubos,Tabla,Figuras,Overlay,Corners,EstLado,EstAncho,EstLargo},
 Escala=Lookup[Opciones,"NmPorPixel",0];
 Validar[NumberQ[Escala]&&Escala>0,"Calibrar nm/pixel antes de medir."];
 Imagen=Import[Archivo];
 Validar[ImageQ[Imagen],"Selecciona un plano TIFF/imagen 2D."];
 Gris=PrepararContrasteTEM[Imagen,Opciones];
 Dimensiones=ImageDimensions[Gris];
 ROI=Lookup[Opciones,"ROI",{0,0,Dimensiones[[1]],Dimensiones[[2]]}];
 Validar[Length[ROI]==4&&VectorQ[ROI,NumericQ],"ROI: izquierda, arriba, ancho, alto, en pixeles."];
 {Izquierda,Superior,AnchoROI,AltoROI}=Round[ROI];
 Validar[0<=Izquierda&&0<=Superior&&AnchoROI>=5&&AltoROI>=5&&Izquierda+AnchoROI<=Dimensiones[[1]]&&Superior+AltoROI<=Dimensiones[[2]],"La ROI queda fuera de la imagen."];
 Recorte=ImageTake[Gris,{Superior+1,Superior+AltoROI},{Izquierda+1,Izquierda+AnchoROI}];
 Senal=If[Lookup[Opciones,"Campo","Claro"]=="Claro",ColorNegate[Recorte],Recorte];
 If[Lookup[Opciones,"Sigma",0.6]>0,Senal=GaussianFilter[Senal,Lookup[Opciones,"Sigma",0.6]]];
 If[Lookup[Opciones,"RadioFondo",0]>0,Senal=ImageSubtract[Senal,GaussianFilter[Senal,Opciones["RadioFondo"]]]];
 Mascara=FillingTransform[Binarize[Senal,If[Lookup[Opciones,"Umbral","Automatic"]=="Automatic",FindThreshold[Senal,Method->"Cluster"],Lookup[Opciones,"Umbral"]]]];
 Etiquetas=MorphologicalComponents[Mascara];
 Medidas=ComponentMeasurements[Etiquetas,{"Area","MinimalBoundingBox","Centroid","AdjacentBorderCount"}];
 AreaMin=Lookup[Opciones,"AreaMin",15];
 AreaMax=Lookup[Opciones,"AreaMax",Infinity];
 RatioCubo=Lookup[Opciones,"RatioCubo",1.15];
 (* Paso 3. Esquinas del rectangulo minimo, no cuatro esquinas ficticias por contraste. *)
 Do[Area=Medida[[2,1]];
 Vertices=N[Medida[[2,2]]];
 If[!MatrixQ[Vertices,NumericQ]||Dimensions[Vertices]!={4,2}||Area<AreaMin||Area>AreaMax||TrueQ[Lookup[Opciones,"ExcluirBorde",True]]&&Medida[[2,4]]>0||MemberQ[Lookup[Opciones,"ExcluirIDs",{}],Medida[[1]]],AppendTo[Excluidos,Medida[[1]]];
 Continue[]];
 Lados=Sort[Norm/@Differences[Append[Vertices,First[Vertices]]]];
 Ancho=Mean[Take[Lados,2]];
 Largo=Mean[Take[Lados,-2]];
 If[Ancho<=0,Continue[]];
 Rectangularidad=Area/(Ancho Largo);
 EsRectangulo=Rectangularidad>=Lookup[Opciones,"RectangularidadMin",0.85];
 AppendTo[Particulas,<|"ID"->Medida[[1]],"AnchoNm"->N[Ancho Escala],"LargoNm"->N[Largo Escala],"LadoNm"->N[(Ancho+Largo) Escala/2],"Ratio"->N[Largo/Ancho],"Rectangularidad"->N[Rectangularidad],"Proyeccion"->If[EsRectangulo,If[Largo/Ancho<=RatioCubo,"Cuadrada","Rectangular"],"Irregular"],"EsquinasROI"->Vertices,"CentroROI"->N[Medida[[2,3]]]|>],{Medida,Medidas}];
 Validar[Length[Particulas]>0,"No hay objetos aceptados; revisar polaridad, umbral, ROI y areas."];
 FraccionCubos=N[Count[Lookup[Particulas,"Proyeccion"],"Cuadrada"]/Length[Particulas]];
 Geometria=Which[FraccionCubos>0.5,"Proyeccion mayormente cuadrada",Count[Lookup[Particulas,"Proyeccion"],"Rectangular"]>Length[Particulas]/2,"Proyeccion mayormente rectangular",True,"Mixta / irregular"];
 (* Paso 4. Estadistica de objetos aceptados; la DE expresa dispersion, no error del promedio. *)
 EstLado=EstadisticaLista[Lookup[Particulas,"LadoNm"]];
 EstAncho=EstadisticaLista[Lookup[Particulas,"AnchoNm"]];
 EstLargo=EstadisticaLista[Lookup[Particulas,"LargoNm"]];
 Tabla=Prepend[({#["ID"],#["Proyeccion"],#["AnchoNm"],#["LargoNm"],#["LadoNm"],#["Ratio"],#["Rectangularidad"]}&/@Particulas),{"ID","Proyeccion","Ancho nm","Largo nm","Lado medio nm","Largo/Ancho","Rectangularidad"}];
 Overlay=Show[Recorte,Graphics[Table[{Directive[Yellow,Opacity[.85]],AbsoluteThickness[1.5],Line[Append[Particula["EsquinasROI"],First[Particula["EsquinasROI"]]]],Red,PointSize[0.008],Point[Particula["EsquinasROI"]],Text[Style[ToString[Particula["ID"]],Black,11,Background->White],Particula["CentroROI"]]},{Particula,Particulas}]],ImageSize->1000];
 Figuras=<|"Esquinas-TEM"->Overlay,"Mascara-TEM"->Mascara|>;
 If[FraccionCubos>0.5,AssociateTo[Figuras,"Histograma-lado"->HistogramaGaussiano[Lookup[Particulas,"LadoNm"],"Lado proyectado (nm)"]],AssociateTo[Figuras,{"Histograma-ancho"->HistogramaGaussiano[Lookup[Particulas,"AnchoNm"],"Ancho proyectado (nm)"],"Histograma-largo"->HistogramaGaussiano[Lookup[Particulas,"LargoNm"],"Largo proyectado (nm)"]}]];
 <|"Tipo"->"TEM","Archivo"->NombreFuente[Archivo],"Geometria"->Geometria,"FraccionCuadrada"->FraccionCubos,"N"->Length[Particulas],"Lado"->EstLado,"Ancho"->EstAncho,"Largo"->EstLargo,"Procesamiento"->KeyTake[Opciones,{"Contraste","Brillo","Gamma","ModoContraste","Sigma","RadioFondo","Umbral"}],"MetodoUmbral"->If[Lookup[Opciones,"Umbral","Automatic"]=="Automatic","Cluster (Otsu)","Manual"],"NmPorPixel"->Escala,"ROI"->ROI,"Coordenadas"->"Wolfram: origen inferior izquierdo de ROI; x derecha, y arriba. Archivo: esquina superior izquierda.","Particulas"->Particulas,"Excluidos"->Excluidos,"Tabla"->Tabla,"Advertencias"->{"Las esquinas son del rectangulo minimo de cada objeto segmentado; revisar contra su contorno.","Una proyeccion cuadrada es compatible con cubos. La imagen 2D sola no determina la geometria tridimensional.","Excluir barra, texto y agregados de la ROI. Revisar objetos unidos y exclusiones."},"Figuras"->Figuras|>];
PanelTEM[Peticion_Association] := DynamicModule[{Config=Lookup[Peticion,"Opciones",<||>],Escala=Lookup[Lookup[Peticion,"Opciones",<||>],"NmPorPixel",0.0],Campo="Claro",Umbral="Automatic",UmbralManual=0.5,MinArea=15,MaxArea=1000000,Sigma=.6,RadioFondo=0,Resultado=<||>,Archivo=First[Lookup[Peticion,"Fuentes",{}]],Imagen,Dim,ROI,Modo="ROI",Clicks={},LongitudBarra=100.,Excluir="",Mensaje="",Contraste=0.,Brillo=0.,Gamma=1.,ModoContraste="Normal",OpacidadROI=.12},
 Campo=Lookup[Config,"Campo","Claro"];
 MinArea=Lookup[Config,"AreaMin",15];
 MaxArea=Lookup[Config,"AreaMax",1000000];
 Sigma=Lookup[Config,"Sigma",.6];
 RadioFondo=Lookup[Config,"RadioFondo",0];
 Imagen=Import[Archivo];
 Dim=ImageDimensions[Imagen];
 ROI=Lookup[Config,"ROI",{0,0,Dim[[1]],Dim[[2]]}];
 Column[{Style["TEM - esquinas y distribucion",Bold,18],PopupMenu[Dynamic[Archivo,(Archivo=#;
 Imagen=Import[Archivo];
 Dim=ImageDimensions[Imagen];
 ROI={0,0,Dim[[1]],Dim[[2]]};
 Escala=Lookup[Lookup[Lookup[Peticion,"CalibracionesFuentes",<||>],Archivo,<||>],"NmPorPixel",Lookup[Config,"NmPorPixel",0.]];
 Resultado=<||>;
 Clicks={})&],Thread[Peticion["Fuentes"]->(Lookup[Lookup[Peticion,"EtiquetasFuentes",<||>],#,FileNameTake[#]]&/@Peticion["Fuentes"]) ]],Row[{"nm/pixel: ",InputField[Dynamic[Escala],Number,FieldSize->8]," Campo: ",PopupMenu[Dynamic[Campo],{"Claro","Oscuro"}]}],Row[{Button["Marcar ROI",Modo="ROI";
 Clicks={}],Button["Marcar barra",Modo="Barra";
 Clicks={}],"Longitud de barra (nm): ",InputField[Dynamic[LongitudBarra],Number,FieldSize->8]}],"Dos clics delimitan la ROI o la barra. Excluir texto, barra y agregados del area de medicion.",
 Row[{"Contraste: ",Slider[Dynamic[Contraste],{-1,1,.05}]," Brillo: ",Slider[Dynamic[Brillo],{-.5,.5,.025}]," Gamma: ",Slider[Dynamic[Gamma],{.2,3,.05}]}],
 Row[{"Tratamiento: ",PopupMenu[Dynamic[ModoContraste],{"Normal"->"Ajuste global","Histograma"->"Ecualizacion de histograma"}]," Relleno ROI: ",Slider[Dynamic[OpacidadROI],{0,.5,.025}],Button["Restablecer contraste",Contraste=0.;Brillo=0.;Gamma=1.;ModoContraste="Normal"]}],
 "Los ajustes de contraste visibles se aplican a la deteccion y se documentan en el resultado. El original se conserva.",
 EventHandler[Dynamic[Show[PrepararContrasteTEM[Imagen,<|"Contraste"->Contraste,"Brillo"->Brillo,"Gamma"->Gamma,"ModoContraste"->ModoContraste|>],Graphics[{EdgeForm[Directive[Yellow,Thick]],FaceForm[Directive[Yellow,Opacity[OpacidadROI]]],Rectangle[{ROI[[1]],Dim[[2]]-ROI[[2]]-ROI[[4]]},{ROI[[1]]+ROI[[3]],Dim[[2]]-ROI[[2]]}],Cyan,PointSize[.01],Point[Clicks]}],ImageSize->800]],{"MouseDown":>Module[{Pos=MousePosition["Graphics"],P1,P2},If[ListQ[Pos],AppendTo[Clicks,N[Pos]];
 If[Length[Clicks]>=2,{P1,P2}=Take[Clicks,-2];
 If[Modo=="ROI",ROI=Round[{Min[P1[[1]],P2[[1]]],Dim[[2]]-Max[P1[[2]],P2[[2]]],Abs[P1[[1]]-P2[[1]]],Abs[P1[[2]]-P2[[2]]]}];
 Mensaje="ROI actualizada.",If[Norm[P1-P2]>0&&LongitudBarra>0,Escala=LongitudBarra/Norm[P1-P2];
 Mensaje="Escala calculada de la barra."]];
 Clicks={}]]]}],
 Row[{"Umbral: ",PopupMenu[Dynamic[Umbral],{"Automatic","Manual"}],InputField[Dynamic[UmbralManual],Number,FieldSize->5]," Area px2 min/max: ",InputField[Dynamic[MinArea],Number,FieldSize->6],InputField[Dynamic[MaxArea],Number,FieldSize->8]}],
 Row[{"Filtro sigma px: ",InputField[Dynamic[Sigma],Number,FieldSize->5],"Fondo amplio radio px (0=sin corregir): ",InputField[Dynamic[RadioFondo],Number,FieldSize->5]}],Row[{"Excluir IDs (separados por coma): ",InputField[Dynamic[Excluir],String,FieldSize->25]}],
 Button["Detectar esquinas y calcular",Resultado=Catch[Module[{IDs=Select[StringTrim/@StringSplit[Excluir,","],#!=""&]},Validar[And@@(StringMatchQ[#,DigitCharacter..]&/@IDs),"Los IDs son numeros enteros."];
 AnalizarTEM[Archivo,Join[Config,<|"Contraste"->Contraste,"Brillo"->Brillo,"Gamma"->Gamma,"ModoContraste"->ModoContraste,"NmPorPixel"->Escala,"ROI"->ROI,"Campo"->Campo,"Umbral"->If[Umbral=="Automatic","Automatic",UmbralManual],"AreaMin"->MinArea,"AreaMax"->MaxArea,"Sigma"->Sigma,"RadioFondo"->RadioFondo,"ExcluirIDs"->(ToExpression/@IDs)|>]]],"BitacoraLab"];
 If[AssociationQ[Resultado],GuardarResultado[Resultado,If[Length[Peticion["Fuentes"]]>1,FileNameJoin[{Lookup[Peticion,"Salida",NotebookDirectory[]],FileBaseName[Archivo]}],Lookup[Peticion,"Salida",NotebookDirectory[]]]];
 Mensaje="Guardado. Revisar las esquinas sobre cada objeto antes de aceptar el resultado.",Mensaje=ToString[Resultado]]],Dynamic[Mensaje],Dynamic[If[KeyExistsQ[Resultado,"Figuras"],Column[Values[Resultado["Figuras"]]],""]]}],SaveDefinitions->True,IncludedContexts->{"BitacoraLab`","BitacoraLab`Private`"}];
End[];
 EndPackage[];
