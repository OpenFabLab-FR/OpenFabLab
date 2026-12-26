"""Single transactional booking engine for kiosk, team and optional WP gateway.

Every booking row represents one person. A separately waitlisted child refers
to a guardian's existing booking; the guardian is never booked twice.
"""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo
import family_model as family
from animation_lifecycle import require_active
from outbound_actions import BusinessRefusal


def effective_service(db, service_id, slot_uuid=None, environment='production', check_open=True):
    row=db.execute("SELECT s.*,c.* FROM fablab_services s JOIN animation_reservation_config c ON c.service_id=s.id WHERE s.id=? AND s.service_type='animation'",(service_id,)).fetchone()
    if not row or not row['enabled'] or row['environment']!=environment:
        raise BusinessRefusal('eligibility', 'Animation indisponible.')
    require_active(db, service_id)
    service=dict(row)
    zone=ZoneInfo(family.setting(db,'structure_timezone','Europe/Paris'))
    start=datetime.fromisoformat(service['service_date']+'T'+(service['start_time'] or '00:00')).replace(tzinfo=zone)
    if service['booking_mode']=='slots':
        slot=db.execute('SELECT * FROM animation_slots WHERE service_id=? AND slot_uuid=? AND active=1',(service_id,slot_uuid)).fetchone()
        if not slot:
            raise BusinessRefusal('eligibility', 'Choisissez un créneau ouvert.')
        start=datetime.fromisoformat(slot['starts_at']).astimezone(zone)
        service.update(capacity=slot['capacity'],service_date=start.date().isoformat())
    elif slot_uuid:
        raise ValueError('Cette animation ne comporte pas de créneau individuel.')
    if check_open:
        now=datetime.now(timezone.utc)
        opening=datetime.fromisoformat(service['signup_open_at'].replace('Z','+00:00')) if service['signup_open_at'] else None
        if opening and not opening.tzinfo:
            opening=opening.replace(tzinfo=zone)
        if (opening and now<opening) or now>=start-timedelta(minutes=service['close_minutes']):
            raise BusinessRefusal('closed', 'Les inscriptions à cette animation sont closes.')
    return service


def choices(db, owner_id, today=None):
    owner=db.execute('SELECT * FROM users WHERE id=? AND active=1',(owner_id,)).fetchone()
    if not owner:
        raise ValueError('Compte inactif ou inconnu.')
    now=family.local_day(db)
    linked=family.members(db,owner_id) if family.eligible(db,owner,now) and family.eligible(db,owner,today) else []
    result={owner_id:dict(owner,label='Moi-même')}
    # No rights through shared members or the reverse of an adult link.
    for member in linked:
        if not member['active']:continue
        adult=(family.age(member,now) or 0)>=18
        if adult and (family.age(owner,now) or 0)<18:continue
        result[member['id']]=dict(member,label='Membre adulte' if adult else 'Membre rattaché')
    if (family.age(owner,now) or 0)<18:
        for responsible in family.responsibles(db,owner_id):
            if family.eligible(db,responsible,today):
                result.setdefault(responsible['id'],dict(responsible,label='Responsable'))
    return list(result.values())


def participants(db, owner_id, ids, service, staff=False, *, guardian=None):
    try:
        selected=list(dict.fromkeys(int(i) for i in ids))
    except (TypeError,ValueError):
        raise ValueError('Sélection de participants invalide.')
    if not selected or len(selected)>20:
        raise ValueError('Sélectionnez de 1 à 20 participants.')
    today=date.fromisoformat(service['service_date'])
    allowed={u['id']:u for u in choices(db,owner_id,today)} if not staff else {
        u['id']:dict(u) for u in db.execute('SELECT * FROM users WHERE active=1')}
    if not set(selected)<=set(allowed):
        raise BusinessRefusal('eligibility', 'Choisissez uniquement des comptes actifs autorisés.')
    people=[allowed[i] for i in selected]
    for user in people:
        age=family.age(user,today)
        if age is None or age<int(service['minimum_age']):
            raise BusinessRefusal('eligibility', 'L’âge minimum de cette animation doit être respecté par chaque participant.')
        if family.state(db,user,today)=='dependent':
            guardians={r['id'] for r in family.responsibles(db,user['id']) if family.eligible(db,r,today)}
            if not guardians & (set(selected)|({guardian} if guardian is not None else set())):
                raise BusinessRefusal('eligibility', user['first_name']+' doit participer avec un responsable. Sélectionnez également un responsable rattaché à son compte.')
    if len(people)>int(service['capacity']):
        raise BusinessRefusal('capacity', 'Le groupe dépasse la capacité totale de cette animation ou de ce créneau.')
    return people


