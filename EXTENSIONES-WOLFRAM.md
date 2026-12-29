# Extensiones de análisis y bitácora en PDF

En el detalle de una medición: **Subir data → Crear gráfico / análisis base → elegir técnica**. Confirma la fecha, el equipo y las condiciones. Puedes preparar un programa editable o calcular el análisis base con el motor local de Mathematica. Los protocolos sólo ofrecen fotos opcionales y su ficha; no muestran un botón .nb.

Cada conjunto tiene un notebook `Extension-<técnica>.nb`, módulos con funciones discretas en CamelCase, variables por pasos y fuentes verificadas. Al abrirlo se crea una copia de trabajo. Evalúa sus bloques en orden; ajusta los parámetros visibles, calcula y guarda el notebook. Después pulsa **Recoger resultados de Mathematica** en la aplicación. Se registran las tablas, las imágenes, el notebook calculado y una copia de la receta usada. Las versiones anteriores permanecen disponibles.

## TEM y DM3

El lector distingue las unidades de espacio real y recíproco; el nombre del archivo no decide la técnica. DM3/DM4 se convierte a TIFF manteniendo idénticos los píxeles, su tipo numérico y las escalas del dataset científico. La miniatura RGB no se usa para medir. El contraste de las vistas PNG es sólo de presentación.

Las unidades nm, µm y Å se convierten a nm/píxel; las recíprocas se expresan en nm⁻¹/píxel. Como en Dimensions and Units de Gwyddion, una imagen sin metadatos suficientes requiere declarar la escala o marcar dos extremos de una barra y su longitud. No se deduce una escala de la resolución del archivo.

Un notebook TEM puede contener todo el conjunto: selecciona una imagen en su lista. Cada imagen conserva su propia calibración. Marca una ROI que excluya barra, texto y agregados; selecciona campo claro u oscuro y ajusta umbral, filtro, área mínima/máxima y sustracción de fondo. Se permite excluir objetos por su ID. El análisis usa el rectángulo orientado mínimo y muestra sus cuatro vértices sobre la imagen.

Se registra ancho, largo, rectangularidad y clasificación de la **proyección**. Una mayoría cuadrada utiliza el lado medio; las demás poblaciones muestran ancho y largo. La desviación es muestral entre objetos. La curva gaussiana estima media y desviación por momentos; con un solo objeto no se inventa una desviación ni un ajuste. Revisa visualmente la segmentación y el solapamiento: una proyección cuadrada no prueba por sí sola una geometría cúbica 3D.

## SAED

1. Selecciona el patrón y confirma el origen 000. El centro brillante sugerido puede fallar por beam stop o saturación.
2. Confirma las escalas X e Y en nm⁻¹/píxel, o mide una barra de longitud recíproca conocida.
3. Confirma si son anillos o puntos. La clasificación automática y la detección de puntos son sugerencias.
4. Selecciona un anillo/punto y pulsa Calcular. El ajuste radial local es opcional en anillos isotrópicos.
5. Revisa radio, g, d y coincidencias de la tabla PCPDF; elige y acepta cada plano. Se pueden editar y eliminar.
6. Guarda tabla e imagen indexada. Cambiar escala u origen exige volver a seleccionar los planos.

Se usa **g = 1/d; d[Å] = 10/g[nm⁻¹]**, sin factor 2π. Para píxeles anisótropos se utilizan ambos ejes y el anillo se dibuja como elipse. El error es `100 |d medido − d referencia| / d referencia`. Las etiquetas tienen fondo blanco y los anillos son amarillos. Las filas dudosas del ODS se señalan para revisión y no se corrigen automáticamente. Una sola distancia no identifica una fase ni un eje de zona.

## XPS

Adjunta survey, C1s y regiones de alta resolución del mismo conjunto. Los VGD se conservan, pero deben exportarse desde el programa del instrumento a CSV/XLSX: no se interpretan como texto. La exportación instrumental usada en el laboratorio admite energía de enlace en columna 2 e intensidad corregida en columna 5; también se admiten tablas estándar X/Y.

La referencia local, tomada de `XPS_Carbon_correction.nb`, es **C1s = 284.6 eV**. En el panel selecciona la fuente C1s, sugiere su máximo, revísalo y confirma. El desplazamiento común se calcula como referencia menos pico medido; no se presupone ±10 eV. Marca «ya corregido» para evitar aplicarlo de nuevo. Se exportan también todas las regiones corregidas en una tabla común.

