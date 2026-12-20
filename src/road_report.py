"""Export only public fields, with local dates and one file per plate."""
import csv
import json
import sqlite3
import urllib.request
from collections import defaultdict, Counter
from datetime import datetime
from prepare_locations import ROOT, parse_location, norm

URL = 'https://data.buenosaires.gob.ar/dataset/camaras-fijas-control-vehicular/resource/juqdkmgo-311-resource'
out = ROOT/'dashboard/public/actas'
out.mkdir(exist_ok=True)
db = sqlite3.connect(ROOT/'data/processed/multas_oficiales.sqlite')
db.row_factory = sqlite3.Row

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',',':')), encoding='utf8')

def point(s):
    import re
    item = parse_location(s)
    if item['kind']=='road_km':
        return item['key']
    s = re.split(r' (?:ENTRE|Y|ESQ\.?) ',norm(s))[0]
    item = parse_location(s)
    if item.get('address'):
        return item['street']+' '+str(item['address'])

cams = defaultdict(set)
cache = ROOT/'data/processed/cameras_gcba.csv'
if not cache.exists():
    cache.write_bytes(urllib.request.urlopen(URL+'/download',timeout=25).read())
with cache.open(encoding='utf-8-sig') as f:
    for row in csv.DictReader(f,delimiter=';'):
        k = point(row['ubicación'])
        if k:
            lat,lon = (float(row[x].replace(',','.')) for x in ('latitud','longitud'))
            if -34.71<lat<-34.52 and -58.54<lon<-58.33:
                cams[k].add((lat,lon))
tasks=json.loads((ROOT/'data/raw/reporte_andy-completo.json').read_text(encoding='utf8'))['tables']['tasks']
status={t['search_value']:t['status'] for t in tasks if t['runner'].endswith('capital-federal')}
del tasks
fleet={v['patente']:dict(model=f"{v['marca']} {v['modelo']} · {v['anio']}",org=v['ministerio'].split(' - ')[-1],kind=v['tipo'],status=status.get(v['patente'],'missing')) for v in db.execute('select * from vehiculos')}
print(Counter(v['status'] for v in fleet.values()))
history=defaultdict(list)
places={}
events=[]
outside=[]
for a in db.execute("select * from multas_snapshots where snapshot='actual' order by fecha_infraccion desc"):
    p=a['patente']
    caba=a['universo_analisis']=='caba_principal'
    dt=datetime.fromisoformat(a['fecha_infraccion'])
    when=dt.strftime('%Y-%m-%d %H:%M' if caba else '%Y-%m-%d')
    place=a['lugar'] if caba else a['jurisdiccion']
    desc=a['descripcion_normalizada'] or ''
    flags=''
    if caba:
        if a['grupo_infraccion']=='Velocidad': flags+='V'
        if 'violar luz roja' in desc: flags+='R'
        if 'mas de 140km/h' in desc or '+ de 140 km/h' in desc: flags+='X'
        if 'incumplimiento de identificacion de conductor' in desc: flags+='I'
        if dt.weekday()>=5 and dt.hour<6: flags+='N'
    history[p].append([when,place,a['descripcion'],a['monto'],flags])
    if not caba:
        outside.append([p,dt.year,place,when])
        continue
    if place not in places:
        k=point(place)
        places[place]=next(iter(cams[k])) if k and len(cams[k])==1 else None
    events.append([p,dt.year,flags,when[:10],places[place],a['monto']])
for p,info in fleet.items():
    info['count']=len(history[p])
    if history[p]:
        save(out/(p+'.json'),history[p])
save(ROOT/'dashboard/app/data/road.json',dict(fleet=fleet,source=URL,outside=outside))
save(out/'eventos.json',events)
import gzip
with gzip.open(out/'datos.json.gz','wt',encoding='utf8') as stream:
    json.dump({p:dict(fleet[p],actas=[dict(fecha=d,lugar=l,descripcion=t,monto=a) for d,l,t,a,_ in history[p]]) for p in fleet},stream,ensure_ascii=False)
print(len(events),sum(bool(e[4]) for e in events),Counter(e[0] for e in events if e[1]>=2024 and 'N' in e[2] and 'V' in e[2]).most_common(3))
