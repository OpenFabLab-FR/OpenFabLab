"""Explicit staff linking: one existing participant, no new booking or account."""
import sqlite3
from datetime import date, datetime
from zoneinfo import ZoneInfo
import family_model as family
from reservations_sync import booking_reservation_status


def candidates(db,person):
    from itertools import islice
    from participant_search import normalized
    def key(value):return ' '.join(normalized(value).split())
    names=(key(person['first_name']),key(person['last_name']))
    if not all(names) or not person['active']:return []
    found=(row for row in db.execute('''SELECT b.first_name,b.last_name,b.external_uuid,b.service_id,b.status,s.title,s.service_date
        FROM animation_bookings b JOIN fablab_services s ON s.id=b.service_id
        WHERE b.user_id IS NULL AND (b.public_id IS NULL OR b.public_id='' OR b.public_id=?)
        AND s.id NOT IN (SELECT service_id FROM animation_cancellations)
        AND b.status NOT IN ('cancelled','expired','declined')
        ORDER BY s.service_date DESC,b.external_uuid''',(person['public_id'],))
        if (key(row['first_name']),key(row['last_name']))==names)
    return [{k:row[k] for k in ('external_uuid','service_id','status','title','service_date')} for row in islice(found,10)]


def context(db, booking, person):
    """Assess accompaniment on the existing registration, without enrolling anyone."""
    service_id = booking['service_id']
    service = db.execute("SELECT service_date FROM fablab_services WHERE id=? AND service_type='animation'", (service_id,)).fetchone()
    if not service:
        raise ValueError('Animation indisponible.')
    day = date.fromisoformat(service['service_date'])
    if booking['slot_uuid']:
        slot = db.execute('SELECT starts_at FROM animation_slots WHERE service_id=? AND slot_uuid=?', (service_id,booking['slot_uuid'])).fetchone()
        if not slot:
            raise ValueError('Créneau introuvable ; le rattachement a été interrompu.')
        day = datetime.fromisoformat(slot['starts_at']).astimezone(
            ZoneInfo(family.setting(db,'structure_timezone','Europe/Paris'))).date()
    state = family.state(db,person,day)
    guardians = []
    if state == 'dependent':
        for guardian in family.responsibles(db,person['id']):
            if not family.eligible(db,guardian,day):
                continue
            registered = db.execute('''SELECT status FROM animation_bookings
                WHERE service_id=? AND environment=? AND COALESCE(slot_uuid,'')=? AND user_id=?
                AND status IN ('confirmed','present','absent') LIMIT 1''',
                (service_id,booking['environment'],booking['slot_uuid'] or '',guardian['id'])).fetchone()
            if registered:
                guardians.append({key:guardian[key] for key in ('first_name','last_name','public_id')}
                                 | {'status':booking_reservation_status(registered)})
    exception = None
    if state == 'dependent' and not guardians:
        exception = 'no_booked_guardian'
    elif state == 'unknown':
        exception = 'unknown_age'
    warnings=historical_conflicts(db,booking,person)
    return {'guardians':guardians,'exception':exception,'slot':bool(booking['slot_uuid']),'warnings':warnings}


def historical_conflicts(db, booking, person):
    """Flag pre-existing commitments without cancelling or creating seats."""
    if booking['status'] in ('cancelled','expired','declined'):return []
    from datetime import timezone
    from family_reservations import _bounds
    import booking_quota
    zone=ZoneInfo(family.setting(db,'structure_timezone','Europe/Paris'))
    span=_bounds(db,booking['service_id'],booking['slot_uuid'],zone)
    warnings=[]
    if span:
        others=db.execute('''SELECT service_id,slot_uuid FROM animation_bookings
            WHERE external_uuid<>? AND environment=? AND service_id NOT IN (SELECT service_id FROM animation_cancellations) AND
            (user_id=? OR (user_id IS NULL AND public_id=? AND link_status IN ('registered','manual','matched','verified')))
            AND status IN ('confirmed','present','absent','offer_pending','waitlisted')''',
            (booking['external_uuid'],booking['environment'],person['id'],person['public_id']))
        for row in others:
            other=_bounds(db,*row,zone)
            if other and max(other[0],span[0])<min(other[1],span[1]):
                warnings.append('overlap');break
        policy=booking_quota.settings(db);now=datetime.now(timezone.utc)
        counted={'confirmed','present','absent','offer_pending'}|({'waitlisted'} if policy['includes_waitlist'] else set())
        if policy['enabled'] and booking['status'] in counted and span[1]>now:
            active=set(booking_quota.count(db,person['id'],booking['environment'],policy,now))
            if len(active|{booking['external_uuid']})>policy['maximum']:warnings.append('quota')
    return warnings


