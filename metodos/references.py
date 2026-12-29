"""Referencias públicas consultadas; no se incluye una copia de bases de datos."""

REFERENCES = [
    dict(
        id="nist-xps",
        title="NIST XPS Database, SRD 20, versión 5",
        url="https://srdata.nist.gov/xps/",
        doi="10.18434/T4T88K",
        use="Consultar energías, desplazamientos químicos y referencias originales; la app no replica ni consulta automáticamente la base.",
    ),
    dict(
        id="xps-guide",
        title="Major et al., Practical guide for curve fitting in XPS (2020)",
        url="https://doi.org/10.1116/6.0000377",
        doi="10.1116/6.0000377",
        use="Justificación física de perfiles y restricciones; revisar residuos y evitar añadir especies sin evidencia.",
    ),
    dict(
        id="shirley",
        title="Shirley, Phys. Rev. B 5, 4709 (1972)",
        url="https://doi.org/10.1103/PhysRevB.5.4709",
        doi="10.1103/PhysRevB.5.4709",
        use="Origen del fondo integral Shirley.",
    ),
    dict(
        id="pb",
        title="Thermo Scientific, Pb 4f",
        url="https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/other-metal/lead.html",
        use="Separación orientativa del doblete Pb 4f: 4.87 eV; comprobar referencia del material.",
    ),
    dict(
        id="s",
        title="Thermo Scientific, S 2p",
        url="https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/non-metal/sulfur.html",
        use="Separación orientativa S 2p: 1.16 eV; editable según referencia.",
    ),
    dict(
        id="br",
        title="Thermo Scientific, Br 3d",
        url="https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/halogen/bromine.html",
        use="Separación orientativa Br 3d: 1.04 eV.",
    ),
    dict(
        id="cs",
        title="Thermo Scientific, Cs 3d",
        url="https://www.thermofisher.com/us/en/home/materials-science/learning-center/periodic-table/alkali-metal/cesium.html",
        use="Separación orientativa Cs 3d: 14.0 eV.",
    ),
    dict(
        id="plqy",
        title="A practical guide to measuring and reporting photophysical data (2025)",
        url="https://doi.org/10.1039/D5DT02095F",
        doi="10.1039/D5DT02095F",
        use="Método relativo, diluciones e índices de refracción. Φ de Rodamina B se declara con solvente, condiciones y fuente; no se fija un valor universal.",
    ),
    dict(
        id="wolfram-particles",
        title="Wolfram Language, ComponentMeasurements",
        url="https://reference.wolfram.com/language/ref/ComponentMeasurements.html",
        use="Segmentación y medición de objetos en imágenes calibradas.",
    ),
    dict(
        id="ftir-nist",
        title="NIST Chemistry WebBook, SRD 69",
        url="https://webbook.nist.gov/chemistry/",
        use="Consultar espectros de referencia. Las bandas detectadas no identifican automáticamente moléculas.",
    ),
    dict(
        id="als",
        title="USGS, PyHAT user guide: asymmetric least squares (2025)",
        url="https://pubs.usgs.gov/publication/ofr20251038/full",
        use="Documentación pública del método de línea base ALS y de sus parámetros.",
    ),
    dict(
        id="scipy",
        title="SciPy least_squares y voigt_profile",
        url="https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.least_squares.html",
        use="Optimización con cotas y pérdidas robustas; el perfil Voigt se calcula con scipy.special.voigt_profile.",
    ),
]
# Razón de áreas débil/fuerte según degeneración 2j+1; no es una razón de alturas.
REGIONS = {
    "Pb 4f": dict(
        split=4.87,
        ratio=0.75,
        window=[134, 147],
        labels=["Pb 4f7/2", "Pb 4f5/2"],
        reference="pb",
    ),
    "S 2p": dict(
        split=1.16,
        ratio=0.5,
        window=[158, 172],
        labels=["S 2p3/2", "S 2p1/2"],
        reference="s",
    ),
    "Br 3d": dict(
        split=1.04,
        ratio=2 / 3,
        window=[65, 73],
        labels=["Br 3d5/2", "Br 3d3/2"],
        reference="br",
    ),
    "Cs 3d": dict(
        split=14.0,
        ratio=2 / 3,
        window=[718, 745],
        labels=["Cs 3d5/2", "Cs 3d3/2"],
        reference="cs",
    ),
    "C 1s": dict(
        split=0, ratio=0, window=[280, 295], labels=["C 1s"], reference="nist-xps"
    ),
    "O 1s": dict(
        split=0, ratio=0, window=[525, 538], labels=["O 1s"], reference="nist-xps"
    ),
    "Personalizada": dict(
        split=0, ratio=0, window=[0, 20], labels=["Componente"], reference="nist-xps"
    ),
}
MATERIALS = {
    "PbS QDs": "Comprobar Pb 4f y S 2p; distinguir contribuciones sulfuro/oxidación con evidencia adicional.",
    "CsPbBr3": "Comprobar Pb 4f, Cs 3d y Br 3d; registrar daño por rayos X y calibración.",
    "CsPbBr3/PbS": "Modelo de fases propuesto por el usuario para core–shell o mezcla. XPS por sí solo no demuestra arquitectura core–shell; Pb 4f puede ser ambiguo.",
    "Otro": "Declarar composición, regiones y referencias.",
}
