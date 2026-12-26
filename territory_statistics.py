"""Offline territorial aggregates; official reference fetches never contain user data."""
import json
import hashlib
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from urllib.request import build_opener, HTTPRedirectHandler, Request

from activity_metrics import category_list, window
from family_model import local_day, setting

ENDPOINT='https://geo.api.gouv.fr'
SOURCE='https://www.data.gouv.fr/datasets/contours-administratifs'
ATTRIBUTION='IGN / Etalab · API Découpage administratif · Licence Ouverte 2.0'
CODE=re.compile(r'[0-9]{9}\Z')
COMMUNE=re.compile(r'(?:[0-9]{5}|2[AB][0-9]{3})\Z')
DIRECTORY_URL='/epcis?fields=nom,code,codesDepartements'
DIRECTORY_FILE=Path(__file__).with_name('static')/'epci-directory.json'
INDICATORS={'created':'Comptes inscrits','people':'Usagers uniques','visits':'Passages identifiés',
            'attendance':'Participations aux animations'}
UNKNOWN={'other':'Autres territoires','blank':'Commune non renseignée','unresolved':'Commune non identifiée avec certitude'}
DISCLOSURE_MIN=5
PALETTE=('#EDF2F2','#C8DFE3','#9DC6D0','#68A4B7','#397C96','#22556E','#123749')
SHARE_LABELS=('0 %','> 0 à < 2 %','2 à < 5 %','5 à < 10 %','10 à < 20 %','20 à < 40 %','≥ 40 %')
DIFFUSION_LABELS=('Non diffusé (0–2)','3–4','5–9','10–14','15–19','20–49','50 et plus')


def share_band(count,total):
    """Compare exact ratios, before rounding a percentage for display."""
    if not count or not total:return 0
    return 1+sum(count*100>=threshold*total for threshold in (2,5,10,20,40))


def default_periods(db):
    from statistics_quality import local_zone
    today=local_day(db)
    year=date(today.year,1,1)
    start=today
    # Use the configured timezone, not SQLite's host timezone. A date-only
    # historical value already denotes a local calendar day.
    zone=local_zone(db)
    historical,stamp=db.execute("""SELECT
        min(CASE WHEN length(created_at)=10 AND date(created_at,'+0 days')=created_at AND
                 created_at BETWEEN '0001-01-02' AND '9999-12-30' THEN created_at END),
        min(CASE WHEN length(created_at)>10 AND date(created_at) BETWEEN '0001-01-02' AND '9999-12-30'
                 THEN unixepoch(created_at) END) FROM users""").fetchone()
    if historical:start=min(start,date.fromisoformat(historical))
    if stamp is not None:
        # Convert the earliest actual instant from UTC; do not treat a
        # historical date without a time as a UTC timestamp.
        start=min(start,datetime.fromtimestamp(stamp,timezone.utc).astimezone(zone).date())
    return {key:(a.isoformat(),b.isoformat()) for key,a,b in (
        ('tout',start,today),('annee',year,today),('annee-precedente',date(today.year-1,1,1),year-timedelta(days=1)))}

from threading import Lock, Thread
_refreshing=set()
_jobs=Lock()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kwargs):
        return None


def download(path,limit=10_000_000):
    from openfablab import __version__
    from runtime_policy import require_external
    require_external()
    # No user address, name, count, postal code or input text is sent here.
    opener=build_opener(NoRedirect)
    with opener.open(Request(ENDPOINT+path,headers={'Accept':'application/json','User-Agent':'OpenFabLab/'+__version__}),timeout=7) as response:
        raw=response.read(limit+1)
    if len(raw)>limit:raise ValueError('Le référentiel dépasse la taille autorisée.')
    return json.loads(raw)


def territory_codes(db):
    raw=setting(db,'territory_epci_codes')
    return parse_codes(raw) if raw else []


def parse_codes(raw):
    values=list(dict.fromkeys(filter(None,re.split(r'[\s,;]+',raw.strip()))))
    if len(values)>6 or any(not CODE.fullmatch(value) for value in values):
        raise ValueError('Indiquez au plus six codes EPCI de neuf chiffres.')
    return values


