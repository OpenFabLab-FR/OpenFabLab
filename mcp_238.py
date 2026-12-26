"""Operations shared with Gestion. No transport, accounts or credentials here."""
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo
import re
import secrets
import unicodedata

import mcp_briefing
import mcp_240
import family_model
import family_reservations
from reservations_sync import booking_reservation_status, booking_presence
from outbound_actions import BusinessRefusal

BOOK = 'animations.bookings.edit'
EXTRA = 'animations.bookings.exception'
CAPACITY = 'animations.capacity.edit'
ATTEND = 'animations.attendance.edit'
WALKINS = 'animations.walkins.edit'
CHECK = 'animations.preparation.edit'
PEOPLE = 'users.identity'
ROSTER = 'animations.participants'
PREP = 'animations.preparation.read'
HISTORY='users.history'
ACCESS='users.identifier'
REQUEST_NAMES='accounts.requests.identity'
HERE='presence.read'
CLOCK='presence.edit'
VISITS='presence.visitors.read'
ADD='presence.visitors.add'
PAST='presence.visitors.history'
REMOVE='presence.visitors.correct'
COUNTERS={CLOCK:'clock',ADD:'visitors',PAST:'corrections',REMOVE:'corrections'}
PERMISSIONS = {
    **mcp_240.PERMISSIONS,
    **mcp_briefing.PERMISSIONS,
    HISTORY:'Consulter les passages et inscriptions d’un usager',
    ACCESS:'Voir l’identifiant d’accès à quatre chiffres',
    REQUEST_NAMES:'Comparer les identités des demandes de comptes',
    HERE:'Voir les personnes actuellement présentes',
    CLOCK:'Pointer les arrivées et les départs',
    VISITS:'Lire les passages anonymes',
    ADD:'Ajouter des visiteurs maintenant',
    PAST:'Ajouter des visiteurs à une date passée',
    REMOVE:'Corriger des passages anonymes identifiés',
    PEOPLE:'Rechercher des usagers par leur identité et leur fréquentation récente',
    ROSTER:'Consulter les inscriptions et présences nominatives',
    BOOK:'Gérer les inscriptions et la liste d’attente',
    EXTRA:'Animations : inscriptions exceptionnelles',
    CAPACITY:'Augmenter la capacité publique',
    ATTEND:'Pointer et corriger les présences nominatives',
    WALKINS:'Comptabiliser les participants sans inscription',
    PREP:'Consulter les préparatifs',
    CHECK:'Cocher et décocher les préparatifs',
}
APPROVALS = {
    **mcp_240.APPROVALS,
    'clock':('Pointage des usagers','Présence et compteur de passages.'),
    'visitors':('Visiteurs anonymes','Ajout de passages maintenant.'),
    'corrections':('Corrections historiques','Saisie rétroactive et suppression ciblée de passages anonymes.'),
    'bookings':('Inscriptions et attente','Inclut les annulations et confirmations de groupes.'),
    'exceptional':('Inscriptions exceptionnelles','Uniquement pour dépasser la capacité publique.'),
    'capacity':('Capacité publique','Une place supplémentaire peut entraîner une proposition.'),
    'attendance':('Présences aux animations','Inclut les corrections et les participants non inscrits.'),
    'preparation':('Préparatifs','Modifications de la checklist existante.'),
}
ACTIONS = {**mcp_240.ACTIONS,**COUNTERS,BOOK:'bookings', EXTRA:'exceptional', CAPACITY:'capacity',
           ATTEND:'attendance', WALKINS:'attendance', CHECK:'preparation'}
REQUIRES = {**mcp_240.REQUIRES,mcp_briefing.AGENDA:('calendar.read',),mcp_briefing.CONTACT:(mcp_briefing.BILLS,),
            mcp_briefing.GRANTS:(PEOPLE,),mcp_briefing.DAILY:('summary.read',),
            CLOCK:(HERE,PEOPLE),REMOVE:(VISITS,),HISTORY:(PEOPLE,),BOOK:(ROSTER,PEOPLE), EXTRA:(BOOK,ROSTER,PEOPLE), ATTEND:(ROSTER,), CHECK:(PREP,)}
