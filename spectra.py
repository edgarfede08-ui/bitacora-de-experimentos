"""Lectura de espectros y PLQY relativo. Sólo biblioteca estándar."""
import csv
import io
import math
import re
from pathlib import Path

NUMBER = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$')

def number(value):
    s = str(value).strip().replace('−', '-')
    if not NUMBER.fullmatch(s):
        raise ValueError('Dato no numérico')
    x = float(s)
    if not math.isfinite(x):
        raise ValueError('Dato no finito')
    return x

def read_series(path):
    path = Path(path)
    if path.suffix.lower() not in ('.csv', '.ssm', '.txt', '.tsv'):
        raise ValueError('Vista espectral disponible para CSV, SSM, TSV y TXT; el original se conserva.')
    raw = path.read_bytes()
    text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='strict')
    lines = text.splitlines()
    delimiter = ',' if path.suffix.lower() == '.csv' else ('\t' if '\t' in text else None)
    if path.suffix.lower() == '.csv' and lines and ';' in lines[0]:
        delimiter = ';'
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter)) if delimiter else [x.split() for x in lines]
    # Sólo bloques consecutivos >= 3 puntos; las cabeceras no se confunden con espectros.
    width = max((len(x) for x in rows), default=0)
    result = []
    for col in range(0, width - 1, 2):
        blocks, block = [], []
        for row_index,row in enumerate(rows,1):
            try:
                values=[row[col],row[col+1]]
                if delimiter in (';', '\t'):values=[v.replace(',', '.') for v in values]
                point = [number(v) for v in values]
                if point[0] <= 0:
                    raise ValueError('Longitud de onda inválida')
                block.append(point)
            except (IndexError, ValueError):
                if block and len(row)>col and NUMBER.fullmatch(str(row[col]).strip()):
                    raise ValueError(f'Dato incompleto o inválido en fila {row_index}, columnas {col+1},{col+2}.')
                if not any(str(v).strip() for v in row):continue
                if len(block) >= 3:
                    blocks.append(block)
                block = []
        if len(block) >= 3:
            blocks.append(block)
        if not blocks:
            continue
        if len(blocks)>1:raise ValueError('Hay varios bloques de datos en el mismo par de columnas; separa las adquisiciones.')
        points = sorted(blocks[0])
        if len({x[0] for x in points}) != len(points):
            raise ValueError('Hay longitudes de onda duplicadas; revisar el archivo.')
        label = next((r[col] for r in rows[:2] if len(r) > col and r[col].strip()), f'Serie {col//2+1}')
        result.append({'column': col+1, 'label': label, 'points': points})
    if not result:
        raise ValueError('No se encontraron pares numéricos consecutivos.')
    return result

def valid_points(points):
    try:
        if len(points)<2 or any(len(p)!=2 for p in points):raise ValueError()
        result=sorted([[number(p[0]),number(p[1])] for p in points])
        if len({p[0] for p in result})!=len(result):raise ValueError()
        return result
    except (TypeError,ValueError,IndexError):
        raise ValueError('El espectro requiere al menos dos pares finitos, sin longitudes de onda repetidas.') from None

def _interpolate(points,x):
    if x < points[0][0] or x > points[-1][0]:
        raise ValueError('Rango fuera del espectro; no se extrapola.')
    for i,(a,y) in enumerate(points):
        if a==x:return y
        if a>x:
            b,z=points[i-1]
            return z+(y-z)*(x-b)/(a-b)
    return points[-1][1]

def interpolate(points,x):
    return _interpolate(valid_points(points),number(x))

def integrate(points,lo,hi,baseline=0):
    points=valid_points(points);lo,hi,baseline=map(number,(lo,hi,baseline))
    if not lo<hi:raise ValueError('El límite inferior debe ser menor al superior.')
    selected=[[lo,_interpolate(points,lo)]]+[p for p in points if lo<p[0]<hi]+[[hi,_interpolate(points,hi)]]
    try:area=math.fsum((b[0]-a[0])*(a[1]+b[1]-2*baseline)/2 for a,b in zip(selected,selected[1:]))
    except OverflowError:raise ValueError('El área excede la precisión numérica disponible.') from None
    if not math.isfinite(area):raise ValueError('El área no es finita; revisa las unidades y los datos.')
    return area

def regression(pairs):
    try:
        if any(len(p)!=2 for p in pairs):raise ValueError()
        pairs=[[number(a),number(b)] for a,b in pairs]
    except (TypeError,ValueError):raise ValueError('Cada dilución requiere dos valores numéricos finitos: A y área.') from None
    if len(pairs) < 3:
        raise ValueError('Se necesitan al menos tres diluciones por serie.')
    n = len(pairs)
    xs, ys = zip(*pairs)
    if any(not 0 < x <= .1 for x in xs):
        raise ValueError('Usa absorbancias 0 < A ≤ 0.10 en la longitud de excitación.')
    if any(y <= 0 or not math.isfinite(y) for y in ys):
        raise ValueError('Las áreas corregidas deben ser positivas y finitas.')
    xm, ym = sum(xs)/n, sum(ys)/n
    sxx = sum((x-xm)**2 for x in xs)
    if sxx <= 0:
        raise ValueError('Las absorbancias deben variar entre diluciones.')
    slope = sum((x-xm)*(y-ym) for x,y in pairs)/sxx
    intercept = ym-slope*xm
    residual = sum((y-intercept-slope*x)**2 for x,y in pairs)
    total = sum((y-ym)**2 for y in ys)
    if slope <= 0 or total <= 0:
        raise ValueError('La pendiente debe ser positiva; revisar diluciones y blancos.')
    if not all(math.isfinite(x) for x in (slope,intercept,residual,total)):raise ValueError('El ajuste excede la precisión numérica; revisa las unidades.')
    return {'slope': slope, 'intercept': intercept, 'r2': 1-residual/total,
            'slope_se': math.sqrt(max(0,residual)/(n-2)/sxx), 'n': n}

def quantum_yield(sample, reference, phi, nx, ns):
    if not 0 < phi <= 1 or nx <= 0 or ns <= 0 or not all(math.isfinite(x) for x in (phi,nx,ns)):
        raise ValueError('Φ referencia debe estar entre 0 y 1; índices de refracción positivos.')
    mx, ms = regression(sample), regression(reference)
    try:phi_x = phi*(mx['slope']/ms['slope'])*(nx/ns)**2
    except OverflowError:raise ValueError('PLQY fuera de precisión numérica.') from None
    if not math.isfinite(phi_x):raise ValueError('PLQY no finito; revisa datos, referencia e índices.')
    warnings = []
    if phi_x > 1:
        warnings.append('Φ > 1: revisar referencia, corrección espectral, absorbancia y condiciones.')
    if min(mx['r2'],ms['r2']) < .98:
        warnings.append('R² < 0.98: revisar la linealidad; no descartar puntos sin justificarlo.')
    return {'phi': phi_x, 'percent': phi_x*100, 'sample': mx, 'reference': ms,
            'fit_se_only': phi_x*math.sqrt((mx['slope_se']/mx['slope'])**2+(ms['slope_se']/ms['slope'])**2),
            'warnings': warnings}
