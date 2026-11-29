"""Additive schema for the optional, local MCP integration."""

TABLES = ('mcp_clients', 'mcp_operations', 'mcp_events')


def ensure(db):
    # Do not use executescript: it implicitly commits the migration transaction.
    db.execute("""CREATE TABLE IF NOT EXISTS mcp_clients (
        id TEXT PRIMARY KEY, label TEXT NOT NULL, token_digest TEXT NOT NULL,
        permissions TEXT NOT NULL, require_approval INTEGER NOT NULL CHECK(require_approval IN (0,1)),
        created_at INTEGER NOT NULL, last_used_at INTEGER, revoked_at INTEGER
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS mcp_operations (
        id TEXT PRIMARY KEY, client_id TEXT NOT NULL REFERENCES mcp_clients(id),
        request_key TEXT NOT NULL, fingerprint TEXT NOT NULL, group_key TEXT NOT NULL, group_hash TEXT NOT NULL,
        action TEXT NOT NULL, target_id INTEGER, target_resource TEXT, status TEXT NOT NULL,
        submitted TEXT, before_state TEXT, after_state TEXT,
        created_at INTEGER NOT NULL, decided_at INTEGER, undone_at INTEGER,
        UNIQUE(client_id,request_key)
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS mcp_operations_created ON mcp_operations(created_at DESC)")
    db.execute("""CREATE TABLE IF NOT EXISTS mcp_events (
        id INTEGER PRIMARY KEY, client_id TEXT REFERENCES mcp_clients(id),
        action TEXT NOT NULL, result TEXT NOT NULL, operation_id TEXT,
        happened_at INTEGER NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS mcp_events_happened ON mcp_events(happened_at DESC)")


def validate(db):
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not set(TABLES) <= names:
        raise RuntimeError("Schéma MCP incomplet.")