READS = mcp_briefing.READS | {'user_history','presence_list','visitor_events','user_search', 'animation_participants', 'animation_preparation'}


def definitions(schema, identifier, key, token):
    page = dict(limit=dict(type='integer',minimum=1,maximum=100), offset=dict(type='integer',minimum=0,maximum=1000000))
    def choice(values):
        return dict(type='string',pattern='^('+values+')$')
    def array(item, limit=20):
        return dict(type='array',items=item,maxItems=limit)
    def change(properties, required):
        return schema(dict(request_key=key,animation_id=identifier,fields=schema(properties,required)),
                      ('request_key','animation_id','fields'))
    selection = dict(user_ids=array(identifier), slot_uuid=key)
    qty = dict(type='integer',minimum=0,maximum=100000)
    def event(fields,required):
        return schema(dict(request_key=key,fields=schema(fields,required)),('request_key','fields'))
    count=dict(type='integer',minimum=1,maximum=100)
    day=dict(type='string',maxLength=10)
    return {
        **mcp_briefing.definitions(schema,identifier,page,choice),
        'user_history':(HISTORY,'Passages, durées et participation pour un compte précis ; période custom avec start/end. Identifiant sur autorisation distincte.',
            schema(dict(user_id=identifier,period=choice('30d|3m|12m|custom|all'),start=day,end=day,
                        cursor=dict(type='string',maxLength=256),include_identifier=dict(type='boolean')),('user_id',))),
        'presence_list':(HERE,'Sessions ouvertes, jamais les visiteurs anonymes. Confirmer tout homonyme.',
            schema(dict(query=dict(type='string',maxLength=120),**page))),
        'presence_record':(CLOCK,'Arrivée ou départ explicite. Résoudre un départ dans presence_list et une arrivée dans user_search.',
            event(dict(user_id=identifier,action=choice('arrival|departure')),('user_id','action'))),
        'visitor_events':(VISITS,'Passages anonymes d’une journée locale. Ne pas les compter comme présents.',
            schema(dict(date=day,**page))),
        'visitor_add':(ADD,'Ajouter maintenant 1 à 100 passages anonymes (1 par défaut), lot atomique.',
            event(dict(quantity=count),())),
        'visitor_record_past':(PAST,'Ajouter de 1 à 100 visiteurs à une heure locale passée et non ambiguë.',
            event(dict(quantity=count,date=day,time=dict(type='string',maxLength=5)),('date','time'))),
        'visitor_correct':(REMOVE,'Retirer seulement les passages erronés identifiés par id et created_at. Lot atomique.',
            event(dict(events=array(schema(dict(id=identifier,created_at=dict(type='string',maxLength=48)),('id','created_at')),100)),('events',))),
        'user_search':(PEOPLE,'Chercher prénom, nom, identifiant. En cas d’homonymes demander un choix, ne jamais décider sur la fréquence.',
            schema(dict(query=dict(type='string',minLength=1,maxLength=120),**page),('query',))),
        'animation_participants':(ROSTER,'Inscriptions nominatives, présences distinctes et propositions. Jamais de coordonnées.',
            schema(dict(animation_id=identifier,query=dict(type='string',maxLength=120),**page),('animation_id',))),
        'animation_preparation':(PREP,'Checklist, tâches restantes et intervenants si autorisés.',schema(dict(animation_id=identifier),('animation_id',))),
        'animation_booking':(BOOK,'Groupe atomique, identifiants résolus. register = si place ; or_wait = sinon attente ; wait = attente seule ; confirm/cancel = groupe exact (tous ses membres). Jamais de dépassement.',
            change(dict(selection,action=choice('register|or_wait|wait|confirm|cancel')),('user_ids','action'))),
        'animation_exception':(EXTRA,'Seulement sur instruction explicite : mêmes usagers et séance, inscription normale si place sinon exceptionnelle. Ne change pas la capacité. Groupe atomique.',
            change(dict(selection,authorize_overflow=dict(type='boolean')),('user_ids','authorize_overflow'))),
        'animation_capacity':(CAPACITY,'Augmentation publique seule, jamais d’inscription. add ou set, créneau explicite si applicable.',
            change(dict(action=choice('add|set'),quantity=qty,slot_uuid=key),('action','quantity'))),
        'animation_attendance':(ATTEND,'Liste explicite et atomique des inscriptions confirmées à pointer ; aucun absent implicite.',
            change(dict(entries=array(schema(dict(booking_uuid=key,status=choice('present|absent|unknown')),('booking_uuid','status')),100)),('entries',))),
        'animation_walkins':(WALKINS,'Participants non inscrits à cette animation uniquement. add ajoute ; set remplace le total.',
            change(dict(action=choice('add|set'),quantity=qty),('action','quantity'))),
        'animation_task':(CHECK,'État cible d’une tâche existante. Fournir position et révision de la checklist.',
            change(dict(position=qty,revision=token,complete=dict(type='boolean')),('position','revision','complete'))),
    }


