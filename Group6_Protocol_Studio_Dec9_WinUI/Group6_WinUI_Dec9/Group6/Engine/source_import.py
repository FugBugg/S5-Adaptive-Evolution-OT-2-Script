"""Offline Excel OD600 source-plate import. Python standard library only."""
import math, re, zipfile, posixpath
from pathlib import Path
from xml.etree import ElementTree as ET
NS={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
WELLS=[f'{r}{c}' for c in range(1,13) for r in 'ABCDEFGH']

def workbook(path):
    """Read cached cell values, including shared/inline strings, from an XLSX."""
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist())>50_000_000: raise ValueError('Workbook is too large for the OD600 importer.')
        strings=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            strings=[''.join(x.text or '' for x in si.findall('.//m:t',NS)) for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',NS)]
        rels={r.attrib['Id']:r.attrib['Target'] for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        result={}
        for sheet in ET.fromstring(z.read('xl/workbook.xml')).findall('m:sheets/m:sheet',NS):
            target=rels[sheet.attrib[REL]]
            name=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl',target))
            cells={}
            for cell in ET.fromstring(z.read(name)).findall('.//m:sheetData/m:row/m:c',NS):
                addr=cell.attrib['r']; typ=cell.attrib.get('t','n'); v=cell.find('m:v',NS)
                if typ=='inlineStr': value=''.join(x.text or '' for x in cell.findall('.//m:t',NS))
                elif v is None or v.text is None: continue
                elif typ=='s': value=strings[int(v.text)]
                elif typ in ('str','e','b'): value=v.text
                else:
                    try: value=float(v.text)
                    except ValueError: value=v.text
                cells[addr]=value
            result[sheet.attrib['name']]=cells
        return result

def colname(i):
    s=''
    while i: i,r=divmod(i-1,26); s=chr(65+r)+s
    return s

def matrix(cells, header_row=None):
    # Locate 1..12 across a row with A..H down the preceding column.
    for addr,val in cells.items():
        m=re.fullmatch(r'([A-Z]+)(\d+)',addr)
        if not m or str(val).strip() not in ('1','1.0'):continue
        col=0
        for ch in m[1]:col=col*26+ord(ch)-64
        row=int(m[2]);
        if header_row is not None and row!=header_row:continue
        if col<2:continue
        if all(str(cells.get(f'{colname(col+j)}{row}','')).strip() in (str(j+1),str(float(j+1))) for j in range(12)) and all(str(cells.get(f'{colname(col-1)}{row+j+1}','')).strip().upper()==r for j,r in enumerate('ABCDEFGH')):
            return {f'{r}{j+1}':cells.get(f'{colname(col+j)}{row+i+1}') for i,r in enumerate('ABCDEFGH') for j in range(12)}
    raise ValueError('Expected a labelled 8 × 12 matrix with columns 1–12 and rows A–H.')

def raw_matrix(cells):
    # The BMG Omega export identifies the raw 600 nm matrix by its heading.
    headings=[a for a,v in cells.items() if re.fullmatch(r'Raw Data\s*\(600(?:\s*nm)?\)',str(v).strip(),re.I)]
    if len(headings)>1:raise ValueError('Multiple Raw Data (600) blocks on one sheet; export one endpoint per plate.')
    if headings:
        row=int(re.search(r'\d+',headings[0]).group())
        for candidate in range(row+1,row+5):
            try:return matrix(cells,candidate)
            except ValueError:pass
        raise ValueError('Raw Data (600) heading found but no labelled 96-well matrix below it.')
    # Backward compatibility for old labelled matrix exports only.
    if any('raw data' in str(v).lower() or 'blank corrected' in str(v).lower() for v in cells.values()):
        raise ValueError('No Raw Data (600) block found. Export OD600, not fluorescence or another wavelength.')
    return matrix(cells)

def import_source(path, fallback_layout=None):
    """Read current source plate(s) without assigning or storing generation numbers."""
    sheets=workbook(path)
    plates=[]; errors=[]
    for index,(name,cells) in enumerate(sheets.items()):
        if name=='Metadata' or name.startswith('Layout '):continue
        try: raw=raw_matrix(cells)
        except ValueError as exc:
            errors.append(f'{name}: {exc}');continue
        layout_name=f'Layout {name[6:]}' if re.fullmatch(r'Plate \d+',name) else 'Layout 1'
        if layout_name in sheets:
            roles=matrix(sheets[layout_name]);note='Workbook layout: known controls and unused wells excluded.'
        elif fallback_layout is not None:
            if set(fallback_layout)!=set(WELLS):raise ValueError('Completed-run layout must describe all 96 wells.')
            roles=dict(fallback_layout);note='Current plan layout: verify it matches the measured plate.'
        else:
            roles={w:'Culture' for w in WELLS};note='No verified layout: manually exclude controls and unused wells before applying.'
        od={};eligible=[]
        for w in WELLS:
            role=str(roles[w] or '').strip();roles[w]=role
            candidate=role=='Culture' or bool(re.fullmatch(r'P[1-9]',role))
            if not (candidate or role in ('Negative','Unused') or re.fullmatch(r'Positive P[1-9]',role)):
                raise ValueError(f'{name} {w}: invalid layout role {role!r}.')
            val=raw[w]
            if val is None or val=='':od[w]=None;continue
            if not isinstance(val,(int,float)) or not math.isfinite(val):raise ValueError(f'{name} {w}: invalid OD600 value.')
            od[w]=val
            if candidate and val>0:eligible.append(w)
        ranked=sorted(eligible,key=lambda w:(-od[w],WELLS.index(w)))
        if any('MOCK_GENERATION_' in str(v) for v in cells.values()):note='MOCK DATA — not real measurements. '+note
        plates.append({'name':name,'od600':od,'roles':roles,'ranked':ranked,'layout_note':note})
    if not plates:raise ValueError('No OD600 plate found. '+ '; '.join(errors))
    return {'workbook':Path(path).name,'plates':plates}