def result(db, group):
    rows=db.execute('SELECT external_uuid,status FROM animation_bookings WHERE group_uuid=? ORDER BY external_uuid',(group,)).fetchall()
    states={r['status'] for r in rows}
    meta=db.execute('SELECT status FROM family_booking_groups WHERE group_uuid=?',(group,)).fetchone()
    has_companion=db.execute('SELECT 1 FROM family_booking_companions c JOIN animation_bookings b ON b.external_uuid=c.child_booking_uuid WHERE b.group_uuid=? LIMIT 1',(group,)).fetchone()
    return {'group_uuid':group,'status':meta['status'] if meta else next(iter(states)) if len(states)==1 else 'updated',
            **({'guardian_waitlist':True} if has_companion else {}),
            'count':len([r for r in rows if r['status'] not in ('cancelled','expired','declined')]),
            'booking_uuids':[r['external_uuid'] for r in rows]}


GUEST_SOURCE = 'family_guest_wordpress'


def _name(value):
    if not isinstance(value,str):
        raise ValueError('Renseignez un prénom et un nom valides.')
    value=unicodedata.normalize('NFKC',value)
    if any(unicodedata.category(c).startswith('C') for c in value) or any(c in value for c in '<>'):
        raise ValueError('Renseignez un prénom et un nom valides.')
    value=' '.join(value.split())
    if not value or len(value)>120 or value[0] in '=+-@':
        raise ValueError('Renseignez un prénom et un nom valides (120 caractères maximum).')
    return value


def guest_person(db, data, service):
    """One autonomous person, never an account or a substitute guardian."""
    first,last=_name(data.get('first_name')),_name(data.get('last_name'))
    try:
        born=date.fromisoformat(data.get('birth_date',''))
    except (ValueError,TypeError):
        raise ValueError('Renseignez une date de naissance valide.')
    if born>family.local_day(db) or family.age({'birth_date':born.isoformat()},family.local_day(db))>120:
        raise ValueError('Renseignez une date de naissance valide.')
    person={'first_name':first,'last_name':last,'birth_year':born.year,
            'birth_date':born.isoformat(),'id':None,'public_id':None}
    years=family.age(person,date.fromisoformat(service['service_date']))
    if years<int(service['minimum_age']):
        raise BusinessRefusal('eligibility', 'L’âge minimum de cette animation doit être respecté.')
    if years<int(family.setting(db,'family_autonomy_age','15')):
        raise BusinessRefusal('eligibility', 'Cette personne doit participer avec un responsable. Utilisez le parcours avec compte pour réserver ensemble.')
    return person


def validate_group(db, group, rows, service):
    """Recheck the same age/family policy for offers and team confirmations."""
    if group['owner_id'] is None and rows and all(r['source']==GUEST_SOURCE and r['user_id'] is None for r in rows):
        if len(rows)!=1 or rows[0]['user_id'] is not None or rows[0]['public_id']:
            raise ValueError('Cette demande sans compte est incohérente. Contactez l’équipe.')
        row=rows[0]
        return [guest_person(db,dict(row,birth_date=row['guest_birth_date']),service)]
    guardian=None
    links= [db.execute('SELECT guardian_booking_uuid FROM family_booking_companions WHERE child_booking_uuid=?',
                        (r['external_uuid'],)).fetchone() for r in rows]
    if any(links):
        if len(rows)!=1:raise BusinessRefusal('eligibility','Vérifiez l’accompagnement de cette inscription.')
        guardian=_confirmed_guardian(db,rows[0]['user_id'],service,group['slot_uuid'],group['environment'],
                                     booking_uuid=links[0][0])['user_id']
    checked=participants(db,group['owner_id'],[r['user_id'] for r in rows],service,True,guardian=guardian)
    if group['owner_id'] is not None and any(r['source'] in ('family_wordpress','family_kiosk') for r in rows):
        allowed={u['id'] for u in choices(db,group['owner_id'],date.fromisoformat(service['service_date']))}
        if any(r['user_id'] not in allowed for r in rows):
            raise BusinessRefusal('eligibility','Choisissez uniquement des comptes actifs autorisés.')
    return checked


def _confirmed_guardian(db,child,service,slot,environment,*,group_uuid=None,booking_uuid=None):
    day=date.fromisoformat(service['service_date'])
    person=db.execute('SELECT * FROM users WHERE id=? AND active=1',(child,)).fetchone()
    if not person or family.state(db,person,day)!='dependent':
        raise BusinessRefusal('eligibility','Cette action concerne un mineur devant être accompagné.')
    guardians={r['id'] for r in family.responsibles(db,child) if r['active'] and family.eligible(db,r,day)}
    for row in db.execute('''SELECT external_uuid,user_id,group_uuid FROM animation_bookings
        WHERE service_id=? AND environment=? AND COALESCE(slot_uuid,'')=?
        AND status IN ('confirmed','present') ORDER BY created_at,external_uuid''',
        (service['service_id'],environment,slot or '')):
        if (row['user_id'] in guardians and (group_uuid is None or group_uuid==row['group_uuid'])
                and (booking_uuid is None or booking_uuid==row['external_uuid'])):return row
    raise BusinessRefusal('eligibility','Aucun responsable rattaché et éligible n’est confirmé sur ce créneau.')