Selecciona la región que ajustarás y sólo los componentes respaldados por evidencia. Los centros, anchuras, separaciones y razones de área son editables. Se ofrecen Gaussiano, pseudo-Voigt y Voigt exacto; fondo Shirley iterativo fijo, lineal o ninguno; inicios múltiples y pesos uniformes/Poisson. Cada doblete enlaza anchuras, separación y razón de áreas. La tabla distingue el parámetro de anchura de la FWHM total Voigt. Se conservan residuos, SSE y AIC.

Los rangos de CsPbBr3, PbBr2, PbS y derivados son hipótesis iniciales basadas en literatura, no asignaciones automáticas. Especies oxidadas pueden solaparse. Contrasta Pb con S, Br, Cs y O; inspecciona residuos, cotas y estabilidad frente al número de componentes. Las áreas de una región no equivalen a porcentajes atómicos. Las fuentes se guardan dentro del paquete en `Referencias-Wolfram.json`.

## UV-Vis, PL y PLQY

CSV de X compartida: primera fila `x,A,B`; después filas numéricas completas, por ejemplo `400,0.10,0.12`. Pares independientes: `A_x,A_y,B_x,B_y`. Las exportaciones UV con doble encabezado `nombre,,nombre,` / `Wavelength,Abs,Wavelength,Abs` se detectan como pares. SSM conserva cada serie de PL. No se ejecutan cadenas del archivo como código, ni se normaliza o suaviza automáticamente.

PLQY reutiliza `SumRange` y la relación de pendientes de `Bitacora-V2.nb`. Referencia fijada: **Rodamina B-21ago26-27ago (20 scans)**, excitación 400 nm, 13 ms y EtOH 99.98 %, según el notebook. Φ=0.49 y los índices 1.375/1.36 son valores heredados editables, dependientes de las condiciones. No se divide automáticamente por el número de scans.

En el notebook debes emparejar explícitamente cada dilución UV con su PL, para muestra y referencia, y confirmar blancos y condiciones comparables. El mapeo no se deduce del orden de archivos. Hay que disponer de tres absorbancias distintas por grupo, positivas y ≤0.10; las áreas corregidas y las pendientes deben ser positivas. Se guarda intercepto libre, R², residuos y advertencias; un resultado >100 % no se recorta. La integración por trapecios es una alternativa explícita, distinta de SumRange.

## Reportes y diagramas

Reportes ofrece por defecto un PDF 16:9 de diapositivas: portada institucional sencilla, protocolo y parámetros, fechas/equipo/condiciones a la izquierda, imágenes individuales a la derecha, timeline vectorial y resumen final. La selección de mediciones y figuras se conserva en el inventario. Los mapas extensos añaden páginas de detalle con sus ancestros para que las etiquetas sigan siendo legibles. El paquete ZIP contiene LaTeX, figuras, diagramas e inventario. También se puede exportar el timeline desde el mapa.

## Conjunto del 23 de julio

Se incorporaron 24 DM3 de `Mariana Verano (jul-ago 2026)/TEM-SAED-CsPbBr3-TMS-23-07-26`: 23 TEM y un SAED. `…_SAED.dm3` está en espacio real (nm); el patrón recíproco es `…_SAED_1.dm3` (0.018641483038663864 nm⁻¹/píxel). FEI Tecnai, 300 kV según metadatos. La fecha interna `10/12/2026` conserva NoDate hasta confirmar el formato. También queda pendiente confirmar qué lavado o alícuota se depositó en la rejilla.

«Et-1--AC-2 #2» se confirmó como lavado etil acetato:acetona 1:2. Las etiquetas PL heredadas que contienen 22jul26 requieren contrastar su asociación antes de conclusiones. No se generó un porcentaje PLQY, una asignación de fase ni una estadística de población TEM sin esa revisión.

## Accesos directos XPS y TEM/SAED — 10 de noviembre de 2026

**Métodos** muestra al principio tres tarjetas: **Survey / Deconvolución XPS**, **TEM / SAED · Anillos y puntos** y **TEM · Tamaño de partículas**. Además hay una pestaña **SAED · Anillos y puntos** con el recorrido de selección. Los programas abren sus controles en una ventana de Mathematica.

