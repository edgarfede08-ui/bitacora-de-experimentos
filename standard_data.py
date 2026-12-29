"""Contrato explícito para tablas; independiente del lector de instrumentos heredado."""
import csv
import io
from pathlib import Path
from spectra import number

FORMATS={'shared':'X compartida: x,A,B,N','pairs':'Pares independientes: A_x,A_y,B_x,B_y'}

def read_table(path,layout='shared',sheet=''):
    path=Path(path)
    if layout not in FORMATS:raise ValueError('Escoge X compartida o pares independientes en Ayuda / Formatos.')
    if path.stat().st_size>32*1024*1024:raise ValueError('La tabla supera 32 MB. Divide los datos para generar el notebook; el original puede adjuntarse completo.')
    if path.suffix.lower()=='.xlsx':
        import zipfile
        with zipfile.ZipFile(path) as z:
            if sum(x.file_size for x in z.infolist())>128*1024*1024:raise ValueError('El XLSX descomprimido supera el límite de 128 MB.')
        try:import openpyxl
        except ImportError:raise ValueError('Falta openpyxl para leer XLSX. Exporta a CSV o instala las dependencias de escritorio.') from None
        book=openpyxl.load_workbook(path,read_only=True,data_only=False)
        try:
            if sheet and sheet not in book.sheetnames:raise ValueError('La hoja no existe: '+sheet)
            ws=book[sheet] if sheet else book.worksheets[0]
            rows=[]
            for row in ws.iter_rows(values_only=True):
                if len(rows)>200000:raise ValueError('Máximo 200000 filas por tabla.')
                rows.append(list(row))
        finally:book.close()
    elif path.suffix.lower() in ('.csv','.txt','.tsv','.ssm'):
        raw=path.read_bytes();text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
        first=next((l for l in text.splitlines() if l.strip()),'')
        sep='\t' if '\t' in first else ';' if ';' in first else ',' if ',' in first else None
        rows=list(csv.reader(io.StringIO(text),delimiter=sep)) if sep else [l.split() for l in text.splitlines()]
        if sep in (';','\t'):
            rows=[[v.replace(',','.') for v in r] if i else r for i,r in enumerate(rows)]
    else:raise ValueError('Para graficar usa CSV, TSV, TXT o XLSX. Otros archivos se conservan como adjuntos. Consulta Ayuda / Formatos.')
    rows=[r for r in rows if any(v is not None and str(v).strip() for v in r)]
    if len(rows)<4:raise ValueError('Se requiere una cabecera y al menos 3 filas numéricas. Consulta Ayuda / Formatos.')
    headers=[str(x).strip() if x is not None else '' for x in rows[0]]
    while headers and not headers[-1]:headers.pop()
    width=len(headers)
    if width<2 or any(not h or len(h)>200 for h in headers):raise ValueError('Todas las columnas necesitan una cabecera de 1 a 200 caracteres.')
    if len(set(headers))!=width:raise ValueError('Las cabeceras deben ser únicas (A, B, N…).')
    if width>100:raise ValueError('Máximo 100 columnas por tabla.')
    if layout=='pairs' and width%2:raise ValueError('El formato de pares requiere un número par de columnas (A_x,A_y,B_x,B_y).')
    if len(rows)>200001:raise ValueError('Máximo 200000 filas por tabla.')
    if width*len(rows)>1000000:raise ValueError('La tabla supera un millón de celdas. Divide las adquisiciones.')
    groups=[(0,y,headers[y]) for y in range(1,width)] if layout=='shared' else [(x,x+1,headers[x].removesuffix('_x')) for x in range(0,width,2)]
    result=[]
    for x,y,label in groups:
        points=[]
        for i,row in enumerate(rows[1:],2):
            if len(row)>width and any(v not in (None,'') for v in row[width:]):raise ValueError(f'Fila {i}: sobran columnas respecto a la cabecera.')
            a=row[x] if x<len(row) else None;b=row[y] if y<len(row) else None
            if layout=='pairs' and a in (None,'') and b in (None,''):continue
            try:point=[number(a),number(b)]
            except ValueError:raise ValueError(f'Fila {i}, columnas {x+1} y {y+1}: se requieren números finitos; sin unidades, fórmulas ni celdas vacías. Consulta Ayuda / Formatos.') from None
            points.append(point)
        if len(points)<3:raise ValueError(f'La serie {label} necesita al menos 3 puntos.')
        if len({p[0] for p in points})!=len(points):raise ValueError(f'La serie {label} tiene valores X repetidos; separa las réplicas en columnas distintas.')
        result.append({'label':label,'column':x+1,'points':sorted(points)})
    return result