def _bounds(db,service_id,slot,zone):
    if slot:
        row=db.execute('SELECT starts_at,ends_at FROM animation_slots WHERE service_id=? AND slot_uuid=?',(service_id,slot)).fetchone()
    else:
        row=db.execute("SELECT service_date||'T'||start_time,service_date||'T'||end_time FROM fablab_services WHERE id=?",(service_id,)).fetchone()
    if not row or not all(row):return None
    pair=[datetime.fromisoformat(value) for value in row]
    return tuple(value if value.tzinfo else value.replace(tzinfo=zone) for value in pair)


def _companion_overlap(db,child,service_id,slot,environment):
    zone=ZoneInfo(family.setting(db,'structure_timezone','Europe/Paris'))
    bounds=_bounds(db,service_id,slot,zone)
    if bounds is None:return
    for row in db.execute('''SELECT b.service_id,b.slot_uuid FROM animation_bookings b JOIN users u ON u.id=?
        WHERE (b.user_id=u.id OR b.public_id=u.public_id) AND b.environment=?
        AND b.service_id NOT IN (SELECT service_id FROM animation_cancellations)
        AND b.status IN ('confirmed','present','offer_pending','waitlisted')''',(child,environment)):
        other=_bounds(db,*row,zone)
        if other and max(other[0],bounds[0])<min(other[1],bounds[1]):
            raise BusinessRefusal('eligibility','Une autre inscription de ce participant chevauche ce créneau.')


def _same_person(db, person, details, service_id, slot_uuid, environment):
    """Bounded to this animation/slot; no directory lookup or auto-linking."""
    names=(_name(person['first_name']).casefold(),_name(person['last_name']).casefold())
    for row in db.execute("SELECT b.first_name,b.last_name,b.email,g.contact_email FROM animation_bookings b LEFT JOIN family_booking_groups g USING(group_uuid) WHERE b.service_id=? AND b.environment=? AND COALESCE(b.slot_uuid,'')=? AND b.status NOT IN('cancelled','expired','declined')",(service_id,environment,slot_uuid or '')):
        if (' '.join(unicodedata.normalize('NFKC',row['first_name']).split()).casefold(),
            ' '.join(unicodedata.normalize('NFKC',row['last_name']).split()).casefold())==names and (row['contact_email'] or row['email'] or '').casefold()==details['email'].casefold():
            raise BusinessRefusal('duplicate', 'Une inscription existe déjà pour cette personne.')


