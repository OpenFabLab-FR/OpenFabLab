"""Internal attendance only: never reserve, promote a waitlist or send a message."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from memberships import atomic
from family_model import setting
from reservations_sync import booking_counts

# Same explicit status precedence as reservations_sync.booking_presence.
# "absent"/"present" were used by older releases before is_present.
CONFIRMATION_SQL = "b.status IN ('confirmed','present','absent')"
PRESENT_SQL = f"({CONFIRMATION_SQL} AND coalesce(b.is_present,b.status='present')=1)"
ABSENT_SQL = f"({CONFIRMATION_SQL} AND coalesce(b.is_present,CASE b.status WHEN 'absent' THEN 0 END)=0)"


def observations(db, services, *, environment='production', category=''):
    """Canonical participation counts; no writes, and no fabricated identities."""
    data={s['id']:dict(s) for s in services}
    ids=list(data)
    result={}
    for offset in range(0,len(ids),500):
        batch=ids[offset:offset+500]
        marks=','.join('?'*len(batch))
        counted={r[0]:r[1:] for r in db.execute(f"""SELECT b.service_id,count(*),
            coalesce(sum({PRESENT_SQL}),0),coalesce(sum({ABSENT_SQL}),0) FROM animation_bookings b
            LEFT JOIN users u ON u.id=b.user_id
            WHERE b.service_id IN ({marks}) AND {CONFIRMATION_SQL}
            AND (? IS NULL OR b.environment=?) AND (?='' OR u.category=?)
            GROUP BY b.service_id""",(*batch,environment,environment,category,category))}
        anonymous={r[0]:r[1:] for r in db.execute(f"""SELECT s.id,w.quantity,c.walkin_count,
            EXISTS(SELECT 1 FROM animation_bookings b WHERE b.service_id=s.id AND {CONFIRMATION_SQL})
            FROM fablab_services s LEFT JOIN animation_walkins w ON w.service_id=s.id
            LEFT JOIN animation_reservation_config c ON c.service_id=s.id
            WHERE s.id IN ({marks})""",batch)}
        for key in batch:
            confirmed,present,absent=counted.get(key,(0,0,0))
            stored,old,has_bookings=anonymous[key]
            walkins=(stored if stored is not None else old) or 0
            # Old services can have just a recorded gross total. Preserve it as
            # undetailed; do not infer an anonymous component by subtraction.
            legacy=(data[key].get('actual_participants') or 0) if (
                not category and stored is None and not walkins and not has_bookings) else 0
            has_count=stored is not None or bool(walkins or legacy or present or absent)
            if category:walkins=0
            unknown=confirmed-present-absent
            result[key]=dict(confirmed=confirmed,registered_present=present,anonymous=walkins,
                historical_present=legacy,actual=present+walkins+legacy,absent=absent,expected=unknown,
                provisional=bool(unknown or not has_count))
    return result


def ratio(a,b):
    return round(a*100/b,1) if b and b>0 else None


def capacity_for(db, service, config):
    if config is not None and config['booking_mode']=='slots':
        return db.execute('SELECT sum(capacity) FROM animation_slots WHERE service_id=? AND active=1',
                          (service['id'],)).fetchone()[0]
    return config['capacity'] if config is not None and config['capacity'] is not None else service['expected_participants']


def presentation(db, service, counts, capacity, *, now=None, zone=None):
    """Use the structure clock, not the state of the registration window."""
    from statistics_quality import animation_end, local_zone
    now=now or datetime.now(timezone.utc)
    zone=zone or local_zone(db)
    end=animation_end(db,service,zone)
    try:
        start=datetime.fromisoformat(service['service_date']+'T'+(service['start_time'] or '00:00')).replace(tzinfo=zone)
    except (ValueError,TypeError):
        start=None
    stage=('ended' if end is not None and end<=now else
           'future' if start is not None and start>now else
           'ongoing' if start is not None and end is not None else 'undated')
    capacity=capacity if capacity and capacity>0 else None
    return dict(counts,stage=stage,capacity=capacity,occupation=ratio(counts['actual'],capacity) if stage=='ended' else None,
                unoccupied=max(0,capacity-counts['actual']) if capacity and stage=='ended' else None,
                excess=max(0,counts['actual']-capacity) if capacity and stage=='ended' else None,
                reservation_rate=ratio(counts['confirmed'],capacity),
                attendance_rate=ratio(counts['registered_present'],counts['registered_present']+counts['absent']))


def period_observations(db,start,end,category='',now=None,*,with_capacity=False):
    from statistics_quality import local_zone
    services=db.execute("""SELECT s.* FROM fablab_services s
        LEFT JOIN animation_reservation_config c ON c.service_id=s.id
        WHERE s.service_type='animation' AND s.id NOT IN (SELECT service_id FROM animation_cancellations) AND s.service_date BETWEEN ? AND ?
        AND (c.environment='production' OR c.environment IS NULL)""",(start,end)).fetchall()
    from animation_lifecycle import unoffered_ids
    drafts=unoffered_ids(db)
    services=[row for row in services if row['id'] not in drafts]
    data=observations(db,services,category=category)
    zone=local_zone(db)
    now=now or datetime.now(timezone.utc)
    configs={c['service_id']:c for c in db.execute("""SELECT c.* FROM animation_reservation_config c
        JOIN fablab_services s ON s.id=c.service_id WHERE c.environment='production' AND s.service_date BETWEEN ? AND ?""",
        (start,end))} if with_capacity else {}
    return {s['id']:detail for s in services
            if (detail:=presentation(db,s,data[s['id']],capacity_for(db,s,configs.get(s['id'])) if with_capacity else None,
                                    now=now,zone=zone))['stage'] in ('ended','ongoing')}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def ensure(db):
    """Schema 22, inside the additive migration transaction. No historical replay."""
    db.execute('''CREATE TABLE IF NOT EXISTS animation_attendance_origin(
        booking_uuid TEXT PRIMARY KEY REFERENCES animation_bookings(external_uuid) ON DELETE CASCADE,
        origin TEXT NOT NULL CHECK(origin IN('manual','kiosk')),recorded_at TEXT NOT NULL,
        session_id INTEGER REFERENCES sessions(id) ON DELETE SET NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS animation_walkins(
        service_id INTEGER PRIMARY KEY REFERENCES fablab_services(id) ON DELETE CASCADE,
        quantity INTEGER NOT NULL CHECK(quantity BETWEEN 0 AND 100000),updated_at TEXT NOT NULL)''')
    # Preserve previous stored totals verbatim. Only seed their anonymous component;
    # an explicit subsequent presence change recomputes the total from its sources.
    db.execute('''INSERT OR IGNORE INTO animation_walkins
        SELECT s.id,MAX(0,CASE WHEN c.enabled=1 THEN c.walkin_count ELSE
          COALESCE(s.actual_participants,0)-(SELECT COUNT(*) FROM animation_bookings b
          WHERE b.service_id=s.id AND b.status IN('confirmed','present','absent')
          AND COALESCE(b.is_present,b.status='present')=1) END),?
        FROM fablab_services s LEFT JOIN animation_reservation_config c ON c.service_id=s.id
        WHERE s.service_type='animation' ''', (stamp(),))
    db.execute("INSERT OR IGNORE INTO app_settings VALUES('animation_auto_presence_enabled','1')")
    db.execute("INSERT OR IGNORE INTO app_settings VALUES('animation_auto_presence_since',?)", (stamp(),))
    db.execute('CREATE INDEX IF NOT EXISTS animation_attendance_users ON animation_bookings(user_id,status,service_id)')
    # All entry points (including cancellations from the WordPress engine) keep
    # aggregates consistent. These triggers do not change booking or seat counts.
    for operation, ref in (('INSERT','NEW'),('UPDATE OF is_present,status,service_id','NEW'),('DELETE','OLD')):
        name={'INSERT':'insert','DELETE':'delete'}.get(operation,'update')
        db.execute(f'''CREATE TRIGGER IF NOT EXISTS attendance_total_{name} AFTER {operation} ON animation_bookings
            BEGIN UPDATE fablab_services SET actual_participants=
              COALESCE((SELECT quantity FROM animation_walkins WHERE service_id={ref}.service_id),
                       (SELECT walkin_count FROM animation_reservation_config WHERE service_id={ref}.service_id),0)
              +(SELECT COUNT(*) FROM animation_bookings b WHERE b.service_id={ref}.service_id
                AND b.status IN('confirmed','present','absent') AND COALESCE(b.is_present,b.status='present')=1)
              WHERE id={ref}.service_id; END''')


def total(db, service_id):
    db.execute('''UPDATE fablab_services SET actual_participants=
        COALESCE((SELECT quantity FROM animation_walkins WHERE service_id=?),0)+
        (SELECT COUNT(*) FROM animation_bookings WHERE service_id=? AND status IN('confirmed','present','absent')
         AND COALESCE(is_present,status='present')=1) WHERE id=?''',(service_id,service_id,service_id))


def summary(db, service_id, bookings):
    counts=booking_counts(bookings)
    row=db.execute('SELECT quantity FROM animation_walkins WHERE service_id=?',(service_id,)).fetchone()
    anonymous=row[0] if row else 0
    return dict(expected=counts['confirmed']-counts['present']-counts['absent'],
                anonymous=anonymous,actual=counts['present']+anonymous)


def manual(db, service_id, booking_uuid, action, role):
    if role not in ('admin','moderator') or action not in ('present','absent','unknown'):
        raise ValueError('Action non autorisée.')
    with atomic(db):
        from animation_lifecycle import require_active
        require_active(db, service_id)
        booking=db.execute('SELECT * FROM animation_bookings WHERE external_uuid=? AND service_id=?',
                           (booking_uuid,service_id)).fetchone()
        if not booking or booking['status'] not in ('confirmed','present','absent'):
            raise ValueError('Confirmez d’abord l’inscription avant de renseigner sa présence.')
        value={'present':1,'absent':0,'unknown':None}[action];now=stamp()
        db.execute("UPDATE animation_bookings SET status='confirmed',is_present=?,updated_at=? WHERE external_uuid=?",
                   (value,now,booking_uuid))
        db.execute("INSERT INTO animation_attendance_origin VALUES(?,'manual',?,NULL) ON CONFLICT(booking_uuid) DO UPDATE SET origin='manual',recorded_at=excluded.recorded_at,session_id=NULL",(booking_uuid,now))
        db.execute('INSERT INTO reservation_actions(booking_uuid,action,actor_role,created_at) VALUES(?,?,?,?)',
                   (booking_uuid,action,role,now))
        total(db,service_id)


def set_walkins(db, service_id, value, role):
    if role not in ('admin','moderator') or not str(value).isdecimal() or not 0<=int(value)<=100000:
        raise ValueError('Indiquez un nombre de participants entre 0 et 100 000.')
    with atomic(db):
        from animation_lifecycle import require_active
        require_active(db, service_id)
        if not db.execute("SELECT 1 FROM fablab_services WHERE id=? AND service_type='animation'",(service_id,)).fetchone():
            raise ValueError('Animation inconnue.')
        db.execute('INSERT INTO animation_walkins VALUES(?,?,?) ON CONFLICT(service_id) DO UPDATE SET quantity=excluded.quantity,updated_at=excluded.updated_at',
                   (service_id,int(value),stamp()))
        db.execute('UPDATE animation_reservation_config SET walkin_count=? WHERE service_id=?',(int(value),service_id))
        total(db,service_id)


def configure(db, enabled):
    with atomic(db):
        previous=setting(db,'animation_auto_presence_enabled','1')
        db.execute("INSERT INTO app_settings VALUES('animation_auto_presence_enabled',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",('1' if enabled else '0',))
        if enabled and previous!='1':
            # Re-enabling is prospective, not a replay of the disabled period.
            db.execute("UPDATE app_settings SET value=? WHERE key='animation_auto_presence_since'",(stamp(),))


def interval(row, zone):
    if row['slot_uuid']:
        if not row['slot_start'] or not row['slot_end']:return None
        start,end=(datetime.fromisoformat(row[k]) for k in ('slot_start','slot_end'))
        if start.tzinfo is None or end.tzinfo is None:return None
    else:
        values=[]
        for key in ('start_time','end_time'):
            wall=datetime.fromisoformat(row['service_date']+'T'+row[key])
            start=wall.replace(tzinfo=zone)
            # Refuse ambiguous/nonexistent local times, as the slot engine does.
            if (start.utcoffset()!=wall.replace(tzinfo=zone,fold=1).utcoffset() or
                    start.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)!=wall):return None
            values.append(start)
        start,end=values
    start,end=start.astimezone(timezone.utc),end.astimezone(timezone.utc)
    return (start,end) if end>start else None


def process(db, now=None, user_id=None):
    """Bounded current-day scan, also called by the native 30s worker.

    Half-open event intervals; an open arrival at exactly the start is evidence.
    Any competing overlapping confirmed registration prevents automation, even
    when one of its statuses was set manually. No PII is copied into the origin.
    """
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Une date avec fuseau est nécessaire.')
    now=now.astimezone(timezone.utc)
    changed=0
    with atomic(db):
        # Preference and horizon are read under the same writer lock as the
        # validation: a concurrent disable/manual decision cannot be bypassed.
        if setting(db,'animation_auto_presence_enabled','1')!='1':return 0
        if any(setting(db,'module_'+key,'1')!='1' for key in ('activities','frequency','users')):return 0
        since=datetime.fromisoformat(setting(db,'animation_auto_presence_since',now.isoformat()))
        zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
        day=now.astimezone(zone).date().isoformat()
        rows=db.execute('''SELECT b.*,s.service_date,s.start_time,s.end_time,
            sl.starts_at AS slot_start,sl.ends_at AS slot_end,o.origin
            FROM fablab_services s JOIN animation_bookings b ON b.service_id=s.id
            LEFT JOIN animation_slots sl ON sl.slot_uuid=b.slot_uuid AND sl.service_id=s.id
            LEFT JOIN animation_attendance_origin o ON o.booking_uuid=b.external_uuid
            WHERE s.service_type='animation' AND s.id NOT IN (SELECT service_id FROM animation_cancellations) AND s.service_date=? AND b.environment='production'
              AND b.status IN('confirmed','present','absent') AND b.user_id IS NOT NULL
              AND b.link_status IN('registered','matched','manual')'''+
            (' AND b.user_id=?' if user_id is not None else ''),(day,user_id) if user_id is not None else (day,)).fetchall()
        ranges={}
        for row in rows:
            try:ranges[row['external_uuid']]=interval(row,zone)
            except (ValueError,TypeError):ranges[row['external_uuid']]=None
        by_user={};ambiguous=set()
        for row in rows:
            if ranges[row['external_uuid']]:by_user.setdefault(row['user_id'],[]).append(row)
        for bookings in by_user.values():
            leader=None;limit=None
            for booking in sorted(bookings,key=lambda b:ranges[b['external_uuid']][0]):
                begin,finish=ranges[booking['external_uuid']]
                if limit is not None and begin<limit:
                    ambiguous.update((leader,booking['external_uuid']))
                if limit is None or begin>=limit or finish>limit:
                    leader=booking['external_uuid'];limit=finish
        for row in rows:
            current=ranges[row['external_uuid']]
            if not current or row['status']!='confirmed' or row['is_present'] is not None or row['origin']:
                continue
            start,end=current
            if start>now or end<=since:continue
            if row['external_uuid'] in ambiguous:continue
            evidence_start=max(start,since)
            linked_at=None
            if row['link_status']=='manual':
                linked=db.execute("""SELECT created_at FROM reservation_actions WHERE booking_uuid=?
                    AND action GLOB 'link_account:*' ORDER BY id DESC LIMIT 1""",(row['external_uuid'],)).fetchone()
                if linked:
                    # A retrospective identity correction is not attendance evidence.
                    linked_at=datetime.fromisoformat(linked['created_at'])
                    if linked_at.tzinfo is None or linked_at>=end:continue
                    evidence_start=max(evidence_start,linked_at)
            evidence=db.execute('''SELECT id,check_in,check_out FROM sessions WHERE user_id=?
                AND entry_method IN('id','qr','manual','list') AND julianday(check_in)<julianday(?)
                AND (check_out IS NULL OR julianday(check_out)>julianday(?)) ORDER BY check_in DESC''',
                (row['user_id'],end.isoformat(),evidence_start.isoformat())).fetchall()
            for passage in evidence:
                try:
                    arrival=datetime.fromisoformat(passage['check_in'])
                    departure=datetime.fromisoformat(passage['check_out']) if passage['check_out'] else now
                    if arrival.tzinfo is None or departure.tzinfo is None:continue
                    if linked_at and arrival<linked_at:continue
                    begin=max(evidence_start,arrival);finish=min(end,now,departure)
                    if not (begin<finish or (passage['check_out'] is None and begin==finish==arrival and start<=arrival<end)):continue
                except (ValueError,TypeError):continue
                db.execute('UPDATE animation_bookings SET is_present=1,updated_at=? WHERE external_uuid=? AND is_present IS NULL',
                           (now.isoformat(timespec='seconds'),row['external_uuid']))
                db.execute("INSERT INTO animation_attendance_origin VALUES(?,'kiosk',?,?)",
                           (row['external_uuid'],now.isoformat(timespec='seconds'),passage['id']))
                changed+=1
                break
    return changed