def attach(db,service_id,booking_uuid,user_id,role,consent=False,override_guardian=False):
    from outbound_actions import transaction
    if role not in ('admin','moderator') or consent is not True:
        raise ValueError('Confirmez explicitement le rattachement au compte choisi.')
    with transaction(db):
        from animation_lifecycle import require_active
        require_active(db,service_id)
        booking=db.execute('SELECT * FROM animation_bookings WHERE external_uuid=? AND service_id=?',(booking_uuid,service_id)).fetchone()
        person=db.execute('SELECT * FROM users WHERE id=? AND active=1',(user_id,)).fetchone()
        if not booking or not person:raise ValueError('Participant ou compte indisponible.')
        if booking['user_id'] is not None:
            if booking['user_id']==person['id']:return False
            raise ValueError('Cette personne est déjà rattachée à un compte. Rien n’a été fusionné.')
        review = context(db, booking, person)
        duplicate=db.execute("SELECT 1 FROM animation_bookings WHERE external_uuid<>? AND service_id=? AND environment=? AND COALESCE(slot_uuid,'')=? AND (user_id=? OR public_id=?) AND status NOT IN('cancelled','expired','declined')",(booking_uuid,service_id,booking['environment'],booking['slot_uuid'] or '',person['id'],person['public_id'])).fetchone()
        if duplicate and booking['status'] not in ('cancelled','expired','declined'):
            raise ValueError('Ce compte possède déjà une inscription active pour cette animation. Rien n’a été fusionné.')
        if review['exception']:
            if role != 'admin':
                raise ValueError('Seul un administrateur peut confirmer ce rattachement exceptionnel.')
            if override_guardian is not True:
                raise ValueError('Confirmez explicitement le rattachement malgré l’avertissement.')
        if 'overlap' in review['warnings'] and role!='admin':
            raise ValueError('Un chevauchement existant doit être vérifié par un administrateur.')
        stamp=family.timestamp()
        db.execute("UPDATE animation_bookings SET user_id=?,public_id=?,link_status='manual',verified_at=?,verified_by_role=? WHERE external_uuid=?",(person['id'],person['public_id'],stamp,role,booking_uuid))
        db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',(booking_uuid,'link_account:'+str(person['id']),role,stamp))
        if review['exception']:
            db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',
                       (booking_uuid,'link_account_override:'+review['exception'],role,stamp))
        for warning in review['warnings']:
            db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',
                       (booking_uuid,'link_account_history:'+warning,role,stamp))
        if booking['group_uuid'] and db.execute('SELECT 1 FROM family_booking_groups WHERE group_uuid=?',(booking['group_uuid'],)).fetchone():
            db.execute('INSERT INTO family_booking_history(group_uuid,status,actor,created_at) VALUES(?,?,?,?)',(booking['group_uuid'],'linked',role,stamp))
        return True


def register(application,a):
    from flask import Blueprint,abort,redirect,render_template,request,url_for
    from i18n import flash
    from evolution_routes import require_team,require_csrf
    from participant_search import search_users
    bp=Blueprint('booking_account_links',__name__)
    @bp.route('/admin/animations/<int:service_id>/inscriptions/<booking_uuid>/compte',methods=['GET','POST'])
    def link(service_id,booking_uuid):
        role=require_team();db=a.get_database()
        booking=db.execute('SELECT * FROM animation_bookings WHERE service_id=? AND external_uuid=?',(service_id,booking_uuid)).fetchone()
        if not booking:abort(404)
        from animation_lifecycle import cancellation
        if cancellation(db,service_id):abort(409)
        selected=None;review=None;errors=[]
        if request.method=='POST':
            require_csrf()
            try:
                person_id=request.form.get('person_id',type=int)
                selected=db.execute('SELECT * FROM users WHERE id=? AND active=1',(person_id,)).fetchone()
                if not selected:raise ValueError('Choisissez un compte actif.')
                review=context(db,booking,selected)
                if request.form.get('action')=='attach':
                    attach(db,service_id,booking_uuid,selected['id'],role,request.form.get('consent')=='1',
                           request.form.get('override_guardian')=='1')
                    flash('La réservation est rattachée au compte choisi. Les places et l’historique sont conservés.','success')
                    return redirect(url_for('admin_animation_bookings',service_id=service_id))
            except (ValueError,sqlite3.IntegrityError) as error:errors.append(str(error))
        return render_template('booking_account_link.html',booking=booking,selected=selected,review=review,role=role,
            users=search_users(db,request.args.get('usager',''))['users'],errors=errors)
    application.register_blueprint(bp)