def _store(db, owner_id, people, details, service, slot_uuid, environment, request_key, fingerprint, source, quota_override=False, *, companion=None, capacity_policy='usual'):
    """Only capacity decision/insertion path, under the caller's write lock."""
    import family_waitlist as waiting
    from reservations_sync import booking_capacity_used
    for person in people:
        _same_person(db,person,details,service['service_id'],slot_uuid,environment)
    available=service['capacity']-booking_capacity_used(db,service['service_id'],slot_uuid)
    state='confirmed' if available>=len(people) else 'waitlisted'
    # The lock also protects outstanding offers. Never change public capacity.
    excess = max(0, len(people) - max(available, 0))
    if state=='waitlisted' and capacity_policy=='only_free':
        raise BusinessRefusal('capacity','Places insuffisantes. Choisissez explicitement l’attente ou une inscription exceptionnelle.')
    if capacity_policy=='wait_only' and state!='waitlisted':
        raise BusinessRefusal('capacity','Une place est disponible. Confirmez le choix d’inscription.')
    if capacity_policy=='exception' and not companion:
        state='confirmed'
    if companion and state!='waitlisted':
        raise BusinessRefusal('capacity','Une place est disponible. Actualisez les inscriptions avant de continuer.')
    if state=='waitlisted' and not service['waitlist_enabled']:
        raise BusinessRefusal('capacity', 'Il ne reste pas assez de places pour tout le groupe. La liste d’attente est fermée.')
    if state=='waitlisted':
        from waitlist_limits import require_room
        require_room(db,service,len(people),slot_uuid,environment)
    import booking_quota
    overridden=booking_quota.check(db,[person['id'] for person in people],environment,
                                   service['service_id'],slot_uuid,state,override=quota_override)
    group=str(uuid4());now=family.timestamp()
    if environment=='production':
        from booking_milestones import before_first
        before_first(db,service['service_id'])
    for index, person in enumerate(people):
        guest=source=='guest_wordpress'
        booking_uuid=str(uuid4())
        db.execute('''INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,birth_year,email,phone,status,link_status,public_id,user_id,group_uuid,source,is_present,created_at,updated_at,slot_uuid,guest_birth_date)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (booking_uuid,service['service_id'],environment,person['first_name'],person['last_name'],person['birth_year'],None,None,state,
             'visitor' if guest else 'registered',person['public_id'],person['id'],group,'family_'+source,None,now,now,slot_uuid or None,person['birth_date'] if guest else None))
        if state=='confirmed' and index >= len(people) - excess:
            db.execute("INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,'confirm_capacity_override','admin',?)",
                       (booking_uuid,now))
        if companion:
            db.execute('INSERT INTO family_booking_companions VALUES(?,?,?)',(booking_uuid,companion,now))
    db.execute('INSERT INTO family_booking_requests VALUES(?,?,?,?,?,?)',(request_key,fingerprint,owner_id,group,source,now))
    waiting.create_group(db,group,owner_id,service['service_id'],slot_uuid,environment,state,details)
    if overridden:
        booking_quota.audit(db,(b[0] for b in db.execute('SELECT external_uuid FROM animation_bookings WHERE group_uuid=?',(group,))),now)
    if environment=='production':
        from booking_milestones import observe
        observe(db,service['service_id'],now,state=='confirmed')
    return result(db,group)


def reserve_guest(db, data, service_id, slot_uuid, request_key, environment='production'):
    """Guest requests use the exact account engine lock, queue and receipt."""
    from outbound_actions import transaction
    import family_waitlist as waiting
    if not isinstance(data,dict) or not re.fullmatch(r'[A-Za-z0-9_-]{24,100}',str(request_key)):
        raise ValueError('Demande invalide.')
    if any(key in data for key in ('participants','public_id','user_id','owner_id','companion')):
        raise ValueError('Une réservation sans compte concerne une seule personne.')
    fingerprint=hashlib.sha256(json.dumps([data,service_id,slot_uuid or '',environment],sort_keys=True,separators=(',',':')).encode()).hexdigest()
    with transaction(db):
        waiting.adopt_candidates(db);waiting.settle(db)
        prior=db.execute('SELECT * FROM family_booking_requests WHERE request_key=?',(request_key,)).fetchone()
        if prior:
            if not hmac.compare_digest(prior['request_hash'],fingerprint):
                raise ValueError('Cette demande a déjà été utilisée pour un autre choix.')
            return result(db,prior['group_uuid'])
        if family.setting(db,'reservation_account_required','0')=='1':
            raise ValueError('Un compte OpenFabLab est nécessaire pour réserver. Identifiez votre compte.')
        service=effective_service(db,service_id,slot_uuid,environment)
        person=guest_person(db,data,service)
        email=data.get('email','');phone=data.get('phone','')
        if not isinstance(email,str) or not waiting.valid_email(email.strip()):
            raise ValueError('Un e-mail valide est obligatoire pour réserver une animation.')
        if not isinstance(phone,str) or (phone.strip() and not waiting.valid_phone(phone.strip())):
            raise ValueError('Renseignez un numéro de téléphone valide.')
        if family.setting(db,'reservation_phone_required','0')=='1' and not waiting.valid_phone(phone.strip()):
            raise ValueError('Un numéro de téléphone valide est obligatoire pour réserver.')
        details={'email':email.strip(),'phone':phone.strip(),'name':person['first_name']+' '+person['last_name']}
        if service['capacity']<1:
            raise BusinessRefusal('capacity', 'Cette animation ne propose aucune place.')
        return _store(db,None,[person],details,service,slot_uuid,environment,request_key,fingerprint,'guest_wordpress')


def delete_animation(db, service_id):
    """Delete only a closed animation's dependencies, under the booking lock.

    No schema/FK changes or global history purge. Durable relay receipts remain
    for anti-replay; requests already queued cannot reserve a deleted service.
    """
    from outbound_actions import transaction
    with transaction(db):
        require_active(db, service_id)
        service = db.execute('SELECT service_type FROM fablab_services WHERE id=?', (service_id,)).fetchone()
        if not service or service['service_type'] != 'animation':
            raise ValueError('Cette animation est introuvable ou ne peut pas être supprimée ici.')
        if db.execute('SELECT 1 FROM billing_records WHERE service_id=?', (service_id,)).fetchone():
            raise ValueError('Cette animation est liée à un dossier de facturation. Gérez-la depuis ce dossier.')
        terminal = "('cancelled','expired','declined')"
        if (db.execute('SELECT 1 FROM animation_bookings WHERE service_id=? AND status NOT IN '+terminal+' LIMIT 1', (service_id,)).fetchone()
                or db.execute('SELECT 1 FROM family_booking_groups WHERE service_id=? AND status NOT IN '+terminal+' LIMIT 1', (service_id,)).fetchone()):
            raise ValueError('Cette animation possède encore des inscriptions actives, des demandes en attente ou des places proposées. Annulez-les avant de la supprimer.')
        groups = {row[0] for row in db.execute('SELECT group_uuid FROM family_booking_groups WHERE service_id=?', (service_id,))}
        groups.update(row[0] for row in db.execute("SELECT group_uuid FROM animation_bookings WHERE service_id=? AND source LIKE 'family_%' AND group_uuid IS NOT NULL", (service_id,)))
        # Never cascade into another animation, even with inconsistent old data.
        for group in groups:
            if (db.execute('SELECT 1 FROM animation_bookings WHERE group_uuid=? AND service_id<>? LIMIT 1', (group, service_id)).fetchone()
                    or db.execute('SELECT 1 FROM family_booking_groups WHERE group_uuid=? AND service_id<>?', (group, service_id)).fetchone()):
                raise ValueError('Un dossier d’inscription est lié à une autre animation. La suppression a été interrompue ; vérifiez ce dossier avec l’équipe.')
        db.execute('SAVEPOINT animation_deletion')
        try:
            # The next protocol-4 snapshot omits the deleted animation.
            for group in groups:
                # Cascades only this group's history and undelivered mail.
                db.execute('DELETE FROM family_booking_requests WHERE group_uuid=?', (group,))
                db.execute('DELETE FROM family_booking_groups WHERE group_uuid=? AND service_id=?', (group, service_id))
            db.execute('DELETE FROM reservation_actions WHERE booking_uuid IN (SELECT external_uuid FROM animation_bookings WHERE service_id=?)', (service_id,))
            db.execute("DELETE FROM reservation_outbox WHERE command_type='booking' AND entity_key IN (SELECT external_uuid FROM animation_bookings WHERE service_id=?)", (service_id,))
            # Explicit ordering also handles the historical slot FK (RESTRICT).
            db.execute('DELETE FROM animation_bookings WHERE service_id=?', (service_id,))
            db.execute("DELETE FROM calendar_visibility WHERE event_kind='animation' AND event_key=?", (str(service_id),))
            db.execute('DELETE FROM fablab_services WHERE id=?', (service_id,))
            from animation_publication import visibility_key
            db.execute('DELETE FROM app_settings WHERE key=?',(visibility_key(service_id),))
        except BaseException as error:
            db.execute('ROLLBACK TO animation_deletion')
            db.execute('RELEASE animation_deletion')
            if isinstance(error, sqlite3.IntegrityError):
                raise ValueError('Cette animation est encore liée à un autre dossier. Rien n’a été supprimé ; vérifiez les liens avant de réessayer.') from error
            raise
        else:
            db.execute('RELEASE animation_deletion')


def reserve(db, owner_id, ids, service_id, slot_uuid, request_key, environment='production', source='kiosk', staff=False,
            *, staff_role=None, quota_override=False, guardian_waitlist=False, capacity_policy='usual'):
    if capacity_policy!='usual' and not (
        capacity_policy in ('only_free','wait_only','exception') and staff is True
        and staff_role=='admin' and source=='administration' and not guardian_waitlist
    ):
        raise ValueError('Décision de capacité non autorisée.')
    if source not in ('kiosk','wordpress','administration') or not re.fullmatch(r'[A-Za-z0-9_-]{24,100}',str(request_key)):
        raise ValueError('Demande invalide.')
    try:
        selected=sorted(set(int(i) for i in ids))
    except (TypeError,ValueError):
        raise ValueError('Sélection invalide.')
    form=[owner_id,selected,service_id,slot_uuid or '',environment]
    if capacity_policy!='usual':form.append(capacity_policy)
    if guardian_waitlist is True:form.append('guardian_waitlist')
    fingerprint=hashlib.sha256(json.dumps(form,separators=(',',':')).encode()).hexdigest()
    owns_transaction = not db.in_transaction
    if owns_transaction:
        db.execute('BEGIN IMMEDIATE')
    try:
        import family_waitlist as waiting
        waiting.adopt_candidates(db)
        waiting.settle(db)
        prior=db.execute('SELECT * FROM family_booking_requests WHERE request_key=?',(request_key,)).fetchone()
        if prior:
            if not hmac.compare_digest(prior['request_hash'],fingerprint):
                raise ValueError('Cette demande a déjà été utilisée pour un autre choix.')
            value=result(db,prior['group_uuid'])
            if owns_transaction: db.commit()
            return value
        service=effective_service(db,service_id,slot_uuid,environment,check_open=not staff)
        companion=None
        if guardian_waitlist is True:
            if len(selected)!=1:raise BusinessRefusal('eligibility','Sélectionnez uniquement l’enfant à inscrire en attente.')
            if not staff and selected[0] not in {u['id'] for u in choices(db,owner_id,date.fromisoformat(service['service_date']))}:
                raise BusinessRefusal('eligibility','Ce participant ne peut pas être géré depuis votre compte.')
            companion=_confirmed_guardian(db,selected[0],service,slot_uuid,environment)
        people=participants(db,owner_id,selected,service,staff,guardian=companion['user_id'] if companion else None)
        from user_participation import check_new_booking
        check_new_booking(db, selected)
        details=waiting.require_contact(db,owner_id,people)
        for person in people:
            duplicate=db.execute("SELECT 1 FROM animation_bookings WHERE service_id=? AND environment=? AND COALESCE(slot_uuid,'')=? AND (user_id=? OR public_id=?) AND status NOT IN('cancelled','expired','declined')",(service_id,environment,slot_uuid or '',person['id'],person['public_id'])).fetchone()
            if duplicate:
                raise BusinessRefusal('duplicate', 'Une inscription existe déjà pour un participant sélectionné.')
        if companion:_companion_overlap(db,selected[0],service_id,slot_uuid,environment)
        value=_store(db,owner_id,people,details,service,slot_uuid,environment,request_key,fingerprint,source,
                     quota_override=staff and staff_role=='admin' and quota_override is True,
                     companion=companion['external_uuid'] if companion else None,capacity_policy=capacity_policy)
        if companion:value['guardian_waitlist']=True
        if owns_transaction: db.commit()
        return value
    except Exception:
        if owns_transaction: db.rollback()
        raise


def limit_identification(db, bucket):
    # Server-side rate limit survives new cookies; hashes avoid storing contacts.
    now=int(time.time())
    safe_bucket=hashlib.sha256(str(bucket).encode()).hexdigest()
    owns_transaction = not db.in_transaction
    if owns_transaction: db.execute('BEGIN IMMEDIATE')
    try:
        since=(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()
        detail=json.dumps({'family_bucket':safe_bucket})
        attempts=db.execute("SELECT COUNT(*) FROM security_events WHERE event_type='family_identify_attempt' AND created_at>? AND details_json=?",(since,detail)).fetchone()[0]
        if attempts>=5:
            raise ValueError('Trop de tentatives. Patientez avant de réessayer.')
        db.execute('INSERT INTO security_events(event_type,created_at,details_json) VALUES(?,?,?)',('family_identify_attempt',family.timestamp(),detail))
        if owns_transaction: db.commit()
    except Exception:
        if owns_transaction: db.rollback()
        raise
    return now


def matching_account(db, public_id, contact):
    user=db.execute('SELECT * FROM users WHERE public_id=? AND active=1',(str(public_id),)).fetchone()
    from reservations_sync import normalize_phone
    contact=str(contact).strip()
    matched=bool(user and contact and ((user['email'] and hmac.compare_digest(user['email'].casefold().encode(),contact.casefold().encode())) or (user['phone'] and hmac.compare_digest(normalize_phone(user['phone_country_code'],user['phone']),normalize_phone('',contact)))))
    return user if matched else None


def identify(db, service_id, public_id, contact, bucket, environment='production', rate_checked=False):
    now=int(time.time()) if rate_checked else limit_identification(db,bucket)
    config=db.execute('SELECT enabled,environment FROM animation_reservation_config WHERE service_id=?',(service_id,)).fetchone()
    if not config or not config['enabled'] or config['environment']!=environment:
        raise ValueError('Animation indisponible.')
    user=matching_account(db,public_id,contact)
    if not user:
        raise ValueError('Identifiant ou coordonnée non concordants. Adressez-vous à l’équipe.')
    token=secrets.token_urlsafe(32)
    from outbound_actions import transaction
    with transaction(db):
        require_active(db, service_id)
        db.execute('DELETE FROM family_booking_grants WHERE expires_at<?',(now,))
        db.execute('INSERT INTO family_booking_grants VALUES(?,?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),user['id'],service_id,environment,now+900))
    return token,user['id']


def grant(db, token, service_id, environment):
    if not isinstance(token,str) or len(token)>100:
        raise ValueError('Identification requise.')
    row=db.execute('SELECT * FROM family_booking_grants WHERE token_hash=? AND service_id=? AND environment=? AND expires_at>?',(hashlib.sha256(token.encode()).hexdigest(),service_id,environment,int(time.time()))).fetchone()
    if not row:
        raise ValueError('Identification expirée. Identifiez-vous à nouveau.')
    require_active(db, service_id)
    return row['owner_id']


def team_action(db, service_id, booking_uuid, action, role, person_id=None, *, quota_override=False, capacity_override=False):
    """Team rights are checked by the route; business checks remain here."""
    if action in ('present','absent','unknown'):
        from animation_attendance import manual
        return manual(db,service_id,booking_uuid,action,role)
    if role not in ('admin','moderator') or action not in ('confirm','cancel','remove','add','add_waitlist','present','absent','verify'):
        raise ValueError('Action non autorisée pour cette réservation.')
    from memberships import atomic
    with atomic(db):
        require_active(db, service_id)
        import family_waitlist as waiting
        waiting.adopt_candidates(db)
        waiting.settle(db)
        booking=db.execute('SELECT * FROM animation_bookings WHERE service_id=? AND external_uuid=?',(service_id,booking_uuid)).fetchone()
        if not booking or not booking['source'].startswith('family_'):
            raise ValueError('Réservation inconnue.')
        group=db.execute("SELECT * FROM animation_bookings WHERE group_uuid=? AND status NOT IN('cancelled','expired','declined')",(booking['group_uuid'],)).fetchall()
        now=family.timestamp()
        import booking_quota
        allow_quota_override = role=='admin' and quota_override is True
        if action=='add_waitlist':
            try:child=int(person_id)
            except (TypeError,ValueError):raise BusinessRefusal('eligibility','Sélectionnez un participant actif.') from None
            service=effective_service(db,service_id,booking['slot_uuid'],booking['environment'])
            tutor=_confirmed_guardian(db,child,service,booking['slot_uuid'],booking['environment'],group_uuid=booking['group_uuid'])
            value=reserve(db,tutor['user_id'],[child],service_id,booking['slot_uuid'],secrets.token_urlsafe(32),
                          booking['environment'],'administration',True,staff_role=role,
                          quota_override=allow_quota_override,guardian_waitlist=True)
            return value
        if action=='add':
            from user_participation import check_new_booking
            check_new_booking(db, [person_id])
            if booking['source']==GUEST_SOURCE:
                raise ValueError('Cette réservation sans compte concerne une seule personne. Créez une demande distincte pour un autre participant.')
            if not group or len({b['status'] for b in group})!=1 or group[0]['status'] not in ('confirmed','waitlisted'):
                raise ValueError('Ce groupe ne peut pas être complété dans son état actuel.')
            service=effective_service(db,service_id,booking['slot_uuid'],booking['environment'],False)
            selected=[b['user_id'] for b in group]+[person_id]
            people=participants(db,group[0]['user_id'],selected,service,True)
            if len(people)!=len(group)+1:
                raise ValueError('Cette personne fait déjà partie de la demande.')
            person=next(p for p in people if p['id']==int(person_id))
            duplicate=db.execute("SELECT 1 FROM animation_bookings WHERE service_id=? AND environment=? AND COALESCE(slot_uuid,'')=? AND (user_id=? OR public_id=?) AND status NOT IN('cancelled','expired','declined')",(service_id,booking['environment'],booking['slot_uuid'] or '',person['id'],person['public_id'])).fetchone()
            if duplicate:
                raise ValueError('Une inscription existe déjà pour cette personne.')
            from reservations_sync import booking_capacity_used
            if group[0]['status']=='confirmed' and booking_capacity_used(db,service_id,booking['slot_uuid'])>=service['capacity']:
                raise ValueError('Aucune place disponible. Le groupe confirmé reste inchangé.')
            if group[0]['status']=='waitlisted':
                from waitlist_limits import require_room
                require_room(db,service,1,booking['slot_uuid'],booking['environment'])
            quota_bypassed=booking_quota.check(db,[person['id']],booking['environment'],service_id,
                booking['slot_uuid'],group[0]['status'],override=allow_quota_override)
            added_uuid=str(uuid4())
            db.execute('''INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,birth_year,email,phone,status,link_status,public_id,user_id,group_uuid,source,is_present,created_at,updated_at,slot_uuid)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (added_uuid,service_id,booking['environment'],person['first_name'],person['last_name'],person['birth_year'],None,None,group[0]['status'],'registered',person['public_id'],person['id'],booking['group_uuid'],'family_administration',None,now,now,booking['slot_uuid']))
            if quota_bypassed:booking_quota.audit(db,[added_uuid],now)
        elif action=='confirm':
            if not group or any(b['status'] not in ('waitlisted','offer_pending') for b in group):
                raise ValueError('Le groupe ne peut pas être confirmé dans son état actuel.')
            service=effective_service(db,service_id,booking['slot_uuid'],booking['environment'],False)
            meta=db.execute('SELECT * FROM family_booking_groups WHERE group_uuid=?',(booking['group_uuid'],)).fetchone()
            validate_group(db,meta,group,service)
            from reservations_sync import booking_capacity_used
            pending=[b for b in group if b['status']=='waitlisted']
            from user_participation import check_new_booking
            check_new_booking(db,[b['user_id'] for b in group if b['user_id'] is not None])
            available=max(0,service['capacity']-booking_capacity_used(db,service_id,booking['slot_uuid']))
            over_capacity=len(pending)>available
            if over_capacity and not (role=='admin' and capacity_override is True):
                raise ValueError('Il ne reste pas assez de places pour confirmer tout le groupe.')
            if booking_quota.check(db,[b['user_id'] for b in pending],booking['environment'],service_id,
                    booking['slot_uuid'],'confirmed',previous='waitlisted',override=allow_quota_override):
                booking_quota.audit(db,[b['external_uuid'] for b in pending],now)
            db.execute("UPDATE animation_bookings SET status='confirmed',updated_at=? WHERE group_uuid=? AND status IN('waitlisted','offer_pending')",(now,booking['group_uuid']))
            waiting.transition(db,booking['group_uuid'],'confirmed',role)
            if over_capacity:
                # The responsible person in an already confirmed group is
                # not part of this transition or its administrative audit.
                db.executemany('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',
                    [(b['external_uuid'],'confirm_capacity_override',role,now) for b in pending[available:]])
        elif action=='cancel':
            waiting.transition(db,booking['group_uuid'],'cancelled',role)
            # Local earlier candidates without a valid contact remain readable.
            db.execute("UPDATE animation_bookings SET status='cancelled',is_present=0,updated_at=? WHERE group_uuid=? AND status NOT IN('cancelled','expired','declined')",(now,booking['group_uuid']))
        elif action=='remove':
            remaining=[b['user_id'] for b in group if b['external_uuid']!=booking_uuid]
            if remaining:
                service=effective_service(db,service_id,booking['slot_uuid'],booking['environment'],False)
                participants(db,remaining[0],remaining,service,True)
            db.execute("UPDATE animation_bookings SET status='cancelled',is_present=0,updated_at=? WHERE external_uuid=?",(now,booking_uuid))
        elif action in ('present','absent'):
            if booking['status']!='confirmed':
                raise ValueError('Confirmez d’abord tout le groupe avant de renseigner une présence.')
            db.execute('UPDATE animation_bookings SET is_present=?,updated_at=? WHERE external_uuid=?',(int(action=='present'),now,booking_uuid))
        else:
            db.execute('UPDATE animation_bookings SET verified_at=?,verified_by_role=?,updated_at=? WHERE external_uuid=?',(now,role,now,booking_uuid))
        db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',(booking_uuid,action,role,now))
        if action in ('add','remove'):
            meta=db.execute('SELECT * FROM family_booking_groups WHERE group_uuid=?',(booking['group_uuid'],)).fetchone()
            if meta:
                db.execute('UPDATE family_booking_groups SET revision=revision+1,updated_at=? WHERE group_uuid=?',(now,booking['group_uuid']))
                db.execute('INSERT INTO family_booking_history(group_uuid,status,actor,created_at) VALUES(?,?,?,?)',(booking['group_uuid'],'modified',role,now))
                if waiting._active(db,booking['group_uuid']):
                    notice={'participants':1,'cancelled_participants':1,'partial':True,'released':int(booking['status'] in ('confirmed','offer_pending','present','absent'))} if action=='remove' else None
                    waiting._queue(db,booking['group_uuid'],'modified',discord_notice=notice)
                else:
                    notice={'participants':1,'cancelled_participants':1,'partial':False,'released':int(booking['status'] in ('confirmed','offer_pending','present','absent'))} if action=='remove' else None
                    waiting.transition(db,booking['group_uuid'],'cancelled',role,discord_notice=notice)
        waiting.settle(db)
        from animation_attendance import total
        total(db,service_id)


