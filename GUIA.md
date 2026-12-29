# Mi Bitácora 2026 · síntesis y seguimiento

Al abrir aparece el **mapa Archify de la última síntesis creada** en la bitácora activa. No se muestra una raíz general de biblioteca ni una vista global. Desde ☰ selecciona otra síntesis para ver sólo su rama y sus síntesis descendientes; sus precursores siguen documentados en la ficha.

- Las pestañas superiores abren **Mapa**, **Lista y seguimiento**, **Plantillas**, **Configuración** y **Ayuda y formatos**. El selector de la izquierda cambia de bitácora.
- **＋ Añadir** ofrece Síntesis, Caracterización, Purificación, Preparación de muestra y Otro. Un tipo personalizado aparece como opción después de guardarse.
- Escoge **Desde una plantilla** o **Añadir nuevo**. Un registro nuevo crea también una plantilla con el nombre de muestra. Se confirman fecha y procedencia cada vez; las plantillas no copian resultados anteriores.
- Las tarjetas son ligeramente rectangulares. La etiqueta de muestra —por ejemplo Coloide madre o Solución madre— aparece pequeña, con color, abajo a la izquierda. Las muestras de salida se integran en la tarjeta de su preparación sin borrar sus identidades ni sus relaciones.
- **.nb**, redondo, abre el notebook adjunto en Mathematica. Para la tarjeta de síntesis, también está disponible su Seguimiento.nb. Los adjuntos se abren en una copia de trabajo editable para conservar el original. Si hay varios notebooks puedes elegir.
- **Data**, localiza el dato registrado en el explorador. Si hay varios permite elegir; en Linux se solicita mostrar el archivo seleccionado y, si el explorador no lo admite, se abre su carpeta. No se confunden los datos con las imágenes o los manifiestos generados.
- El botón de **nota +** muestra las observaciones en un cuadro temporal; **−** lo oculta. Los botones atenuados indican que faltan datos, notebook o nota.
- Para caracterizar o tratar una muestra indica su registro y muestra de origen, o **As received** si es externa. Identifica el material y añade una nota de procedencia; puedes indicar Sigma Aldrich u otra empresa. La fecha es de registro, sin inventar una fabricación previa.
- Una purificación o preparación produce una muestra de salida. La siguiente actividad propone esa salida. El mapa anida los procesos y las mediciones sin duplicar cajas para Coloide madre o Material/colección.
- Arrastra tarjetas; Ctrl + clic selecciona varias. Arrastrar una zona vacía dibuja una selección. Mano, Espacio + arrastrar y botón derecho + arrastrar desplazan el lienzo. Ctrl + rueda cambia el zoom. Clic derecho ofrece acciones y doble clic abre el seguimiento.
- Las posiciones se guardan por bitácora, síntesis y modo de mapa. Mover tarjetas sólo cambia su presentación, nunca la procedencia científica.
- **Configuración → Bitácoras** permite crear, renombrar y cambiar paleta, fondo y bordes —suaves, rectos o redondeados—. También permite mover registros completos entre bitácoras. Las hijas se seleccionan explícitamente si deben moverse junto con la madre.

La paleta general combina verde claro y oscuro. **Calendario** registra las actividades por fecha; **Métodos** genera gráficas, ajustes XPS, análisis FTIR y tamaños TEM/SEM; **Reportes** produce PDF y fuente LaTeX seleccionando las fichas y figuras. Consulta [METODOS.md](METODOS.md) para formatos, parámetros y criterios científicos.