def _validate_label(value):
    if not isinstance(value,str) or not 1<=len(value)<=160 or any(ord(c)<32 for c in value):
        raise ValueError('Libellé géographique invalide.')
    return value


def _code_name(raw):
    key,name=raw['code'],_validate_label(raw['nom'])
    if not isinstance(key,str) or not COMMUNE.fullmatch(key):
        raise ValueError('Code commune invalide.')
    zips=raw.get('codesPostaux',[])
    if not isinstance(zips,list) or any(not isinstance(code,str) or not re.fullmatch(r'[0-9]{5}',code) for code in zips):
        raise ValueError('Codes postaux invalides.')
    return [key,name,zips,raw.get('codeEpci') or '']


def _points(geometry):
    kind=geometry['type']
    if kind not in ('Polygon','MultiPolygon'):
        raise ValueError('Contour géographique invalide.')
    source=geometry['coordinates']
    polygons=source if kind=='MultiPolygon' else [source]
    if not polygons:raise ValueError('Contour vide.')
    output=[]
    total=0
    for polygon in polygons:
        clean=[]
        for ring in polygon:
            points=[]
            for point in ring:
                x,y=point[:2]
                if type(x) not in (int,float) or type(y) not in (int,float) or not -180<=x<=180 or not -90<=y<=90:
                    raise ValueError('Coordonnées géographiques invalides.')
                pair=[round(x,5),round(y,5)]
                if not points or points[-1]!=pair:points.append(pair)
            if len(points)<4 or points[0]!=points[-1]:continue
            total+=len(points)
            if total>180000:raise ValueError('Contour trop volumineux.')
            clean.append(points)
        if clean:output.append(clean)
    if not output:raise ValueError('Aucun contour utilisable.')
    return output


def fetch_reference(codes,fetch=download):
    if parse_codes(' '.join(codes))!=list(codes):raise ValueError('Codes EPCI invalides.')
    result={}
    metadata=fetch('/communes?fields=nom,code,codesPostaux,codeEpci')
    if not isinstance(metadata,list) or not 30000<=len(metadata)<=41000:
        raise ValueError('Le catalogue officiel reçu est incomplet.')
    result['catalogue']=[_code_name(row) for row in metadata]
    for code in codes:
        flags='&geometry=contour&format=geojson'
        epci=fetch('/epcis/'+code+'?fields=nom,code,contour'+flags)
        towns=fetch('/epcis/'+code+'/communes?fields=nom,code,codesPostaux,contour'+flags)
        if epci['properties']['code']!=code or not 1<=len(towns['features'])<=250:
            raise ValueError('Périmètre EPCI incohérent.')
        result[code]={'name':_validate_label(epci['properties']['nom']),'polygons':_points(epci['geometry']),
            'towns':[{'code':_code_name(t['properties'])[0],'name':_validate_label(t['properties']['nom']),
                      'polygons':_points(t['geometry'])} for t in towns['features']]}
    return result


def cache_reference(db,result,stamp):
    db.executemany("""INSERT INTO territory_reference VALUES(?,?,?)
        ON CONFLICT(code) DO UPDATE SET fetched_on=excluded.fetched_on,document=excluded.document""",
        [(code,stamp,json.dumps(value,ensure_ascii=False,separators=(',',':'))) for code,value in result.items()])


def parse_directory(rows):
    if not isinstance(rows,list) or not 1000 <= len(rows) <= 2000:
        raise ValueError('Le catalogue officiel reçu est incomplet.')
    result={}
    for row in rows:
        code,name,depts=row['code'],_validate_label(row['nom']),row.get('codesDepartements',[])
        if not CODE.fullmatch(code) or code in result or not all(re.fullmatch(r'(?:\d{2,3}|2[AB])', dept) for dept in depts):
            raise ValueError('Référentiel des intercommunalités invalide.')
        result[code]=dict(code=code,name=name,departments=depts)
    return result


@lru_cache(maxsize=1)
def bundled_directory():
    return parse_directory(json.loads(DIRECTORY_FILE.read_text(encoding='utf-8')))


def directory(db):
    row=db.execute("SELECT document FROM territory_reference WHERE code='epci-directory'").fetchone()
    return parse_directory(json.loads(row[0])) if row else bundled_directory()