Para XPS pulsa **Abrir programa XPS**, elige la síntesis y su seguimiento XPS y **Abrir programa en Mathematica**. Puedes abrirlo aunque todavía no haya CSV adjuntos. En el notebook pulsa el botón grande **Iniciar deconvolución XPS** y luego **Cargar panel**. Si faltan datos, usa **Seleccionar archivos** para elegir C1s y las regiones CSV/XLSX/TXT exportadas del equipo. VGD conserva su requisito de exportación numérica.

El panel permite seleccionar la fuente C1s y sugerir su máximo, confirmar la referencia y si los datos ya están corregidos. Después elige región/archivo e intervalo, añade o quita componentes y edita sus centros, anchuras, separación y razón de áreas. Perfil, fondo, pesos y arranques se cambian en controles; no es necesario editar una celda para ajustar estos parámetros. El resultado incluye las curvas, los residuos y la tabla.

Para difracción pulsa **Abrir selector de anillos**, elige la síntesis del 23 de julio, su seguimiento SAED y `…_SAED_1.dm3`. La app prepara la copia TIFF con su calibración. En Mathematica: **Iniciar selección de anillos y puntos → Cargar panel → Definir 000 → Confirmar escala → Seleccionar anillo / punto → Calcular → elegir coincidencia → Aceptar plano**. Puedes repetir, editar y eliminar. El tamaño de vista y el contraste gamma sólo cambian la visualización; no cambian píxeles originales ni calibración. Gamma queda documentada al exportar.

Tras guardar, vuelve a **Métodos → el mismo programa y medición → Recoger resultados**. Las fuentes seleccionadas dentro de Mathematica se copian por sesión, se verifican con SHA-256 y se adjuntan al seguimiento junto con sus resultados. Cambiar una fuente después de calcular impide recogerla como si fuera la misma versión.

**Sin vincular** abre un programa independiente en `Biblioteca/06_Programas`. Sus resultados no se asignan automáticamente a una síntesis: elige una medición al abrir si necesitas guardarlos directamente en su timeline. Para DM3 utiliza el seguimiento registrado; el selector de imágenes de Mathematica acepta TIFF/PNG/JPEG.


## Survey XPS: registro preliminar rápido

En **Métodos → Survey / Deconvolución XPS → Abrir programa XPS**, selecciona el seguimiento. En Mathematica pulsa **Iniciar deconvolución XPS → Seleccionar archivos → Cargar panel**. Incluye Survey y C1s de la misma adquisición; admite CSV, TXT, TSV y XLSX instrumental. La ventana detecta el Survey por el nombre o el intervalo energético, y ofrece cambiar entre **Survey preliminar** y **Región de alta resolución**.

Confirma el C1s medido, la referencia local de 284.6 eV y si ya está corregido; no se impone un corrimiento fijo de 10 eV. Pulsa **Proponer picos y crear vista preliminar**. Sólo se proponen máximos observados en ventanas orientativas; puedes cambiar nombre, centro y FWHM, desactivar, eliminar o añadir familias. **Actualizar vista** recalcula las áreas no negativas. **Refinar centros +/-0.2 eV** permite ese margen alrededor de los centros editados, con FWHM libre o fija. Un ajuste que no mejora conserva la vista anterior e informa la situación. Se exportan curvas, fondo, residuos y tabla; guarda y pulsa **Recoger resultados** en la bitácora.

El Survey ofrece envolventes exploratorias gaussianas con dobletes enlazados donde corresponde. No determina por sí solo estados químicos, fases ni porcentajes atómicos: S 2p/Cs 4p puede solaparse y pueden aparecer líneas Auger. Para PbS, CsPbBr3, PbBr2 y derivados, usa las regiones de alta resolución con componentes, Voigt/pseudo-Voigt, FWHM y fondo editables. Las ventanas y referencias se guardan en Catalogo-XPS.json junto a cada versión.

Los datos XPS originales del 23 de julio incluyen VGD; deben exportarse a CSV/XLSX para calcular. El programa ya puede abrirse y seleccionar esa exportación después. No se reutilizan espectros de referencia de origen por confirmar como si fueran de la muestra madre.

La app acepta directamente los DM3 registrados y prepara internamente el TIFF científico con su escala. En esta instalación Wolfram 15 no anuncia DM3 entre sus formatos de importación; la adaptación permite analizarlos sin modificar los originales. No se usa la miniatura RGB ni el nombre del archivo para inferir si es TEM o SAED.


