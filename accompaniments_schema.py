"""Private activity records. Never part of the public catalogue or snapshots."""
TABLES = ('support_taxonomy', 'support_structures', 'support_projects', 'support_exchanges',
          'support_project_categories', 'support_exchange_categories', 'support_photos')

DEFAULTS = {
    'type': [('business','Entreprise'),('association','Association'),('education','Établissement scolaire'),
             ('government','Collectivité'),('individual','Porteur de projet'),('other_type','Autre')],
    'channel': [('phone','Téléphone'),('mail','E-mail'),('openlab','OpenLab'),('appointment','Rendez-vous'),
                ('visit','Visite'),('remote','À distance'),('out_of_hours','Hors ouverture'),('other_channel','Autre')],
    'category': [('information','Renseignement'),('advice','Conseil technique'),('feasibility','Étude de faisabilité'),
                 ('prototype','Prototypage'),('model','Modélisation 3D'),('repair','Réparation'),
                 ('fabrication','Fabrication numérique'),('training','Formation'),
                 ('customization','Personnalisation'),('referral','Orientation vers un partenaire')],
}


def ensure(db):
    # Do not use executescript: it implicitly commits the surrounding migration.
    for sql in (
        """CREATE TABLE IF NOT EXISTS support_taxonomy (
            key TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('type','channel','category')),
            name TEXT NOT NULL, color TEXT NOT NULL, active INTEGER NOT NULL CHECK(active IN (0,1)),
            position INTEGER NOT NULL, normalized TEXT NOT NULL, UNIQUE(kind,normalized)
        )""",
        """CREATE TABLE IF NOT EXISTS support_structures (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, normalized TEXT NOT NULL,
            type_key TEXT NOT NULL REFERENCES support_taxonomy(key), city TEXT NOT NULL DEFAULT '',
            postal TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '', siret TEXT UNIQUE,
            contact TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            billing_client_id INTEGER UNIQUE REFERENCES billing_clients(id) ON DELETE SET NULL,
            commune_code TEXT NOT NULL DEFAULT '', lat REAL, lon REAL,
            created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
            CHECK((lat IS NULL AND lon IS NULL) OR
                  (lat IS NOT NULL AND lon IS NOT NULL AND lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180))
        )""",
        """CREATE TABLE IF NOT EXISTS support_projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT, structure_id INTEGER NOT NULL REFERENCES support_structures(id),
            title TEXT NOT NULL, started_on TEXT NOT NULL, closed_on TEXT,
            state TEXT NOT NULL CHECK(state IN ('ongoing','waiting','done','referred','dropped')),
            need TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            revision INTEGER NOT NULL DEFAULT 1, UNIQUE(id,structure_id),
            CHECK((state IN ('ongoing','waiting') AND closed_on IS NULL) OR
                  (state IN ('done','referred','dropped') AND closed_on IS NOT NULL AND closed_on>=started_on))
        )""",
        """CREATE TABLE IF NOT EXISTS support_exchanges (
            id INTEGER PRIMARY KEY AUTOINCREMENT, structure_id INTEGER NOT NULL REFERENCES support_structures(id),
            exchanged_on TEXT NOT NULL,
            channel_key TEXT NOT NULL REFERENCES support_taxonomy(key),
            direction TEXT NOT NULL CHECK(direction IN ('received','response','follow_up','initiative','unclassified')),
            subject TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '',
            minutes INTEGER CHECK(minutes BETWEEN 0 AND 1440),
            staff_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            result TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
            project_id INTEGER, created_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY(project_id,structure_id) REFERENCES support_projects(id,structure_id)
        )""",
        """CREATE TABLE IF NOT EXISTS support_project_categories (
            project_id INTEGER NOT NULL REFERENCES support_projects(id) ON DELETE CASCADE,
            category_key TEXT NOT NULL REFERENCES support_taxonomy(key), PRIMARY KEY(project_id,category_key)
        )""",
        """CREATE TABLE IF NOT EXISTS support_exchange_categories (
            exchange_id INTEGER NOT NULL REFERENCES support_exchanges(id) ON DELETE CASCADE,
            category_key TEXT NOT NULL REFERENCES support_taxonomy(key), PRIMARY KEY(exchange_id,category_key)
        )""",
        """CREATE TABLE IF NOT EXISTS support_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL REFERENCES support_projects(id) ON DELETE CASCADE,
            photo BLOB NOT NULL CHECK(length(photo) BETWEEN 1 AND 1000000), created_at TEXT NOT NULL
        )""",
        'CREATE INDEX IF NOT EXISTS support_exchanges_period ON support_exchanges(exchanged_on,structure_id)',
        'CREATE INDEX IF NOT EXISTS support_exchanges_history ON support_exchanges(structure_id,exchanged_on)',
        'CREATE INDEX IF NOT EXISTS support_exchanges_project ON support_exchanges(project_id)',
        'CREATE INDEX IF NOT EXISTS support_projects_dates ON support_projects(structure_id,started_on,closed_on)',
        'CREATE INDEX IF NOT EXISTS support_structures_names ON support_structures(normalized,id)',
        'CREATE INDEX IF NOT EXISTS support_photos_project ON support_photos(project_id,id)',
    ):
        db.execute(sql)
    from participant_search import normalized
    for kind, choices in DEFAULTS.items():
        db.executemany('INSERT OR IGNORE INTO support_taxonomy VALUES(?,?,?,?,?,?,?)',
            [(key,kind,name,'#307b9a',1,i,normalized(name)) for i,(key,name) in enumerate(choices)])


def validate(db):
    rows={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name GLOB 'support_*'")}
    if not set(TABLES)<=rows:
        raise RuntimeError('Le schéma des accompagnements est incomplet.')


def prepare_unpublished_worktree(db):
    # Developers may already have run schema 32 before this module existed.
    # Only the wholly absent module is upgraded here; incomplete sets fail closed.
    present={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name GLOB 'support_*'")}
    if not present or present==set(TABLES)-{'support_photos'}:
        db.execute('BEGIN IMMEDIATE')
        try:
            ensure(db)
            validate(db)
            db.commit()
        except Exception:
            db.rollback()
            raise
