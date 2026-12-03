"""Additive 2.29 migration; existing rows, custom lists and durations survive."""

from accompaniments_schema import DEFAULTS, TABLES as SUPPORT_TABLES

REVISED={
    'type':DEFAULTS['type'],
    'channel':[row for row in DEFAULTS['channel'] if row[0] not in ('remote','visit','out_of_hours')],
    'category':[(key,'Orientation' if key=='referral' else name) for key,name in DEFAULTS['category']
                if key not in ('feasibility','model','customization')],
}

def reference_rows(definition):
    from participant_search import normalized
    return sorted((key,kind,name,'#307b9a',1,i,normalized(name)) for kind,values in definition.items()
                  for i,(key,name) in enumerate(values))

TABLES=('family_booking_companions','support_structure_requests','support_taxonomy_events','support_mcp_releases')
SETTINGS={'module_accompaniments':'0','support_show_duration':'0'}


def ensure(db):
    db.execute('''CREATE TABLE IF NOT EXISTS family_booking_companions (
        child_booking_uuid TEXT PRIMARY KEY NOT NULL REFERENCES animation_bookings(external_uuid) ON DELETE CASCADE,
        guardian_booking_uuid TEXT NOT NULL,
        created_at TEXT NOT NULL,
        CHECK(child_booking_uuid<>guardian_booking_uuid))''')
    db.execute('CREATE INDEX IF NOT EXISTS family_companion_guardian ON family_booking_companions(guardian_booking_uuid)')
    db.execute('''CREATE TABLE IF NOT EXISTS support_structure_requests (
        request_key TEXT PRIMARY KEY NOT NULL, content_hash TEXT NOT NULL,
        structure_id INTEGER NOT NULL REFERENCES support_structures(id) ON DELETE CASCADE)''')
    db.execute('''CREATE TABLE IF NOT EXISTS support_taxonomy_events (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, action TEXT NOT NULL,
        source_key TEXT NOT NULL, replacement_key TEXT, uses INTEGER NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS support_mcp_releases (
        year INTEGER PRIMARY KEY, through TEXT NOT NULL, report TEXT NOT NULL)''')
    db.executemany('INSERT OR IGNORE INTO app_settings(key,value) VALUES (?,?)',SETTINGS.items())
    if (not any(db.execute('SELECT 1 FROM '+table+' LIMIT 1').fetchone() for table in SUPPORT_TABLES if table!='support_taxonomy')
        and not db.execute('SELECT 1 FROM support_taxonomy_events LIMIT 1').fetchone()
        and [tuple(r) for r in db.execute('SELECT * FROM support_taxonomy ORDER BY key')]==reference_rows(DEFAULTS)):
        db.execute('DELETE FROM support_taxonomy')
        db.executemany('INSERT INTO support_taxonomy VALUES(?,?,?,?,?,?,?)',reference_rows(REVISED))
    validate(db)


def validate(db):
    columns={r[1] for r in db.execute('PRAGMA table_info(family_booking_companions)')}
    if columns!={'child_booking_uuid','guardian_booking_uuid','created_at'}:
        raise RuntimeError('Le schéma des accompagnateurs de réservation est incomplet.')
    for table in TABLES:
        if not db.execute('SELECT 1 FROM sqlite_schema WHERE name=? AND type=?',(table,'table')).fetchone():
            raise RuntimeError('Le schéma complémentaire est incomplet.')
