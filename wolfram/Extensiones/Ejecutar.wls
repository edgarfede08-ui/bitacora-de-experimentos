(* Adaptador JSON. Solo carga los metodos de esta extension. *)
CarpetaPrograma=DirectoryName[$InputFileName];
Scan[Get[FileNameJoin[{CarpetaPrograma,#}]]&, {"Comun.wl","Xps.wl","Tem.wl","Saed.wl","Optica.wl"}];
ArchivoPeticion=FileNameJoin[{CarpetaPrograma,"Peticion-Wolfram.json"}];
PeticionPaso1=Import[ArchivoPeticion,"RawJSON"];
ResultadoPaso4=Catch[Module[{Tipo=PeticionPaso1["Tipo"],Opciones=Lookup[PeticionPaso1,"Opciones",<||>],Series,Correccion,IndiceRegion},Switch[Tipo,
 "XPS",Validar[TrueQ[Lookup[Opciones,"CarbonoConfirmado",False]],"Confirmar la referencia de carbono antes de ajustar."];Series=Flatten[LeerSeries[#,Lookup[Opciones,"Formato","Automatic"]]&/@PeticionPaso1["Fuentes"]];IndiceRegion=First[FirstPosition[Lookup[Series,If[KeyExistsQ[PeticionPaso1,"ArchivoAjusteAlias"],"Alias","Archivo"]],Lookup[PeticionPaso1,"ArchivoAjusteAlias",Lookup[PeticionPaso1,"ArchivoAjuste",""]],{Lookup[Opciones,"Serie",1]}]];Correccion=CorregirCarbono[Series,Opciones["PicoCarbonoMedido"],Lookup[Opciones,"ReferenciaCarbono",284.6],Lookup[Opciones,"YaCorregido",False]];Join[AjustarXPS[Correccion["Series"][[IndiceRegion]]["Datos"],PeticionPaso1["Componentes"],Opciones],<|"CorreccionCarbono"->KeyDrop[Correccion,"Series"],"EspectrosCorregidos"->Correccion["Series"]|>],
 "TEM",AnalizarTEM[First[PeticionPaso1["Fuentes"]],Opciones],
 "PLQY",CalcularPLQY[TablaDiluciones[Flatten[LeerSeries/@PeticionPaso1["UVMuestra"]],Flatten[LeerSeries/@PeticionPaso1["PLMuestra"]],PeticionPaso1["MapeoMuestra"],Opciones],TablaDiluciones[Flatten[LeerSeries/@PeticionPaso1["UVReferencia"]],Flatten[LeerSeries/@PeticionPaso1["PLReferencia"]],PeticionPaso1["MapeoReferencia"],Opciones],Opciones],
 "SAED",Fallar["Seleccionar y aceptar planos en el panel interactivo de Mathematica."],
 _,AnalizarOptica[PeticionPaso1["Fuentes"],Tipo,Opciones]]],"BitacoraLab"];
If[FailureQ[ResultadoPaso4],Print[ExportString[<|"ok"->False,"error"->ToString[ResultadoPaso4["MessageTemplate"]]|>,"RawJSON"]];Quit[2]];
If[!AssociationQ[ResultadoPaso4],Print[ExportString[<|"ok"->False,"error"->"El metodo no produjo un resultado valido. Revisar mensajes e importaciones."|>,"RawJSON"]];Quit[3]];
GuardarResultado[ResultadoPaso4,PeticionPaso1["Salida"]];
(* Notebook calculado: resultados e imagenes se incluyen sin ejecutar adjuntos externos. *)
CeldasResultado=Join[{Cell[Lookup[PeticionPaso1,"Nombre","Analisis Wolfram"],"Title"],Cell["Resultados calculados en Wolfram. La receta editable esta en Extension.nb.","Text"],Cell[BoxData[ToBoxes[Dataset[KeyDrop[ResultadoPaso4,{"Figuras","ObjetoAjuste"}]]]],"Output"]},Cell[BoxData[ToBoxes[#]],"Output"]&/@Values[Lookup[ResultadoPaso4,"Figuras",<||>]]];
Put[Notebook[CeldasResultado,CellContext->Notebook,StyleDefinitions->"Default.nb"],FileNameJoin[{PeticionPaso1["Salida"],"Resultado-Wolfram.nb"}]];
ArchivoExtension=First[FileNames["Extension-*.nb",DirectoryName[ArchivoPeticion]]];
NotebookExtension=Get[ArchivoExtension];NotebookExtension=ReplacePart[NotebookExtension,1->Join[NotebookExtension[[1]],{Cell["Paso 6. Resultado base calculado","Section"]},Rest[CeldasResultado]]];Put[NotebookExtension,ArchivoExtension];
Print[ExportString[<|"ok"->True,"tipo"->PeticionPaso1["Tipo"]|>,"RawJSON"]];
