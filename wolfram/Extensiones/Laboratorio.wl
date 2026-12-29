(* ::Package:: *)
BeginPackage["BitacoraLab`"];
PanelLaboratorio::usage="PanelLaboratorio[Peticion, Carpeta] selecciona archivos e inicia XPS, TEM o SAED sin editar codigo.";
PrepararSesionAnalisis::usage="PrepararSesionAnalisis[Peticion, Carpeta, Archivos] conserva copias y hashes de las fuentes de una sesion.";
Begin["`Private`"];

(* Paso 1. Copias de entrada por sesion, sin cambiar los originales. *)
PrepararSesionAnalisis[Peticion_Association,Carpeta_String,Archivos_List] := Module[
 {Tipo=Peticion["Tipo"],Identificador,Entrada,Salida,Fuentes={},Inventario={},Etiquetas=<||>,Origenes,OriginalesQ,Opciones,Alias,Destino,HashAntes,Nombre,Config},
 Validar[1<=Length[Archivos]<=120&&And@@(StringQ[#]&&FileExistsQ[#]&/@Archivos),"Seleccionar archivos existentes."];
 Validar[Tipo!="SAED"||Length[Archivos]==1,"SAED utiliza un patron por sesion."];
 Validar[And@@(MemberQ[If[Tipo=="XPS",{"csv","txt","tsv","xlsx"},{"tif","tiff","png","jpg","jpeg","bmp"}],ToLowerCase[FileExtension[#]]]&/@Archivos),"XPS: CSV/XLSX/TXT. TEM/SAED: TIFF/PNG/JPEG. Para DM3, cargar la imagen desde la bitacora."];
 Identificador=StringReplace[CreateUUID[],"-"->""];
 Entrada=FileNameJoin[{Carpeta,"Entradas",Identificador}];
 Salida=FileNameJoin[{Carpeta,"Resultados",Identificador}];
 CreateDirectory[Entrada,CreateIntermediateDirectories->True];
 CreateDirectory[Salida,CreateIntermediateDirectories->True];
 Origenes=ExpandFileName[FileNameJoin[{Carpeta,#}]]&/@Lookup[Peticion,"Fuentes",{}];
 OriginalesQ=Archivos===Origenes&&And@@Table[FileHash[Archivos[[i]],"SHA256","HexString"]===Lookup[Lookup[Peticion,"HashesFuentes",<||>],FileNameTake[Archivos[[i]]],"no verificado"],{i,Length[Archivos]}];
 Do[
  Alias="Fuente-"<>IntegerString[i,10,4]<>"."<>ToLowerCase[FileExtension[Archivos[[i]]]];
 Destino=FileNameJoin[{Entrada,Alias}];
 HashAntes=FileHash[Archivos[[i]],"SHA256","HexString"];
 OriginalesQ=OriginalesQ&&HashAntes===Lookup[Lookup[Peticion,"HashesFuentes",<||>],FileNameTake[Archivos[[i]]],"no verificado"];
  CopyFile[Archivos[[i]],Destino];
 Validar[FileHash[Destino,"SHA256","HexString"]===HashAntes&&FileHash[Archivos[[i]],"SHA256","HexString"]===HashAntes,"Una fuente cambio durante la copia. Volver a cargar."];
  Nombre=Lookup[Lookup[Peticion,"EtiquetasFuentes",<||>],FileNameTake[Archivos[[i]]],FileNameTake[Archivos[[i]]]];
  AppendTo[Fuentes,Destino];
 AppendTo[Inventario,<|"path"->FileNameJoin[{"Entradas",Identificador,Alias}],"name"->Nombre,"sha256"->HashAntes|>];
 AssociateTo[Etiquetas,Alias->Nombre],
 {i,Length[Archivos]}];
 Export[FileNameJoin[{Entrada,"Peticion-Wolfram.json"}],<|"EtiquetasFuentes"->Etiquetas|>,"RawJSON"];
 Export[FileNameJoin[{Salida,"Fuentes-Analisis.json"}],<|"version"->1,"sources"->Inventario,"kind"->Tipo|>,"RawJSON"];
 Opciones=Lookup[Peticion,"Opciones",<||>];
 If[!OriginalesQ,Opciones=KeyDrop[Opciones,{"NmPorPixel","EscalaNmInversoPorPixel","ROI"}]];
 Config=Join[Peticion,<|"Fuentes"->Fuentes,"Salida"->Salida,"Opciones"->Opciones,"EtiquetasFuentes"->Etiquetas,"CalibracionesFuentes"->If[OriginalesQ,Association[Table[Fuentes[[i]]->Lookup[Lookup[Peticion,"CalibracionesFuentes",<||>],FileNameTake[Archivos[[i]]],<||>],{i,Length[Fuentes]}]],<||>]|>];
 If[KeyExistsQ[Peticion,"CatalogoXPS"],AssociateTo[Config,"CatalogoXPS"->FileNameJoin[{Carpeta,Peticion["CatalogoXPS"]}]]];
 If[KeyExistsQ[Peticion,"BasePCPDF"],AssociateTo[Config,"BasePCPDF"->FileNameJoin[{Carpeta,Peticion["BasePCPDF"]}]]];
 Config];

(* Paso 2. Selector visible. No se necesita editar una celda para abrir el panel. *)
PanelLaboratorio[Peticion_Association,Carpeta_String] := DynamicModule[
 {Archivos=ExpandFileName[FileNameJoin[{Carpeta,#}]]&/@Lookup[Peticion,"Fuentes",{}],Tipo=Peticion["Tipo"],VistaAnalisis="",Mensaje="",Config,ModoXPS="Region",Raiz=Carpeta},
 Column[{
  Style[Switch[Tipo,"XPS","Deconvolucion XPS","SAED","TEM / SAED - anillos y puntos",_,"TEM - tamanos y esquinas"],Darker[Green],Bold,22],
  "1. Seleccionar datos. 2. Cargar el panel. 3. Ajustar y guardar. En la bitacora, pulsar Recoger resultados.",
  If[Tipo=="XPS","C1s y regiones de una misma adquisicion. Los VGD adjuntos se adaptan automaticamente a CSV desde la bitacora; para elegir archivos aqui usa CSV/XLSX.","Los DM3 registrados se abren con su TIFF calibrado. Para otras imagenes TIFF/PNG, confirmar la escala manualmente."],
  FileNameSetter[Dynamic[Archivos,(Archivos=#;
 VistaAnalisis="";
 Mensaje="Seleccion nueva. Pulsar Cargar panel.")&],"OpenList",If[Tipo=="XPS",{"Tablas XPS"->{"*.csv","*.CSV","*.xlsx","*.txt","*.tsv"}},{"Imagenes"->{"*.tif","*.tiff","*.png","*.jpg","*.jpeg","*.bmp"}}],Appearance->"Seleccionar archivos"],
  Dynamic[Column[Lookup[Lookup[Peticion,"EtiquetasFuentes",<||>],FileNameTake[#],FileNameTake[#]]&/@Archivos]],
  Button["Cargar panel",Config=Catch[PrepararSesionAnalisis[Peticion,Raiz,Archivos],"BitacoraLab"];
   If[AssociationQ[Config],
    If[Tipo=="XPS",ModoXPS=If[AnyTrue[Values[Config["EtiquetasFuentes"]],StringContainsQ[ToLowerCase[#],"survey"|"wide"]&]||AnyTrue[Flatten[LeerSeries/@Config["Fuentes"]],Last[#["Datos"]][[1]]-First[#["Datos"]][[1]]>200&],"Survey","Region"]];
    VistaAnalisis=Catch[If[Tipo=="XPS",Column[{Row[{"Modo: ",PopupMenu[Dynamic[ModoXPS],{"Survey"->"Survey preliminar","Region"->"Region de alta resolucion"}]}],Dynamic[If[ModoXPS=="Survey",PanelSurvey[Config],PanelXPS[Config]],TrackedSymbols:>{ModoXPS}]}],If[Tipo=="SAED",PanelSAED[Config],PanelTEM[Config]]],"BitacoraLab"];
    Mensaje=If[FailureQ[VistaAnalisis],ToString[VistaAnalisis["MessageTemplate"]],"Panel listo. Los resultados de esta sesion conservan sus propias fuentes."],Mensaje=ToString[Config["MessageTemplate"]]],Method->"Queued"],
  Dynamic[Style[Mensaje,Darker[Green]]],
  Dynamic[VistaAnalisis]
 },Spacings->1.2],SaveDefinitions->True,IncludedContexts->{"BitacoraLab`","BitacoraLab`Private`"}];
End[];
 EndPackage[];
