"""Read-only release discovery cache owned by the web app, not the OTA agent."""
import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Lock
from time import time

from family_model import setting
from update_wire import Refused

INTERVALS=(12,24,72,168)
TABLE='release_discovery'
_checking=Lock()

def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS release_discovery (
        id INTEGER PRIMARY KEY CHECK(id=1), attempted_at INTEGER NOT NULL, snapshot TEXT NOT NULL
    )""")

def options(db):
    raw=setting(db,'update_check_hours','24')
    return (setting(db,'update_check_enabled','1')=='1',
            int(raw) if raw in tuple(map(str,INTERVALS)) else 24)


def remember(db,key,value):
    db.execute('INSERT INTO app_settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))


def metadata(db):
    try:
        row=db.execute('SELECT snapshot FROM release_discovery WHERE id=1').fetchone()
        value=json.loads(row[0]) if row else {}
        return value if type(value) is dict else {}
    except ValueError:return {}

def attempted(db):
    row=db.execute('SELECT attempted_at FROM release_discovery WHERE id=1').fetchone()
    return row[0] if row else 0


def read_scope(application, get_database):
    """Bind a delayed read to this installation, without retaining its session or SQLite handle."""
    from runtime_policy import storage_guard, is_test_instance
    from pin_security import credential_path
    path = Path(application.config['DATABASE'])

    def identity():
        db = path.stat()
        pin = credential_path(path, 'admin')
        return (db.st_dev, db.st_ino, application.secret_key, is_test_instance(path),
                pin.stat().st_ino if pin.exists() else None)

    with storage_guard(path):
        original = identity()

    @contextmanager
    def scope():
        with storage_guard(path), application.app_context():
            if original != identity():
                raise Refused('INSTALLATION_CHANGED')
            yield get_database()
    return scope


def discover(db,agent,*,automatic=False,periodic=False,now=None,scope=None):
    """Only wait for the signed, read-only agent response outside the storage guard."""
    now=int(time()) if now is None else now
    scope = scope or (lambda: nullcontext(db))
    with scope() as current:
        enabled,hours=options(current)
        cached=metadata(current)
        if automatic and not enabled:return cached | {'cached': True}
        delay=hours*3600 if periodic and not cached.get('check_problem') else 600 if automatic else 60
        if 0 <= now-attempted(current) < delay:return cached | {'cached': True}
    if not _checking.acquire(blocking=False):return cached | {'cached': True}
    try:
        with scope() as current:
            if 0 <= now-attempted(current) < delay:return metadata(current) | {'cached': True}
            current.execute("""INSERT INTO release_discovery VALUES (1,?,'{}') ON CONFLICT(id)
                              DO UPDATE SET attempted_at=excluded.attempted_at""",(now,))
            current.commit()
        try:
            value=agent('discover',{})|{'last_checked':now}
        except Refused as error:
            value=cached|{'check_problem':error.code}
        with scope() as current:
            current.execute('UPDATE release_discovery SET snapshot=? WHERE id=1 AND attempted_at=?',
                            (json.dumps(value,ensure_ascii=False,separators=(',',':')), now))
            current.commit()
        return value
    finally:
        _checking.release()