## Actualización del 11 de noviembre: equipos, VGD y selección de anillos

Añadir seguimiento → Caracterización muestra el tipo de técnica y los equipos correspondientes. UV-Vis incluye Cary 5000 y JASCO V-700; PL incluye SILVER-NOVA TE y FLS1000. FTIR, TEM/SAED y SEM tienen sus equipos registrados. PLQY permite marcar instrumentos UV-Vis y PL en una misma adquisición. Se pueden registrar equipos adicionales por técnica. Fuente de excitación, potencia con unidad y régimen/pulsos son opcionales para PL y PLQY; se guardan con la medición y pasan a los reportes.

Repetir en otra fecha mantiene la muestra y continúa la técnica en su rama temporal. Cada adquisición conserva sus archivos y equipos. Elegir otra técnica no la anida debajo de la medición anterior de una técnica distinta. Los equipos de catálogo no se asignan retrospectivamente a mediciones históricas.

El programa XPS carga los VGD espectrales de la medición seleccionada. Se adaptan con vgd-reader 0.1.0 y olefile 0.47 a CSV de dos columnas: energía de enlace y cuentas originales. Se conservan VGD, huellas, metadatos y receta; no se aplica una normalización temporal ni corrección de carbono oculta. El lector actual admite VGD espectrales unidimensionales con energía Al Kα verificable; otros formatos requieren exportación desde Avantage. Los VGD de imágenes X/Y no son espectros y permanecen como adjuntos. En EtAc 1:2 se verificaron ocho espectros y dos imágenes VGD. La pareja VGD/XLSX de referencia coincide en energía y cuentas con error máximo inferior a 10⁻⁸; esta comprobación no reasigna la referencia a otra muestra.

En SAED, tras confirmar 000 y escala, Seleccionar anillo / punto permite dibujar el círculo de inmediato con un clic. Seleccionar N puntos ajusta el círculo usando los puntos marcados. Con centro fijo conserva 000; con centro libre exige tres puntos distintos no colineales, muestra el centro y el residuo, y conserva 000 por separado. Se pueden quitar puntos y deshacer. Adoptar centro ajustado como 000 es una acción explícita que reinicia los planos anteriores. El ajuste se hace en coordenadas físicas y contempla píxeles anisótropos; por ello una circunferencia física puede aparecer elíptica en la imagen. Los arcos cortos o mal condicionados se señalan.

La herramienta **Trazar geometría** permite además medir segmentos y círculos sin añadirlos a la lista de planos indexados. **Línea · 2 puntos** dibuja el segmento entre los dos clics y calcula su longitud en píxeles, `g` en nm⁻¹ y `d` en Å usando las escalas X/Y confirmadas. **Círculo ajustado · 3 o más puntos** ajusta un círculo de centro libre por mínimos cuadrados en coordenadas recíprocas físicas; muestra centro, radio equivalente y residuo RMS. El círculo se representa como elipse en pantalla cuando las escalas por píxel difieren. Añade más puntos si el arco es corto o el ajuste es sensible, y pulsa **Aceptar trazo** para conservarlo en la imagen. Estas geometrías permanecen separadas de los planos y sus coincidencias PCPDF.

El botón **Guardar una copia PNG en otra carpeta** es opcional. Actívalo, pulsa **Elegir carpeta…** y después guarda la tabla/imagen indexada; el PNG adicional incluye los planos y geometrías aceptados. Si cambias las escalas, los trazos guardados se limpian para evitar mezclar medidas calculadas con calibraciones distintas. El guardado normal de los resultados sigue en la carpeta de salida del análisis.

TEM utiliza Method → "Cluster" para Otsu. La ROI amarilla tiene transparencia ajustable. Contraste, brillo, gamma y ecualización se aplican a la vista y la segmentación y quedan guardados en Procesamiento; no modifican el original. Restablecer contraste vuelve al ajuste neutro. Revisa polaridad, objetos unidos, ROI y esquinas antes de utilizar las estadísticas.

Al pulsar .nb en una tarjeta XPS/TEM/SAED se solicita la versión actual del programa, sin sobrescribir copias editadas anteriores. Los programas antiguos permanecen identificados como versiones anteriores. Si tienes abierto un notebook de antes de esta actualización, cierra esa ventana y abre el programa más reciente desde la bitácora para cargar los módulos corregidos.
