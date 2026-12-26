"""Quota global des animations, vérifié sous le verrou du moteur de réservation."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from family_model import setting
from outbound_actions import BusinessRefusal

MESSAGE = ('Le nombre maximal de réservations actives est atteint pour au moins un participant. '
           'Une réservation terminée ou annulée libère une place dans le quota.')


def settings(db):
    try:
        maximum = int(setting(db,'reservation_quota_max','3'))
    except ValueError:
        maximum = 3
    return dict(enabled=setting(db,'reservation_quota_enabled','0')=='1',
                maximum=maximum if 1<=maximum<=100 else 3,
                includes_waitlist=setting(db,'reservation_quota_waitlist','0')=='1',
                admin_override=setting(db,'reservation_quota_admin','0')=='1')


def settings_form(form):
    try:
        maximum=int(form.get('maximum',''))
        if not 1<=maximum<=100:raise ValueError
    except (ValueError,TypeError):
        raise ValueError('Saisissez un quota entre 1 et 100 réservations.') from None
    return dict(reservation_quota_max=str(maximum),
                reservation_quota_enabled='1' if form.get('enabled')=='1' else '0',
                reservation_quota_waitlist='1' if form.get('waitlist')=='1' else '0',
                reservation_quota_admin='1' if form.get('override')=='1' else '0')


def end_time(service_day,start,end,slot_end,zone):
    if slot_end:
        stamp=datetime.fromisoformat(slot_end)
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=zone)
    day=datetime.fromisoformat(service_day).date()
    if not end:
        return datetime.combine(day+timedelta(days=1),time.min,zone)
    finish=datetime.combine(day,time.fromisoformat(end),zone)
    if start and time.fromisoformat(end)<time.fromisoformat(start):
        finish+=timedelta(days=1)
    return finish


def count(db,person_id,environment,policy,now):
    states=['confirmed','present','absent','offer_pending']
    if policy['includes_waitlist']: states.append('waitlisted')
    zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
    user=db.execute('SELECT public_id FROM users WHERE id=?',(person_id,)).fetchone()
    if user is None: return 0
    rows=db.execute('''SELECT s.service_date,s.start_time,s.end_time,sl.ends_at,
                              b.external_uuid,b.status,g.offer_expires_at
        FROM animation_bookings b JOIN fablab_services s ON s.id=b.service_id
        LEFT JOIN animation_slots sl ON sl.slot_uuid=b.slot_uuid AND sl.service_id=s.id
        LEFT JOIN family_booking_groups g ON g.group_uuid=b.group_uuid
        WHERE b.environment=? AND s.service_type='animation'
        AND s.id NOT IN (SELECT service_id FROM animation_cancellations)
        AND (b.user_id=? OR (b.user_id IS NULL AND b.public_id=?
            AND b.link_status IN ('registered','manual','matched','verified')))
        AND b.status IN ('''+','.join('?' for _ in states)+')',
        (environment,person_id,user[0],*states))
    for day,start,end,slot_end,booking,status,expires in rows:
        if status=='offer_pending' and expires:
            stamp=datetime.fromisoformat(expires)
            if (stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc))<=now:
                continue
        if end_time(day,start,end,slot_end,zone)>now:
            yield booking


def overview(db,people,environment,now=None):
    policy=settings(db)
    if not policy['enabled']:return None
    now=now or datetime.now(timezone.utc)
    maximum=policy['maximum']
    result=[]
    for p in people:
        active=sum(1 for _ in count(db,p['id'],environment,policy,now))
        result.append(dict(person=p['id'],active=active,remaining=max(0,maximum-active)))
    return dict(maximum=maximum,includes_waitlist=policy['includes_waitlist'],participants=result)


def check(db,people,environment,service_id,slot_uuid,target,previous=None,override=False,now=None):
    """Only increases count; existing commitments are kept even above the cap."""
    policy=settings(db)
    if not policy['enabled']:return False
    counted={'confirmed','offer_pending','present','absent'}
    if policy['includes_waitlist']:counted.add('waitlisted')
    if target not in counted or previous in counted:return False
    ids={int(p) for p in people if p is not None}
    if not ids:return False  # A self-declared contact is not proof of identity.
    now=now or datetime.now(timezone.utc)
    service=db.execute('''SELECT s.service_date,s.start_time,s.end_time,sl.ends_at
        FROM fablab_services s LEFT JOIN animation_slots sl
            ON sl.service_id=s.id AND sl.slot_uuid=?
        WHERE s.id=? AND s.service_type='animation' ''',(slot_uuid,service_id)).fetchone()
    zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
    if not service or end_time(*service,zone)<=now:return False
    if not any(sum(1 for _ in count(db,p,environment,policy,now))>=policy['maximum'] for p in ids):
        return False
    if override and policy['admin_override']:return True
    raise BusinessRefusal('quota',MESSAGE)


def audit(db,bookings,at):
    db.executemany("INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,'quota_override','admin',?)",
                   ((key,at) for key in bookings))
