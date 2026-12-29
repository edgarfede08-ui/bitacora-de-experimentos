# Métodos, calendario y reportes

La aplicación conserva **Mi Bitácora 2026** y abre su última síntesis creada. El tema general usa verde claro y verde oscuro. Las pestañas **Calendario**, **Métodos** y **Reportes** reúnen las funciones nuevas; el mapa, los adjuntos y las plantillas siguen disponibles.

## Calendario

El mes reúne las fechas registradas de síntesis, preparaciones, purificaciones y mediciones. Selecciona un día para ver sus actividades o registrar una nueva en esa fecha. Cada entrada abre su seguimiento. No se asignan fechas a los históricos desconocidos ni se interpretan como horas de medición las fechas de carga de archivos. El calendario cambia con la bitácora activa.

## Flujo de análisis

1. Registra la caracterización y adjunta sus datos originales.
2. Abre **Métodos**, elige técnica, síntesis, seguimiento y archivo.
3. Confirma formato, unidades, calibración y parámetros. Ejecuta el método.
4. Revisa gráfica, residuos, tablas y observaciones antes de interpretar.
5. **Abrir .nb** abre una copia de trabajo en Mathematica. **Ver resultados en carpeta** reúne el paquete completo: fuentes, resultados, notebook, método, petición y motor reproducible. Las ediciones de trabajo no reemplazan los adjuntos originales.

**Análisis guardados de este seguimiento** permite abrir versiones anteriores y cargar sus parámetros y fuentes. Cargar una receta no reemplaza el resultado anterior: una nueva ejecución guarda otra versión.

Los motores numéricos son programas Python separados de la interfaz. La segmentación TEM/SEM ejecuta comandos Wolfram. Cuando se solicita evaluar el notebook, la imagen se exporta del gráfico Wolfram; si la exportación falla, se identifica la figura de Python. No se ejecuta código procedente de las tablas o de notebooks adjuntados.

Cada ejecución genera una versión: `Resultado.json`, tablas CSV, `Grafica.nb`, `Metodo.wl`, figuras SVG/PNG/PDF, `Manifest.json`, referencias, versiones de dependencias y `Motor-reproducible.zip`. Los datos fuente se verifican con SHA-256. Un análisis fallido no guarda un paquete parcial. Una ficha que cambia durante el cálculo exige repetirlo para confirmar sus fuentes.

## Formatos de entrada

CSV, TXT, TSV o XLSX: cabecera en la primera fila, sin fórmulas, unidades en celdas numéricas, títulos previos o celdas combinadas. Coma, punto y coma o tabulador; el punto y coma/tabulador también admite coma decimal. No usar separadores de miles. Las X deben ser finitas y únicas dentro de cada serie. Las réplicas ocupan columnas diferentes.

**X compartida**:

```csv
x,A,B
400,0.12,0.14
410,0.16,0.17
420,0.13,0.15
```

**Pares independientes**:

```csv
A_x,A_y,B_x,B_y
400,0.12,402,0.14
410,0.16,412,0.17
420,0.13,422,0.15
```

El texto de las cabeceras nombra las curvas. Las tablas instrumentales con metadatos se exportan primero a este contrato, conservando el original adjunto. Los ejemplos sólo ilustran el formato, no valores recomendados de una muestra.

### UV-Vis y PL

Una o varias fuentes de la misma caracterización, hasta 40 curvas. La longitud de onda se declara en nm. No se normaliza por defecto. Si se elige normalización por máximo o área, queda registrada; no usar una PL normalizada para calcular PLQY. Los nombres de series, ejes y título son editables. El estilo usa marco negro completo, escalas y etiquetas negras en negrita, leyenda superior derecha y curvas verdes.

### PLQY con Rodamina B

Dos series de **absorbancia en λexc frente a área PL corregida**: muestra primero, referencia después. El formato compartido es `x,Muestra,RodaminaB`; cuando las absorbancias difieren, usar `Muestra_x,Muestra_y,RodaminaB_x,RodaminaB_y`.

Se necesitan al menos tres diluciones por serie, absorbancias positivas ≤0.10 y áreas positivas. Se ajustan rectas con intercepto libre y se calcula:

`Φmuestra = Φreferencia × pendiente_muestra / pendiente_referencia × (n_muestra / n_referencia)²`

Φ de Rodamina B, índices, solventes, temperatura, excitación y fuente se declaran cada vez; **no se propone un Φ universal**. El error mostrado sólo incluye las pendientes, no incertidumbre de la referencia, calibración o índices. Los datos de emisión deben tener corrección espectral y blanco adecuados. El flujo detallado de PLQY anterior sigue disponible para enlazar UV-Vis e integrar PL por dilución. Criterios basados en la [guía fotofísica de RSC](https://doi.org/10.1039/D5DT02095F).

## XPS para PbS QDs, CsPbBr3 y CsPbBr3/PbS

Se ajustan regiones de alta resolución, no el survey completo. `x` es **energía de enlace en eV**; la señal se declara como cuentas, CPS o unidades arbitrarias. El eje visual se muestra decreciente. No se convierte automáticamente energía cinética ni se presupone una referencia C 1s.

Selecciona el material propuesto y la región. Añade sólo componentes con justificación física/química; sus nombres son hipótesis del analista. Pb metálico no forma parte automática del modelo CsPbBr3/PbS. Los centros y cotas son explícitos. La app enlaza [NIST SRD 20](https://srdata.nist.gov/xps/) para consultar las energías y fuentes: **no contiene una copia completa de NIST ni identifica fases mediante una búsqueda automática**.

| Región | Separación inicial editable (eV) | Razón de áreas débil/fuerte |
| --- | ---: | ---: |
| Pb 4f | 4.87 | 0.75 |
| S 2p | 1.16 | 0.50 |
| Br 3d | 1.04 | 2/3 |
| Cs 3d | 14.0 | 2/3 |
| C 1s / O 1s | Singlete | 0 |

Las separaciones orientativas proceden de las páginas técnicas de [Pb](https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/other-metal/lead.html), [S](https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/non-metal/sulfur.html), [Br](https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/halogen/bromine.html) y [Cs](https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/alkali-metal/cesium.html). Las razones usan degeneración 2j+1; son de áreas, no de alturas. Verifica los valores para tu material y equipo.

### Opciones del ajuste

- Voigt real, pseudo-Voigt como suma, Gaussiano o Lorentziano, con áreas no negativas. Los miembros de un doblete comparten FWHM y forma. La FWHM de Voigt se parametriza mediante su anchura real a media altura.
- En Voigt, η expresa la proporción entre anchuras Lorentziana y Gaussiana de la convolución; en pseudo-Voigt es el peso de la suma de perfiles normalizados. No son parámetros intercambiables entre programas.
- Fondo ninguno, lineal o Shirley iterativo con integral positiva y amortiguación. Los extremos se promedian y se guardan. El fondo se calcula antes del ajuste; su incertidumbre no se incluye en la covarianza.
- Cotas y centros por especie, cota instrumental de FWHM opcional y hasta seis componentes químicos. Fijar mínimo=máximo fija un parámetro. No hay una FWHM universal ni se fuerza una especie adicional para mejorar R².
- Optimización con cotas, múltiples arranques reproducibles y pérdidas cuadrática, Soft L1 o Huber. Poisson se permite únicamente para cuentas sin normalizar, no CPS.
- Se guardan señal original, fondo, componentes, ajuste total y residuos. Incluye RMSE, R², rango/condición del Jacobiano y parámetros que alcanzan cotas. AIC/BIC se ofrecen con pérdida cuadrática, para comparar modelos sobre los mismos datos y condiciones; no seleccionan fases automáticamente.
- Los errores estándar son aproximaciones locales condicionadas al modelo. No se publican cuando el Jacobiano no es fiable o se usa pérdida robusta. El bootstrap opcional es exploratorio: residuos centrados para pesos uniformes o simulación Poisson para cuentas; no incorpora incertidumbre de calibración/fondo.

La [guía de Major et al.](https://doi.org/10.1116/6.0000377) sustenta la elección revisable de perfiles y restricciones. El [trabajo de Shirley](https://doi.org/10.1103/PhysRevB.5.4709) es la referencia del fondo integral. Las áreas relativas de una región **no son porcentajes atómicos**, y la presencia de componentes compatibles con CsPbBr3/PbS no demuestra por sí sola una estructura core–shell. Para cuantificación elemental hacen falta factores de sensibilidad y condiciones instrumentales; el programa no los inventa. El método ajusta picos espectrales; no invierte una función instrumental desconocida.

## Tamaño de partícula TEM / SEM

Usa PNG, JPEG, BMP o TIFF de un solo plano. Declara nm/píxel con su fuente o marca una barra de longitud conocida. Arrastra una ROI y excluye texto/barra de escala. Sus coordenadas parten de la esquina superior izquierda; los centroides de salida usan el sistema Wolfram, con origen inferior izquierdo dentro de la ROI.

El método Wolfram aplica conversión a escala de grises, polaridad, filtro Gaussiano opcional, umbral Otsu o manual, relleno y componentes. Watershed es opcional para objetos unidos; revisa sobresegmentación. Se filtra por área, circularidad, borde y exclusiones por ID. Cambiar umbral/ROI puede cambiar esos IDs: revisar las exclusiones en cada segmentación.

Se guardan máscara, superposición numerada, tabla e histograma. El diámetro principal es **equivalente de disco proyectado 2D**; los ejes son los de la elipse ajustada. No se afirma que un agregado sea una partícula ni se determina automáticamente espesor de shell o tamaño cristalográfico. La calibración, contraste y selección de campos afectan la distribución. Referencia: [ComponentMeasurements y morfología de Wolfram](https://reference.wolfram.com/language/ref/ComponentMeasurements.html).

## FTIR

Declara absorbancia, %T o transmitancia fraccional. La conversión usa `A = −log10(T)` y rechaza T≤0 sin recortarla. Puede aplicar fondo lineal o ALS, con parámetros guardados. ALS requiere una malla aproximadamente uniforme. Savitzky–Golay opcional sólo modifica la señal para detectar bandas; la señal corregida original permanece disponible.

Las bandas se detectan mediante prominencia y separación. La anchura reportada es a **media prominencia**, no FWHM de una banda deconvolucionada. No se asignan enlaces/moléculas automáticamente. Consulta espectros y condiciones en [NIST WebBook](https://webbook.nist.gov/chemistry/); la implementación ALS y sus parámetros se documentan en la [guía pública de USGS](https://pubs.usgs.gov/publication/ofr20251038/full).

## Reportes LaTeX

En **Reportes** selecciona registros y sus seguimientos; elige las versiones de figura. Por defecto se propone la última previsualización por actividad. Puedes añadir imágenes originales. El PDF contiene fichas, reactivos/parámetros, observaciones, figuras, resultados de métodos seleccionados, referencias y trazabilidad. No incorpora automáticamente otras síntesis de la biblioteca.

Se generan `Reporte.pdf`, `Reporte.tex`, `Fuentes.json` y `Reporte.zip` con las figuras. Puedes abrir PDF/TeX, ver la carpeta o exportar el ZIP. LaTeX funciona localmente con XeLaTeX y sin shell escape. Los textos se escapan; no se interpreta como código LaTeX el contenido de una nota.

## Motor independiente y mantenimiento

El motor puede usarse fuera de la GUI mediante `python -m metodos Peticion.json salida`. El paquete reproducible contiene su código; abre la carpeta de trabajo, extrae `Motor-reproducible.zip` allí y usa las fuentes relativas de `Peticion.json`. `Entorno.json` registra versiones. WolframKernel es necesario para segmentación y evaluación de notebooks; NumPy/SciPy/Matplotlib para cálculo; XeLaTeX y CairoSVG para reportes.

El programa conserva respaldos previos y evidencia de validación. No elimina datos, notebooks manuales o respaldos al limpiar archivos temporales. La validación con señales/imágenes sintéticas comprueba funcionamiento y recuperación matemática; la interpretación científica debe revisarse con tus datos instrumentales reales y referencias adecuadas.