def increase_capacity(db, service_id, slot, action, quantity):
    """Raise a published limit only. Never bypass topology or allocate a seat."""
    import family_waitlist
    import waitlist_limits
    from memberships import atomic
    with atomic(db):
        service=effective_service(db,service_id,slot,check_open=False)
        old=service['capacity']
        new=quantity+old if action=='add' else quantity
        config=db.execute('SELECT capacity FROM animation_reservation_config WHERE service_id=?',(service_id,)).fetchone()
        total=config[0]+new-old
        if action not in ('add','set') or type(quantity) is not int or new<=old or total>100000:
            raise ValueError('Augmentez la capacité sans dépasser 100 000 places.')
        if slot:
            db.execute('UPDATE animation_slots SET capacity=? WHERE slot_uuid=? AND service_id=? AND active=1',
                       (new,slot,service_id))
        now=family.timestamp()
        db.execute('UPDATE animation_reservation_config SET capacity=?,updated_at=? WHERE service_id=?',(total,now,service_id))
        db.execute('UPDATE fablab_services SET expected_participants=?,updated_at=? WHERE id=?',(total,now,service_id))
        waitlist_limits.observe_service(db,service_id)
        family_waitlist.adopt_candidates(db)
        family_waitlist.settle(db)
        return dict(previous_capacity=old,capacity=new)
