"""Private structures, exchanges and project records. No other module writes."""
import re
import sqlite3
from datetime import date
from uuid import uuid4

from family_model import local_day, setting, timestamp
from participant_search import normalized

DIRECTIONS = {'received':'Sollicitation reçue','response':'Réponse','follow_up':'Suivi',
              'initiative':'Initiative du FabLab','unclassified':'Non précisé'}
PROJECT_STATES = {'ongoing':'En cours','waiting':'En attente','done':'Terminé',
                  'referred':'Orienté vers un partenaire','dropped':'Sans suite'}
TAXONOMIES = {'category':'Catégories d’accompagnement','type':'Types de structures','channel':'Modes d’échange'}


def field(form, key, limit, required=False, multiline=False):
    value = str(form.get(key) or '').strip()
    if not multiline:
        value = ' '.join(value.split())
    if (required and not value) or len(value)>limit or any(ord(char)<32 and char not in '\n\t\r' for char in value):
        raise ValueError('Vérifiez les champs obligatoires et la longueur du texte.')
    return value


def number(raw,maximum=2**31-1):
    if raw in (None,''):return None
    if not re.fullmatch(r'\d{1,10}',str(raw)) or not 0<=int(raw)<=maximum:
        raise ValueError('Saisissez un nombre entier dans les limites indiquées.')
    return int(raw)


def day(raw):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw or ''):
        raise ValueError('Saisissez une date valide.')
    return date.fromisoformat(raw).isoformat()


def row(db, table, key):
    # Callers use constant table names; never pass a request parameter.
    result=db.execute(f'SELECT * FROM support_{table} WHERE id=?',(key,)).fetchone()
    if result is None:raise LookupError('Élément introuvable.')
    return result


def taxonomy(db):
    return {kind:[dict(r) for r in db.execute("SELECT * FROM support_taxonomy WHERE kind=? AND key<>'_unrecorded' ORDER BY position,normalized,key",(kind,))]
            for kind in TAXONOMIES}


def taxonomy_uses(db, key, kind):
    fields={'type':(('support_structures','type_key'),),'channel':(('support_exchanges','channel_key'),),
            'category':(('support_exchange_categories','category_key'),('support_project_categories','category_key'))}
    return sum(db.execute(f'SELECT COUNT(*) FROM {table} WHERE {column}=?',(key,)).fetchone()[0]
               for table,column in fields[kind])


def manage_taxonomy(db, form):
    key=form.get('key');operation=form.get('manage')
    current=db.execute("SELECT kind,active FROM support_taxonomy WHERE key=? AND key<>'_unrecorded'",(key,)).fetchone()
    if not current:raise LookupError('Option introuvable.')
    kind=current[0];uses=taxonomy_uses(db,key,kind);target=None
    if operation in ('delete','replace') and form.get('confirmed')!='1':raise ValueError('Confirmation nécessaire.')
    if operation=='delete':
        if uses:raise ValueError('Cette option est utilisée. Archivez-la ou remplacez-la.')
        db.execute('DELETE FROM support_taxonomy WHERE key=?',(key,))
    elif operation in ('archive','restore'):
        db.execute('UPDATE support_taxonomy SET active=? WHERE key=?',(int(operation=='restore'),key))
    elif operation in ('up','down'):
        keys=[o['key'] for o in taxonomy(db)[kind] if o['active']]
        if key not in keys:raise ValueError('Réactivez cette option avant de la déplacer.')
        at=keys.index(key);new=at-1 if operation=='up' else at+1
        if 0<=new<len(keys):
            keys[at],keys[new]=keys[new],keys[at]
            db.executemany('UPDATE support_taxonomy SET position=? WHERE key=?',enumerate(keys))
    elif operation=='replace':
        target=form.get('replacement')
        if target in (key,'_unrecorded') or not target or number(form.get('uses'))!=uses:
            raise ValueError('Vérifiez de nouveau l’option et son nombre d’utilisations.')
        choice(db,target,kind)
        if kind=='category':
            for entity in ('exchange','project'):
                db.execute(f'INSERT OR IGNORE INTO support_{entity}_categories SELECT {entity}_id,? FROM support_{entity}_categories WHERE category_key=?',(target,key))
                db.execute(f'DELETE FROM support_{entity}_categories WHERE category_key=?',(key,))
        elif kind=='type':db.execute('UPDATE support_structures SET type_key=?,revision=revision+1 WHERE type_key=?',(target,key))
        else:db.execute('UPDATE support_exchanges SET channel_key=?,revision=revision+1 WHERE channel_key=?',(target,key))
        db.execute('UPDATE support_taxonomy SET active=0 WHERE key=?',(key,))
    else:raise ValueError('Action inconnue.')
    db.execute('INSERT INTO support_taxonomy_events(created_at,action,source_key,replacement_key,uses) VALUES(?,?,?,?,?)',
               (timestamp(),operation,key,target,uses))


