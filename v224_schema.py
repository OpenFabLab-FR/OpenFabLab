"""Additive 30 → 31 storage; no defaults or historic records are rewritten."""

TABLES = (
    'animation_organization',
    'animation_speakers',
    'territory_reference',
    'territory_user_corrections',
    'animation_booking_milestones',
)


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS animation_organization (
        service_id INTEGER PRIMARY KEY REFERENCES fablab_services(id) ON DELETE CASCADE,
        notes TEXT NOT NULL CHECK(length(notes)<=6000),
        revision TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS animation_speakers (
        service_id INTEGER NOT NULL REFERENCES animation_organization(service_id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        external_name TEXT,
        CHECK((user_id IS NULL AND external_name IS NOT NULL) OR (user_id IS NOT NULL AND external_name IS NULL)),
        PRIMARY KEY(service_id,position)
    )""")
    db.execute('CREATE INDEX IF NOT EXISTS animation_speakers_user_idx ON animation_speakers(user_id)')
    db.execute("""CREATE TABLE IF NOT EXISTS territory_reference (
        code TEXT PRIMARY KEY,
        fetched_on TEXT NOT NULL,
        document TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS territory_user_corrections (
        user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        commune_code TEXT NOT NULL,
        declared_city TEXT NOT NULL,
        declared_postal TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS animation_booking_milestones (
        service_id INTEGER PRIMARY KEY REFERENCES fablab_services(id) ON DELETE CASCADE,
        configuration TEXT NOT NULL,
        first_at TEXT,
        full_at TEXT
    )""")


def validate(db):
    current={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not set(TABLES)<=current:
        raise RuntimeError('Tables de la version 2.24 manquantes.')
