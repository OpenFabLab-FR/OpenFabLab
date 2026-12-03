"""V2.28 additive schema for private administration and relay diagnostics."""
import accompaniments_schema

TABLES = ('wordpress_action_outcomes', 'animation_preparation', 'animation_preparation_templates',*accompaniments_schema.TABLES)
OUTCOMES = ('success', 'capacity', 'quota', 'duplicate', 'closed', 'eligibility',
            'technical', 'unknown')


def ensure(db):
    db.execute('''CREATE TABLE IF NOT EXISTS wordpress_action_outcomes(
        environment TEXT NOT NULL, action_id TEXT NOT NULL,
        outcome TEXT NOT NULL CHECK(outcome IN
            ('success','capacity','quota','duplicate','closed','eligibility','technical','unknown')),
        PRIMARY KEY(environment,action_id),
        FOREIGN KEY(environment,action_id) REFERENCES wordpress_action_receipts(environment,action_id)
            ON DELETE CASCADE)''')
    db.execute('''CREATE INDEX IF NOT EXISTS wordpress_action_receipts_recent
        ON wordpress_action_receipts(environment,created_at)''')
    db.execute('''CREATE INDEX IF NOT EXISTS booking_quota_user
        ON animation_bookings(user_id,environment,status) WHERE user_id IS NOT NULL''')
    db.execute('''CREATE INDEX IF NOT EXISTS booking_quota_historical
        ON animation_bookings(public_id,environment,status) WHERE user_id IS NULL AND public_id IS NOT NULL''')
    db.execute('''CREATE TABLE IF NOT EXISTS animation_preparation(
        service_id INTEGER NOT NULL REFERENCES fablab_services(id) ON DELETE CASCADE,
        position INTEGER NOT NULL, label TEXT NOT NULL, complete INTEGER NOT NULL CHECK(complete IN (0,1)),
        PRIMARY KEY(service_id,position))''')
    db.execute('''CREATE TABLE IF NOT EXISTS animation_preparation_templates(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        tasks TEXT NOT NULL)''')
    accompaniments_schema.ensure(db)
    validate(db)


def validate(db, *, include_accompaniments=True):
    if {r[1] for r in db.execute('PRAGMA table_info(wordpress_action_outcomes)')} != {
            'environment', 'action_id', 'outcome'}:
        raise RuntimeError('Le schéma des résultats du relais est incomplet.')
    for table, columns in (
        ('animation_preparation', {'service_id', 'position', 'label', 'complete'}),
        ('animation_preparation_templates', {'id', 'name', 'tasks'}),
    ):
        if {r[1] for r in db.execute(f'PRAGMA table_info({table})')} != columns:
            raise RuntimeError('Le schéma des préparatifs est incomplet.')
    if include_accompaniments:
        accompaniments_schema.validate(db)