def find_epcis(entries, query, normalize):
    keys=(normalize(query[:100]) or '').split()
    if not keys or len(''.join(keys))<2:
        return []
    phrase=' '.join(keys)
    matches=[]
    for item in entries.values():
        name=normalize(re.sub(r'^(?:CA|CC|CU|EPT|SAN)\s+', '', item['name']))
        if all(key in name or key==item['code'] for key in keys):
            matches.append((0 if name==phrase else 1 if name.startswith(phrase) else 2,name,item['code'],item))
    return [item[-1] for item in sorted(matches)[:12]]


def catalogue(db):
    row=db.execute("SELECT document FROM territory_reference WHERE code='catalogue'").fetchone()
    return parsed_catalogue(row[0]) if row else []


@lru_cache(maxsize=1)
def parsed_catalogue(document):
    return json.loads(document)


def geographical_mapping(towns, normalize):
    by_name=defaultdict(list)
    by_code={}
    for code,name,postals,epci in towns:
        by_name[normalize(name)].append((code,postals))
        by_code[code]=(name,epci)
    return by_name,by_code


def resolve_commune(declared, postal, correction, by_name, by_code, normalize):
    declared=(declared or '').strip()
    postal=(postal or '').strip()
    if correction and correction['commune_code'] in by_code and (
        correction['declared_city'],correction['declared_postal'])==(declared,postal):
        return correction['commune_code'],'manual'
    if not declared:return '', 'blank'
    matches=by_name.get(normalize(declared),[])
    if postal:matches=[item for item in matches if postal in item[1]]
    if len(matches)==1:return matches[0][0], 'automatic'
    return '', 'ambiguous' if matches else 'unresolved'


def department(code):
    return code[:3] if code.startswith(('97','98')) else code[:2]

def declaration_snapshot(user):
    return hashlib.sha256(json.dumps([(user[k] or '').strip() for k in ('city','postal_code')],
                                 ensure_ascii=False).encode()).hexdigest()


def search_communes(towns, epcis, query, normalize):
    keys=(normalize(query[:100]) or '').split()
    if not keys or len(''.join(keys))<2:return []
    phrase=' '.join(keys)
    ranked=[]
    parent_keys={}
    for code,name,postals,epci in towns:
        clean=normalize(name) or ''
        if epci not in parent_keys:
            title=epcis.get(epci,{}).get('name','')
            title=re.sub(r'^(?:CA|CC|CU|EPT|SAN)\s+','',title)
            parent_keys[epci]=title,normalize(title) or ''
        title,parent=parent_keys[epci]
        if not all(any(k in value for value in (clean,*postals,parent)) for k in keys):
            continue
        dept=department(code)
        detail=' · '.join(filter(None,(', '.join(postals),dept,title)))
        ranked.append((0 if clean==phrase else 1 if phrase in postals else 2 if clean.startswith(phrase) else 3,
                       clean,dept,code,dict(code=code,name=name,detail=detail)))
    return [item[-1] for item in sorted(ranked)[:15]]


