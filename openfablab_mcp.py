"""Local MCP use cases. SQL is fixed and no personal records are exported."""
import mcp_238
import mcp_240
import hashlib
import hmac
import json
import re
import secrets
import time
from datetime import date, datetime

from animation_information import validate_url
from animation_publication import visibility_key
from family_model import setting

PERMISSIONS = {
    **mcp_238.PERMISSIONS,
    'animations.read': 'Consulter les animations et le calendrier',
    'animations.capacity': 'Consulter les capacités et les disponibilités',
    'animations.booking_status': 'Consulter le remplissage opérationnel des animations publiées',
    'animations.create': 'Créer des animations',
    'animations.edit': 'Modifier des animations',
    'animations.publish': 'Publier des animations sur WordPress',
    'animations.unpublish': 'Retirer des animations de la publication',
    'resources.read': 'Consulter les ressources',
    'resources.edit': 'Modifier la disponibilité des ressources',
    'resources.profile.edit': 'Proposer la modification d’une fiche ressource déjà publique',
    'summary.read': 'Consulter les indicateurs anonymisés',
    'tasks.read': 'Consulter le nombre d’éléments à traiter',
    'accounts.requests.read':'Consulter les demandes de comptes sans données nominatives',
    'accounts.requests.decide':'Traiter les demandes de comptes après vérification',
    'statistics.read': 'Consulter les statistiques agrégées',
    'statistics.territory': 'Consulter le rayonnement territorial agrégé',
    'diagnostic.read':'Consulter un état technique expurgé',
    'themes.read':'Consulter les thèmes et l’ambiance de la borne',
    'themes.edit':'Choisir le thème et l’ambiance de la borne',
    'accompaniments.statistics':'Consulter la synthèse annuelle agrégée des accompagnements',
    'accompaniments.structures.read':'Rechercher les structures accompagnées',
    'accompaniments.structures.edit':'Créer et modifier les structures accompagnées',
    'accompaniments.directory.link':'Rechercher et réutiliser l’identité des organisations de Facturation',
    'accompaniments.exchanges.read':'Consulter les échanges et sollicitations internes',
    'accompaniments.exchanges.edit':'Créer et modifier les échanges',
    'accompaniments.projects.read':'Consulter les projets accompagnés',
    'accompaniments.projects.edit':'Créer et modifier les projets accompagnés',
    'accompaniments.internal_report':'Consulter les bilans internes exacts des accompagnements',
    'calendar.read': 'Consulter le calendrier en lecture seule',
    'animations.notes.read': 'Lire les notes internes des animations',
    'animations.notes.edit': 'Modifier les notes internes des animations',
    'animations.speakers.read': 'Consulter les effectifs des intervenants',
    'animations.speakers.edit': 'Gérer les intervenants extérieurs',
    'maintenance.read': 'Consulter les opérations de maintenance',
    'maintenance.intervention.edit': 'Enregistrer ou modifier une intervention réalisée',
    'maintenance.plan.edit': 'Planifier une opération de maintenance',
    'maintenance.reminder.create': 'Créer un rappel d’entretien',
    'maintenance.release':'Consigner une remise en service administrative',
}
RETENTION = (7, 15, 30, 60, 90)
APPROVALS = {
    **mcp_238.APPROVALS,
    'drafts':('Création et modification des brouillons','Concerne les nouvelles animations, les brouillons et leur duplication.'),
    'published':('Modification des animations publiées','Concerne les horaires, la liste d’attente et les autres réglages d’une animation déjà visible.'),
    'visibility':('Publication et retrait de publication','Concerne le passage d’un brouillon au site public et son retrait du catalogue.'),
    'resources':('Ressources et maintenance','Concerne aussi les remises en service administratives autorisées explicitement.'),
    'themes':('Thèmes de la borne','Concerne le thème, l’ambiance et les animations décoratives.'),
    'support':('Accompagnements','Concerne les écritures sur les structures, les projets et les échanges.'),
    'accounts':('Demandes de comptes','L’application directe ne remplace jamais la vérification d’identité ou du responsable.'),
}
VISIBILITY_ACTIONS = ('animations.publish','animations.unpublish')
KEY = re.compile(r'[A-Za-z0-9_-]{1,72}\Z')
TOKEN = re.compile(r'ofl_([a-f0-9]{24})_[\w-]{43}\Z', re.ASCII)
BASE_FIELDS = {
    'title': dict(type='string', minLength=1, maxLength=160),
    'service_date': dict(type='string', format='date'),
    'start_time': dict(type='string', pattern=r'^\d{2}:\d{2}$'),
    'end_time': dict(type='string', pattern=r'^\d{2}:\d{2}$'),
    'expected_participants': dict(type='integer', minimum=0, maximum=100000),
    'minimum_age': dict(type='integer', minimum=0, maximum=120),
    'description': dict(type='string', maxLength=3000),
    'information_url': dict(type='string', maxLength=500),
}
REQUIRED = ('title','service_date','start_time','end_time','expected_participants','minimum_age')
ONLINE_FIELDS = ('environment','audience','signup_open_at','close_minutes','accompaniment_under_age',
                 'waitlist_enabled','waitlist_limit_mode','waitlist_limit_value','reminder_one_hours',
                 'reminder_two_hours','booking_mode','slot_duration_minutes','slot_gap_minutes','slot_capacity')
BOOKING_FIELDS = {
    'online_environment':dict(type='string', pattern='^(production|test)$'),
    'online_audience':dict(type='string', pattern='^(registered|all)$'),
    'signup_open_at':dict(type='string', maxLength=45,
        description='Date et heure ISO de l’ouverture des inscriptions ; fuseau du FabLab si aucun décalage. Chaîne vide pour retirer la date.'),
    'close_minutes':dict(type='integer',minimum=0,maximum=1440),
    'accompaniment_under_age':dict(type='integer',minimum=0,maximum=120),
    'waitlist_enabled':dict(type='boolean'),
    'waitlist_limit_mode':dict(type='string',pattern='^(general|custom|unlimited)$'),
    'waitlist_limit_value':dict(type='integer',minimum=0,maximum=100000),
    'reminder_one_hours':dict(type='integer',minimum=0,maximum=168),
    'reminder_two_hours':dict(type='integer',minimum=0,maximum=168),
    'booking_mode':dict(type='string',pattern='^(whole|slots)$'),
    'slot_duration_minutes':dict(type='integer',minimum=1,maximum=480),
    'slot_gap_minutes':dict(type='integer',minimum=0,maximum=480),
    'slot_capacity':dict(type='integer',minimum=1,maximum=100000),
    'hide_before_opening':dict(type='boolean'),
}
SERVICE = 'SELECT * FROM fablab_services WHERE service_type=\'animation\''


