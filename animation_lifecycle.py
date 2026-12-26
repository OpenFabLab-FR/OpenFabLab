"""One occurrence = one animation service (all its reservation slots).

An undated reschedule references the frozen original. Never put a placeholder
date into the calendar, or a duplicate booking into the participant history.
"""
from datetime import datetime, timezone

from outbound_actions import transaction


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS animation_cancellations(
        service_id INTEGER PRIMARY KEY REFERENCES fablab_services(id) ON DELETE CASCADE,
        cancelled_at TEXT NOT NULL, actor TEXT NOT NULL, reason TEXT NOT NULL,
        confirmed INTEGER NOT NULL CHECK(confirmed>=0),
        waiting INTEGER NOT NULL CHECK(waiting>=0),
        capacity INTEGER NOT NULL CHECK(capacity>=0),
        was_public INTEGER NOT NULL CHECK(was_public IN (0,1)))""")
    db.execute("""CREATE TABLE IF NOT EXISTS animation_reschedules(
        id INTEGER PRIMARY KEY,
        original_id INTEGER NOT NULL REFERENCES animation_cancellations(service_id) ON DELETE CASCADE,
        service_id INTEGER UNIQUE REFERENCES fablab_services(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL, CHECK(service_id<>original_id))""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_pending_reschedule
        ON animation_reschedules(original_id) WHERE service_id IS NULL""")
    validate(db)


def validate(db):
    db.execute('SELECT service_id,cancelled_at,actor,reason,confirmed,waiting,capacity,was_public FROM animation_cancellations LIMIT 0')
    db.execute('SELECT id,original_id,service_id,created_at FROM animation_reschedules LIMIT 0')


def cancellation(db, key):
    return db.execute('SELECT * FROM animation_cancellations WHERE service_id=?', (key,)).fetchone()


def require_active(db, key):
    if cancellation(db, key):
        raise ValueError('Cette animation est annulée.')


def cancellation_counts(db, key):
    return db.execute("""SELECT COUNT(*) FILTER(WHERE status IN ('confirmed','present','absent')),
        COUNT(*) FILTER(WHERE status='waitlisted') FROM animation_bookings WHERE service_id=?""", (key,)).fetchone()


def cancel(db, key, actor, reason, revision, *, client_id=None):
    """Serialize with the booking engine; never run the waitlist while closing."""
    if actor != 'admin':
        raise ValueError('Action non autorisée.')
    reason = reason.strip()
    if len(reason) > 500:
        raise ValueError('Limitez le motif à 500 caractères.')
    with transaction(db):
        service = db.execute("""SELECT s.updated_at, COALESCE(c.capacity,s.expected_participants,0) AS capacity
            FROM fablab_services s LEFT JOIN animation_reservation_config c ON c.service_id=s.id
            WHERE s.id=? AND s.service_type='animation'""", (key,)).fetchone()
        if not service:
            raise ValueError('Animation introuvable.')
        if cancellation(db, key):
            return False
        if not revision or revision != service['updated_at']:
            raise ValueError('La fiche a changé. Vérifiez la date avant de confirmer.')
        confirmed, waiting = cancellation_counts(db, key)
        from animation_publication import clock
        instant = datetime.now(timezone.utc)
        published = db.execute("""SELECT s.service_date,s.start_time,s.end_time,c.*
            FROM fablab_services s JOIN animation_reservation_config c ON c.service_id=s.id
            WHERE s.id=? AND c.enabled=1 AND s.start_time<>'' AND s.end_time<>''""", (key,)).fetchone()
        # A hidden, not-yet-released event must not surface later, even after opening.
        was_public = bool(published and clock(db, published, instant)['visible'])
        now = instant.isoformat()
        db.execute('INSERT INTO animation_cancellations VALUES(?,?,?,?,?,?,?,?)',
                   (key, now, 'mcp:'+client_id if client_id else actor, reason, confirmed, waiting, service['capacity'], was_public))
        db.execute('UPDATE fablab_services SET updated_at=? WHERE id=?', (now, key))
        # Disable every admission path, independently of read-only publication.
        db.execute('UPDATE animation_reservation_config SET enabled=0, updated_at=? WHERE service_id=?', (now, key))
        db.execute("""UPDATE family_booking_emails SET state='superseded' WHERE state='pending'
            AND group_uuid IN (SELECT group_uuid FROM family_booking_groups WHERE service_id=?)""", (key,))
        db.execute("""UPDATE reservation_discord_events SET state='skipped'
            WHERE service_id=? AND state='pending'""", (key,))
        return True


def notice_text(row, structure, mode='none', report=None):
    from i18n import t
    from localized_formats import day
    hours = '–'.join(filter(None, (row['start_time'], row['end_time'])))
    when = ' · '.join(filter(None, (day(row['service_date']), hours)))
    body = [t('Bonjour,'), t('L’animation « {0} » ({1}) est annulée.',row['title'],when)]
    if mode != 'none':
        text = (t('Nouvelle date confirmée : {0}.',day(report['service_date'])+' · '+report['start_time'])
                if mode == 'date' else t('Nous envisageons un report. La date reste à définir.'))
        body.append(text+' '+t('Une nouvelle inscription sera nécessaire pour participer.'))
    body.append(t('Merci de votre compréhension.')+'\n'+structure)
    return t('Annulation · {0}',row['title']), '\n\n'.join(body)


def notice_contacts(db, key):
    """One address per booking contact, never a directory of relatives.

    An offer alive at cancellation stops there: never settle a frozen queue
    just to prepare a message. Ignore test, expired and withdrawn bookings.
    """
    from family_waitlist import valid_email
    contacts = {}
    missing = []
    rows = db.execute("""SELECT b.first_name,b.last_name,b.status,
            CASE WHEN b.source LIKE 'family_%' THEN g.contact_email ELSE b.email END AS address
        FROM animation_bookings b
        JOIN animation_cancellations x ON x.service_id=b.service_id
        LEFT JOIN family_booking_groups g ON g.group_uuid=b.group_uuid
            AND g.service_id=b.service_id AND g.environment=b.environment
        WHERE b.service_id=? AND b.environment='production'
            AND (b.status IN ('confirmed','present','absent','waitlisted') OR
                 (b.status='offer_pending' AND julianday(g.offer_expires_at)>julianday(x.cancelled_at)))
        ORDER BY b.created_at,b.rowid""", (key,))
    for row in rows:
        address = (row['address'] or '').strip()
        if not valid_email(address):
            missing.append((row['first_name'], row['last_name']))
            continue
        counts = contacts.setdefault(address.casefold(),
            dict(address=address, confirmed=0, waitlisted=0, offer_pending=0))
        status = row['status']
        counts[status if status in ('waitlisted', 'offer_pending') else 'confirmed'] += 1
    return list(contacts.values()), missing


def link_report(db, key, new_id=None):
    """Caller owns the write lock. A date resolves the pending draft, if any."""
    if not cancellation(db, key):
        raise ValueError('Seule une animation annulée peut être reportée sans date.')
    if db.execute('SELECT 1 FROM animation_reschedules WHERE original_id=? AND service_id IS NULL', (key,)).fetchone():
        if new_id is not None:
            db.execute('UPDATE animation_reschedules SET service_id=? WHERE original_id=? AND service_id IS NULL',
                       (new_id, key))
    else:
        db.execute('INSERT INTO animation_reschedules(original_id,service_id,created_at) VALUES(?,?,?)',
                   (key, new_id, datetime.now(timezone.utc).isoformat()))


def history(db, key):
    return dict(cancellation=cancellation(db, key),
                original=db.execute("""SELECT s.id,s.title,s.service_date FROM animation_reschedules r
                    JOIN fablab_services s ON s.id=r.original_id WHERE r.service_id=?""", (key,)).fetchone(),
                reports=db.execute("""SELECT r.service_id,s.service_date FROM animation_reschedules r
                    LEFT JOIN fablab_services s ON s.id=r.service_id WHERE r.original_id=? ORDER BY r.id""",
                                   (key,)).fetchall())


def unoffered_ids(db):
    return {r[0] for r in db.execute("""SELECT s.id FROM fablab_services s
        LEFT JOIN animation_reservation_config c ON c.service_id=s.id
        LEFT JOIN animation_reschedules r ON r.service_id=s.id
        WHERE (c.enabled=0 OR (c.service_id IS NULL AND r.id IS NOT NULL))
        AND COALESCE(s.actual_participants,0)=0
        AND NOT EXISTS (SELECT 1 FROM animation_bookings b WHERE b.service_id=s.id)
        AND s.id NOT IN (SELECT service_id FROM animation_cancellations)""")}


def outcomes(db, services, now, zone):
    """Do not infer that time elapsed means the event took place.

    An unpublished reservation draft without any activity is not an offer.
    Historical offline events have no config: absence of one proves nothing.
    """
    from statistics_quality import animation_end
    cancelled = {row['service_id']: row for row in db.execute(
        'SELECT service_id,confirmed,waiting,capacity FROM animation_cancellations')}
    drafts = unoffered_ids(db)
    results = {}
    for row in services:
        key = row['id']
        if key in cancelled:
            label = 'Annulée'
        elif key in drafts:
            label = 'Non proposée'
        elif (end := animation_end(db, row, zone)) is None:
            label = 'Date à définir'
        elif end > now:
            label = 'Programmée'
        else:
            label = 'Réalisée' if row['actual_participants'] else 'Réalisation non vérifiée'
        results[key] = (label, cancelled.get(key))
    return results