def _recordset(db,indicator,start,end,category,*,all_accounts=False):
    lower,upper=window(db,start,end,max_days=None)
    if indicator in ('people','visits'):
        select="""SELECT u.id,u.city,u.postal_code,c.commune_code,c.declared_city,c.declared_postal,
            CASE WHEN u.id IS NULL THEN s.statistical_city ELSE u.city END AS declared,
            """+('1' if indicator=='people' else 'count(*)')+""" AS quantity
            FROM sessions s LEFT JOIN users u ON u.id=s.user_id
            LEFT JOIN territory_user_corrections c ON c.user_id=u.id
            WHERE check_in>=? AND check_in<? AND (?='' OR statistical_category=?)
            GROUP BY s.statistical_user_key"""
    elif indicator=='created':
        select="""SELECT u.id,u.city,u.postal_code,c.commune_code,c.declared_city,c.declared_postal,u.city AS declared,1 AS quantity
            FROM users u LEFT JOIN territory_user_corrections c ON c.user_id=u.id
            WHERE (?='' OR u.category=?)"""
        if all_accounts:return db.execute(select,(category,category))
        # A retained account is counted regardless of its origin/state;
        # only dated accounts can be assigned to a specific period.
        return db.execute(select+""" AND CASE WHEN length(u.created_at)=10 THEN
            date(u.created_at,'+0 days')=u.created_at AND u.created_at BETWEEN ? AND ? ELSE julianday(u.created_at)>=julianday(?) AND
            julianday(u.created_at)<julianday(?) END""",(category,category,start,end,lower,upper))
    else:
        from animation_attendance import PRESENT_SQL
        select=f"""SELECT a.id AS animation_id,u.id,u.city,u.postal_code,c.commune_code,c.declared_city,c.declared_postal,u.city AS declared,count(*) AS quantity
            FROM animation_bookings b JOIN fablab_services a ON b.service_id=a.id
            LEFT JOIN users u ON u.id=b.user_id LEFT JOIN territory_user_corrections c ON c.user_id=u.id
            WHERE a.id NOT IN (SELECT service_id FROM animation_cancellations) AND a.service_date BETWEEN ? AND ? AND b.environment='production'
                AND {PRESENT_SQL} AND (?='' OR u.category=?)
            GROUP BY a.id,u.id"""
        return db.execute(select,(start,end,category,category))
    return db.execute(select,(lower,upper,category,category))


def aggregate(db,indicator,start,end,category='',with_geometry=False,*,all_accounts=False):
    from app import normalize_text_key
    if indicator not in INDICATORS:raise ValueError('Indicateur territorial inconnu.')
    active=territory_codes(db)
    by_name,by_code=geographical_mapping(catalogue(db),normalize_text_key)
    refs={}
    for code in active:
        row=db.execute('SELECT fetched_on,document FROM territory_reference WHERE code=?',(code,)).fetchone()
        result=json.loads(row[1]) if row else {'name':code,'towns':[]}
        result['fetched_on']=row[0] if row else None
        refs[code]=result
        for town in result['towns']:
            # Same official fetch for boundaries and aggregation; do not rely on stale memberships.
            by_code[town['code']]=(town['name'],code)
    regions=Counter()
    places=Counter()
    event_counts=None
    if indicator=='attendance':
        from animation_attendance import period_observations
        event_counts=period_observations(db,start,end,category)
        regions['blank']+=sum(r['anonymous']+r['historical_present'] for r in event_counts.values())
    for row in _recordset(db,indicator,start,end,category,all_accounts=all_accounts):
        if event_counts is not None and row['animation_id'] not in event_counts:continue
        declared=(row['declared'] or '').strip()
        postal=(row['postal_code'] or '').strip()
        town,status=resolve_commune(declared,postal,row,by_name,by_code,normalize_text_key)
        quantity=row['quantity']
        if town:
            places[town]+=quantity
            key=by_code[town][1]
            regions[key if key in refs else 'other']+=quantity
        else:
            regions['unresolved' if declared else 'blank']+=quantity
    total=sum(regions.values())
    labels={key:refs[key]['name'] for key in active}|UNKNOWN
    answer={'total':total,'referenced':len(places),'filled_percent':round(100*(total-regions['blank'])/total,1) if total else None,
            'territories':[dict(code=key,name=name,count=regions[key]) for key,name in labels.items()],
            'communes':[dict(code=key,name=by_code[key][0],epci=by_code[key][1],count=places[key])
                        for key in sorted(places,key=lambda c:(-places[c],by_code[c][0]))],
            'dates':[entry['fetched_on'] for entry in refs.values() if entry['fetched_on']],
            'missing_contours':any(not entry['fetched_on'] for entry in refs.values()),
            'has_catalogue':bool(by_name)}
    if with_geometry:
        answer['geo']=project(refs,regions,places,total)
    return answer


def coarse(count):
    if count is None:return None
    # A missing/suppressed cell never distinguishes zero from 1–4.
    if count<DISCLOSURE_MIN:return None
    lower=count//DISCLOSURE_MIN*DISCLOSURE_MIN
    return [lower,lower+DISCLOSURE_MIN-1]


def diffusion_range(count):
    """Public territorial exports only. The MCP and support rules use coarse()."""
    if count<3:return None
    if count<5:return [3,4]
    lower=count//5*5
    return [lower,lower+4]