def refuse(code,message,**info):
    from openfablab_mcp import Refused
    raise Refused(code,message,**info)


def enabled(scope, modules):
    if scope in (mcp_240.RETURN,mcp_240.RECEIPT):
        return modules.get('resources') or (modules.get('rentals') and modules.get('billing'))
    if scope in (mcp_240.PAID,mcp_240.QUOTE):
        return modules.get('billing') and (modules.get('rentals') or modules.get('booking_slots'))
    if scope in (mcp_briefing.DAILY,mcp_briefing.AGENDA):return True
    if scope==mcp_briefing.TRAFFIC:return modules.get('frequency')
    if scope==mcp_briefing.GRANTS:return modules.get('authorizations')
    if scope==mcp_briefing.LOANS:return modules.get('resources') or modules.get('rentals')
    if scope in (mcp_briefing.BILLS,mcp_briefing.CONTACT):return modules.get('billing')
    if scope in (PEOPLE,ACCESS):return modules.get('users')
    if scope in (HERE,CLOCK,HISTORY):return modules.get('users') and modules.get('frequency')
    if scope in (VISITS,ADD,PAST,REMOVE):return modules.get('frequency')
    if scope==REQUEST_NAMES:return modules.get('users')
    if scope in (BOOK,EXTRA,CAPACITY):
        return modules.get('activities') and modules.get('public_reservations')
    return modules.get('activities')


def fold(s):
    return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s or '').casefold().replace('’',' ')
        .replace('œ','oe').replace('æ','ae').encode('ascii','ignore').decode()))


def matches(q,*values):
    phrase = fold(' '.join(v or '' for v in values))
    return all(word in phrase for word in q.split()) or q.replace(' ','') in phrase.replace(' ','')


def page(values,args):
    start=args.get('offset',0)
    end=start+args.get('limit',25)
    return dict(total=len(values),items=values[start:end],next_offset=end if len(values)>end else None)


def people(db,args,access):
    q=fold(args['query'])
    if not q:refuse('EMPTY','Précisez le nom ou l’identifiant.')
    now=datetime.now(timezone.utc)
    since=(now-timedelta(days=90)).isoformat()
    recent=(now-timedelta(days=30)).isoformat()
    results=[]
    for row in db.execute("""SELECT u.id,u.public_id,u.first_name,u.last_name,u.active,
            count(CASE WHEN julianday(s.check_in)>=julianday(?) THEN 1 END) n90,
            count(CASE WHEN julianday(s.check_in)>=julianday(?) THEN 1 END) n30,
            max(s.check_in) last_seen FROM users u LEFT JOIN sessions s ON s.user_id=u.id
            GROUP BY u.id""",(since,recent)):
        first,last=row['first_name'],row['last_name']
        if not matches(q,first,last) and q!=str(row['id']) and not (access and q==row['public_id']):continue
        exact=q in (fold(first),fold(last),fold(first+' '+last),fold(last+' '+first),str(row['id'])) or (access and q==row['public_id'])
        results.append(dict(user_id=row['id'],first_name=first,last_name=last,active=bool(row['active']),
            exact=exact,visits_30d=row['n30'],visits_90d=row['n90'],last_visit=row['last_seen']))
    results.sort(key=lambda r:(r['exact'],r['active'],r['visits_30d'],r['visits_90d'],r['last_visit'] or '',-r['user_id']),reverse=True)
    return page(results,args)|dict(choice_required=len(results)>1,as_of=now.isoformat())

