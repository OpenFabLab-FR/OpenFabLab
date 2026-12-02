"""Prospective booking measurements, with no identities or audit row per booking."""
from datetime import datetime
from zoneinfo import ZoneInfo

from family_model import setting


def configuration(db,service_id):
    import hashlib,json
    c=db.execute("""SELECT s.service_date,s.start_time,s.end_time,c.enabled,c.environment,c.booking_mode,
        c.signup_open_at,c.capacity FROM animation_reservation_config c JOIN fablab_services s ON s.id=c.service_id
        WHERE c.service_id=?""",(service_id,)).fetchone()
    if not c or not c['enabled'] or c['environment']!='production' or not c['signup_open_at']:return None,None,[]
    if c['booking_mode']=='slots':
        capacities=[tuple(slot) for slot in db.execute('SELECT slot_uuid,capacity FROM animation_slots WHERE service_id=? AND active=1 ORDER BY slot_uuid',(service_id,))]
    else:capacities=[(None,c['capacity'])]
    try:opening=datetime.fromisoformat(c['signup_open_at'].replace('Z','+00:00'))
    except ValueError:return None,None,[]
    if not opening.tzinfo:opening=opening.replace(tzinfo=ZoneInfo(setting(db,'structure_timezone','Europe/Paris')))
    fingerprint=hashlib.sha256(json.dumps([tuple(c),capacities,str(opening.utcoffset())]).encode()).hexdigest()
    return fingerprint,opening,capacities


def before_first(db,service_id):
    """Set a baseline only when the service has no previous reservation history."""
    if db.execute('SELECT 1 FROM animation_booking_milestones WHERE service_id=?',(service_id,)).fetchone():return
    if db.execute('SELECT 1 FROM animation_bookings WHERE service_id=? LIMIT 1',(service_id,)).fetchone():return
    fingerprint,_,_=configuration(db,service_id)
    if fingerprint:
        db.execute('INSERT INTO animation_booking_milestones VALUES(?,?,NULL,NULL)',(service_id,fingerprint))


def observe(db,service_id,instant,confirmed=False):
    from reservations_sync import booking_capacity_used
    row=db.execute('SELECT * FROM animation_booking_milestones WHERE service_id=?',(service_id,)).fetchone()
    if not row or row['full_at']:return
    fingerprint,opening,capacities=configuration(db,service_id)
    now=datetime.fromisoformat(instant)
    if opening is None or now<opening or row['configuration']!=fingerprint:return
    full=bool(capacities and all(capacity and booking_capacity_used(db,service_id,slot)>=capacity for slot,capacity in capacities))
    if confirmed or full:
        db.execute('UPDATE animation_booking_milestones SET first_at=COALESCE(first_at,?),full_at=COALESCE(full_at,?) WHERE service_id=?',
                   (instant if confirmed else None,instant if full else None,service_id))


def delays(db,service_id,row):
    fingerprint,opening,_=configuration(db,service_id)
    if not row or not opening or row['configuration']!=fingerprint:return None,None
    return tuple(max(0,round((datetime.fromisoformat(row[key])-opening).total_seconds()/60)) if row[key] else None
                 for key in ('first_at','full_at'))