def diffusion_shapes(data,mode='commune',scope=''):
    """Do not carry exact data, percentages or totals into a map export."""
    if not data.get('geo'):return []
    return [dict(name=item['name'],path=item['path'],main=item['main'],
                 band=0 if item['count']<3 else 1+sum(item['count']>=value for value in (5,10,15,20,50)))
            for item in data['geo'][mode] if not scope or item['main']==(scope=='main')]


def diffusion_svg(data, mode, scope, title, period, translate):
    """Render the published bands only; never export the interactive SVG/DOM."""
    from xml.etree import ElementTree as xml
    items=diffusion_shapes(data,mode,scope)
    svg=xml.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':'0 0 900 660','role':'img','font-family':'sans-serif'})
    xml.SubElement(svg,'title').text=title
    xml.SubElement(svg,'rect',{'width':'900','height':'660','fill':'#fff'})
    def line(x,y,value,size=14):
        xml.SubElement(svg,'text',{'x':str(x),'y':str(y),'font-size':str(size),'fill':'#233740'}).text=value
    line(24,33,title,22)
    line(24,57,period)
    shapes=xml.SubElement(svg,'g',{'transform':'translate(0 60)'})
    for item in items:
        band=item['band']
        path=xml.SubElement(shapes,'path',{'d':item['path'],'fill':PALETTE[band],'stroke':'#657f8a','stroke-width':'1','fill-rule':'evenodd'})
        xml.SubElement(path,'title').text=f"{item['name']} · {translate(DIFFUSION_LABELS[band])}"
    for index,(color,label) in enumerate(zip(PALETTE,DIFFUSION_LABELS)):
        x=24+index*121
        xml.SubElement(svg,'rect',{'x':str(x),'y':'598','width':'20','height':'15','fill':color,'stroke':'#657f8a'})
        line(x+25,611,translate(label),11)
    line(24,638,ATTRIBUTION,11)
    return xml.tostring(svg,encoding='utf-8',xml_declaration=True)


def project(refs,regions,places,total,*,markers=None):
    all_bounds=[p for r in refs.values() for polygon in r.get('polygons',[]) for ring in polygon for p in ring]
    if not all_bounds:return None
    west,east=min(p[0] for p in all_bounds),max(p[0] for p in all_bounds)
    south,north=min(p[1] for p in all_bounds),max(p[1] for p in all_bounds)
    longitude_factor=max(.15,math.cos(math.radians((north+south)/2)))
    scale=min(850/max(.00001,(east-west)*longitude_factor),480/max(.00001,north-south))
    pad_x=(900-(east-west)*longitude_factor*scale)/2
    pad_y=(530-(north-south)*scale)/2
    def xy(pair):
        return (round(pad_x+(pair[0]-west)*longitude_factor*scale,1),round(pad_y+(north-pair[1])*scale,1))
    def item(data,count,code,parent='',main=False):
        # All path strings are generated from bounds-checked numbers.
        rings=[ring for polygon in data['polygons'] for ring in polygon]
        paths=''.join('M'+'L'.join(f'{x:g},{y:g}' for x,y in map(xy,ring))+'Z' for ring in rings)
        big=max(rings,key=len)
        center=xy(((max(p[0] for p in big)+min(p[0] for p in big))/2,(max(p[1] for p in big)+min(p[1] for p in big))/2))
        return {'code':code,'name':data['name'],'parent':parent,'main':main,'count':count,'path':paths,'band':share_band(count,total),
                'share':round(count*100/total,1) if total else None,'x':center[0],'y':center[1]}
    epcis=[];towns=[]
    for i,(code,data) in enumerate(refs.items()):
        if not data.get('polygons'):continue
        epcis.append(item(data,regions.get(code,0),code,main=i==0))
        towns.extend(item(town,places.get(town['code'],0),town['code'],data['name'],main=i==0) for town in data['towns'])
    for region in epcis:
        words=region['name'].split()
        region['map_label']=next((word for word in words if word not in ('CA','CC','CU','de','des','du','Communauté','Métropole')),region['name'])
    displayed=[]
    for town in sorted(towns,key=lambda v:-v['count']):
        if not town['count'] or len(displayed)>=7:continue
        label={'x':town['x'],'y':town['y'],'width':len(town['name'])*7.5}
        if any(abs(label['y']-old['y'])<26 and abs(label['x']-old['x'])<(label['width']+old['width'])/2+10 for old in displayed):
            continue
        town['map_label']=town['name']
        displayed.append(label)
    result={'commune':towns,'epci':epcis}
    if markers is not None:
        clusters={}
        for key,x,y in markers:
            if not (west<=x<=east and south<=y<=north):continue
            px,py=xy((x,y))
            bucket=(round(px/24),round(py/24))
            cluster=clusters.setdefault(bucket,{'x':px,'y':py,'ids':[]})
            cluster['ids'].append(key)
        result['pins']=list(clusters.values())
    return result


