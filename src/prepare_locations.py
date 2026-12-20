"""Deduplicate act locations locally; no network requests and no guessed coordinates."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from difflib import SequenceMatcher
import gzip
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parents[1]


def norm(value):
    value = ''.join(c for c in unicodedata.normalize('NFKD', value.upper()) if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', value).strip().upper()


# Explicit aliases only: fuzzy matches are suggestions, never automatic unions.
ALIASES = {
    'DEL LIBERTADOR': 'DEL LIBERTADOR AV',
    'DIRECTORIO': 'DIRECTORIO AV', '27 DE FEBRERO': '27 DE FEBRERO AV',
    'JUAN DE GARAY': 'JUAN DE GARAY AV', 'GARAY JUAN DE': 'JUAN DE GARAY AV',
    'DE LOS CONSTITUYENTES': 'DE LOS CONSTITUYENTES AV',
    'JOSE MARIA MORENO': 'JOSE MARIA MORENO AV', 'J M MORENO': 'JOSE MARIA MORENO AV',
    'FIGUEROA ALCORTA PRES': 'FIGUEROA ALCORTA AV',
    'CORDOBA': 'CORDOBA AV', 'CORRIENTES': 'CORRIENTES AV',
    'RIVADAVIA': 'RIVADAVIA AV', 'CALLAO': 'CALLAO AV',
    'INDEPENDENCIA': 'INDEPENDENCIA AV', 'SAN JUAN': 'SAN JUAN AV',
    'SANTA FE': 'SANTA FE AV', 'CABILDO': 'CABILDO AV',
    'TRIUNVIRATO': 'TRIUNVIRATO AV', 'BELGRANO': 'BELGRANO AV',
    'ESTADO DE ISRAEL': 'ESTADO DE ISRAEL AV',
    'ALSINA': 'ADOLFO ALSINA', 'ALSINA ADOLFO': 'ADOLFO ALSINA',
    'JUSTO JUAN B': 'JUAN B JUSTO AV', 'JUAN B JUSTO': 'JUAN B JUSTO AV',
    'J NEWBERY': 'JORGE NEWBERY', 'NEWBERY JORGE': 'JORGE NEWBERY',
    'SAENZ PENA ROQUE': 'ROQUE SAENZ PENA AV', 'R SAENZ PENA': 'ROQUE SAENZ PENA AV',
    'ROQUE SAENZ PENA': 'ROQUE SAENZ PENA AV',
    'GOYENA PEDRO': 'PEDRO GOYENA AV', 'PEDRO GOYENA': 'PEDRO GOYENA AV',
    'ALBERDI JUAN B': 'JUAN B ALBERDI AV', 'JUAN B ALBERDI': 'JUAN B ALBERDI AV',
    'GARCIA MARTIN': 'MARTIN GARCIA AV', 'MARTIN GARCIA': 'MARTIN GARCIA AV',
    'PELLEGRINI CARLOS': 'CARLOS PELLEGRINI',
    'YRIGOYEN HIPOLITO': 'HIPOLITO YRIGOYEN',
    'ALCORTA FIGUEROA': 'FIGUEROA ALCORTA AV',
    'FIGUEROA ALCORTA': 'FIGUEROA ALCORTA AV',
}


def street(value):
    value = re.sub(r'\bAVENIDA\b', 'AV', value)
    value = re.sub(r'\b(?:NRO|NO|Nº|N°)\s*$', '', value)
    value = re.sub(r'\bC\s*\d+\b', '', value)
    value = re.sub(r'[.,]', ' ', value)
    value = re.sub(r'\s+', ' ', value).strip(' -')
    avenue = bool(re.search(r'\bAV\b', value))
    base = re.sub(r'\bAV\b', '', value)
    base = re.sub(r'\s+', ' ', base).strip()
    if base in ALIASES:
        return ALIASES[base]
    return base + (' AV' if avenue else '')


def uid(value):
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def parse_location(original):
    text = norm(original)
    directions = re.findall(r'\b(?:ASCENDENTE|DESCENDENTE|SENT(?:IDO|\.)?\s*(?:PCIA|CENTRO|NORTE|SUR))\b', text)
    result = dict(original=original, normalized=text, directions=directions)
    def review(reason):
        return dict(result, kind='review', key='review|' + text, label=original, reason=reason)
    if text in {'', '-', 'S/D', 'SIN DATOS'} or 'SIN NOMBRE' in text:
        return review('Ubicación ausente o sin nombre identificable')
    km = re.findall(r'\bKM\.?\s*(\d+(?:[.,]\d+)?)', text)
    road = None
    if 'RAMAL' in text:
        return review('Ramal: necesita identificar el enlace y la progresiva')
    if 'PASEO DEL BAJO' in text:
        road = 'PASEO DEL BAJO'
    elif re.search(r'25\s+DE\s+MAYO', text) and (km or re.search(r'\bAU', text)):
        road = 'AUTOPISTA 25 DE MAYO'
    elif re.search(r'(?:PERITO|P\.)\s*MORENO', text):
        road = 'AUTOPISTA PERITO MORENO'
    elif re.search(r'\bILLIA\b', text):
        road = 'AUTOPISTA ARTURO ILLIA'
    elif 'ARTURO FRONDIZI' in text:
        road = 'AUTOPISTA ARTURO FRONDIZI'
    elif 'DELLEPIANE' in text and (km or re.search(r'\bAU', text)):
        road = 'AUTOPISTA DELLEPIANE'
    elif re.search(r'(?:GENERAL|GRAL\.?)[ ,]*PAZ|PAZ[ ,]+GRAL', text) and (km or re.search(r'\d+[.,]\d+', text)):
        road = 'AVENIDA GENERAL PAZ'
    elif 'LUGONES' in text and (km or re.search(r'\bAU|\d+[.,]\d+', text)):
        road = 'AVENIDA LEOPOLDO LUGONES'
    elif 'CANTILO' in text and km:
        road = 'AVENIDA INTENDENTE CANTILO'
    if road:
        if not km:
            # Decimal after road name: excludes lane numbers (C1, C2, etc.).
            km = re.findall(r'(?<![A-Z0-9])(\d+[.,]\d+)(?!\d)', text)
        kms = sorted({Decimal(v.replace(',', '.')) for v in km})
        if len(kms) != 1:
            return review('Kilómetros contradictorios' if len(kms) > 1 else 'Autopista sin kilómetro interpretable')
        value = format(kms[0].normalize(), 'f')
        return dict(result, kind='road_km', key=f'km|{road}|{value}', label=f'{road} km {value}', road=road, km=value,
                    reason='Requiere referencia kilométrica; no enviar como altura de calle')
    if km or re.search(r'\b(?:AUTOPISTA|AU\d?)\b', text):
        return review('Vía o referencia kilométrica sin resolver')
    # Remove direction/lane suffixes only; parenthetical notes remain for review.
    text = re.sub(r'\bESQ\.?\s*', ' Y ', text)
    text = re.sub(r'\s*-?\s*C\.?A\.?B\.?A\.?\s*$', '', text)
    clean = re.split(r'\b(?:ASCENDENTE|DESCENDENTE|SENTIDO|SENT\.)\b', text)[0].strip()
    clean = re.sub(r'\s*-?\s*ASC\..*$', '', clean).strip()
    clean = re.sub(r'\s*[-,]?\s*(?:C\d+\s*[-,]?\s*)?(?:ASC|DESC)\b.*$', '', clean).strip(' -,')
    clean = re.sub(r'\s+FRENTE AL\s+', ' ', clean)
    clean = re.sub(r'\s+N[Oº°]\s*', ' ', clean)
    clean = re.sub(r'\s+DEL\s+(\d+)\s+AL\s+(\d+)\s*$', r' \1-\2', clean)
    ranged = re.fullmatch(r'(.+?)\s+(\d{1,5})\s*-\s*(\d{1,5})', clean)
    if ranged:
        name, lo, hi = ranged.groups()
        lo, hi = int(lo), int(hi)
        if lo % 100 or hi != lo + 100:
            return review('Rango de alturas que no equivale a un tramo de cien')
        address = None
    else:
        match = re.fullmatch(r'(.+?)\s+(\d{1,5})', clean)
        if not match:
            # Only unambiguous two-street intersections are accepted.
            parts = re.split(r'\s+Y\s+', clean)
            if len(parts) == 2 and all(parts) and not any(re.fullmatch(r'[\d .,]+', p) for p in parts):
                names = sorted(street(p) for p in parts)
                return dict(result, kind='intersection', key='intersection|'+'|'.join(names),
                            label=' y '.join(names), query=' y '.join(names))
            return review('Falta altura o formato no interpretable')
        name, address = match.groups()
        address = int(address)
        if address == 0:
            return review('Altura cero: puede indicar un dato ausente')
        lo = address // 100 * 100
        hi = lo + 100
    if any(c in name for c in '()/') or re.search(r'\bY\s*$', name):
        return review('Dirección con aclaración o cruce ambiguo')
    name = street(name)
    return dict(result, kind='address_block', key=f'block|{name}|{lo}', label=f'{name} {lo}–{hi-1}',
                street=name, block_start=lo, block_end=hi-1, address=address,
                reason='Tramo de numeración aproximado; no equivale necesariamente a una cuadra física')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, default=ROOT/'data/processed/multas_oficiales.sqlite')
    parser.add_argument('--output', type=Path, default=ROOT/'data/processed/locations')
    args = parser.parse_args()
    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    acts = list(con.execute("SELECT clave_acta, patente, lugar FROM multas_snapshots WHERE snapshot='actual' AND universo_analisis='caba_principal'"))
    counts = Counter(a['lugar'] or '' for a in acts)
    parsed = {place: parse_location(place) for place in counts}
    groups = {}
    for place, item in parsed.items():
        key = item['key']
        group = groups.setdefault(key, dict(id=uid(key), key=key, kind=item['kind'], label=item['label'],
            precision='tramo_numeracion' if item['kind']=='address_block' else item['kind'],
            reason=item.get('reason'), acts=0, variants=[], addresses=[], directions=set(), plates=set()))
        group['acts'] += counts[place]
        group['variants'].append(dict(text=place, acts=counts[place]))
        group['directions'].update(item['directions'])
        if item.get('address') is not None:
            group['addresses'].append(item['address'])
        if item['kind'] == 'intersection':
            group['query'] = item['query']
        if item['kind'] == 'address_block':
            group['street'] = item['street']
            group['block_start'] = item['block_start']
    for act in acts:
        groups[parsed[act['lugar'] or '']['key']]['plates'].add(act['patente'])
    queue = {}
    for group in groups.values():
        group['vehicles'] = len(group.pop('plates'))
        group['directions'] = sorted(group['directions'])
        group['variants'].sort(key=lambda v: (-v['acts'], v['text']))
        group['addresses'] = sorted(set(group['addresses']))
        if group['kind'] == 'address_block':
            # A real reported height is preferable; a range-only group needs review.
            if group['addresses']:
                height = group['addresses'][len(group['addresses'])//2]
                group['query'] = f"{group['street']} {height}"
                group['representative_height'] = height
            else:
                group['reason'] = 'Solo rango de alturas: elegir referencia antes de geocodificar'
        if group.get('query'):
            query_id = uid('CABA|'+group['query'])
            group['query_id'] = query_id
            queue.setdefault(query_id, dict(id=query_id, jurisdiction='CABA', query=group['query'],
                group_ids=[], status='pending', latitude=None, longitude=None))['group_ids'].append(group['id'])
    # Candidate aliases: same block and very similar street name, never merged silently.
    candidates = []
    blocks = defaultdict(list)
    for group in groups.values():
        if group['kind']=='address_block':
            blocks[group['block_start']].append(group)
    for same_block in blocks.values():
        for i, a in enumerate(same_block):
            for b in same_block[i+1:]:
                score = SequenceMatcher(None, a['street'], b['street']).ratio()
                if score >= .84:
                    candidates.append(dict(a=a['id'], b=b['id'], label_a=a['label'], label_b=b['label'],
                        similarity=round(score,3), acts=a['acts']+b['acts'], status='review'))
    ordered = sorted(groups.values(), key=lambda g: (-g['acts'], g['label']))
    summary = dict(schema_version=1, input_sha256=uid(json.dumps(sorted(counts.items()),ensure_ascii=False)), acts=len(acts), original_locations=len(parsed), grouped_locations=len(groups),
        geocoding_queries=len(queue), acts_in_geocoding_queue=sum(g['acts'] for g in ordered if g.get('query')),
        by_kind={kind:dict(groups=sum(g['kind']==kind for g in ordered), acts=sum(g['acts'] for g in ordered if g['kind']==kind))
                 for kind in sorted({g['kind'] for g in ordered})}, candidate_merges=len(candidates),
        source='multas_snapshots: actual, CABA', coordinates_generated=False)
    assert len({a['clave_acta'] for a in acts})==len(acts)
    assert sum(g['acts'] for g in ordered)==len(acts)
    assert len({g['id'] for g in ordered})==len(groups)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, value in [('summary',summary),('locations',ordered),('geocoding_queue',list(queue.values())),
                        ('review',[g for g in ordered if not g.get('query')]),('candidate_merges',sorted(candidates,key=lambda c:-c['acts']))]:
        (args.output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with gzip.open(args.output/'act_locations.jsonl.gz','wt',encoding='utf-8') as output:
        for act in acts:
            output.write(json.dumps(dict(act_id=act['clave_acta'],location_id=uid(parsed[act['lugar'] or '']['key'])),ensure_ascii=False)+'\n')
    lines = ['# Ubicaciones preparadas para geocodificar', '',
        f"{len(acts):,} actas · {len(parsed):,} textos originales · {len(groups):,} grupos · {len(queue):,} consultas de calles y cruces.", '',
        'Los tramos de cien números son aproximaciones, no cuadras físicas verificadas. Cada grupo conserva las direcciones originales. Las coordenadas futuras representarán el grupo, no necesariamente el punto exacto de cada multa.', '',
        '## Grupos con más actas', '', '| Ubicación | Actas | Variantes |', '|---|---:|---:|']
    lines += [f"| {g['label']} | {g['acts']} | {len(g['variants'])} |" for g in ordered[:25]]
    lines += ['', '## Archivos', '',
        '- locations.json: grupos con variantes, cantidades y precisión.',
        '- geocoding_queue.json: consultas únicas pendientes; coordenadas vacías.',
        '- act_locations.jsonl.gz: vínculo de cada acta con su grupo.',
        '- review.json: kilómetros, datos incompletos y rangos sin dirección representativa.',
        '- candidate_merges.json: nombres parecidos que requieren revisión; no se fusionaron.',
        '- summary.json: conteos y controles.', '',
        'USIG normaliza direcciones e intersecciones. Los kilómetros requieren referencias de autopistas o peajes.',
        'Documentación oficial: https://usig.buenosaires.gob.ar/apis/', '',
        'No se realizaron consultas de geocodificación. Guardar las respuestas futuras en una caché separada por query_id para no repetir consultas ni sobrescribir resultados al regenerar esta preparación.']
    (args.output/'README.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':
    main()