Los archivos y el catálogo permanecen locales. Los controles de navegación siguen la instalación local de ServinorteFinancial y la [ayuda oficial de Miro](https://help.miro.com/hc/en-us/articles/360017731053-Using-Miro-with-a-mouse-trackpad-or-touchscreen).

## Organización

Se usa un registro por síntesis y seguimientos independientes por fecha. Una película preparada dos meses después conserva el ID de la síntesis y el de la alícuota que se usó. La fecha del experimento es la de síntesis; la fecha de preparación de una película y la fecha de medición son campos distintos.

```text
Experimentos/
  Abrir organizador.sh
  Organizador/                    Programa y funciones comunes
  Biblioteca/
    catalogo.sqlite3              Catálogo e historial de cambios
    INDICE.md / INDICE.json
    MIGRACION.csv / MIGRACION.json Original → copia organizada → SHA-256
    INVENTARIO_ORIGINAL.json      Estado de los 292 archivos antes de importar
    00_Metodos/                   Biblioteca Wolfram y versiones por hash
    00_Respaldos/                  Copias del catálogo SQLite
    01_Experimentos/
      CsPbBr3-16oct26-5s--ID/
        experimento.json          Ficha generada para consulta y Wolfram
        REGISTRO.md               Resumen legible generado
        datos/evento/archivo/     Copias originales por seguimiento
        procesados/
        graficos/
        wolfram/
          Seguimiento.nb          Notebook propio del experimento
          inicio.wl               Carga de ficha, archivos y métodos
          analisis.wl             Análisis manual, nunca regenerado
    02_Referencias/                Series de Rodamina B
    03_Por_revisar/                Colecciones históricas ambiguas
```

El ID interno es estable aunque cambies la etiqueta. Las carpetas no se renombran automáticamente al editar una ficha: esto conserva los vínculos con los archivos. SQLite es la fuente del catálogo; los JSON y Markdown son exportaciones regeneradas. Edita la ficha en la GUI; los cambios manuales en esas exportaciones se reemplazan en el siguiente guardado.

Los notebooks nuevos tienen `CellContext -> Notebook`, para que las variables de dos experimentos abiertos no se mezclen en el kernel. Las funciones comunes están en el paquete `BitacoraNano`. Se conserva el estilo de tus notebooks: secciones **Formatos**, **Funciones**, **UV-Vis**, **PL** y **PLQY**, variables descriptivas y nombres como `DataSelectCol`, `SumRange` y `PLQYcalc`.

## Registro de síntesis

En Nuevo experimento puedes elegir un montaje base. Los montajes iniciales contienen material sugerido; no representan cantidades confirmadas de tus síntesis anteriores. Completa capacidad de jeringa, calibre de aguja, glassware, volúmenes, lotes y purezas. La casilla de verificación distingue recursos sugeridos de recursos realmente utilizados.

Selecciona los parámetros que variarás y escribe sus valores: tiempo real de inyección en segundos, PbBr₂ en mg, ODE/OA/OAm en mL, temperatura en °C, primera purificación en RPM y tiempo de centrifugación en minutos. Otros parámetros, atmósfera, enfriamiento y concentración del precursor pueden registrarse con sus unidades en Otros parámetros y Condiciones.

Para lavado, separa solvente, antisolvente o mezcla, y proporción con volúmenes. Por ejemplo: solvente `hexano`, antisolvente `acetona:etil acetato`, proporción `hexano:mezcla = 1:2 v/v; acetona:etil acetato = 1:1`. Si haces varios ciclos con condiciones distintas, registra cada ciclo como seguimiento y, si cambia la muestra, como coloide derivado.

Después de completar una ficha, Guardar ficha como montaje base la convierte en una plantilla reutilizable. Una nueva síntesis recibe una copia de esa información; editarla no cambia el experimento del que salió la plantilla.

## Lotes de Cs-oleato y síntesis consumidoras

La preparación de la solución madre es una **síntesis propia**, de tipo **Preparación de Cs-oleato · solución madre**, con sus condiciones, recursos, seguimiento y notebook. En Nuevo experimento elige ese tipo o el montaje **Cs-oleato — solución madre 20 mL**. El volumen final propone 20 mL y es editable. Confirma la cantidad preparada y documenta concentración con unidades, reactivos y lotes, temperatura, duración y almacenamiento. No se han supuesto cantidades de reactivos ni concentraciones.

Cada preparación recibe un ID estable y puede abastecer muchas síntesis de nanopartículas. Usa una etiqueta como `Cs-Oleato-26oct26-Lote01` para distinguir preparaciones, incluso del mismo día. Desde su ficha, **＋ Síntesis con este lote** abre una nueva síntesis con el precursor seleccionado.

En la ficha de una síntesis de nanopartículas, **Editar ficha → Solución madre utilizada** permite seleccionar el lote e indicar el volumen tomado, en mL. Es el mismo dato de precursor Cs (`parameters.volumen_Cs_mL`), no un segundo volumen independiente. Este procedimiento también sirve para vincular las síntesis antiguas cuando hayas confirmado su procedencia. Si falta el dato, deja el lote o el volumen por confirmar. Los registros históricos no se asignaron automáticamente a un lote ficticio.

La ficha del lote lista sus síntesis consumidoras y permite abrirlas. Muestra consumo cuantificado, número de usos sin volumen y **balance según registros = volumen preparado − consumo cuantificado**. Si falta algún volumen, el balance sólo es un máximo pendiente de confirmar. No contabiliza pérdidas, evaporación, descartes ni usos fuera de la bitácora, por lo que no certifica existencias físicas.

El sistema rechaza una síntesis anterior a la preparación del precursor, un lote inexistente o de otro tipo y consumos acumulados mayores al volumen preparado. Tampoco permite reducir el lote por debajo de lo ya registrado ni cambiar su fecha o tipo contradiciendo sus consumidoras. Puedes corregir el volumen tomado o el lote de una síntesis; se actualizan ambas relaciones y queda historial de la edición.

Las películas, alícuotas y caracterizaciones permanecen asociadas a su síntesis de nanopartículas, que a su vez identifica el lote de Cs-oleato. La preparación del precursor tiene como muestra raíz **Solución madre de Cs-oleato**, en lugar de Coloide madre.

La trazabilidad aparece en `experimento.json` y `REGISTRO.md`. Al reevaluar la primera celda de Seguimiento.nb, `inicio.wl` también carga `csOleato`. Para un lote puedes consultar `Dataset[csOleato["uses"]]`; para una síntesis consumidora, `csOleato["batch"]` y `csOleato["volume_ml"]`. Los notebooks y `analisis.wl` existentes se conservan. Las plantillas guardan el montaje y volúmenes propuestos, pero no reutilizan la identidad del lote consumido.

## Seguimiento y genealogía

1. Conserva **Coloide madre** como origen.
2. Crea `A01`, `TEM-G01` o `P01` en Muestras y derivados, con fecha y preparación. Puedes usar nombres más largos como `CsPbBr3-16oct26-5s-P01`.
3. Selecciona esa muestra al crear un seguimiento. Para SEM o PL de una película selecciona P01; para TEM selecciona la rejilla, y para envejecimiento en coloide selecciona la alícuota correspondiente.
4. Añade los archivos al seguimiento. Nombres repetidos se guardan en carpetas con ID diferentes; ningún original se sobrescribe.
5. Para PL con temperatura y tiempo registra temperatura, tiempo desde inicio del ensayo, integración, potencia, atmósfera y demás condiciones. Un seguimiento representa una condición o serie con contexto común. Los datos tabulares del barrido quedan como adjuntos.

Las fechas no pueden preceder a la muestra de origen. Puedes corregir la fecha de una ficha histórica, si no contradice los seguimientos o derivados ya registrados. Para corregir información de un seguimiento, añade una **Nota / cambio** que identifique el ID corregido; el historial anterior queda preservado.

Los archivos se pueden cargar desde el selector del navegador. Para archivos mayores de 32 MB, usa Importar rutas locales: una ruta absoluta por línea, dentro de Experimentos. La importación copia los archivos; no los mueve. Para reclasificar un histórico ambiguo, crea o selecciona la síntesis confirmada e importa allí los archivos desde sus rutas originales registradas en MIGRACION.csv; deja una nota con el ID del registro histórico. Se conserva la procedencia de ambas copias.

## Configuración, reactivos y síntesis base

El botón **Configuración** sustituye al modo compacto. **Parámetros y catálogos** permite añadir parámetros experimentales con nombre, unidad y rango positivo o con signo; puedes desactivarlos para que no se propongan en fichas nuevas. Las fichas y plantillas que ya los usan conservan su definición y sus valores. No se permite cambiar la unidad de un parámetro con datos históricos: crea otro para esa unidad.

Los reactivos tienen un desplegable independiente de los parámetros físicos. **Cs2CO3** está incluido junto con PbBr2, PbI2, ODE, OA, OAm y otros materiales habituales. Elige **Otro…** para escribir un nombre como `SnBr3`; al guardar la ficha o el montaje, ese nombre queda en el catálogo para futuras síntesis. Cada fila tiene cantidad, unidad, lote/pureza y notas o etapa. Las unidades iniciales son **g, mg, L, mL, µL, mol y mmol**; **Otra…** permite añadir una unidad que también se recuerda. Puedes registrar varias adiciones del mismo reactivo o dejar la cantidad pendiente.

Las unidades escritas se conservan en cada fila. Para compatibilidad con los parámetros anteriores se convierten únicamente g/mg/µg y L/mL/µL a los campos históricos correspondientes; no se convierten moles a masa ni se suponen concentraciones. Los volúmenes de consumo de Cs-oleato deben coincidir con el vínculo al lote si también se especifican en reactivos. Las cantidades históricas ya registradas se muestran como filas de reactivos, sin modificar el registro por abrirlo.

En **Síntesis base** puedes crear, editar o archivar montajes: nombre, tipo de síntesis, compuesto propuesto, parámetros seleccionados, reactivos con unidades, condiciones base, cristalería ideal, recursos adicionales y notas. Los parámetros pueden quedar seleccionados aunque todavía no tengan valor. **Crear experimento** prellena una ficha nueva; los cambios posteriores en la plantilla no alteran las síntesis ya creadas. Las plantillas no copian la identidad del lote de Cs-oleato consumido. La cristalería propuesta se verifica en cada ficha mediante la confirmación de recursos utilizados.

En **Estilo de gráficas** se guardan, por separado para UV-Vis, PL y PLQY, título, nombres de ejes, colores de las series, fondo, grosor, tamaño de letra y visibilidad de la leyenda. En UV-Vis/PL también puedes editar y guardar el nombre y color de cada curva; su identidad usa experimento, archivo y par de columnas. Los SVG exportados reflejan esos estilos. Cambiar la apariencia no modifica las intensidades, áreas, ajustes ni porcentajes. Los ajustes se exportan a `00_Metodos/configuracion.json` y están disponibles en Mathematica como `ajustesVisuales`; los reactivos aparecen como `reactivos` al reevaluar inicio.

## Mapa de síntesis · Archify

Abre el mapa general desde el botón lateral o el de una síntesis desde **Mapa Archify**. Usa el mismo motor local Archify 3.2.0 que Servinorte Financial. **Mapa de ramas** representa lote de Cs-oleato → síntesis consumidora → muestras y derivadas → seguimientos → archivos opcionales, según los IDs existentes. Un registro sin lote confirmado permanece independiente; la distancia entre ramas no mide tiempo.

Selecciona un ámbito, busca texto o activa **Incluir archivos** y pulsa **Actualizar mapa**. Los controles de Archify permiten zoom, encajar y plegar ramas. Puedes seleccionar un nodo o usar **Detalle y registro de origen** para leer su contexto y abrir la ficha correspondiente. La vista anterior se conserva si una nueva consulta no puede generarse.

**Línea temporal por día** posiciona sólo nodos con fecha registrada, en días civiles de México. Las 00:00 usadas como coordenada no representan horas experimentales. Los nodos sin fecha siguen en el detalle y en la vista de ramas; no se usa la fecha de carga de un archivo como fecha de medida. Un mapa sin fechas no inventa una cronología.

**Guardar HTML interactivo** abre Guardar como y exporta una fotografía autocontenida del mapa actual. No se actualiza por sí sola ni abre el catálogo cuando se consulta fuera de la aplicación. El mapa integrado está aislado en la ventana y sus conexiones de red están bloqueadas. El HTML puede contener nombres y fechas de tus experimentos. El motor y sus licencias están en `Organizador/vendor/archify`; su generación usa Node.js local, no un servicio externo.

## Vista de caracterizaciones y organización visual · 12 nov 2026

En **Lista y seguimiento → Caracterizaciones**, pulsa un archivo `.dm3` o `.dm4` para cargar una miniatura en el panel de detalle a la derecha. Desde ahí puedes abrir el original en Gwyddion (si está instalado), abrir el notebook de Wolfram del experimento, revelar el archivo en el explorador o llevar el registro a Reportes. La miniatura ajusta únicamente el contraste de visualización; no cambia el archivo científico. Si el evento ya tiene una gráfica generada, el selector **Guardar gráfica como** ofrece JPG, PNG, SVG y PDF.

En **Reportes**, abre un registro para cargar bajo demanda las vistas previas de sus figuras. En la pestaña **Archivos**, elige **Import para Wolfram**, selecciona los archivos fuente y copia los bloques agrupados por técnica y fecha. Para UV‑Vis se agrega un comentario con las notas, condiciones o nombre del archivo. Las etiquetas se administran en la ficha, la lista de muestras, los seguimientos y Archivos; se pueden usar para buscar y agrupar sin sustituir la identidad ni el linaje.

Las bitácoras existentes siguen siendo las colecciones de experimentos. El catálogo inicial de regiones XPS está en `catalogos/regiones-xps.json`; contiene los nombres observados en esta Biblioteca y deja las ventanas de energía sin definir hasta confirmarlas desde la adquisición. **Pendiente de una siguiente iteración:** asociar series individuales UV‑Vis/PL, construir el comparador cruzado por serie y exponer el catálogo XPS editable desde la interfaz. Las vistas previas de Reportes actuales corresponden a figuras ya generadas/adjuntas.

## Gráficos estándar

| Caracterización | Datos y ejes | Comparación y exportación |
| --- | --- | --- |
| UV-Vis | λ en nm, absorbancia adimensional; blanco de solvente documentado | Misma ventana espectral y escala vertical dentro de una comparación; conservar curva sin normalizar para comparar absorción. Registrar camino óptico y dilución. |
| PL | λ en nm, señal de emisión corregida por respuesta instrumental | Gráfica cuantitativa sin normalizar; versión normalizada separada para comparar forma, λmáx y anchura. Mantener excitación, integración, rendijas, ganancia y geometría comparables. |
| PLQY | Área de PL corregida, sin normalizar, frente a A en λexc | Puntos por dilución y recta con intercepto libre para analito y Rodamina B. Mostrar pendiente, intercepto, R² y número de puntos. |
| Seguimiento | Edad desde síntesis y tiempo desde inicio de ensayo como variables distintas | Para PL vs temperatura-tiempo, conservar triples `{tiempo, temperatura, intensidad}` y separar curvas por temperatura o usar un mapa de intensidad con escala común. |

La GUI permite superponer series, leer A por interpolación e integrar por trapecios con límites elegidos. Puedes exportar SVG. Para una figura de publicación, usa la biblioteca Wolfram y exporta PDF/SVG; añade en la leyenda ID de muestra, fecha de medida, dilución y excitación, según corresponda. No suavices para integrar ni ocultes réplicas; si haces suavizado para mostrar, conserva también la curva original y registra el método.

La GUI reconoce CSV de columnas alternadas `{λ, señal}`, incluyendo el blanco, y SSM/TXT/TSV con pares numéricos. Es necesario seleccionar las columnas de la dilución correcta: en muchos de tus CSV el primer par es Hex o EtOH, y el segundo par es C1 o RB1. No supone que el primer par sea el analito. Los formatos binarios DSW, JWS y VGD, imágenes y hojas de cálculo se guardan como originales; exporta la señal a CSV/TXT para el visor. Los TXT de JASCO con XYDATA sí pueden leerse.

### UV-Vis y PL en Mathematica

Abre Seguimiento.nb desde su carpeta. La primera celda carga `inicio.wl`, la ficha y la lista de archivos con sus ID. Las rutas son relativas a Biblioteca. No descargues únicamente el notebook esperando que incluya los datos; copia la estructura completa si cambias de computadora.

En analisis.wl puedes partir de:

```wolfram
(* ::Section:: *)
(* UV-Vis *)
uvImp = Import[rutaDato["ID_ARCHIVO_UV"], "CSV"];
uv = DataSelectCol[uvImp, 3, 4]; (* confirmar que sea la muestra correcta *)
uvPlot = ListLinePlot[uv, Evaluate[Sequence @@ uvSingleFormat],
  PlotRange -> {{350, 750}, All}, PlotLabel -> experimento["name"]];
Export[FileNameJoin[{baseDir, "graficos", "UV-Vis.pdf"}], uvPlot];

(* ::Section:: *)
(* PL *)
pl = ImportSpectrum[rutaDato["ID_ARCHIVO_PL"]];
(* Si tienes blanco espectral: pl = SubtractBlank[pl, blancoPL]; *)
plPlot = ListLinePlot[pl, Evaluate[Sequence @@ plSingleFormat],
  PlotRange -> {{450, 650}, All}];
areaPL = SumRange[pl, 480, 620, 0]; (* límites sólo de ejemplo: incluir toda la emisión *)
```

Edita analisis.wl y evalúa su celda `Get[...]` desde el notebook del experimento. Así se ejecuta en su contexto independiente. Las ventanas numéricas del ejemplo no son recomendaciones fijas para todos los espectros. Rodamina B necesita su propio rango de integración, completo y consistente entre diluciones; no recortes su emisión usando los límites de CsPbBr₃.

`SumRange` en la bitácora vieja sumaba intensidades. La función nueva integra con Δλ y extremos interpolados: esto evita que el área dependa del paso espectral. No se recalcularon ni reemplazaron tus resultados históricos. Para comparar valores viejos y nuevos, vuelve a procesar ambos conjuntos con la misma definición de área y las mismas correcciones.

### PLQY con Rodamina B

Se calcula:

`Φx = Φref (mx / mref) (nx / nref)^2`

Las pendientes provienen del ajuste del área de PL frente a A(λexc), con intercepto libre. Se necesitan al menos tres diluciones; cinco permiten evaluar mejor la linealidad. El programa utiliza `0 < A ≤ 0.10` para este método de baja absorbancia, siguiendo la metodología relativa descrita por [HORIBA](https://static.horiba.com/fileadmin/Horiba/Application/Materials/Material_Research/Quantum_Dots/quantumyieldstrad.pdf). Procura misma excitación y condiciones instrumentales comparables; una corrección de índice de refracción no compensa cambios de excitación, respuesta espectral o geometría.

En tu Bitacora-V2.nb se usan Φref = 0.49, nhexano = 1.375 y nEtOH = 1.36. La GUI los muestra como antecedente, pero pide introducir los valores y documentar su fuente. El valor 0.49 para Rodamina B en etanol se usa, por ejemplo, en este [material suplementario de RSC](https://www.rsc.org/suppdata/d3/ob/d3ob00869j/d3ob00869j1.pdf); esto no valida automáticamente las condiciones de tu referencia concreta. Registra solvente, temperatura, lote y estado de la solución. No confundas Rodamina B con Rodamina 101.

Cada fila corresponde a **una misma dilución**: etiqueta, A en la excitación común y área de PL corregida. Puedes tomar A desde un archivo UV y seleccionar su par de columnas; después enlazar su archivo PL, límites y blanco constante. Si el área es manual, registra cómo se obtuvo en Condiciones. Para un blanco variable o datos aún no corregidos por respuesta espectral, procesa primero en Mathematica; el programa no inventa una corrección instrumental.

Las áreas deben representar emisión en unidades proporcionales al número de fotones; si el equipo entrega densidad espectral de potencia, hace falta la conversión apropiada antes de integrar. La definición de rendimiento cuántico en términos de fotones y la corrección espectral aparecen también en la documentación metrológica de [BAM](https://rrr.bam.de/RRR/Content/EN/Downloads/RM-Certificates/RM-cert-optical-properties/bam_f018e.pdf?__blob=publicationFile).

Selecciona un seguimiento de tipo PLQY para guardar el resultado. El registro conserva filas, fuentes, archivos enlazados, hashes, límites de integración, blanco, pendientes, interceptos y R². Si no seleccionas un seguimiento, el cálculo es temporal y puedes descargarlo como JSON. Un resultado mayor a 100% genera una advertencia; no se recorta al 100%. El error reportado considera sólo el ajuste de pendientes, no la incertidumbre total del experimento.

## Importación histórica

Se copiaron y verificaron los 292 archivos originales (184,824,498 bytes). El manifiesto registra cada origen, destino, experimento, archivo y SHA-256. La importación es idempotente y no duplica los datos al ejecutarse de nuevo.

Se identificaron cinco registros de síntesis, dos referencias de Rodamina B y cinco colecciones históricas. Todos están por revisar: las fechas en nombres no sustituyen una ficha experimental. Los seguimientos con fecha desconocida se mantienen sin fecha; no se usó la modificación del archivo como fecha experimental.

Pendientes concretos:

- **24ago26**: carpeta `585ms` frente a `5.85s` en el notebook. Confirmar tiempo real y correspondencia de las series filtradas del 26 y 27 de agosto.
- **28ago26**: carpeta `420ms` frente a `4.2s` en el notebook. También confirmar la fecha real de síntesis.
- **TMS**: se conservó un registro provisional con submuestras XPS separadas por sus directorios. Hay nombres con 22jul y 23jul; referencias y tratamientos requieren confirmar su genealogía.
- **Rodamina 22jul–21ago**: contiene más de una fecha; no se asumió cuándo fue preparada o medida.
- **Colecciones ene–jun y Mariana Verano**: se conservan completas en Por revisar para evitar asignar una medición a una síntesis sólo por coincidencia de fecha.

Los notebooks heredados mantienen sus rutas absolutas a los originales; por eso éstos siguen en su lugar. El organizador nuevo utiliza copias y rutas relativas. No elimines los originales antiguos mientras dependas de aquellos notebooks.

## Tabla histórica incorporada el 26-oct-2026

Se revisaron 30 filas de la tabla del usuario: cinco síntesis existentes se ampliaron, se añadieron 21 registros y se conservaron en la fuente cuatro filas con fecha pero sin etiqueta o contenido experimental. Dos filas con etiqueta y fecha, sin condiciones, sí tienen ficha pendiente de completar. Las colecciones históricas ambiguas conservan sus archivos sin asignarlos por coincidencia de fecha.

La ficha muestra **Datos de la tabla histórica** con absorción, emisión, FWHM y porcentaje PLQY tal como fueron reportados. Se conservan las casillas TRUE/FALSE del origen, aunque haya porcentaje con casilla PLQY FALSE. No se recalculó PLQY, no se generaron espectros ni se tomó la fecha de síntesis como fecha de caracterización. En Mathematica, al reevaluar inicio, estos datos están en `datosReportados`.

Los tiempos de reacción y hasta quenching tienen campos propios: no se copiaron como duración real de la inyección. La tabla aclara 5.85 s para el 24-ago-2026 y ~4.2 s para el 28-ago-2026. Sus carpetas y notebooks mantienen las rutas anteriores; la etiqueta visible se actualizó y el nombre heredado queda como alias. El 2-sep-2026 reporta 4.25 s aunque la etiqueta original diga 425ms.

Las preparaciones de Cs-oleato del 10-oct-2025 y del 3-jul-2026 se registraron como lotes nominales de 20 mL. Sus siete usos explícitos están vinculados, sin suponer volúmenes consumidos. El lote atribuido a Aleena queda como procedencia textual, porque no hay fecha o ID suficiente. La preparación de PbI2 y el tratamiento de tamices tienen tipo **Preparación de reactivo / material**. La síntesis del 16-jun-2026 tiene cinco alícuotas documentadas: 10, 20, 30, 40 y 60 s.

Revisiones principales: el 24-jun-2026 contiene dos pares temperatura/tiempo; el lote del 3-jul tiene etiqueta 030426; la síntesis del 13-jul tiene etiqueta 130723. Se usó la fecha explícita de la columna, dejando las contradicciones visibles. La emisión 415 del 15-jul se conservó literalmente. En las filas que citan otro protocolo no se rellenaron cantidades o tiempos por herencia.

La fuente TSV exacta, su SHA-256 y el informe por fila están en `Biblioteca/00_Fuentes`. Cada ficha guarda fila, etiqueta original, texto íntegro y normalización. El importador `importar_tabla.py` usa un mapeo revisado, comprueba toda la importación en un catálogo temporal, respalda antes de modificar y evita duplicados al repetir la misma tabla. Requiere la aplicación cerrada. Otra versión de la tabla necesita revisar su mapeo; no se interpreta libremente como si fuera la misma fuente.

## Respaldo y mantenimiento

El programa guarda cada cambio en SQLite y exporta la ficha a JSON/Markdown. El historial conserva versiones de la ficha; los archivos originales y el análisis manual no se reemplazan. Cada inicio crea un respaldo del catálogo. Se guardan versiones de la biblioteca Wolfram por SHA-256 y la ficha exportada anota qué versión estaba instalada.

Para un respaldo completo y consistente: cierra el programa y copia Biblioteca y Organizador a otro disco. La copia SQLite del botón no incluye los datos ni el trabajo manual. Para restaurar el catálogo desde un respaldo, con el programa cerrado, guarda primero el catálogo actual aparte y copia el respaldo deseado a `Biblioteca/catalogo.sqlite3`. Los archivos referidos deben seguir presentes. En el siguiente inicio se regeneran las fichas exportadas desde el catálogo restaurado.

No ejecutes varias instancias sobre la misma Biblioteca. El servicio interno de la ventana sólo escucha en un puerto aleatorio de 127.0.0.1; se cierra con la aplicación y no se publica en internet. Usa `--root /ruta/Biblioteca` para indicar otra Biblioteca. Para diagnóstico web explícito puedes usar `--web --port 8766`. Para detenerlo, usa Cerrar programa en la GUI o Ctrl+C en la terminal que lo inició.

Pruebas reproducibles:

```bash
python3 -m unittest discover -s Organizador/tests -v
WolframKernel -noprompt -script Organizador/tests/run.wls
```

Las pruebas HTTP necesitan permiso del sistema para abrir un puerto local. Sus datos se crean en una carpeta temporal. Las pruebas numéricas cubren pasos espectrales desiguales, interpolación de extremos, blancos, ajustes con intercepto libre y corrección de índice de refracción.

## Materiales, precursores y síntesis derivadas · 4 nov 2026

La aplicación abre en **Síntesis**. El menú lateral separa precursores, materiales preparados y referencias. **Nuevo registro** permite una síntesis libre, hot injection, Cs-oleato, precursor o preparación. Compuesto, familia, lote, proveedor y almacenamiento son editables. En **Parámetros libres** se añaden filas de nombre, valor numérico o texto, unidad y sección. Los parámetros y reactivos de un montaje siguen siendo reutilizables desde Configuración.

En una ficha pulsa **Síntesis a partir de este material** para registrar un core–shell o una reacción subsecuente. Se conserva la relación con la madre sin cambiarle identidad o fecha. En Editar ficha puedes añadir varios precursores, seleccionar una muestra o actividad de origen, y registrar cantidad, unidad y papel. El primer origen se dibuja como rama principal; todos se conservan en ficha y en el detalle. No se calculan balances de materiales generales ni conversiones masa/moles. El balance de Cs-oleato sigue siendo específico de sus lotes.

El mapa adopta el visor de ServinorteFinancial: ámbito, ramas o cronología, filtro, zoom, encajar, centrar origen y panel de detalle/buscador. El ámbito incluye descendientes y los precursores necesarios para interpretar la cadena. Una nueva medición de la misma técnica y muestra continúa por fecha la anterior; XPS, UV-Vis y cada muestra tienen ramas separadas. Se puede iniciar una rama independiente. La cronología usa días civiles, sin inventar horas; los registros sin fecha permanecen en ramas y detalle.

### Adjuntos y notebooks por caracterización

1. En **Seguimiento** registra la técnica y muestra. La técnica admite nombres propios y se ofrece en registros futuros.
2. **Adjuntar archivos** está en la cabecera y en cada actividad. También puedes arrastrarlos: la ventana conserva la app y permite elegir el seguimiento de destino. Si no existe un seguimiento, se ofrece crearlo. Si hay un formulario abierto, se conservan sus cambios y los archivos quedan preparados para adjuntar después.
3. Adjunta datos, imágenes, informes o notebooks. Las mediciones pendientes se identifican; para marcarse como completas requieren datos y un .nb. Se conserva cada original mediante copia y SHA-256.
4. **Generar .nb y gráfica** crea un paquete versionado con Grafica.nb, Metodo.wl, Grafica.svg y Manifest.json. Selecciona formato y etiquetas. El notebook es autocontenido: incorpora datos y código, además de la salida gráfica cuando hay kernel Wolfram. La app muestra la exportación del mismo gráfico; si falta FrontEnd identifica una reserva visual calculada con los mismos datos.
5. Al abrir un .nb se usa una copia editable en `wolfram/trabajo/ID_ARCHIVO/`, que nunca se sobrescribe al volver a abrirla. Adjunta esa copia para registrar una nueva versión de tus cambios. Los notebooks y analisis.wl anteriores no se regeneran ni sustituyen.

### Contrato de datos estándar

CSV UTF-8, TSV/TXT tabulado o XLSX. La primera fila debe contener cabeceras únicas y después al menos tres filas numéricas; sin unidades ni fórmulas en las celdas. En XLSX, tabla desde A1 y hoja elegible; por defecto se usa la primera. No se admiten X repetidas dentro de una serie, valores no finitos o pares incompletos.

**X compartida**: todas las columnas Y se grafican juntas y sus cabeceras se convierten en leyendas.

```csv
x,A,B,N
400,0.10,0.12,0.15
410,0.20,0.22,0.24
420,0.30,0.31,0.33
```

**Pares independientes**: cada adquisición tiene su X y su Y. Selecciona «Pares» al generar. Se aceptan pares finales completamente vacíos para series con distintas longitudes.

```csv
A_x,A_y,B_x,B_y
400,0.10,405,0.12
410,0.20,415,0.22
420,0.30,425,0.32
```

Admite coma, punto y coma o tabulador. Con punto y coma o tabulador admite coma decimal; sin separador de miles. Máximos: 32 MB por tabla, 200000 filas, 100 columnas, un millón de celdas, 40 series y 300000 puntos por notebook. Los archivos instrumentales con metadatos deben exportarse a este contrato para generar el notebook; el lector instrumental de la vista rápida anterior se conserva.

Las gráficas estándar usan `Frame -> True`, `Axes -> False`, `FrameTicks -> All`, marco y escalas negros, etiquetas negras en negrita y `PlotLegends -> Placed[nombres, {Right, Top}]`. `Frame` es la opción de ListLinePlot; no se usa la opción inexistente `Framed -> True`. Se conserva la tabla sin normalizar ni suavizar. Para otras técnicas cambia los nombres y unidades de los ejes. En PLQY se muestran puntos; el cálculo por diluciones con Rodamina B y las condiciones explícitas permanece en PLQY.

**Ayuda · formatos y ejemplos** incluye estos contratos, mensajes de validación y ejemplos CSV descargables.

## Pendientes y organización de conjuntos (6-nov-2026)

**Pendientes** reúne avisos automáticos y tareas propias. Cada entrada indica qué falta, por qué y cómo resolverlo. Puedes buscar, filtrar, crear, editar y cambiar el estado. Para «Resuelto» o «No aplica» se exige una explicación. Corregir la fuente hace desaparecer el aviso automático correspondiente; descartarlo conserva la decisión documentada. Los avisos pertenecen a la bitácora activa.

En el detalle de una tarjeta, **Organizar muestras y fechas** permite revisar etiquetas, origen, equivalencias y fechas. También está en Lista y seguimiento → Herramientas. Estas correcciones de organización se guardan aparte de los registros originales. «Equivalente a» reúne etiquetas del mismo material; «Por revisar» aparta una asociación de las ramas activas sin eliminar sus archivos. El sistema impide ciclos, incluso al combinar equivalencias y orígenes.

El mapa sigue **protocolo → productos reales → lavados/preparaciones → caracterizaciones**. La madre es la muestra sin lavar. Mediciones posteriores de una misma técnica y muestra continúan su rama. Adquisiciones de la misma fecha se reúnen con X2, X3, etc.; el botón muestra las adquisiciones y sus archivos. Si no se conoce la fecha, NoDate y el pendiente recuerdan revisar la agrupación: varias carpetas no prueban réplicas independientes. Las fechas coherentes extraídas de nombres se señalan como sugeridas; no se usa la fecha de modificación de los archivos.

Para `CsPbBr3-TMS2S-23jul26-TMS-6s-5s`, TMS2S y TMS2S #02 se reúnen bajo la madre. Ref_CsPbBr3 y el material fechado 22jul2026 quedan como asociaciones por revisar. Et-1--AC-2 y Et-15--AC-15 son los lavados identificados; `Et-1--AC-2 #2` se muestra como **Etiqueta por confirmar**, sin contarlo como tercer lavado confirmado. Un pendiente pide confirmar si es otro lavado o una repetición e identificar el tercer lavado real. No se crea una referencia ni una muestra ficticia.

**.nb** prepara y abre el notebook actual del conjunto. **Data** localiza sus fuentes. **▤ +** abre un ticket tabulado y las observaciones; **−** lo oculta. Los tres botones están abajo a la derecha. El ticket distingue datos de inventario, fechas sugeridas y resultados calculados. PL: máximo/FWHM estimados y posibles máximos secundarios; UV-Vis: banda candidata de mayor longitud de onda; TEM: tamaño ± desviación entre objetos sólo cuando existe análisis calibrado; SEM: inventario de imágenes; XPS/EDS: regiones y survey; PLQY: resultado sólo con cálculo y referencia documentados.

Cada conjunto tiene un **Conjunto.nb** y **Conjunto.json** actuales, con inventario, huellas, secciones por fuente y resultados de métodos guardados. Los notebooks manuales y las versiones anteriores se conservan. Al abrir se reúnen copias verificadas en la carpeta de trabajo; una edición existente no se reemplaza. Las imágenes se cargan bajo demanda. Las gráficas numéricas usan el marco negro, escalas, etiquetas negras/negritas y leyenda a la derecha arriba. El binario VGD se conserva y exige exportación numérica desde el programa del instrumento; no se simula su lectura.

**Reportes** presenta la selección a la izquierda y las herramientas e historial a la derecha. Filtra por búsqueda, material, técnica y fecha de síntesis o medición. El filtro conserva las selecciones y avisa de las que quedan ocultas; «Seleccionar visibles» actúa sobre las coincidencias. El PDF identifica las fechas sugeridas y los tickets de conjuntos; las figuras y observaciones respetan la selección.