def refresh_later(path,codes,*,refresh_directory=True):
    from runtime_policy import external_allowed, storage_guard
    import sqlite3
    if not external_allowed(path):raise ValueError('L’accès réseau est désactivé sur cette instance.')
    with _jobs:
        if path in _refreshing:return False
        _refreshing.add(path)
    def worker():
        try:
            data={}
            errors=False
            if refresh_directory:
                try:
                    catalog=download(DIRECTORY_URL,600_000)
                    parse_directory(catalog)
                    data['epci-directory']=catalog
                except (OSError,ValueError,KeyError,TypeError):
                    errors=True
            if codes:
                try:data.update(fetch_reference(codes))
                except (OSError,ValueError,KeyError,TypeError):errors=True
            with storage_guard(path), sqlite3.connect(path) as db:
                if territory_codes(db)!=codes:return
                if data:
                    cache_reference(db,data,date.today().isoformat())
                    if 'catalogue' in data:
                        keep=['catalogue','epci-directory',*codes]
                        db.execute('DELETE FROM territory_reference WHERE code NOT IN ('+','.join('?'*len(keep))+')',keep)
                db.execute("""INSERT INTO app_settings VALUES('territory_refresh_status',?)
                    ON CONFLICT(key) DO UPDATE SET value=excluded.value""",('error' if errors else 'ready',))
        finally:
            with _jobs:_refreshing.discard(path)
    Thread(target=worker,name='territory-reference',daemon=True).start()
    return True


