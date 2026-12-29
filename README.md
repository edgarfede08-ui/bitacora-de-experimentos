# Bitácora de experimentos

Local desktop application for synthesis records, sample genealogy, characterizations,
scientific methods, Wolfram notebooks, and experimental reports.

The interface uses pywebview with GTK/WebKit, an internal HTTP server bound to
127.0.0.1, SQLite, and a filesystem library. Analysis helpers run as local processes.

## Installation on Linux

Install Python 3, PyGObject, GTK 3, and WebKit2GTK 4.1 through your distribution.
Then, from this repository:

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-desktop.txt
chmod +x launch.sh
./launch.sh
```

For an explicit library location: `./launch.sh --root /path/to/Biblioteca`.
The default is `../Biblioteca`. No personal experiment library is included.
Node.js 18+ is required for bundled Archify diagrams. Scientific extensions may
require WolframKernel; PDF reports require XeLaTeX. These programs are installed
separately and are not bundled.

## Documentation

- [User guide](GUIA.md)
- [Desktop details](ESCRITORIO.md)
- [Scientific methods](METODOS.md)
- [Wolfram extensions](EXTENSIONES-WOLFRAM.md)
- [Public source snapshot](PUBLICATION.md)

Historical documentation describes the original workstation. Machine-specific
desktop shortcuts and real experimental data are excluded from this repository.
Third-party licenses are retained under `vendor/`.