def roster(db, sid):
    from booking_presentation import CAPACITY_MARKER
    for row in db.execute(f"""SELECT b.external_uuid,b.user_id,b.first_name,b.last_name,b.status,b.is_present,
        b.slot_uuid,b.group_uuid,b.updated_at,b.environment,u.birth_date,coalesce(u.birth_year,b.birth_year) birth_year,
        g.offer_expires_at,{CAPACITY_MARKER} FROM animation_bookings b
        LEFT JOIN family_booking_groups g USING(group_uuid) LEFT JOIN users u ON u.id=b.user_id
        WHERE b.service_id=? ORDER BY b.created_at,b.external_uuid""",(sid,)):
        yield row


def presence(row):
    return {True:'present',False:'absent',None:'unknown'}[booking_presence(row)]


def overview(db, sid, slot=None):
    from waitlist_limits import availability
    service=family_reservations.effective_service(db,sid,slot,check_open=False)
    result=availability(db,service,slot)
    rows=[r for r in roster(db,sid) if r['slot_uuid']==slot and r['environment']=='production']
    confirmed=[r for r in rows if booking_reservation_status(r)=='confirmed']
    offers=[r['offer_expires_at'] for r in rows if r['status']=='offer_pending']
    return result|dict(occupied=result['confirmed'],confirmed=len(confirmed),offers=len(offers),
                       exceptional=sum(r['exceptional'] for r in confirmed),offer_deadlines=offers)


def read(db,name,args,allowed):
    import openfablab_mcp as mcp
    if name=='user_search':return people(db,args,allowed(ACCESS))
    if name=='user_history':return history(db,args,allowed)
    if name=='presence_list':return present(db,args)
    if name=='visitor_events':
        try:return visitor_events(db,args)
        except (ValueError,OverflowError):refuse('DATE','Date invalide.')
    sid=args['animation_id']
    service=mcp.service_row(db,sid)
    day=date.fromisoformat(service['service_date'])
    if name=='animation_preparation':
        import animation_preparation, animation_organization
        data=animation_preparation.state(db,sid)
        state=animation_organization.state(db,sid)
        if allowed('animations.notes.read'):data['notes']=state['notes']
        if allowed('animations.speakers.read') and allowed(PEOPLE):
            data['speakers']=[]
            for key,external in state['speakers']:
                row=db.execute('SELECT first_name,last_name FROM users WHERE id=?',(key,)).fetchone()
                data['speakers'].append(dict(row) if row else dict(external=external))
        data['tasks']=[dict(position=i,label=v[0],complete=bool(v[1])) for i,v in enumerate(data['tasks'])]
        return data
    values=[]
    query=fold(args.get('query'))
    for r in roster(db,sid):
        if not matches(query,r['first_name'],r['last_name']):continue
        values.append(dict(booking_uuid=r['external_uuid'],user_id=r['user_id'],first_name=r['first_name'],
            last_name=r['last_name'],age=family_model.age(r,day),slot_uuid=r['slot_uuid'],group_uuid=r['group_uuid'],
            status=booking_reservation_status(r),presence=presence(r),exceptional=bool(r['exceptional']),
            offer_expires_at=r['offer_expires_at'] if r['status']=='offer_pending' else None,environment=r['environment']))
    return page(values,args)|dict(animation_id=sid,title=service['title'],date=service['service_date'],
                                  walkins=walkins(db,sid))