def register(app,api):
    import csv
    import io
    from flask import Response, abort, current_app, jsonify, redirect, render_template, request, url_for
    from evolution_routes import require_csrf, require_team
    from animation_program import csv_safe
    from i18n import flash, t as translate

    def territory_view(*, export=False):
        require_team(admin=True)
        db=api['get_database']()
        categories=category_list(db)
        periods=default_periods(db)
        preset=request.args.get('periode','tout')
        prior=periods.get(preset,periods['tout'])
        start,end=(request.args.get('debut',prior[0]),request.args.get('fin',prior[1]))
        full_directory=preset=='tout' and 'debut' not in request.args and 'fin' not in request.args
        export_period=dict(periode='tout') if full_directory else dict(debut=start,fin=end)
        category=request.args.get('categorie','')
        indicator=request.args.get('indicateur','created')
        mode='epci' if request.args.get('mode')=='epci' else 'commune'
        scope=request.args.get('territoire','')
        if scope not in ('','main','partners'):scope=''
        opts=dict(categories=categories,start=start,end=end,category=category,indicators=INDICATORS,indicator=indicator,mode=mode,
                  periods=periods,full_directory=full_directory,export_period=export_period,legend=zip(PALETTE,SHARE_LABELS),palette=PALETTE,
                  source=SOURCE,attribution=ATTRIBUTION,codes=' '.join(territory_codes(db)),status=setting(db,'territory_refresh_status'),scope=scope)
        opts['refreshing']=current_app.config['DATABASE'] in _refreshing
        try:
            if category and category not in {r[0] for r in categories}:raise ValueError('Catégorie inconnue.')
            data=aggregate(db,indicator,start,end,category,with_geometry=export!='csv',all_accounts=full_directory)
        except (ValueError,OverflowError) as exc:
            return render_template('territory_statistics.html',**opts,error=str(exc)),400
        if export=='svg':
            if not data['geo']:abort(404)
            title=translate('Rayonnement territorial')+' · '+translate(INDICATORS[indicator])
            period=translate('Tout le répertoire') if full_directory and indicator=='created' else start+' — '+end
            if category:period+=' · '+next(row[1] for row in categories if row[0]==category)
            return Response(diffusion_svg(data,mode,scope,title,period,translate),mimetype='image/svg+xml',
                headers={'Content-Disposition':'attachment; filename="rayonnement.svg"','Cache-Control':'private, no-store',
                         'Content-Security-Policy':"default-src 'none'; sandbox",'X-Content-Type-Options':'nosniff'})
        if export=='csv':
            buffer=io.StringIO(newline='')
            writer=csv.writer(buffer,delimiter=';')
            title=INDICATORS[indicator]
            if full_directory and indicator=='created':title+=' · '+translate('Tout le répertoire')
            writer.writerow(['Période',start,end,title])
            writer.writerow(['Source des contours',ATTRIBUTION, ', '.join(sorted(set(data['dates'])))])
            writer.writerow(['Code','Territoire','Valeur diffusable groupée'])
            for item in data['territories' if mode=='epci' else 'communes']:
                group=diffusion_range(item['count'])
                if mode=='commune' and group is None:continue  # do not disclose existence by listing that commune
                writer.writerow([csv_safe(item['code']),csv_safe(item['name']),
                                 f'{group[0]}–{group[1]}' if group else translate(DIFFUSION_LABELS[0])])
            return Response('\ufeff'+buffer.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="rayonnement-'+mode+'.csv"','Cache-Control':'private, no-store'})
        response=app.make_response(render_template('territory_statistics.html',**opts,data=data))
        response.headers['Cache-Control']='private, no-store'
        return response

    @app.get('/admin/statistiques/rayonnement')
    def admin_territory_statistics():
        return territory_view()

    @app.get('/admin/statistiques/rayonnement.csv')
    def admin_territory_statistics_csv():
        return territory_view(export='csv')

    @app.get('/admin/statistiques/rayonnement.svg')
    def admin_territory_statistics_svg():
        return territory_view(export='svg')

    @app.get('/admin/reglages/structure/territoires')
    def admin_territory_configuration():
        require_team(admin=True)
        db=api['get_database']()
        codes=territory_codes(db)
        entries=directory(db)
        selected=[entries.get(code,dict(code=code,name=code,departments=[])) for code in codes]
        stamps=[row[0] for code in codes
                if (row:=db.execute('SELECT fetched_on FROM territory_reference WHERE code=?',(code,)).fetchone())]
        return render_template('territory_configuration.html',selected=selected,codes=' '.join(codes),
            status=setting(db,'territory_refresh_status'),stamps=sorted(set(stamps)),source=SOURCE,
            refreshing=current_app.config['DATABASE'] in _refreshing)

    @app.get('/admin/reglages/structure/territoires/recherche')
    def admin_territory_search():
        require_team(admin=True)
        from app import normalize_text_key
        db=api['get_database']()
        matches=find_epcis(directory(db),request.args.get('q',''),normalize_text_key)
        response=jsonify(matches)
        response.headers['Cache-Control']='private, no-store'
        return response

    @app.post('/admin/statistiques/rayonnement/reglages')
    def admin_territory_settings():
        require_team(admin=True)
        require_csrf()
        db=api['get_database']()
        try:
            if request.form.get('action')=='refresh':
                refresh_later(current_app.config['DATABASE'],territory_codes(db))
                flash('Actualisation lancée. Vous pouvez continuer à travailler puis recharger cette page.','success')
            else:
                codes=parse_codes(request.form.get('codes',''))
                allowed=set(directory(db))|set(territory_codes(db))
                if set(codes)-allowed:raise ValueError('Sélectionnez un territoire du référentiel.')
                with db:
                    api['write_setting'](db,'territory_epci_codes',' '.join(codes))
                flash('Territoires enregistrés. Actualisez le référentiel pour afficher leurs contours.','success')
        except ValueError as exc:
            flash(str(exc),'error')
        return redirect(url_for('admin_territory_configuration'))

    @app.post('/admin/usagers/<int:user_id>/commune-statistique')
    def admin_territory_user(user_id):
        require_team(admin=True)
        require_csrf()
        db=api['get_database']()
        from outbound_actions import transaction
        code=request.form.get('territory_commune','').strip().upper()
        with transaction(db):
            row=db.execute('SELECT city,postal_code FROM users WHERE id=?',(user_id,)).fetchone()
            if not row:abort(404)
            submitted=request.form.get('territory_snapshot')
            if submitted is not None and submitted!=declaration_snapshot(row):
                flash('La commune déclarée a changé. Vérifiez la correspondance avant de réessayer.','error')
                return redirect(url_for('admin_edit_user',user_id=user_id,territoire=1,_anchor='territory-user'))
            if not code:
                db.execute('DELETE FROM territory_user_corrections WHERE user_id=?',(user_id,))
            elif COMMUNE.fullmatch(code) and any(item[0]==code for item in catalogue(db)):
                db.execute("""INSERT INTO territory_user_corrections VALUES(?,?,?,?)
                    ON CONFLICT(user_id) DO UPDATE SET commune_code=excluded.commune_code,
                    declared_city=excluded.declared_city,declared_postal=excluded.declared_postal""",
                    (user_id,code,(row[0] or '').strip(),(row[1] or '').strip()))
            else:
                flash('Choisissez une commune dans le référentiel local.','error')
                return redirect(url_for('admin_edit_user',user_id=user_id))
        flash('Association statistique enregistrée ; la déclaration d’origine est inchangée.','success')
        return redirect(url_for('admin_edit_user',user_id=user_id,territoire=1,_anchor='territory-user'))

    @app.get('/admin/usagers/communes-territoriales')
    def admin_territory_communes():
        require_team(admin=True)
        from app import normalize_text_key
        db=api['get_database']()
        data=search_communes(catalogue(db),directory(db),request.args.get('q',''),normalize_text_key)
        return jsonify(data),{'Cache-Control':'private, no-store'}

    @app.get('/admin/statistiques/rayonnement/correspondances')
    def admin_territory_unmatched():
        require_team(admin=True)
        from app import normalize_text_key
        db=api['get_database']()
        towns=catalogue(db)
        by_name,by_code=geographical_mapping(towns,normalize_text_key)
        unmatched=[]
        if towns:
            for row in db.execute("""SELECT u.id,u.first_name,u.last_name,u.city,u.postal_code,
                c.commune_code,c.declared_city,c.declared_postal FROM users u LEFT JOIN territory_user_corrections c ON c.user_id=u.id
                WHERE u.active=1 AND trim(coalesce(u.city,''))<>'' ORDER BY u.last_name,u.first_name,u.id"""):
                _,state=resolve_commune(row['city'],row['postal_code'],row,by_name,by_code,normalize_text_key)
                if state in ('ambiguous','unresolved'):unmatched.append(dict(row)|{'state':state})
                if len(unmatched)>100:break
        return render_template('territory_unmatched.html',users=unmatched[:100],truncated=len(unmatched)>100,ready=bool(towns)),{'Cache-Control':'private, no-store'}

    @app.context_processor
    def correction_for_form():
        from flask import session
        if request.endpoint!='admin_edit_user' or session.get('access_role')!='admin':
            return {}
        db=api['get_database']()
        from app import normalize_text_key
        uid=request.view_args['user_id']
        user=db.execute('SELECT city,postal_code FROM users WHERE id=?',(uid,)).fetchone()
        if not user:return {}
        towns=catalogue(db)
        by_name,by_code=geographical_mapping(towns,normalize_text_key)
        correction=db.execute('SELECT * FROM territory_user_corrections WHERE user_id=?',(uid,)).fetchone()
        code,state=resolve_commune(user['city'],user['postal_code'],correction,by_name,by_code,normalize_text_key)
        identified=by_code.get(code)
        area=directory(db).get(identified[1],{}).get('name','') if identified else ''
        return {'territorial_status':state,'territorial_has_catalogue':bool(towns),'territorial_previous':bool(correction),
                'territorial_identified':identified[0] if identified else '', 'territorial_epci':area,
                'territorial_declared':[part for part in (user['city'],user['postal_code']) if part],
                'territorial_snapshot':declaration_snapshot(user)}