def save_taxonomy(db, form):
    kind=form.get('kind')
    if kind not in TAXONOMIES:raise ValueError('Liste inconnue.')
    key=form.get('key') or uuid4().hex
    if key=='_unrecorded':raise ValueError('Ce libellé est réservé.')
    existing=db.execute('SELECT kind FROM support_taxonomy WHERE key=?',(key,)).fetchone()
    if (existing and existing[0]!=kind) or (not existing and form.get('key')):
        raise LookupError('Option introuvable.')
    name=field(form,'name',80,True)
    if not normalized(name):raise ValueError('Choisissez un nom lisible.')
    color=form.get('color','#307b9a')
    if not re.fullmatch(r'#[\da-fA-F]{6}',color):raise ValueError('Couleur invalide.')
    position=number(form.get('position'),1000)
    if position is None:
        position=db.execute("SELECT COALESCE(MAX(position),-1)+1 FROM support_taxonomy WHERE kind=? AND key<>'_unrecorded'",(kind,)).fetchone()[0]
    if not existing and db.execute('SELECT COUNT(*) FROM support_taxonomy WHERE kind=?',(kind,)).fetchone()[0]>=100:
        raise ValueError('Une liste peut contenir jusqu’à 100 options.')
    try:
        db.execute("""INSERT INTO support_taxonomy VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(key) DO UPDATE SET name=excluded.name, color=excluded.color,active=excluded.active,
           position=excluded.position,normalized=excluded.normalized""",
           (key,kind,name,color,int(form.get('active')=='1'),position,normalized(name)))
    except sqlite3.IntegrityError as exc:
        raise ValueError('Ce libellé existe déjà dans cette liste.') from exc


def choice(db,key,kind,old=()):
    option=db.execute('SELECT active FROM support_taxonomy WHERE kind=? AND key=?',(kind,key)).fetchone()
    if option is None or not option[0] and key not in old:
        raise ValueError('Sélectionnez une option active dans la liste.')
    return key


def assigned(db, entity, key):
    return [r[0] for r in db.execute(
        f'SELECT category_key FROM support_{entity}_categories WHERE {entity}_id=? ORDER BY category_key',(key,))]


def assign(db, entity, key, selections):
    picks=list(dict.fromkeys(selections))
    if len(picks)>12:raise ValueError('Sélectionnez jusqu’à 12 catégories.')
    previous=assigned(db,entity,key)
    for selected in picks:choice(db,selected,'category',previous)
    db.execute(f'DELETE FROM support_{entity}_categories WHERE {entity}_id=?',(key,))
    db.executemany(f'INSERT INTO support_{entity}_categories VALUES(?,?)',[(key,k) for k in picks])


