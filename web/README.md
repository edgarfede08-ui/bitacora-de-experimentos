# Interfaz del organizador

Aplicación local integrada en GTK/WebKit. No requiere un proceso de compilación ni dependencias de JavaScript adicionales. `index.html` carga los archivos locales en orden con `defer`; `app.py` permite únicamente esos recursos.

## Responsabilidades

| Archivo | Responsabilidad |
| --- | --- |
| `app.js` | Estado compartido, API autenticada, diálogos y exportaciones nativas. |
| `shell.js` | Pestañas, selector de bitácora, tabla y seguimiento detallado. |
| `forms.js` | Formulario de síntesis por apartados y creación desde montajes. |
| `materials.js` | Editores de reactivos, unidades, parámetros libres y precursores. |
| `records.js` | Ficha, recursos, muestras, archivos, genealogía y bitácora Wolfram. |
| `characterizations.js` | Línea temporal de una selección, adjuntos, arrastre, notebooks y vistas previas. |
| `analysis.js` | Espectros, estilos individuales y cálculo PLQY. |
| `configuration.js` | Bitácoras, parámetros, catálogos, plantillas y estilos. |
| `map.js` | Visor Archify aislado a la selección y comunicación validada con su iframe. |
| `map_bridge.js` | Tarjetas, notas temporales, botones, gestos y cámara del SVG. |
| `canvas_frame.css` | Estilos del lienzo autocontenido. |
| `registration.js` | Añadir actividades, procedencia y plantillas. |
| `calendar.js` | Calendario de fechas experimentales por bitácora y agenda diaria. |
| `methods.js` | Laboratorio de métodos, ROI/calibración de imagen e historial de ajustes. |
| `reporting.js` | Selección de fichas, eventos y figuras, y acceso a PDF/LaTeX/ZIP. |
| `help.js` | Formatos de datos y ejemplos descargables. |
| `style.css` | Estilos del contenedor, formularios y vistas detalladas. |

El diseño toma las tarjetas y ramas de las imágenes de ServinorteFinancial y conserva su lista y seguimiento como apartado secundario. Se conserva el servidor Python existente para no cambiar el catálogo ni la lógica científica.

## Reglas de navegación

- El inicio es `map`, en la última síntesis **creada** de la bitácora activa. La fecha experimental no sustituye la fecha de creación para escogerla. El selector cambia de bitácora y las pestañas cambian de apartado.
- `mapRecord` identifica la raíz visible, independientemente de la selección de tarjeta. `scope: "branch"` incluye la síntesis y descendientes, sin sus ancestros ni registros ajenos. Los ámbitos `record` y `lineage` quedan para compatibilidad.
- `tracking_map.py` proyecta las muestras como etiquetas de sus síntesis o preparaciones y redirige las aristas visuales. Las fichas originales y los IDs científicos permanecen intactos. Cuando un precursor secundario es la raíz seleccionada, se muestra su relación documentada como origen visible.
- Archify calcula las dimensiones y conexiones. Las extensiones optativas de tamaño se documentan en `vendor/archify/LOCAL-CHANGES.md`. `canvas_html.py` extrae el SVG y aplica una CSP sin red ni unsafe-eval. `map_bridge.js` incorpora tarjetas HTML/SVG con texto seguro, botones y gestos.
- El seguimiento de estados guía la apertura del análisis y la localización de datos; conserva los notebooks adjuntos como archivos del registro. El contenedor valida ventana emisora, generación de vista y nodo antes de una acción. Las notas sólo son popups temporales, sin duplicados persistentes.
- `journals.py` guarda nombre, paleta, fondo, bordes, bitácora activa y pertenencia de registros en tablas separadas. Las fichas existentes pertenecen a Mi Bitácora 2026 sin reescribirse. Las nuevas reciben pertenencia dentro de la misma transacción. Mover registros conserva sus archivos e historial.
- `canvas_layout.py` guarda posiciones y cámara bajo una clave de bitácora/raíz/modo. Los mensajes de un visor anterior no pueden sobrescribir la disposición del siguiente. Arrastrar no cambia padres ni muestras.
- `registration.py` guarda registro, plantilla, tipo personalizado e identificador idempotente de solicitud en una sola transacción. Se rechazan revisiones de plantilla y bitácoras activas obsoletas.
- La tabla detallada y el separador de seguimiento siguen disponibles. `viewHost()` dirige las herramientas al panel correcto. Los formularios pendientes se protegen al navegar y F5 no sustituye un diálogo abierto.
- `receiveNativeDrop()` sigue siendo la entrada de GTK para adjuntos; la protección impide que un TXT sustituya la app.

## Verificación

`tests/ui_canvas.js` comprueba el flujo dentro de la ventana propia, con una biblioteca temporal vacía; `tests/canvas_gestures.js` comprueba eventos de puntero sobre el SVG del visor. `smoke_ui.py` toma capturas de tamaño normal y 760 × 560. `--self-test-ui` rechaza bibliotecas existentes. El arranque de producción no ejecuta pruebas.

Los casos Python incluyen bitácoras, aislamiento, asignaciones atómicas, formatos, datos, notebooks, archivos, cronología y API privada. `test_journals_cards.py` cubre la proyección de tarjetas y la persistencia sin reescribir fichas; `test_http.py` verifica la apertura de ubicaciones mediante sustitutos de las acciones nativas, sin abrir aplicaciones ajenas durante la prueba.

## Motores científicos y reportes · 5 nov 2026

`metodos/` es un programa CLI independiente. `methods_service.py` verifica fuentes registradas, ejecuta el proceso con límites, comprueba revisiones/hashes y adjunta el paquete de forma atómica. El historial se obtiene por ID de paquete y manifiesto, sin inferir versiones de nombres repetidos. `metodos/xps.py` contiene el ajuste con restricciones; `ftir.py`, la conversión/línea base/bandas; `particles.py`, la generación y ejecución de código Wolfram; `rendering.py`, las figuras y notebooks.

`reports.py` valida la selección, convierte figuras locales, escapa texto y compila XeLaTeX sin shell escape. Guarda reportes en `04_Reportes`, con PDF, TeX, ZIP y fuentes. Los endpoints mantienen autenticación y los trabajos largos impiden cerrar la ventana durante una escritura. `theme.py` aplica una migración visual única a paletas y configuración, sin reescribir fichas.

Al abrir un notebook, `working_notebook` reúne los archivos del mismo paquete en una carpeta de trabajo, verifica las copias y no sobreescribe ediciones. Esto permite evaluar las imágenes y ejecutar el motor separado con sus fuentes relativas. Los límites e interpretación científica se documentan en `../METODOS.md`.