def walkins(db,sid):
    row=db.execute('SELECT quantity FROM animation_walkins WHERE service_id=?',(sid,)).fetchone()
    return row[0] if row else 0


def snapshot(db,action,sid,f):
    """Fingerprint only relevant state; never copy contacts, tokens or birth dates to the log."""
    import openfablab_mcp as mcp
    import animation_preparation
    if action in COUNTERS:return counter_snapshot(db,action,f)
    s=mcp.snapshot(db,sid)
    a=s['animation']
    result=dict(animation_id=sid,title=a['title'],date=a['service_date'],start=a['start_time'])
    if action==CHECK:
        checklist=animation_preparation.state(db,sid)
        if f['position']>=len(checklist['tasks']):refuse('TASK','Étape introuvable.')
        return result|dict(revision=checklist['revision'],task=checklist['tasks'][f['position']])
    if action==WALKINS:return result|dict(walkins=walkins(db,sid))
    rows=list(roster(db,sid))
    if action==ATTEND:
        keys={v['booking_uuid'] for v in f['entries']}
        if not keys or len(keys)!=len(f['entries']):refuse('SELECTION','Sélection vide ou répétée.')
        selected=[r for r in rows if r['external_uuid'] in keys and r['environment']=='production'
                  and booking_reservation_status(r)=='confirmed']
        if len(selected)!=len(keys):refuse('SELECTION','Vérifiez les inscriptions confirmées de cette séance.')
        result['attendance']=[dict(booking_uuid=r['external_uuid'],name=r['first_name']+' '+r['last_name'],
                                   presence=presence(r)) for r in selected]
    else:
        result.update(overview(db,sid,f.get('slot_uuid')))
        if action!=CAPACITY:
            ids=f['user_ids']
            if not ids or len(ids)!=len(set(ids)):refuse('SELECTION','Liste vide ou doublon.')
            result['users']=[]
            for uid in ids:
                u=db.execute('SELECT id,first_name,last_name,active FROM users WHERE id=?',(uid,)).fetchone()
                if not u:refuse('NOT_FOUND','Compte introuvable.')
                result['users'].append(dict(u))
    result['revision']=mcp.digest(mcp.dump([s,[[r[k] for k in ('external_uuid','status','user_id','group_uuid','updated_at','is_present')] for r in rows]]))
    return result


def booking(db,action,sid,f):
    ids=f['user_ids']
    slot=f.get('slot_uuid')
    intent=f.get('action','register')
    if action==EXTRA:
        if f.get('authorize_overflow') is not True:refuse('INTENT','Autorisation explicite requise.')
    rows=[r for r in roster(db,sid) if r['environment']=='production' and r['slot_uuid']==slot
          and r['status'] not in ('cancelled','expired','declined')]
    selected=[r for r in rows if r['user_id'] in ids]
    if selected or intent in ('confirm','cancel'):
        if not selected:refuse('NOT_FOUND','Aucune inscription active pour cette sélection.')
        group=selected[0]['group_uuid']
        members=[r for r in rows if r['group_uuid']==group]
        if not group or len(members)!=len(ids) or set(ids)!={r['user_id'] for r in members}:
            refuse('GROUP','Précisez tous les membres du groupe existant. Aucun changement appliqué.')
        if intent!='cancel' and (intent in ('or_wait','wait') or any(r['status'] not in ('waitlisted','offer_pending') for r in members)):
            refuse('DUPLICATE','Une inscription existe déjà.')
        family_reservations.team_action(db,sid,selected[0]['external_uuid'],
            'cancel' if intent=='cancel' else 'confirm','admin',capacity_override=action==EXTRA)
    else:
        policy='exception' if action==EXTRA else dict(register='only_free',or_wait='usual',wait='wait_only')[intent]
        family_reservations.reserve(db,ids[0],ids,sid,slot,secrets.token_hex(24),source='administration',
            staff=True,staff_role='admin',capacity_policy=policy)
    return dict(participants=[dict(user_id=r['user_id'],status=r['status'],exceptional=bool(r['exceptional']))
        for r in roster(db,sid) if r['user_id'] in ids and r['slot_uuid']==slot and r['environment']=='production'
        and (r['status'] not in ('cancelled','expired','declined') if intent!='cancel'
             else r['group_uuid']==group)])


