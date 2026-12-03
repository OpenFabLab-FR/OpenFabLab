"""Support statistics count entities distinctly and never infer time or work."""
from collections import Counter, defaultdict
from datetime import date
import json

from accompaniments import number, PROJECT_STATES
from participant_search import normalized
from territory_statistics import catalogue, geographical_mapping, resolve_commune, territory_codes, project, coarse, directory as epci_directory


def directory(db, query='', kind=''):
    keys=normalized(query[:120]).split()
    return [dict(row) for row in db.execute("""SELECT s.*,t.name AS type_name,
        (SELECT COUNT(*) FROM support_exchanges e WHERE e.structure_id=s.id) AS exchanges,
        (SELECT MAX(exchanged_on) FROM support_exchanges e WHERE e.structure_id=s.id) AS latest,
        (SELECT COUNT(*) FROM support_projects p WHERE p.structure_id=s.id) AS projects
        FROM support_structures s JOIN support_taxonomy t ON t.key=s.type_key
        WHERE (?='' OR s.type_key=?) ORDER BY s.normalized,s.id""",(kind,kind))
        if all(token in normalized(row['name']+' '+row['city']+' '+str(row['siret'] or '')) for token in keys)]


def geographies(db,structures):
    names,codes=geographical_mapping(catalogue(db),normalized)
    regions=territory_codes(db)
    refs={}
    epcis=epci_directory(db)
    for key in regions:
        cached=db.execute('SELECT document FROM territory_reference WHERE code=?',(key,)).fetchone()
        data=json.loads(cached[0]) if cached else {'name':key,'towns':[]}
        refs[key]=data
        for town in data['towns']:
            codes[town['code']]=(town['name'],key)
    for item in structures:
        selected=item['commune_code'] if item['commune_code'] in codes else None
        if not selected:
            selected,_=resolve_commune(item['city'],item['postal'],None,names,codes,normalized)
        name,epci=codes.get(selected,('', ''))
        item.update(place=selected,place_name=name,epci=epci,epci_name=(refs.get(epci,{}).get('name') or epcis.get(epci,{}).get('name','')),
                    scope=('main' if regions and epci==regions[0] else
                           'partner' if epci in refs else 'other' if selected else 'unknown'))
    return refs