class Refused(ValueError):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code, self.details = code, details


def dump(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def digest(raw):
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def client_label(label):
    label = label.strip()
    if not 1 <= len(label) <= 80 or any(ord(ch)<32 for ch in label):
        raise Refused('CLIENT_NAME', 'Indiquez un nom de client de 1 à 80 caractères.')
    return label


def new_client(db, label, permissions=(), require_approval=True, now=None):
    label=client_label(label)
    if not set(permissions) <= PERMISSIONS.keys():
        raise Refused('PERMISSIONS', 'Permissions inconnues.')
    identifier = secrets.token_hex(12)
    token = 'ofl_'+identifier+'_'+secrets.token_urlsafe(32)
    now = int(time.time() if now is None else now)
    db.execute('INSERT INTO mcp_clients VALUES (?,?,?,?,?,?,NULL,NULL)',
               (identifier,label,digest(token),dump(sorted(set(permissions))),int(require_approval),now))
    event(db,identifier,'client.add','ok',now=now)
    notify(db,'mcp_client',identifier)
    return token


def authenticate(db, token):
    match = TOKEN.fullmatch(token)
    if not match:
        return None
    client = db.execute('SELECT * FROM mcp_clients WHERE id=? AND revoked_at IS NULL',(match[1],)).fetchone()
    return client if client and hmac.compare_digest(client['token_digest'], digest(token)) else None


def renew_client(db,identifier):
    token='ofl_'+identifier+'_'+secrets.token_urlsafe(32)
    if db.execute('UPDATE mcp_clients SET token_digest=? WHERE id=? AND revoked_at IS NULL',
                  (digest(token),identifier)).rowcount!=1:
        raise Refused('ACCESS_REVOKED','Ce client n’est plus actif.')
    return token


def event(db, client, action, result, op=None, now=None):
    db.execute('INSERT INTO mcp_events(client_id,action,result,operation_id,happened_at) VALUES (?,?,?,?,?)',
               (client,action,result,op,int(time.time() if now is None else now)))


def notify(db, kind, reference):
    """Reuse the durable Discord outbox; pass only a technical dedupe key."""
    from reservation_notifications import discord_event_enabled, queue
    if not discord_event_enabled(db,kind):return
    environment='test' if setting(db,'online_relay_environment','production')=='test' else 'production'
    queue(db,'mcp/'+kind+'/'+reference,kind,environment=environment)


def notify_operation(db,kind,operation,now,*,total=1):
    from reservation_notifications import mcp_notice
    environment='test' if setting(db,'online_relay_environment','production')=='test' else 'production'
    mcp_notice(db,kind,operation,environment,now,total=total)


def failure_notice(db,operation,total,now):
    notify_operation(db,'mcp_failure',operation,now,total=total)


def direct_failure_notice(db,client,action,args,now):
    if type(args) is not dict:return
    group,request=args.get('group_key',''),args.get('request_key','')
    if not isinstance(group,str) or not isinstance(request,str) or not KEY.fullmatch(request) or (group and not KEY.fullmatch(group)):return
    record=dict(id=digest(dump([client['id'],action,request])),client_id=client['id'],
                group_key=group,group_hash=digest(group),action=action)
    failure_notice(db,record,None,now)


def permits(client, scope):
    return client and scope in json.loads(client['permissions'])


def approval_settings(db, client):
    # The original column remains the setting for drafts. The other preferences
    # use the existing per-object settings store and need no backfill.
    return {'drafts':bool(client['require_approval']),
            'resources':setting(db,f'mcp_approval_{client["id"]}_resources',str(client['require_approval']))!='0',
            **{key:setting(db,f'mcp_approval_{client["id"]}_{key}','1')!='0' for key in ('published','visibility','themes','support','accounts',*mcp_238.APPROVALS)}}


def approval_required(db, client, action, state):
    options=approval_settings(db,client)
    if action in VISIBILITY_ACTIONS:return options['visibility']
    if action=='resources.edit':
        return (options['resources']
                or (state['resource']['announce'] and state['resource']['public_listed']))
    if action=='animations.edit' and state['online'] and state['online']['enabled']:return options['published']
    return options['drafts']


def touch(db, client, now):
    if (client['last_used_at'] or 0) + 60 <= now:
        db.execute('UPDATE mcp_clients SET last_used_at=? WHERE id=? AND revoked_at IS NULL',(now,client['id']))


def date_key(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat()==value:
            return parsed
    except (TypeError, ValueError):
        pass
    raise Refused('DATE', 'Indiquez une date au format AAAA-MM-JJ.')


def escape_like(s):
    return s.replace('!', '!!').replace('%', '!%').replace('_', '!_')


def service_row(db, target):
    row = db.execute(SERVICE+' AND id=?',(target,)).fetchone()
    if not row:
        raise Refused('NOT_FOUND', 'Cette animation est introuvable.')
    return row


def snapshot(db, target):
    row = service_row(db,target)
    config = db.execute('SELECT * FROM animation_reservation_config WHERE service_id=?',(target,)).fetchone()
    slots = db.execute('SELECT slot_uuid, starts_at, ends_at, capacity, active FROM animation_slots WHERE service_id=? ORDER BY slot_uuid',(target,))
    values = {k:row[k] for k in BASE_FIELDS}
    values.update(amount_cents=row['amount_cents'],updated_at=row['updated_at'],actual_participants=row['actual_participants'])
    online = {k:config[k] for k in (*ONLINE_FIELDS,'enabled','capacity','updated_at')} if config else None
    return dict(animation=values,online=online,slots=[list(s) for s in slots],
                hidden=setting(db,visibility_key(target),'0'))


def detail(db, target, client):
    state = snapshot(db,target)
    fields = {k:v for k,v in state['animation'].items() if k in ('title','service_date','start_time','end_time','minimum_age','description','information_url','amount_cents')}
    fields.update(id=target, published=bool(state['online'] and state['online']['enabled']))
    fields['pricing']='historical_amount' if fields['amount_cents'] is not None else 'not_managed'
    from animation_lifecycle import cancellation
    cancelled=cancellation(db,target)
    if cancelled:
        fields['cancelled']=True
    if state['online']:
        fields['reservation']={k:state['online'][k] for k in ONLINE_FIELDS if k!='slot_capacity' or permits(client,'animations.capacity')}
        fields['reservation']['hide_before_opening']=state['hidden']=='1'
    if permits(client,'animations.capacity'):
        from reservations_sync import booking_capacity_used
        capacity = state['online']['capacity'] if state['online'] else state['animation']['expected_participants']
        counts = dict(db.execute("""SELECT status,count(*) FROM animation_bookings WHERE service_id=?
            AND status IN ('confirmed','waitlisted','offer_pending') GROUP BY status""",(target,)))
        slot_mode = state['online'] and state['online']['booking_mode']=='slots'
        config_walkin = db.execute('SELECT quantity FROM animation_walkins WHERE service_id=?',(target,)).fetchone()
        if slot_mode:
            from animation_slots import slots_summary
            from reservations_sync import pending_confirmation_ids
            slots=slots_summary(db,target,setting(db,'structure_timezone','Europe/Paris'))
            pending=pending_confirmation_ids(db,target)
            held={}
            if pending:
                for slot,identifier in db.execute("SELECT slot_uuid,external_uuid FROM animation_bookings WHERE service_id=? AND status='waitlisted'",(target,)):
                    if identifier in pending:held[slot]=held.get(slot,0)+1
            def remaining(s):return max(0,s['available']-held.get(s['slot_uuid'],0))
            available=sum(map(remaining,slots))
            fields['slot_count']=len(slots)
            fields['slots']=[dict(start=s['starts_at'],end=s['ends_at'],capacity=s['capacity'],
                                 waiting=s['waiting'],available=remaining(s)) for s in slots[:40]]
        else:
            available = max(0,(capacity or 0)-booking_capacity_used(db,target)-(config_walkin[0] if config_walkin else 0))
        fields.update(capacity=capacity, confirmed=counts.get('confirmed',0), waiting=counts.get('waitlisted',0), available=available)
        if state['online'] and state['online']['enabled'] and state['online']['environment']=='production' and not slot_mode:
            fields['availability']=mcp_238.overview(db,target)
            fields['available']=fields['availability']['available']
    if cancelled and 'available' in fields:
        fields['available']=0
        for slot in fields.get('slots',()):
            slot['available']=0
    return fields


def listing(db, args, client=None):
    from datetime import timedelta
    from family_model import local_day
    from mcp_238 import fold, matches
    first = date_key(args['from_date']) if 'from_date' in args else local_day(db)
    last = date_key(args['to_date']) if 'to_date' in args else first+timedelta(days=365)
    if not 0 <= (last-first).days <= 366:
        raise Refused('DATE_RANGE', 'Choisissez une période de 366 jours maximum.')
    q = fold(args.get('query'))
    rows = db.execute("""SELECT id,title,description,service_date,start_time,end_time,
        id IN (SELECT service_id FROM animation_cancellations) AS cancelled FROM fablab_services WHERE service_type='animation' AND service_date BETWEEN ? AND ?
        ORDER BY service_date,start_time,id""",(first.isoformat(),last.isoformat()))
    hits = [r for r in rows if matches(q,r['title'],r['description'])]
    items = []
    offset=args.get('offset',0)
    for r in hits[offset:offset+args.get('limit',25)]:
        item={k:r[k] for k in ('id','title','service_date','start_time','end_time')}
        if r['cancelled']:item['cancelled']=True
        if q:
            item['match']='title' if matches(q,r['title']) else 'description'
        if permits(client,'animations.capacity'):
            details=detail(db,r['id'],client)
            item.update({k:details[k] for k in ('confirmed','capacity','waiting','available','reservation','minimum_age','published','availability') if k in details})
        items.append(item)
    return dict(animations=items,total=len(hits),choice_required=len(hits)>1)


def resources(db, query='', limit=25, target=None):
    """Return operational fields only; no internal notes, reports or borrower."""
    from resource_loans import availability
    if target:
        rows=db.execute("""SELECT r.resource_uuid,r.name,t.name AS category FROM resources r
            JOIN resource_types t USING(type_key) WHERE r.archived_at IS NULL AND r.resource_uuid=?""",(target,)).fetchall()
        if not rows:raise Refused('RESOURCE_NOT_FOUND','Cette ressource est introuvable.')
    else:
        rows=db.execute("""SELECT r.resource_uuid,r.name,t.name AS category FROM resources r
            JOIN resource_types t USING(type_key) WHERE r.archived_at IS NULL AND r.name LIKE ? ESCAPE '!'
            ORDER BY r.name,r.resource_uuid LIMIT ?""",('%'+escape_like(query)+'%',limit)).fetchall()
    items=[]
    for r in rows:
        state=availability(db,r['resource_uuid'])
        info=dict(id=r['resource_uuid'],title=r['name'],category=r['category'],status=state['status'],available=state['available'])
        if target:
            info['documentation']=[dict(d) for d in db.execute("""SELECT d.title,d.language
                FROM resource_documents d JOIN resource_document_links x USING(document_uuid)
                WHERE d.archived_at IS NULL AND d.public=1 AND x.resource_uuid=? ORDER BY d.title LIMIT 30""",(target,))]
            from resource_profile import public_projection
            overview=public_projection(db,r['resource_uuid'])
            if overview:info['profile']=overview
        items.append(info)
    return items[0] if target else {'resources':items}


def aggregate_summary(db, modules, tasks=False):
    from admin_summary import build
    result=build(db,modules,'admin',actions_only=tasks)
    if tasks:
        groups={}
        for item in result['actions']:
            groups[item['kind']]=groups.get(item['kind'],0)+item['count']
        return {'total':result['action_count'],'categories':groups}
    return {'indicators':[dict(label=row['title'],count=row['count']) for row in result['cards']]}


def form_from_state(state):
    svc, online = state['animation'], state['online']
    form = {key:str(svc[key]) if svc[key] is not None else '' for key in BASE_FIELDS}
    if online:
        form.update({key:str(online[key]) if online[key] is not None else '0' if key.startswith('reminder_') else ''
                     for key in ONLINE_FIELDS})
        for key in ('enabled','audience','environment'):
            form['online_'+key] = str(online[key])
        if online['capacity'] is not None:
            form['expected_participants'] = str(online['capacity'])
    form['hide_before_opening'] = state['hidden']
    return form


def normalize(db, changes, parser, state=None):
    unknown = set(changes)-(BASE_FIELDS.keys()|BOOKING_FIELDS.keys())
    if unknown:
        raise Refused('FIELDS', 'Certains champs ne sont pas modifiables via MCP.')
    if state and state['animation']['amount_cents'] is not None:
        raise Refused('LEGACY_PRICE','Cette animation possède un tarif historique. Utilisez sa fiche pour modifier ce dossier.')
    if state and state['slots'] and set(changes)&{'service_date','start_time','end_time','expected_participants',
            'booking_mode','slot_duration_minutes','slot_gap_minutes','slot_capacity'}:
        raise Refused('SLOT_GEOMETRY','Modifiez les horaires et les capacités de créneaux depuis la fiche.')
    form = form_from_state(state) if state else {}
    if not state:
        required = [key for key in REQUIRED if key not in changes]
        if required:
            raise Refused('MISSING_FIELDS','Complétez les informations indispensables.',missing=required)
        form['waitlist_enabled']=setting(db,'reservation_waitlist_enabled','1')
        form['online_audience']='registered'
    form.update({key:str(int(value)) if type(value) is bool else str(value) for key,value in changes.items()})
    form['service_type']='animation'
    date_key(form['service_date'])
    values, errors = parser(form)
    if errors:
        raise Refused('ANIMATION_INVALID','Certains champs sont invalides.',errors=errors)
    try:
        form['information_url']=validate_url(form.get('information_url',''))
    except ValueError as error:
        raise Refused('INFORMATION_URL',str(error)) from None
    return values,form


def conflicts(db, values, target=None):
    hits = db.execute(SERVICE+""" AND service_date=? AND id<>?
        AND start_time<? AND end_time>? ORDER BY start_time,id LIMIT 20""",
        (values['service_date'],target or 0,values['end_time'],values['start_time']))
    rows = [dict(id=r['id'],title=r['title'],start_time=r['start_time'],end_time=r['end_time']) for r in hits]
    identical = db.execute(SERVICE+""" AND service_date=? AND id<>?
        AND start_time=? AND end_time=? AND title=? COLLATE NOCASE LIMIT 1""",
        (values['service_date'],target or 0,values['start_time'],values['end_time'],values['title'])).fetchone()
    return rows, identical['id'] if identical else None


def dependencies(db, target):
    # Do not erase even cancelled participants or attendance history.
    for table in ('animation_bookings','family_booking_groups','billing_records','resource_bookings',
                  'animation_walkins','family_reservation_offers','reservation_discord_events'):
        if db.execute('SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=?',(table,)).fetchone():
            if db.execute(f'SELECT 1 FROM {table} WHERE service_id=? LIMIT 1',(target,)).fetchone():
                return True
    return bool(db.execute("SELECT 1 FROM calendar_visibility WHERE event_kind='animation' AND event_key=?",(str(target),)).fetchone())


def harmless_waitlist_limit(action, state, changes):
    return (action=='animations.edit' and bool(state and state['online'] and state['online']['waitlist_enabled'])
            and bool({'waitlist_limit_mode','waitlist_limit_value'} & changes.keys())
            and set(changes)<={'waitlist_enabled','waitlist_limit_mode','waitlist_limit_value'}
            and changes.get('waitlist_enabled',True) is True)


def check_animation_change(db, action, state, target, changes):
    from animation_lifecycle import cancellation
    if target and cancellation(db,target):
        raise Refused('CANCELLED','Cette animation est annulée.')
    if action in VISIBILITY_ACTIONS:
        published=bool(state and state['online'] and state['online']['enabled'])
        if published==(action=='animations.publish'):
            raise Refused('NO_CHANGE','La visibilité de cette animation est déjà dans l’état demandé.')
    linked=bool(state and action!='animations.duplicate' and dependencies(db,target))
    if linked and not harmless_waitlist_limit(action,state,changes):
        raise Refused('DEPENDENCIES','Cette animation a des inscriptions ou un historique ; utilisez sa fiche.')
    return linked


def operation_result(row):
    result=dict(operation_id=row['id'],status=row['status'])
    if row['action'] in mcp_238.ACTIONS:
        return result|{k:v for k,v in json.loads(row['after_state'] or '{}').items() if k!='revision'}
    if row['action']=='accounts.requests.decide':
        return result|{k:v for k,v in json.loads(row['after_state'] or '{}').items() if k in ('request_id','decision')}
    if row['action'].startswith('accompaniments.') or row['action']=='themes.edit':
        return result|{k:v for k,v in json.loads(row['after_state'] or '{}').items()
                       if k in ('record_id','structure_id','exchange_id','project_id','settings')}
    result['resource_id' if row['target_resource'] else 'animation_id']=row['target_resource'] or row['target_id']
    if row['action'].startswith('maintenance.') and row['after_state']:
        extra=json.loads(row['after_state'])
        record=extra.get('record')
        if record:result['record_id']=record.get('intervention_uuid') or record.get('slot_uuid')
        elif 'record_id' in extra:result['record_id']=extra['record_id']
    return result


def duplicate_candidate(db,target,fields,parser):
    from animation_program import duplicate_form
    try:
        _,form=duplicate_form(db,target,fields)
        form['service_type']='animation'
        values,errors=parser(form)
    except (ValueError,OverflowError) as error:
        raise Refused('DUPLICATION_INVALID',str(error)) from None
    if errors:
        raise Refused('ANIMATION_INVALID','Certains champs sont invalides.',errors=errors)
    return values


def resource_state(db, target):
    row=db.execute("""SELECT r.archived_at,r.availability_mode,c.status,c.status_since,c.announce,c.public_listed,
        c.public_reason,c.return_estimate,c.publish_return,c.updated_at FROM resources r
        LEFT JOIN machine_condition c USING(resource_uuid) WHERE r.resource_uuid=?""",(target,)).fetchone()
    if not row or row['archived_at']:
        raise Refused('RESOURCE_NOT_FOUND','Cette ressource active est introuvable.')
    last=db.execute('SELECT max(rowid) FROM machine_history WHERE resource_uuid=?',(target,)).fetchone()
    return dict(resource=dict(row),last_history=last[0])


def change_resource(db, target, values, actor):
    from machine_maintenance import set_condition
    if not setting(db,'module_maintenance','0')=='1':
        raise Refused('MAINTENANCE_DISABLED','Le module de maintenance est désactivé.')
    try:set_condition(db,target,values,'admin',actor)
    except ValueError as error:raise Refused('RESOURCE_STATE',str(error)) from None


def validate_condition(state,fields):
    # Never bypass the maintenance sign-off or hide an out-of-service incident.
    if state['resource']['status'] in ('maintenance','out_of_service'):
        raise Refused('MAINTENANCE_WORKFLOW','Utilisez la fiche pour traiter la maintenance ou la remise en service.')
    if fields['status'] not in ('operational','unavailable'):
        raise Refused('RESOURCE_STATE','Choisissez Disponible ou Indisponible.')
    if fields['status']==state['resource']['status']:
        raise Refused('NO_CHANGE','Cette ressource a déjà cet état.')
    return fields


def apply_operation(db, operation, save, parser, now):
    data=json.loads(operation['submitted'])
    target=data.get('target')
    import mcp_231
    if operation['action'] in mcp_238.ACTIONS:
        action=operation['action']
        client=db.execute('SELECT * FROM mcp_clients WHERE id=? AND revoked_at IS NULL',(operation['client_id'],)).fetchone()
        if not all(permits(client,k) for k in (action,*mcp_238.REQUIRES.get(action,()))):
            raise Refused('PERMISSION','Droits insuffisants.')
        def check(execute=False):
            if action in mcp_240.ACTIONS:
                return mcp_240.checked(db,client,action,target,data['fields'],save,parser,execute)
            return mcp_238.checked(db,action,target,data['fields'],execute)
        if dump(check())!=operation['before_state']:
            raise Refused('SOURCE_CHANGED','La sélection a changé. Vérifiez à nouveau les données.')
        after=check(True)
        db.execute("UPDATE mcp_operations SET status='applied',after_state=?,decided_at=? WHERE id=?",
                   (dump(after),now,operation['id']))
        event(db,operation['client_id'],action,'applied',operation['id'],now)
        notify_operation(db,'mcp_change',operation,now)
        return operation_result(db.execute('SELECT * FROM mcp_operations WHERE id=?',(operation['id'],)).fetchone())
    if operation['action'] in mcp_231.ACTIONS:
        action=operation['action']
        client=db.execute('SELECT * FROM mcp_clients WHERE id=? AND revoked_at IS NULL',(operation['client_id'],)).fetchone()
        mcp_231.restrictions(client,action,data['fields'])
        if dump(mcp_231.snapshot(db,action,target,data['fields']))!=operation['before_state']:
            raise Refused('SOURCE_CHANGED','La fiche ou les réglages ont changé depuis la proposition.')
        after,_=mcp_231.apply(db,action,target,data['fields'],'mcp:'+operation['client_id'])
        db.execute("UPDATE mcp_operations SET status='applied',after_state=?,decided_at=? WHERE id=?",
                   (dump(after),now,operation['id']))
        event(db,operation['client_id'],action,'applied',operation['id'],now)
        notify_operation(db,'mcp_change',operation,now)
        return operation_result(db.execute('SELECT * FROM mcp_operations WHERE id=?',(operation['id'],)).fetchone())
    from mcp_224 import PRIVATE,MAINTENANCE,PROFILES,state as extended_state,apply as apply_extended
    if operation['action'] in (*PRIVATE,*MAINTENANCE,*PROFILES):
        current=extended_state(db,operation['action'],target,data['fields'])
        if dump(current)!=operation['before_state']:
            raise Refused('SOURCE_CHANGED','La fiche a été modifiée depuis la proposition.')
        after,key=apply_extended(db,operation['action'],target,current,data['fields'])
        db.execute("UPDATE mcp_operations SET status='applied',after_state=?,decided_at=? WHERE id=?",
                   (dump(after),now,operation['id']))
        event(db,operation['client_id'],operation['action'],'applied',operation['id'],now)
        notify_operation(db,'mcp_change',operation,now)
        return (operation_result(operation)|{'status':'applied'})|({'record_id':key} if key else {})
    if operation['action']=='resources.edit':
        state=resource_state(db,target)
        if dump(state)!=operation['before_state']:
            raise Refused('SOURCE_CHANGED','La ressource a été modifiée depuis la proposition.')
        change_resource(db,target,validate_condition(state,data['fields']),'mcp')
        after=resource_state(db,target)
        db.execute("UPDATE mcp_operations SET status='applied',after_state=?,decided_at=? WHERE id=?",
                   (dump(after),now,operation['id']))
        event(db,operation['client_id'],operation['action'],'applied',operation['id'],now)
        notify_operation(db,'mcp_change',operation,now)
        return dict(operation_id=operation['id'],status='applied',resource_id=target)
    state=snapshot(db,target) if target else None
    if state and dump(state)!=operation['before_state']:
        raise Refused('SOURCE_CHANGED','Cette animation a été modifiée depuis la proposition.')
    action=operation['action']
    copying=action=='animations.duplicate'
    linked=check_animation_change(db,action,state,target,data['fields'])
    values,form=(duplicate_candidate(db,target,data['fields'],parser),None) if copying else normalize(db,data['fields'],parser,state)
    overlaps, duplicate=conflicts(db,values,target)
    if duplicate:
        raise Refused('DUPLICATE','Une animation identique existe déjà.',animation_id=duplicate)
    if action in VISIBILITY_ACTIONS:form['online_enabled']='1' if action=='animations.publish' else '0'
    if copying:
        from animation_program import duplicate as make_duplicate
        result=make_duplicate(db,target,data['fields'],save)
    else:
        result=save(db,form,target)
    after=snapshot(db,result)
    if action in VISIBILITY_ACTIONS and bool(after['online'] and after['online']['enabled'])!=(action=='animations.publish'):
        raise Refused('PUBLICATION_DISABLED','La visibilité demandée ne peut pas être enregistrée. Vérifiez la réservation publique.')
    if linked:
        other=business_state(after)
        before=business_state(state)
        for key in ('waitlist_limit_mode','waitlist_limit_value'):
            other['online'][key]=before['online'][key]
        if other!=before or any(str(after['online'][key])!=str(data['fields'][key]) for key in
                               ('waitlist_limit_mode','waitlist_limit_value') if key in data['fields']):
            raise Refused('WAITLIST_LIMIT_ONLY','Seule la limite de la liste d’attente peut être modifiée pour cette animation.')
    db.execute("""UPDATE mcp_operations SET target_id=?,status='applied',after_state=?,decided_at=? WHERE id=?""",
               (result,dump(after),now,operation['id']))
    event(db,operation['client_id'],action,'applied',operation['id'],now)
    if action in ('animations.create','animations.duplicate') and operation['group_key']:
        notify_operation(db,'mcp_group',operation,now)
    else:
        notify_operation(db,'mcp_change',operation,now)
    return dict(operation_id=operation['id'],status='applied',animation_id=result,overlaps=overlaps)


def submit(db, client, action, args, save, parser, now):
    from mcp_224 import PRIVATE,MAINTENANCE,PROFILES,state as extended_state,apply as apply_extended
    import mcp_231
    adapter=action in mcp_231.ACTIONS
    is_resource=action in ('resources.edit',*MAINTENANCE,*PROFILES,mcp_231.RELEASE)
    extended=action in (*PRIVATE,*MAINTENANCE,*PROFILES)
    target=args.get('resource_id' if is_resource else 'animation_id')
    data=dict(target=target,fields=args.get('fields',{}))
    if action in mcp_240.ACTIONS:
        mcp_240.guard(db,client,action,data['fields'])
        if args.get('confirm') and 'revision' not in args:
            raise Refused('INTENT','Vérifiez d’abord l’aperçu de cette opération.')
        if 'revision' in args:
            data['revision']=args['revision']
    if adapter:mcp_231.restrictions(client,action,data['fields'])
    group=args.get('group_key','')
    label=args.get('group_label','').strip()
    if label:
        if not group or len(label)>100 or any(ord(ch)<32 for ch in label):
            raise Refused('GROUP_LABEL','Indiquez un intitulé de 100 caractères au plus avec un identifiant de groupe.')
        data['group_label']=label
    fingerprint=digest(dump([action,data,group]))
    request_key=digest(args['request_key'])
    existing=db.execute('SELECT * FROM mcp_operations WHERE client_id=? AND request_key=?',(client['id'],request_key)).fetchone()
    if existing:
        if existing['fingerprint']!=fingerprint:
            raise Refused('REQUEST_KEY_REUSED','Cette clé correspond à une autre opération.')
        return operation_result(existing)
    if label:
        for entry in db.execute('SELECT submitted FROM mcp_operations WHERE client_id=? AND group_hash=? AND submitted IS NOT NULL',
                                (client['id'],digest(group))):
            previous=json.loads(entry['submitted']).get('group_label')
            if previous and previous!=label:
                raise Refused('GROUP_LABEL','Cet identifiant est déjà associé à un autre intitulé de groupe.')
    overlaps=[]
    if action in mcp_240.ACTIONS:
        state=mcp_240.checked(db,client,action,target,data['fields'],save,parser)
        if action==mcp_240.REPORT and data['fields']['mode']=='dated':
            # Exercise the actual form and slot validation without creating a draft.
            db.execute('SAVEPOINT validate_report')
            try:mcp_240.checked(db,client,action,target,data['fields'],save,parser,True)
            finally:
                db.execute('ROLLBACK TO validate_report')
                db.execute('RELEASE validate_report')
        requires=approval_settings(db,client)[mcp_240.ACTIONS[action]]
        preview=mcp_240.preview(db,client,action,args,state,requires)
        if preview is not None:
            event(db,client['id'],action,'preview',now=now)
            return preview
        overlaps=state.get('overlaps',[])
    elif action in mcp_238.ACTIONS:
        state=mcp_238.checked(db,action,target,data['fields'])
        if approval_settings(db,client)[mcp_238.ACTIONS[action]]:
            db.execute('SAVEPOINT validate_team')
            try:mcp_238.checked(db,action,target,data['fields'],True)
            finally:
                db.execute('ROLLBACK TO validate_team')
                db.execute('RELEASE validate_team')
    elif adapter:
        mcp_231.restrictions(client,action,data['fields'])
        state=mcp_231.snapshot(db,action,target,data['fields'])
        db.execute('SAVEPOINT validate_business_mcp')
        try:mcp_231.apply(db,action,target,data['fields'],'mcp:'+client['id'])
        finally:
            db.execute('ROLLBACK TO validate_business_mcp')
            db.execute('RELEASE validate_business_mcp')
    elif extended:
        state=extended_state(db,action,target,data['fields'])
        db.execute('SAVEPOINT validate_extended_mcp')
        try:
            apply_extended(db,action,target,state,data['fields'])
        finally:
            db.execute('ROLLBACK TO validate_extended_mcp')
            db.execute('RELEASE validate_extended_mcp')
    elif is_resource:
        state=resource_state(db,target)
        validate_condition(state,data['fields'])
        if not state['resource']['status']:
            raise Refused('RESOURCE_STATE','Initialisez d’abord la disponibilité sur la fiche de la ressource.')
    else:
        state=snapshot(db,target) if target else None
        copying=action=='animations.duplicate'
        check_animation_change(db,action,state,target,data['fields'])
        values=duplicate_candidate(db,target,data['fields'],parser) if copying else normalize(db,data['fields'],parser,state)[0]
        overlaps,duplicate=conflicts(db,values,target)
        if duplicate:
            raise Refused('DUPLICATE','Une animation identique existe déjà.',animation_id=duplicate)
    identifier=secrets.token_hex(16)
    db.execute("""INSERT INTO mcp_operations(id,client_id,request_key,fingerprint,group_key,group_hash,action,
        target_id,target_resource,status,submitted,before_state,created_at) VALUES(?,?,?,?,?,?,?,?,?,'pending',?,?,?)""",
        (identifier,client['id'],request_key,fingerprint,group,digest(group),action,None if is_resource else target,
         target if is_resource else None,dump(data),dump(state),now))
    op=db.execute('SELECT * FROM mcp_operations WHERE id=?',(identifier,)).fetchone()
    # Private organization uses the existing draft/published approval levels.
    # Maintenance uses the resource option, without ever changing public state.
    if action in mcp_238.ACTIONS:
        requires=approval_settings(db,client)[mcp_238.ACTIONS[action]]
    elif adapter:
        key='resources' if action==mcp_231.RELEASE else 'themes' if action==mcp_231.THEME else 'accounts' if action==mcp_231.ACCOUNTS else 'support'
        requires=approval_settings(db,client)[key]
    elif action in PRIVATE:
        published=db.execute('SELECT enabled FROM animation_reservation_config WHERE service_id=?',(target,)).fetchone()
        requires=approval_settings(db,client)['published' if published and published[0] else 'drafts']
    elif action in PROFILES:
        requires=True
    elif action in MAINTENANCE:
        requires=approval_settings(db,client)['resources']
    else:requires=approval_required(db,client,action,state)
    if requires:
        event(db,client['id'],action,'pending',identifier,now)
        notify_operation(db,'mcp_approval',op,now)
        return operation_result(op)|dict(overlaps=overlaps)
    return apply_operation(db,op,save,parser,now)


def business_state(state):
    """Strip only timestamps written by save_animation_form; keep all business fields."""
    return state|{key:{k:v for k,v in state[key].items() if k!='updated_at'}
                  for key in ('animation','online') if state[key] is not None}


def legacy_restored(expected, actual, stamp):
    """A 2.20 undo recorded a journal event, but no precise revision receipt."""
    if business_state(actual)!=business_state(expected):return False
    try:
        clocks=[datetime.fromisoformat(actual[key]['updated_at']) for key in ('animation','online') if actual[key]]
        return all(clock.tzinfo is not None and clock.microsecond==0 and clock.timestamp()==stamp
                   for clock in clocks)
    except (KeyError,TypeError,ValueError,OverflowError):return False


def verify_undo_revision(db, op, live, *, private=False):
    """Follow the proven history, not a comparison that ignores all revisions."""
    if db.execute("SELECT 1 FROM mcp_operations WHERE target_id=? AND status='pending' LIMIT 1",(op['target_id'],)).fetchone():
        raise Refused('UNDO_PENDING','Une proposition MCP concernant cette animation attend une décision. Traitez-la d’abord.')
    origin=db.execute("SELECT id FROM mcp_events WHERE operation_id=? AND action=? AND result='applied' ORDER BY id LIMIT 1",
                      (op['id'],op['action'])).fetchone()
    changed=Refused('UNDO_CONFLICT','La fiche a changé depuis cette opération ou la continuité du journal ne peut pas être vérifiée. Rien n’a été remplacé.')
    if not origin:raise changed
    expected=json.loads(op['after_state']); legacy=None
    stack=[op['id']]
    from mcp_224 import PRIVATE
    events=db.execute("""SELECT o.id,o.action,o.status,o.undone_at,o.submitted,o.before_state,o.after_state,
        e.action AS event_action,e.happened_at FROM mcp_events e JOIN mcp_operations o ON o.id=e.operation_id
        WHERE o.target_id=? AND e.id>? AND ((e.result='applied' AND e.action=o.action) OR (e.result='ok' AND e.action='undo'))
        ORDER BY e.id""",(op['target_id'],origin['id']))
    def matches(observed):
        return legacy_restored(expected,observed,legacy) if legacy is not None else observed==expected
    for row in events:
        if (row['action'] in PRIVATE)!=private:continue
        if row['event_action']=='undo':
            if len(stack)==1 or stack[-1]!=row['id'] or row['status']!='undone' or row['undone_at']!=row['happened_at']:
                raise changed
            if row['action'] not in (PRIVATE if private else ('animations.edit',*VISIBILITY_ACTIONS)) or not row['before_state'] or not row['submitted']:
                raise changed
            old=json.loads(row['before_state']); receipt=json.loads(row['submitted']).get('undo_restored')
            if private:
                if receipt is None or {k:v for k,v in receipt['organization'].items() if k!='revision'}!={k:v for k,v in old['organization'].items() if k!='revision'}:raise changed
            elif receipt is not None and business_state(receipt)!=business_state(old):raise changed
            expected=receipt or old
            legacy=None if receipt is not None else row['happened_at']
            stack.pop()
        else:
            if row['status']=='applied':
                raise Refused('UNDO_LATER_OPERATION','Une opération MCP plus récente est toujours active. Annulez-la d’abord.')
            old=json.loads(row['before_state'] or 'null')
            if not old or not row['after_state'] or not matches(old):raise changed
            stack.append(row['id'])
            expected=json.loads(row['after_state']); legacy=None
    if len(stack)!=1 or not matches(live):raise changed


def undo(db, op, save, now):
    if op['status']!='applied' or op['undone_at'] or not op['after_state']:
        raise Refused('UNDO_UNAVAILABLE','Cette opération ne peut plus être annulée.')
    target=op['target_id'] or op['target_resource']
    import mcp_231
    if op['action'] in mcp_238.ACTIONS:
        raise Refused('UNDO_UNAVAILABLE','Utilisez une correction explicite pour préserver l’historique.')
    if op['action'] in mcp_231.ACTIONS:
        if op['action']!=mcp_231.THEME:
            raise Refused('UNDO_UNAVAILABLE','Corrigez cette opération depuis sa fiche, sans supprimer son historique.')
        if db.execute("""SELECT 1 FROM mcp_operations newer JOIN mcp_operations original ON original.id=?
            WHERE newer.action=? AND newer.status IN ('applied','pending') AND newer.rowid>original.rowid LIMIT 1""",
            (op['id'],mcp_231.THEME)).fetchone():
            raise Refused('UNDO_LATER_OPERATION','Traitez la modification de thème plus récente avant le retour arrière.')
        mcp_231.undo_theme(db,json.loads(op['before_state']),json.loads(op['after_state']))
        db.execute("UPDATE mcp_operations SET status='undone',undone_at=? WHERE id=?",(now,op['id']))
        event(db,op['client_id'],'undo','ok',op['id'],now)
        notify_operation(db,'mcp_undo',op,now)
        return
    from mcp_224 import PRIVATE,MAINTENANCE,PROFILES,state as extended_state,undo as undo_extended
    if op['action'] in (*PRIVATE,*MAINTENANCE,*PROFILES):
        old=json.loads(op['before_state']);after=json.loads(op['after_state'])
        if op['action'] in PRIVATE:
            live=extended_state(db,op['action'],target,{})
            verify_undo_revision(db,op,live,private=True)
            after=live
        restored=undo_extended(db,op['action'],target,old,after)
        if restored is not None:
            payload=json.loads(op['submitted'])|{'undo_restored':restored}
            db.execute('UPDATE mcp_operations SET submitted=? WHERE id=?',(dump(payload),op['id']))
        db.execute("UPDATE mcp_operations SET status='undone',undone_at=? WHERE id=?",(now,op['id']))
        event(db,op['client_id'],'undo','ok',op['id'],now)
        notify_operation(db,'mcp_undo',op,now)
        return
    if op['action']=='resources.edit':
        if dump(resource_state(db,target))!=op['after_state']:
            raise Refused('UNDO_CONFLICT','L’état de la ressource a changé. Rien n’a été remplacé.')
        old=json.loads(op['before_state'])['resource']
        change_resource(db,target,{k:old[k] for k in ('status','public_reason','return_estimate')},'mcp-undo')
        db.execute("UPDATE mcp_operations SET status='undone',undone_at=? WHERE id=?",(now,op['id']))
        event(db,op['client_id'],'undo','ok',op['id'],now)
        notify_operation(db,'mcp_undo',op,now)
        return
    if dependencies(db,target):
        raise Refused('UNDO_DEPENDENCIES','Des inscriptions ou d’autres données sont liées à cette animation. Rien n’a été remplacé.')
    verify_undo_revision(db,op,snapshot(db,target))
    if op['action'] in ('animations.create','animations.duplicate'):
        from animation_organization import state
        private_state=state(db,target)
        if private_state['notes'] or private_state['speakers'] or db.execute(
                'SELECT 1 FROM animation_preparation WHERE service_id=? LIMIT 1',(target,)).fetchone():
            raise Refused('UNDO_DEPENDENCIES','Une organisation interne est associée à cette animation. Rien n’a été supprimé.')
        from family_reservations import delete_animation
        delete_animation(db,target)
    else:
        old=json.loads(op['before_state'])
        after=json.loads(op['after_state'])
        if not old or bool(old['online'])!=bool(after['online']) or old['animation']['amount_cents'] is not None:
            raise Refused('UNDO_UNAVAILABLE','Les valeurs historiques nécessitent une intervention sur la fiche.')
        save(db,form_from_state(old),target)
        restored=snapshot(db,target)
        if business_state(restored)!=business_state(old):
            raise Refused('UNDO_NOT_RESTORED','La fiche ne peut pas retrouver toutes ses anciennes valeurs. Rien n’a été remplacé.')
        payload=json.loads(op['submitted'])|{'undo_restored':restored}
        db.execute('UPDATE mcp_operations SET submitted=? WHERE id=?',(dump(payload),op['id']))
    db.execute("UPDATE mcp_operations SET status='undone',undone_at=? WHERE id=?",(now,op['id']))
    event(db,op['client_id'],'undo','ok',op['id'],now)
    notify_operation(db,'mcp_undo',op,now)


def undo_group(db, operation, save, now):
    if not operation['group_key']:
        raise Refused('GROUP_UNAVAILABLE','Cette opération ne fait pas partie d’un groupe.')
    rows=db.execute("""SELECT * FROM mcp_operations WHERE client_id=? AND group_hash=?
        ORDER BY created_at DESC,rowid DESC LIMIT 101""",(operation['client_id'],operation['group_hash'])).fetchall()
    if not 2<=len(rows)<=100 or any(row['status']!='applied' or row['created_at']<history_cutoff(db,now) for row in rows):
        raise Refused('GROUP_UNAVAILABLE','Toutes les opérations du groupe doivent être encore annulables.')
    if len({row['target_id'] or row['target_resource'] for row in rows})!=len(rows):
        raise Refused('GROUP_CONFLICT','Une animation a été modifiée plusieurs fois. Annulez les modifications séparément.')
    # One transaction owned by the caller: a refusal cancels everything.
    for row in rows:undo(db,row,save,now)


def history_cutoff(db, now=None):
    now=int(time.time() if now is None else now)
    value=setting(db,'mcp_retention','30')
    days=int(value) if value in tuple(map(str,RETENTION)) else 30
    return now-days*86400


def history_shortcut(db):
    cutoff=history_cutoff(db)
    pending=db.execute("SELECT count(*) FROM mcp_operations WHERE status='pending' AND submitted IS NOT NULL AND created_at>=?",(cutoff,)).fetchone()[0]
    if (pending or db.execute('SELECT 1 FROM mcp_clients WHERE revoked_at IS NULL LIMIT 1').fetchone()
        or db.execute('SELECT 1 FROM mcp_events WHERE happened_at>=? LIMIT 1',(cutoff,)).fetchone()
        or db.execute('SELECT 1 FROM mcp_operations WHERE submitted IS NOT NULL AND created_at>=? LIMIT 1',(cutoff,)).fetchone()):
        return {'pending':pending}
    return None


def purge(db, now=None):
    now=int(time.time() if now is None else now)
    cutoff=history_cutoff(db,now)
    db.execute('DELETE FROM mcp_events WHERE happened_at<?',(cutoff,))
    # Keep only a compact, opaque idempotency receipt for one year; no
    # submitted text, history or actor label is copied into that receipt.
    db.execute("""UPDATE mcp_operations SET submitted=NULL,before_state=NULL,after_state=NULL,group_key='',
        status=CASE WHEN status='pending' THEN 'expired' ELSE status END
        WHERE created_at<? AND submitted IS NOT NULL""",(cutoff,))
    db.execute('DELETE FROM mcp_operations WHERE created_at<?',(now-366*86400,))