def apply(db,action,sid,f):
    import animation_attendance, animation_preparation
    if action in COUNTERS:return counter(db,action,f)
    if action in (BOOK,EXTRA):return booking(db,action,sid,f)
    if action==CAPACITY:
        return family_reservations.increase_capacity(db,sid,f.get('slot_uuid'),f['action'],f['quantity'])
    if action==WALKINS:
        old=walkins(db,sid)
        new=f['quantity']+(old if f['action']=='add' else 0)
        if new!=old:animation_attendance.set_walkins(db,sid,new,'admin')
        return dict(previous=old,changed=old!=new)
    if action==CHECK:
        state=animation_preparation.state(db,sid)
        if f['revision']!=state['revision']:refuse('SOURCE_CHANGED','Rechargez la checklist.')
        changed=bool(state['tasks'][f['position']][1])!=f['complete']
        if changed:animation_preparation.update(db,sid,dict(action='toggle',revision=f['revision'],position=f['position']))
        return dict(changed=changed)
    if action!=ATTEND:refuse('ACTION','Action non disponible.')
    current={r['external_uuid']:presence(r) for r in roster(db,sid)}
    same=0
    for item in f['entries']:
        key=item['booking_uuid']
        if current[key]==item['status']:same+=1
        else:animation_attendance.manual(db,sid,key,item['status'],'admin')
    return dict(changed=len(f['entries'])-same,unchanged=same)

def checked(db,action,sid,f,execute=False):
    import openfablab_mcp as mcp
    try:
        if not execute:return snapshot(db,action,sid,f)
        changes=apply(db,action,sid,f)
        # Counter changes return the final receipt. Removed events must no longer exist.
        if action in COUNTERS:return changes
        return snapshot(db,action,sid,f)|changes
    except mcp.Refused:raise
    except ValueError as err:
        code=err.outcome.upper() if isinstance(err,BusinessRefusal) else 'RULE'
        details={}
        if code=='CAPACITY' and action in (EXTRA,BOOK):
            details.update(overview(db,sid,f.get('slot_uuid')),animation_id=sid,user_ids=f['user_ids'])
        refuse(code,str(err),**details)


def history(db,args,allowed):
    from attendance_analysis import analyse, zone, history as history_page, scope, period
    from user_participation import active_restriction
    u=db.execute('SELECT * FROM users WHERE id=?',(args['user_id'],)).fetchone()
    if not u:refuse('NOT_FOUND','Compte introuvable.')
    if args.get('include_identifier') and not allowed(ACCESS):refuse('PERMISSION','Identifiant d’accès non autorisé.')
    now=datetime.now(timezone.utc)
    try:
        if ('start' in args or 'end' in args) and args.get('period')!='custom':raise ValueError('Choisissez la période personnalisée.')
        result=analyse(db,args,now)
        if args.get('cursor'):
            clause,parameters,_=scope(db,args)
            start,end=period(db,args,clause,parameters,now)
            result['history']=history_page(db,clause,parameters,start,end,zone(db),args['cursor'])
    except ValueError as err:refuse('PERIOD',str(err))
    if not allowed(ROSTER):result.pop("animations",None)
    result['metrics']={k:result['metrics'][k] for k in ('visits','seconds','mean_seconds','has_mean','last')}
    result.update(category=u['category'],active=bool(u['active']),age=family_model.age(u,family_model.local_day(db)),
                  blocked=bool(active_restriction(db,u['id'])))
    if args.get('include_identifier'):result['public_id']=u['public_id']
    return result


