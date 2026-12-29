# Aplicación de escritorio

Abre **Bitácora de experimentos** desde el icono del escritorio de esta computadora. El acceso directo instalado es:

`/home/usuario/Escritorio/Bitacora-experimentos.desktop`

El programa abre una ventana propia de GTK/WebKit. Python sigue administrando SQLite, archivos, copias, análisis y notebooks. La interfaz está integrada en la ventana; no necesitas abrir una dirección en el navegador. El servicio interno escucha en un puerto aleatorio de 127.0.0.1 y se cierra con la ventana.

## Uso diario

- **Ventana completa**: doble clic en el icono.
- **Configuración**: abre parámetros, catálogos de reactivos y unidades, síntesis base y estilos de gráficas. El modo compacto y su acción del acceso directo se retiraron el 28-oct-2026.
- **Importar archivos**: Añadir archivos → seleccionar seguimiento → Seleccionar archivos. Puedes elegir archivos de cualquier carpeta de esta computadora; sólo se copian los que selecciones en el diálogo nativo. Ya no necesitas escribir rutas ni convertir archivos grandes a base64.
- **Exportar**: los botones abren Guardar como. Si eliges un archivo existente se solicita confirmación. Las exportaciones no pueden sustituir archivos dentro de Biblioteca ni el código de Organizador.
- **Cerrar**: usa el botón de la ventana o Cerrar programa. Se advierte si hay un formulario con cambios. No se cierra durante una operación de archivos. El servidor y el bloqueo de Biblioteca se liberan al salir.

Se utiliza la misma Biblioteca existente; no hay que importar de nuevo los experimentos. Un bloqueo impide ejecutar dos instancias nuevas sobre la misma Biblioteca. Si ya la tienes abierta, cambia a esa ventana o ciérrala antes de abrir otra.

## Arranque alternativo

```bash
bash '/home/usuario/Documentos/Doctorado/Experimentos/Abrir organizador.sh'
```

El modo navegador queda disponible únicamente de forma explícita para diagnóstico:

```bash
bash '/home/usuario/Documentos/Doctorado/Experimentos/Abrir organizador.sh' --web
```

## Instalación y mantenimiento

La instalación de esta computadora reutiliza GTK 3 y WebKit2 4.1, que ya estaban presentes. Las dependencias Python están aisladas en `Organizador/.venv` y fijadas en `requirements-desktop.txt`. No se instalaron paquetes Python globales ni se modificaron las preferencias del navegador.

Para reconstruir el entorno en esta misma computadora, con la aplicación cerrada:

```bash
cd '/home/usuario/Documentos/Doctorado/Experimentos'
python3 -m venv --without-pip --system-site-packages Organizador/.venv
python3 -m pip --python Organizador/.venv/bin/python install -r Organizador/requirements-desktop.txt
```

En otra computadora Linux deben estar instalados Python, PyGObject, GTK 3 y WebKit2 4.1. El entorno virtual no debe copiarse entre sistemas operativos. El acceso directo contiene rutas absolutas: si mueves esta carpeta, actualiza Exec, Icon y Path en la entrada de escritorio.

Los errores técnicos se registran en `Organizador/logs/desktop.log`. El análisis de fallos y las validaciones de esta entrega están en `Organizador/REVISION-CODIGO.md`.

## Respaldo

El botón de respaldo copia **sólo el catálogo SQLite**. Para respaldar todos los datos, cierra la aplicación y copia Biblioteca completa, incluyendo datos, análisis manual, notebooks y gráficos. Conserva también el código de Organizador y los originales históricos mientras dependas de sus notebooks antiguos.

## Pruebas

```bash
python3 -m unittest discover -s Organizador/tests -v
WolframKernel -noprompt -script Organizador/tests/run.wls
```

La prueba de interfaz utiliza una Biblioteca temporal vacía. Nunca debe hacerse sobre los experimentos reales:

```bash
BITACORA_QA_DIR="$(mktemp -d)"
bash 'Abrir organizador.sh' --root "$BITACORA_QA_DIR" --smoke-test /tmp/bitacora-qa.json --self-test-ui
```

Estas pruebas necesitan acceso a la sesión gráfica y a un puerto local. La ventana de prueba se cierra automáticamente.

El mapa Archify funciona localmente con Node.js 18 o posterior, sin descargar librerías ni enviar datos a internet. Se utiliza el mismo motor 3.2.0 incorporado en Servinorte Financial, con sus licencias y adaptación de fechas en español conservadas. Si cambia la ubicación de Node, puede indicarse mediante BITACORA_NODE.

## Actualización de genealogía y adjuntos · 4 nov 2026

La ventana abre ahora en Registros. El mapa ocupa todo el espacio disponible y conserva los controles y el detalle de ServinorteFinancial. Hay un botón visible **Adjuntar archivos** en la cabecera y en Seguimiento; soltar archivos no debe navegar fuera de la app. Las protecciones se aplican tanto al documento integrado como al visor nativo.

La generación automática de imágenes requiere WolframKernel y su FrontEnd gráfico. En esta computadora se verificó la exportación real; si falla se conserva un notebook válido y una reserva visual identificada. XLSX usa openpyxl 3.1.5, ya disponible en el entorno. No se ejecutan notebooks adjuntados ni instrucciones de los archivos de datos: sólo el método generado con tablas numéricas validadas. La ventana espera durante una generación antes de cerrarse. El acceso directo existente sigue abriendo esta versión.


## Interfaz simplificada · 4 nov 2026

Al abrir aparece el mapa de la última síntesis creada en **Mi Bitácora 2026**, sin raíz de biblioteca. El acceso directo existente abre esta versión. Las pestañas superiores cambian de apartado y ☰ permite elegir otra síntesis.

Las tarjetas incluyen la etiqueta de muestra abajo a la izquierda, acceso .nb, Data y notas desplegables con +/−. Configuración → Bitácoras administra nombres, paletas, fondos, bordes y pertenencia de registros. Las fichas y los archivos originales se conservan. Las posiciones del lienzo son independientes por bitácora y síntesis.

Se conservan selección múltiple, arrastre, movimiento, plegado y zoom. El visor y sus controles se comprueban en GTK/WebKit y en ventanas de 760 × 560. La guía completa está en GUIA.md.

## Métodos y reportes · 5 nov 2026

El tema general ahora es verde claro y verde oscuro. Calendario, Métodos y Reportes son pestañas propias. Los motores científicos se ejecutan en procesos separados de la interfaz y guardan paquetes por seguimiento. La carpeta de trabajo de un notebook reúne sus archivos asociados sin sobrescribir ediciones. Reportes utiliza XeLaTeX local y conserva PDF, fuente y ZIP. Consulte METODOS.md para requisitos, formatos y criterios de revisión.