def save_structure(db,form,key=None):
    previous=row(db,'structures',key) if key else None
    name=field(form,'name',180,True)
    client=number(form.get('billing_client_id'))
    if client and client!=(previous['billing_client_id'] if previous else None):
        if not db.execute('SELECT 1 FROM billing_clients WHERE id=? AND structure_name<>\'\'',(client,)).fetchone():
            raise ValueError('Choisissez une fiche client qui identifie une organisation.')
    siret=re.sub(r'\s+','',field(form,'siret',22)) or None
    if siret and not re.fullmatch('[0-9]{14}',siret):
        raise ValueError('Le SIRET doit comporter 14 chiffres.')
    city=field(form,'city',120)
    postal=field(form,'postal',12)
    address=field(form,'address',240)
    commune=field(form,'commune_code',5)
    if commune:
        from territory_statistics import catalogue
        if not any(r[0]==commune and normalized(r[1])==normalized(city) and (not postal or postal in r[2])
                   for r in catalogue(db)):
            raise ValueError('Choisissez une commune qui correspond au référentiel local.')
    geo_enabled=setting(db,'support_precise_locations','0')=='1'
    coords=[field(form,k,20) for k in ('lat','lon')]
    if any(coords):
        if not geo_enabled or form.get('verified_site')!='1' or not address:
            raise ValueError('Confirmez que les coordonnées décrivent un site professionnel vérifié.')
        try: lat,lon=map(lambda s:float(s.replace(',','.')),coords)
        except ValueError:raise ValueError('Indiquez une latitude et une longitude valides.') from None
        if not (-90<=lat<=90 and -180<=lon<=180):raise ValueError('Coordonnées hors limites.')
    else:
        lat,lon=(previous['lat'],previous['lon']) if previous and not geo_enabled else (None,None)
    values=(name,normalized(name),choice(db,form.get('type_key'),'type',(previous['type_key'],) if previous else ()),
            city,postal,address,siret,field(form,'contact',240),field(form,'notes',5000,multiline=True),client,commune,lat,lon)
    try:
        if previous is None:
            return db.execute("""INSERT INTO support_structures
               (name,normalized,type_key,city,postal,address,siret,contact,notes,billing_client_id,commune_code,lat,lon,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",(*values,timestamp())).lastrowid
        cursor=db.execute("""UPDATE support_structures SET name=?,normalized=?,type_key=?,city=?,postal=?,address=?,
            siret=?,contact=?,notes=?,billing_client_id=?,commune_code=?,lat=?,lon=?,revision=revision+1 WHERE id=? AND revision=?""",
            (*values,key,number(form.get('revision'))))
        if cursor.rowcount!=1:raise ValueError('La fiche a changé. Rechargez la page.')
        return key
    except sqlite3.IntegrityError as exc:
        raise ValueError('Ce SIRET ou ce lien de facturation appartient déjà à une fiche. Vérifiez le répertoire.') from exc


def save_project(db,form,structure_id,key=None,categories=()):
    row(db,'structures',structure_id)
    previous=row(db,'projects',key) if key else None
    if previous and previous['structure_id']!=structure_id:raise LookupError('Projet introuvable.')
    state=form.get('state','ongoing')
    today=local_day(db).isoformat()
    opened=day(form.get('started_on'))
    if state not in PROJECT_STATES or opened>today:
        raise ValueError('Vérifiez l’état et la date de début.')
    closed=day(form.get('closed_on')) if state not in ('ongoing','waiting') else None
    if closed and not opened<=closed<=today:
        raise ValueError('La date de clôture doit suivre le début sans dépasser aujourd’hui.')
    values=(field(form,'title',180,True),opened,closed,state,field(form,'need',4000,multiline=True),
            field(form,'result',4000,multiline=True),field(form,'notes',5000,multiline=True))
    if previous is None:
        key=db.execute("""INSERT INTO support_projects(structure_id,title,started_on,closed_on,state,need,result,notes)
            VALUES(?,?,?,?,?,?,?,?)""",(structure_id,*values)).lastrowid
    else:
        cursor=db.execute("""UPDATE support_projects SET title=?,started_on=?,closed_on=?,state=?,need=?,result=?,notes=?,
            revision=revision+1 WHERE id=? AND revision=?""",(*values,key,number(form.get('revision'))))
        if cursor.rowcount!=1:raise ValueError('Le projet a changé. Rechargez la page.')
    assign(db,'project',key,categories)
    return key


def save_exchange(db,form,key=None,categories=()):
    previous=row(db,'exchanges',key) if key else None
    structure=previous['structure_id'] if previous else number(form.get('structure_id'))
    row(db,'structures',structure)
    when=day(form.get('exchanged_on'))
    if when>local_day(db).isoformat():raise ValueError('Un échange enregistré ne peut pas être daté dans le futur.')
    project=number(form.get('project_id'))
    inline=field(form,'new_project',180)
    if inline:
        if project or previous:raise ValueError('Choisissez un projet existant ou créez-en un nouveau, pas les deux.')
        project=save_project(db,dict(title=inline,started_on=when),structure)
    if project and row(db,'projects',project)['structure_id']!=structure:
        raise ValueError('Ce projet appartient à une autre structure.')
    direction=form.get('direction','received')
    if direction not in DIRECTIONS:raise ValueError('Sens de l’échange invalide.')
    staff=number(form.get('staff_id'))
    if staff and staff!=(previous['staff_id'] if previous else None) and not db.execute(
            "SELECT 1 FROM users WHERE id=? AND active=1 AND category IN ('volunteer','voluntary','fabmanager','staff','intern')",(staff,)).fetchone():
        raise ValueError('Sélectionnez un membre actif de l’équipe.')
    channel=form.get('channel_key')
    if not channel or channel=='_unrecorded':
        channel='_unrecorded'
        db.execute("INSERT OR IGNORE INTO support_taxonomy VALUES('_unrecorded','channel','Non renseigné','#307b9a',0,1001,?)",('\x00ofl:unrecorded',))
    else:channel=choice(db,channel,'channel',(previous['channel_key'],) if previous else ())
    values=(when,channel,
            direction,field(form,'subject',180,True),field(form,'answer',4000,multiline=True),
            number(form.get('minutes'),1440),staff,field(form,'result',2000,multiline=True),
            field(form,'notes',5000,multiline=True),project)
    if previous is None:
        key=db.execute("""INSERT INTO support_exchanges (structure_id,exchanged_on,channel_key,direction,subject,answer,
            minutes,staff_id,result,notes,project_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (structure,*values,timestamp())).lastrowid
    else:
        cursor=db.execute("""UPDATE support_exchanges SET exchanged_on=?,channel_key=?,direction=?,subject=?,answer=?,minutes=?,
            staff_id=?,result=?,notes=?,project_id=?,revision=revision+1 WHERE id=? AND revision=?""",
            (*values,key,number(form.get('revision'))))
        if cursor.rowcount!=1:raise ValueError('L’échange a changé. Rechargez la page.')
    assign(db,'exchange',key,categories)
    return key


def attach(db,key,project_id,revision):
    exchange=row(db,'exchanges',key)
    if project_id is not None and row(db,'projects',project_id)['structure_id']!=exchange['structure_id']:
        raise ValueError('Ce projet appartient à une autre structure.')
    cursor=db.execute('UPDATE support_exchanges SET project_id=?,revision=revision+1 WHERE id=? AND revision=?',
                      (project_id,key,revision))
    if cursor.rowcount!=1:raise ValueError('L’échange a changé. Rechargez la page.')


def add_photo(db,project,upload):
    from resource_profile import picture
    row(db,'projects',project)
    if not upload or not upload.filename:raise ValueError('Sélectionnez une photo.')
    if db.execute('SELECT COUNT(*) FROM support_photos WHERE project_id=?',(project,)).fetchone()[0]>=6:
        raise ValueError('Un projet peut contenir jusqu’à six photos.')
    # Existing validator re-encodes a bounded image without EXIF or GPS.
    content=picture(upload)
    if not content or len(content)>1_000_000:raise ValueError('La photo préparée ne doit pas dépasser 1 Mo.')
    return db.execute('INSERT INTO support_photos(project_id,photo,created_at) VALUES(?,?,?)',
        (project,content,timestamp())).lastrowid