def present(db,args):
    now=datetime.now(timezone.utc)
    q=fold(args.get('query'))
    rows=db.execute("""SELECT s.id,s.user_id,s.check_in,u.first_name,u.last_name,u.category
        FROM sessions s JOIN users u ON s.user_id=u.id WHERE s.check_out IS NULL ORDER BY s.check_in,s.id""")
    values=[dict(r)|dict(seconds=max(0,int((now-datetime.fromisoformat(r['check_in'])).total_seconds())))
            for r in rows if matches(q,r['first_name'],r['last_name'])]
    return page(values,args)|dict(choice_required=len(values)>1,as_of=now.isoformat())


def visitor_events(db,args):
    from attendance_analysis import zone
    local=zone(db)
    selected=date.fromisoformat(args['date']) if 'date' in args else family_model.local_day(db)
    start=datetime.combine(selected,datetime.min.time(),local)
    end=start+timedelta(days=1)
    rows=db.execute("""SELECT id,created_at FROM visitors WHERE julianday(created_at)>=julianday(?)
        AND julianday(created_at)<julianday(?) ORDER BY created_at,id""",(start.isoformat(),end.isoformat()))
    return dict(date=selected.isoformat(),timezone=local.key,**page([dict(r) for r in rows],args))


def counter_snapshot(db,action,f):
    if action==CLOCK:
        row=db.execute("""SELECT u.id,u.first_name,u.last_name,u.active,
            (SELECT id FROM sessions WHERE user_id=u.id AND check_out IS NULL) session_id
            FROM users u WHERE u.id=?""",(f['user_id'],)).fetchone()
        if not row or not row['active']:refuse('NOT_FOUND','Compte actif requis.')
        return dict(row)|dict(title=row['first_name']+' '+row['last_name'])
    if action==REMOVE:
        items=f['events']
        if not items or len({v['id'] for v in items})!=len(items):refuse('SELECTION','Sélection exacte et sans doublon requise.')
        for v in items:
            if not db.execute('SELECT 1 FROM visitors WHERE id=? AND created_at=?',(v['id'],v['created_at'])).fetchone():
                refuse('SOURCE_CHANGED','Passage anonyme absent ou modifié.')
        return dict(title='Correction des passages anonymes',events=items)
    return dict(title='Passages anonymes',quantity=f.get('quantity',1),local_time=f.get('time'),date=f.get('date'))


def counter(db,action,f):
    from app import apply_presence, add_visitor_event, remove_visitor_event, parse_admin_local_datetime
    import animation_attendance
    from attendance_analysis import zone
    if action==CLOCK:
        uid=f['user_id']
        changed=apply_presence(db,uid,'admin',intent=f['action'])
        if changed:animation_attendance.process(db,user_id=uid)
        return counter_snapshot(db,action,f)|dict(changed=bool(changed),present=f['action']=='arrival')
    if action==REMOVE:
        for v in f['events']:remove_visitor_event(db,v)
        return dict(title='Correction des passages anonymes',removed=len(f['events']))
    local=zone(db)
    now=datetime.now(timezone.utc)
    stamp=now
    if action==PAST:
        stamp,error=parse_admin_local_datetime(f['date'],f['time'],'Heure',local)
        if error or stamp>now:refuse('DATETIME',error or 'La date doit être passée.')
        if stamp.astimezone(local).replace(fold=1).utcoffset()!=stamp.astimezone(local).utcoffset():
            refuse('DATETIME','Heure ambiguë au changement d’heure.')
    ids=[add_visitor_event(db,stamp) for _ in range(f.get('quantity',1))]
    day=stamp.astimezone(local).date().isoformat()
    return dict(title='Passages anonymes',date=day,added=len(ids),event_ids=ids,
                created_at=stamp.isoformat(timespec='seconds'),total=visitor_events(db,dict(date=day))['total'])
