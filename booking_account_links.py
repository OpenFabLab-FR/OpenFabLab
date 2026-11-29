"""Explicit staff linking: one existing participant, no new booking or account."""
import sqlite3
from datetime import date, datetime
from zoneinfo import ZoneInfo
import family_model as family
from reservations_sync import booking_reservation_status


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
    return {'guardians':guardians,'exception':exception,'slot':bool(booking['slot_uuid'])}


def attach(db,service_id,booking_uuid,user_id,role,consent=False,override_guardian=False):
    from outbound_actions import transaction
    if role not in ('admin','moderator') or consent is not True:
        raise ValueError('Confirmez explicitement le rattachement au compte choisi.')
    with transaction(db):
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
        stamp=family.timestamp()
        db.execute("UPDATE animation_bookings SET user_id=?,public_id=?,link_status='manual',verified_at=?,verified_by_role=? WHERE external_uuid=?",(person['id'],person['public_id'],stamp,role,booking_uuid))
        db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',(booking_uuid,'link_account:'+str(person['id']),role,stamp))
        if review['exception']:
            db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',
                       (booking_uuid,'link_account_override:'+review['exception'],role,stamp))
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
