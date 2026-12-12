"""Schema 35: private follow-ups and a transactional head for kiosk preferences."""
TABLES = ('support_followups', 'kiosk_revision')
THEME_KEYS = ('home_theme', 'kiosk_theme_motion', 'kiosk_theme_ambiance', 'winter_intensity', 'winter_motion')


def triggers():
    for event, refs in [('INSERT', ('NEW',)), ('UPDATE', ('NEW', 'OLD')), ('DELETE', ('OLD',))]:
        condition = ' OR '.join(f'{ref}.key IN {THEME_KEYS}' for ref in refs)
        name = 'kiosk_revision_' + event.lower()
        yield name, f"""CREATE TRIGGER {name} AFTER {event} ON app_settings
            WHEN {condition} BEGIN
                UPDATE kiosk_revision SET head=lower(hex(randomblob(16))) WHERE singleton=1;
            END"""


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS support_followups (
        exchange_id INTEGER PRIMARY KEY REFERENCES support_exchanges(id) ON DELETE CASCADE,
        task TEXT NOT NULL CHECK(length(trim(task)) BETWEEN 1 AND 240),
        due TEXT, done INTEGER NOT NULL CHECK(done IN (0,1)))""")
    db.execute("CREATE INDEX IF NOT EXISTS support_due ON support_followups(done,due)")
    db.execute("""CREATE TABLE IF NOT EXISTS kiosk_revision (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), head TEXT NOT NULL CHECK(length(head)=32))""")
    db.execute("INSERT OR IGNORE INTO kiosk_revision VALUES (1,lower(hex(randomblob(16))))")
    for name, sql in triggers():
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?", (name,)).fetchone():
            db.execute(sql)
    validate(db)


def validate(db):
    db.execute('SELECT exchange_id,task,due,done FROM support_followups LIMIT 0')
    head = db.execute('SELECT head FROM kiosk_revision WHERE singleton=1').fetchone()
    if not head or len(head[0]) != 32:
        raise RuntimeError('Révision des préférences indisponible.')
    for name, sql in triggers():
        found = db.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (name,)).fetchone()
        if not found or found[0] != sql:
            raise RuntimeError('Contrôle des préférences indisponible.')
