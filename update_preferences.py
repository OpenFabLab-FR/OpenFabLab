"""Read-only release discovery cache owned by the web app, not the OTA agent."""
import json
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


def discover(db,agent,*,automatic=False,periodic=False,now=None):
    now=int(time()) if now is None else now
    enabled,hours=options(db)
    cached=metadata(db)
    if automatic and not enabled:return cached
    last=attempted(db)
    delay=hours*3600 if periodic and not cached.get('check_problem') else 600 if automatic else 60
    if 0 <= now-last < delay:return cached
    if not _checking.acquire(blocking=False):return cached
    try:
        last=attempted(db)
        if 0 <= now-last < delay:return metadata(db)
        db.execute("""INSERT INTO release_discovery VALUES (1,?,'{}') ON CONFLICT(id)
                      DO UPDATE SET attempted_at=excluded.attempted_at""",(now,))
        db.commit()
        try:
            value=agent('discover',{})|{'last_checked':now}
        except Refused as error:
            value=cached|{'check_problem':error.code}
        db.execute('UPDATE release_discovery SET snapshot=? WHERE id=1',
                   (json.dumps(value,ensure_ascii=False,separators=(',',':')),))
        db.commit()
        return value
    finally:
        _checking.release()