def dashboard(db, start, end, filters=None, *, with_map=False, precise=False):
    from reservation_overview import bounds
    start,end=bounds(start,end)
    f=filters or {}
    ident=number(f.get('structure'))
    kind=f.get('type','')
    scope=f.get('territory','')
    place=f.get('commune','')
    stage=f.get('state','')
    category=f.get('category','')
    channel=f.get('channel','')
    if stage and stage not in PROJECT_STATES:raise ValueError('État de projet inconnu.')
    structures=directory(db,kind=kind)
    if ident is not None:structures=[s for s in structures if s['id']==ident]
    refs=geographies(db,structures)
    structure_by_id={s['id']:s for s in structures if (not scope or s['scope']==scope) and (not place or s['place']==place)}
    for item in structure_by_id.values():
        item.update(exchanges=0,received=0,linked_projects=set())
    by_cat=defaultdict(list)
    for item in db.execute("""SELECT x.exchange_id,t.key,t.name FROM support_exchange_categories x
        JOIN support_taxonomy t ON t.key=x.category_key JOIN support_exchanges e ON e.id=x.exchange_id
        WHERE e.exchanged_on BETWEEN ? AND ? ORDER BY t.position,t.name""",(start,end)):
        by_cat[item['exchange_id']].append((item['key'],item['name']))
    exchanges=[]
    months=defaultdict(lambda:{'received':0,'structures':set()})
    channels=Counter()
    categories=Counter()
    received=set()
    projects_helped=set()
    duration=[]
    first_inbound={row[0]:row[1] for row in db.execute("""SELECT structure_id,MIN(exchanged_on) FROM support_exchanges
        WHERE direction='received' GROUP BY structure_id""")}
    for item in db.execute("""SELECT e.*,t.name AS channel_name,p.state AS project_state,p.title AS project_title
      FROM support_exchanges e JOIN support_taxonomy t ON t.key=e.channel_key
      LEFT JOIN support_projects p ON p.id=e.project_id WHERE e.exchanged_on BETWEEN ? AND ?
      AND (?='' OR e.channel_key=?) AND (?='' OR p.state=?) ORDER BY e.exchanged_on DESC,e.id DESC""",
      (start,end,channel,channel,stage,stage)):
        structure=structure_by_id.get(item['structure_id'])
        selections=by_cat[item['id']]
        if structure is None or category and category not in {key for key,_ in selections}:continue
        month=months[item['exchanged_on'][:7]]
        month['structures'].add(structure['id'])
        if item['direction']=='received':
            month['received']+=1
            received.add(structure['id'])
        if item['project_id'] is not None:projects_helped.add(item['project_id'])
        structure['exchanges']+=1
        structure['received']+=int(item['direction']=='received')
        if item['project_id'] is not None:structure['linked_projects'].add(item['project_id'])
        if item['minutes'] is not None:duration.append(item['minutes'])
        channels[item['channel_name']]+=1
        categories.update(name for _,name in selections)
        exchanges.append(dict(item)|{'structure_name':structure['name'],'categories':[name for _,name in selections]})
    projects=[]
    for item in db.execute("""SELECT * FROM support_projects WHERE started_on<=?
        AND (?='' OR state=?) ORDER BY started_on DESC,id DESC""",(end,stage,stage)):
        sid=item['structure_id']
        if sid not in structure_by_id or (channel and item['id'] not in projects_helped):continue
        if not (item['id'] in projects_helped or start<=item['started_on'] or (item['closed_on'] and start<=item['closed_on']<=end)):
            continue
        selections=db.execute("""SELECT t.key,t.name FROM support_project_categories c
            JOIN support_taxonomy t ON t.key=c.category_key WHERE c.project_id=? ORDER BY t.position,t.name""",(item['id'],)).fetchall()
        if category and item['id'] not in projects_helped and category not in {r[0] for r in selections}:continue
        projects.append(dict(item)|{'structure_name':structure_by_id[sid]['name'],'categories':[r[1] for r in selections]})
    active={e['structure_id'] for e in exchanges}
    kinds=Counter(structure_by_id[key]['type_name'] for key in active)
    territories=Counter(structure_by_id[key]['scope'] for key in active)
    communes=defaultdict(lambda:dict(exchanges=0,received=0,projects=set(),structures=set()))
    for item in exchanges:
        record=structure_by_id[item['structure_id']]
        if not record['place']:continue
        counts=communes[record['place']]
        counts.update(name=record['place_name'],territory=record['scope'])
        counts['structures'].add(record['id'])
        counts['exchanges']+=1
        counts['received']+=int(item['direction']=='received')
        if item['project_id'] is not None: counts['projects'].add(item['project_id'])
    counts=dict(structures=len(active), solicited=len(received),
        businesses=sum(structure_by_id[sid]['type_key']=='business' for sid in active),
        new=sum(start<=first_inbound[sid]<=end for sid in received),
        received=sum(m['received'] for m in months.values()), exchanges=len(exchanges),
        opened=sum(start<=p['started_on']<=end for p in projects), helped=len(projects_helped),
        done=sum(p['state']=='done' and start<=p['closed_on']<=end for p in projects),
        minutes=sum(duration) if duration else None, timed=len(duration), located=len(active)-territories['unknown'])
    definition='Structures ayant au moins un échange dans la période, comptées par fiche. Les établissements distincts ne sont pas regroupés par entreprise mère.'
    result=dict(counts=counts, channels=channels, categories=categories, kinds=kinds, territories=territories,
        communes=[dict(code=key,name=value['name'],territory=value['territory'],exchanges=value['exchanges'],
                       received=value['received'],projects=len(value['projects']),structures=len(value['structures']))
                  for key,value in sorted(communes.items(),key=lambda entry:entry[1]['name'])],
        months=[dict(label=k,received=v['received'],structures=len(v['structures'])) for k,v in sorted(months.items())],
        structures=[v for v in structure_by_id.values() if v['id'] in active],
        exchanges=exchanges,projects=projects,definition=definition,start=start,end=end)
    if with_map:
        territories_by_code=Counter(structure_by_id[key]['epci'] for key in active)
        towns={key:len(value['structures']) for key,value in communes.items()}
        markers=[(s['id'],s['lon'],s['lat']) for s in result['structures'] if precise and s['lat'] is not None]
        result['geo']=project(refs,territories_by_code,towns,len(active),markers=markers)
    result['commune_choices']=sorted({(s['place'],s['place_name']) for s in structures if s['place']},key=lambda p:p[1])
    return result


