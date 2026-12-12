"""Private schema 34: add notes and explicit shared references without rewriting old rows."""

TABLES = ('support_exchange_details', 'support_client_references', 'support_structure_details')


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS support_exchange_details (
        exchange_id INTEGER PRIMARY KEY REFERENCES support_exchanges(id) ON DELETE CASCADE,
        summary TEXT NOT NULL CHECK(length(summary)<=4000))""")
    db.execute("""CREATE TABLE IF NOT EXISTS support_client_references (
        structure_id INTEGER PRIMARY KEY REFERENCES support_structures(id) ON DELETE CASCADE,
        client_id INTEGER NOT NULL UNIQUE REFERENCES billing_clients(id) ON DELETE CASCADE,
        separate_address INTEGER NOT NULL DEFAULT 0 CHECK(separate_address IN (0,1)))""")
    db.execute("""CREATE TABLE IF NOT EXISTS support_structure_details (
        structure_id INTEGER PRIMARY KEY REFERENCES support_structures(id) ON DELETE CASCADE,
        email TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '')""")
    validate(db)


def validate(db):
    names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not set(TABLES)<=names:
        raise RuntimeError('Le schéma des références communes est incomplet.')