def diffusion(report):
    """Deliberately omit geography, small cells, and cross-filterable breakdowns.

    The private dashboard still reports exact aggregates to authorized staff.
    """
    counts=report['counts']
    keys=('structures','solicited','businesses','new','received','exchanges','opened','helped','done','located')
    return {'definition':report['definition'],'start':report['start'],'end':report['end'],
            'counts':{key:coarse(counts[key]) for key in keys}}


def descriptive(report):
    """One reported project, or one independent exchange; no inferred grouping."""
    projects={p['id']:p for p in report['projects']}
    grouped=defaultdict(list)
    for exchange in report['exchanges']:
        group=('project',exchange['project_id']) if exchange['project_id'] in projects else ('exchange',exchange['id'])
        grouped[exchange['structure_id'],group].append(exchange)
    types={row['id']:row for row in report['structures']}
    result=[]
    for (sid,(kind,identifier)),items in grouped.items():
        project=projects.get(identifier) if kind=='project' else None
        def lines(key):return list(dict.fromkeys(item[key] for item in reversed(items) if item[key]))
        structure=types[sid]
        result.append(dict(structure_id=sid,structure=structure['name'],city=structure['city'],type=structure['type_name'],
            project_id=identifier if project else None,title=project['title'] if project else items[0]['subject'],
            need=project['need'] if project else '',answers=lines('answer'),
            results=list(dict.fromkeys(([project['result']] if project and project['result'] else [])+lines('result'))),
            state=project['state'] if project else '',count=len(items),last=items[0]['exchanged_on']))
    return sorted(result,key=lambda r:(normalized(r['structure']),r['structure_id'],r['last'],r['title']))


def mcp_year(db, year, businesses=False):
    from family_model import local_day
    from openfablab_mcp import Refused
    today=local_day(db)
    if not 2000<=year<=today.year:
        raise Refused('FILTER','Choisissez une année civile valide.')
    stored=db.execute('SELECT report FROM support_mcp_releases WHERE year=?',(year,)).fetchone()
    if stored:
        if businesses:raise Refused('FILTER','Seul le périmètre figé tous types est disponible pour cette année.')
        return json.loads(stored[0])
    if year==today.year:
        raise Refused('FILTER','L’instantané de l’année en cours doit être préparé dans les réglages Accompagnements.')
    filters={'type':'business'} if businesses else {}
    return diffusion(dashboard(db,f'{year}-01-01',f'{year}-12-31',filters))


def release_current_year(db):
    """One fixed, immutable all-types release. No date or cohort query oracle."""
    from datetime import timedelta
    from family_model import local_day
    today=local_day(db)
    if db.execute('SELECT 1 FROM support_mcp_releases WHERE year=?',(today.year,)).fetchone():
        raise ValueError('Un instantané est déjà disponible pour cette année.')
    through=today.replace(day=1)-timedelta(days=1)
    if through.year!=today.year:raise ValueError('Attendez la fin du premier mois de l’année.')
    data=dashboard(db,f'{today.year}-01-01',through.isoformat())
    if data['counts']['structures']<5:raise ValueError('Effectif insuffisant pour une diffusion via MCP.')
    # Omit overlapping subgroups and ratios. Retain the same result even after
    # year end: neither edits nor arbitrary filters can create a second release.
    report=diffusion(data)
    report['counts']={key:report['counts'][key] for key in ('structures','received','helped')}
    if data['counts']['solicited']<5:report['counts']['received']=None
    if sum(bool(s['linked_projects']) for s in data['structures'])<5:report['counts']['helped']=None
    report['scope']='all_types_frozen';report['reference_date']=through.isoformat()
    db.execute('INSERT INTO support_mcp_releases VALUES(?,?,?)',(today.year,through.isoformat(),json.dumps(report,ensure_ascii=False)))


def sharing_breakdown(report):
    """Public summary: disclose no category supported by fewer than five structures."""
    category_members=defaultdict(set)
    type_members=defaultdict(set)
    for item in report['exchanges']:
        for label in item['categories']:category_members[label].add(item['structure_id'])
    for item in report['structures']:type_members[item['scope']].add(item['id'])
    return {'categories':{label:band for label,identifiers in category_members.items() if (band:=coarse(len(identifiers)))},
            'territories':{scope:band for scope,identifiers in type_members.items() if (band:=coarse(len(identifiers)))}}
