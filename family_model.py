"""Private user relationships and age policy; no independent family accounts.

Year-only ages intentionally retain the historical reference-year method.
Exact dates use the local calendar birthday. Neither autonomy nor eligibility
to be responsible is a declaration of legal majority.
"""
from i18n import native as __ui_native__
import json
import re
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

SCHEMA = 36
POLICIES = {'none':__ui_native__('Aucun'), 'email':__ui_native__('E-mail'), 'phone':__ui_native__('Téléphone'),
            'either':__ui_native__('E-mail ou téléphone'), 'both':__ui_native__('E-mail et téléphone')}
DEFAULTS = {'family_autonomy_age':'15', 'family_responsible_age':'18',
            'family_contact_dependent':'none', 'family_contact_autonomous':'none',
            'family_contact_responsible':'both', 'home_title':'Aujourd’hui au FabLab',
            'reservation_account_required':'0'}
LABELS = {'dependent':__ui_native__('Responsable nécessaire'), 'autonomous':__ui_native__('Participant autonome'),
          'responsible':__ui_native__('Peut être responsable'), 'unknown':__ui_native__('Âge à renseigner')}


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def setting(db, key, default=''):
    row = db.execute('SELECT value FROM app_settings WHERE key=?', (key,)).fetchone()
    return row[0] if row else default


def local_day(db):
    return datetime.now(ZoneInfo(setting(db, 'structure_timezone', 'Europe/Paris'))).date()


def _validate_installed(db, version):
    from account_schema import validate
    validate(db)
    from mcp_schema import validate as validate_mcp
    validate_mcp(db)
    from v224_schema import validate as validate_224
    validate_224(db)
    from v228_schema import validate as validate_228
    from v229_schema import validate as validate_229
    validate_228(db)
    validate_229(db)
    from v232_schema import validate as validate_232
    validate_232(db)
    from v236_schema import validate as validate_236
    validate_236(db)
    if version >= 36:
        from animation_lifecycle import validate as validate_occurrences
        validate_occurrences(db)


def backup_before(db, path):
    """Coherent offline PRE before *any* initialization writes, not a DB copy."""
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version==SCHEMA:
        _validate_installed(db, version)
        return
    if version == 35:
        _validate_installed(db, version)
    if version > SCHEMA:
        raise RuntimeError('Base plus récente que ce runtime ; démarrage refusé.')
    extra_needed = (version == 15 and not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='family_booking_groups'").fetchone())
    if version not in range(14, SCHEMA) and not extra_needed:
        return None
    root = Path(path).parent / 'migration-backups'
    root.mkdir(mode=0o700, exist_ok=True)
    destination = {35:'2.40',34:'2.36',33:'2.32',31:'2.28',30:'2.24',29:'2.19',28:'2.17',27:'2.15.4',26:'2.15.3',
                   25:'2.15',24:'2.14.4',23:'2.14.1',22:'2.14',21:'2.11',20:'2.10'}.get(version,'2.8')
    target = root / f'before-{destination}-schema-{version}-{uuid4().hex}.db'
    with sqlite3.connect(target) as copy:
        db.backup(copy)
        if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or copy.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Sauvegarde avant migration invalide ; démarrage refusé.')
    target.chmod(0o600)
    return target


def migrate(db, fail_after=None):
    """Add tables without rewriting business rows on a recent schema."""
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version==SCHEMA:
        _validate_installed(db, version)
        return
    if version not in range(14, SCHEMA):
        # Earlier schemas must first complete the existing evolution migration.
        # In particular, never stamp an incomplete old database as schema 15.
        if version > SCHEMA:
            raise RuntimeError('Schéma plus récent non pris en charge.')
        return
    db.commit()
    try:
        db.execute('BEGIN IMMEDIATE')
        from maintenance_planning import ensure as ensure_2154
        from v2153_schema import ensure as ensure_2153
        from account_schema import ensure as ensure_online
        from mcp_schema import ensure as ensure_mcp
        from resource_profile import ensure as ensure_resource_profiles
        from update_preferences import ensure as ensure_release_discovery
        from v224_schema import ensure as ensure_224
        from v228_schema import ensure as ensure_228
        from v229_schema import ensure as ensure_229
        from v232_schema import ensure as ensure_232
        from v236_schema import ensure as ensure_236
        from animation_lifecycle import ensure as ensure_occurrences
        if version == 35:
            _validate_installed(db, version)
        # Older migrations seed waitlist state through the live booking checks.
        ensure_occurrences(db)
        if version in (34, 35):
            if version == 34:
                from v232_schema import validate as validate_232
                validate_232(db)
                ensure_236(db)
                from v236_schema import validate as validate_236
                validate_236(db)
            if fail_after:fail_after(db)
            if db.execute('PRAGMA foreign_key_check').fetchone() or db.execute('PRAGMA integrity_check').fetchall()[0][0]!='ok':
                raise RuntimeError('Migration des ressources refusée : intégrité invalide.')
            db.execute(f'PRAGMA user_version={SCHEMA}')
            db.commit()
            return
        if version >= 24:
            # A current source needs only this additive migration. Do not replay
            # older historical seeding (ages/attendance/defaults) on new rows.
            if version < 26:
                from v2144_schema import ensure as ensure_2144
                ensure_2144(db)
                from v215_schema import ensure as ensure_215
                ensure_215(db)
            if version<27:ensure_2153(db)
            if version<28:ensure_2154(db)
            if version<29:ensure_online(db)
            if version<30:
                ensure_mcp(db)
                ensure_resource_profiles(db)
                ensure_release_discovery(db)
            ensure_224(db)
            if version<32:ensure_228(db)
            if version<33:ensure_229(db)
            ensure_232(db)
            ensure_236(db)
            if fail_after:fail_after(db)
            if db.execute('PRAGMA foreign_key_check').fetchall() or db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise RuntimeError('Migration des ressources refusée : intégrité invalide.')
            db.execute(f'PRAGMA user_version={SCHEMA}');db.commit();return
        columns={row['name'] for row in db.execute('PRAGMA table_info(users)')}
        if 'birth_date' not in columns:
            db.execute('ALTER TABLE users ADD COLUMN birth_date TEXT')
        if 'birth_precision' not in columns:
            db.execute("ALTER TABLE users ADD COLUMN birth_precision TEXT NOT NULL DEFAULT 'year' CHECK(birth_precision IN('year','exact'))")
        if 'affiliation_client_id' not in columns:
            db.execute('ALTER TABLE users ADD COLUMN affiliation_client_id INTEGER REFERENCES billing_clients(id) ON DELETE SET NULL')
        if 'affiliation_name' not in columns:
            db.execute("ALTER TABLE users ADD COLUMN affiliation_name TEXT NOT NULL DEFAULT ''")
        # Existing installs retain discreet assignment. A genuinely new
        # installation is initialized by app.default_application_settings.
        db.execute("INSERT OR IGNORE INTO app_settings VALUES('public_id_assignment_mode','automatic_discreet')")
        db.execute("INSERT OR IGNORE INTO app_settings VALUES('attendance_reference','10')")
        db.execute('''CREATE TABLE IF NOT EXISTS user_family_links (
            link_uuid TEXT PRIMARY KEY,
            member_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            responsible_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            created_at TEXT NOT NULL, ended_at TEXT,
            CHECK(member_id != responsible_id))''')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS family_active_pair ON user_family_links(member_id,responsible_id) WHERE ended_at IS NULL')
        db.execute('CREATE INDEX IF NOT EXISTS family_responsible_index ON user_family_links(responsible_id,ended_at)')
        db.execute('''CREATE TABLE IF NOT EXISTS family_booking_requests(
            request_key TEXT PRIMARY KEY, request_hash TEXT NOT NULL,
            owner_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            group_uuid TEXT NOT NULL UNIQUE, source TEXT NOT NULL,
            created_at TEXT NOT NULL)''')
        db.execute('''CREATE TABLE IF NOT EXISTS family_booking_grants(
            token_hash TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            service_id INTEGER NOT NULL REFERENCES fablab_services(id) ON DELETE CASCADE,
            environment TEXT NOT NULL, expires_at INTEGER NOT NULL)''')
        db.execute('CREATE TABLE IF NOT EXISTS family_api_nonces(nonce_hash TEXT PRIMARY KEY, expires_at INTEGER NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS family_age_observations(
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            was_responsible INTEGER NOT NULL DEFAULT 0,
            notified_at TEXT, notification_state TEXT)''')
        db.execute('''CREATE TABLE IF NOT EXISTS calendar_visibility(
            event_kind TEXT NOT NULL, event_key TEXT NOT NULL, occurrence_date TEXT NOT NULL,
            hidden INTEGER NOT NULL CHECK(hidden IN(0,1)), updated_at TEXT NOT NULL,
            PRIMARY KEY(event_kind,event_key,occurrence_date))''')
        from family_waitlist import ensure_schema
        ensure_schema(db)
        from reservation_notifications import ensure_schema as ensure_discord_schema
        ensure_discord_schema(db)
        service_columns={row['name'] for row in db.execute('PRAGMA table_info(fablab_services)')}
        if 'information_url' not in service_columns:
            db.execute("ALTER TABLE fablab_services ADD COLUMN information_url TEXT NOT NULL DEFAULT ''")
        from outbound_actions import ensure_schema as ensure_outbound_schema
        ensure_outbound_schema(db)
        booking_columns={row['name'] for row in db.execute('PRAGMA table_info(animation_bookings)')}
        if 'guest_birth_date' not in booking_columns:
            db.execute('ALTER TABLE animation_bookings ADD COLUMN guest_birth_date TEXT')
        for key, value in DEFAULTS.items():
            db.execute('INSERT OR IGNORE INTO app_settings(key,value) VALUES(?,?)', (key,value))
        # Baseline existing adults: a migration is not a birthday notification.
        today = local_day(db)
        for user in db.execute('SELECT * FROM users').fetchall():
            db.execute('INSERT OR IGNORE INTO family_age_observations(user_id,was_responsible) VALUES(?,?)',
                       (user['id'], int(state(db,user,today)=='responsible')))
        from v290_schema import ensure as ensure_290
        ensure_290(db)
        from v210_schema import ensure as ensure_210
        ensure_210(db)
        from animation_attendance import ensure as ensure_211
        ensure_211(db)
        from v214_schema import ensure as ensure_214
        ensure_214(db)
        from v2141_schema import ensure as ensure_2141
        ensure_2141(db)
        from v2144_schema import ensure as ensure_2144
        ensure_2144(db)
        from v215_schema import ensure as ensure_215
        ensure_215(db)
        ensure_2153(db)
        ensure_2154(db)
        ensure_online(db)
        ensure_mcp(db)
        ensure_resource_profiles(db)
        ensure_release_discovery(db)
        ensure_224(db)
        ensure_228(db)
        ensure_229(db)
        ensure_232(db)
        ensure_236(db)
        if fail_after:
            fail_after(db)
        if db.execute('PRAGMA foreign_key_check').fetchall() or db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise RuntimeError('Migration famille refusée : intégrité invalide.')
        db.execute(f'PRAGMA user_version={SCHEMA}')
        db.commit()
    except Exception:
        db.rollback()
        raise


def age(user, today):
    user = dict(user)
    if user.get('birth_date'):
        born = date.fromisoformat(user['birth_date'])
        return today.year-born.year-((today.month,today.day)<(born.month,born.day))
    return today.year-int(user['birth_year']) if user.get('birth_year') else None


def state(db, user, today=None):
    years = age(user, today or local_day(db))
    if years is None:
        return 'unknown'
    if years < int(setting(db,'family_autonomy_age','15')):
        return 'dependent'
    if years < int(setting(db,'family_responsible_age','18')):
        return 'autonomous'
    return 'responsible'


def missing_contacts(policy, user):
    user = dict(user)
    email = bool(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', user.get('email') or ''))
    phone = len(re.sub(r'\D','',user.get('phone') or '')) >= 8
    if policy == 'either':
        return [] if email or phone else ['e-mail ou téléphone']
    return ([label for label, present in [('e-mail',email),('téléphone',phone)] if not present]
            if policy=='both' else ([] if policy=='none' or (email if policy=='email' else phone)
                                   else ['e-mail' if policy=='email' else 'téléphone']))


def contact_policy(db, user, today=None):
    status = state(db,user,today)
    return setting(db,'family_contact_'+status,'both' if status in ('responsible','unknown') else 'none')


def eligible(db, user, today=None):
    return bool(user['active'] and state(db,user,today)=='responsible'
                and not missing_contacts(setting(db,'family_contact_responsible','both'),user))


def validate_settings(values):
    result = {k:str(values.get(k,v)).strip() for k,v in DEFAULTS.items() if k.startswith('family_')}
    try:
        autonomy, responsible = int(result['family_autonomy_age']), int(result['family_responsible_age'])
        if not 0 <= autonomy <= responsible <= 120:
            raise ValueError
    except ValueError:
        raise ValueError('Âges requis de 0 à 120 ans, avec autonomie ≤ responsable. Ces seuils ne définissent pas la majorité juridique.')
    for key in ('family_contact_dependent','family_contact_autonomous','family_contact_responsible'):
        if result[key] not in POLICIES:
            raise ValueError('Règle de coordonnées inconnue.')
    return result


def responsibles(db, member_id):
    return db.execute('SELECT u.*,l.link_uuid FROM user_family_links l JOIN users u ON u.id=l.responsible_id WHERE l.member_id=? AND l.ended_at IS NULL ORDER BY u.last_name,u.first_name', (member_id,)).fetchall()


def members(db, responsible_id):
    return db.execute('SELECT u.*,l.link_uuid FROM user_family_links l JOIN users u ON u.id=l.member_id WHERE l.responsible_id=? AND l.ended_at IS NULL ORDER BY u.last_name,u.first_name', (responsible_id,)).fetchall()


def link(db, member_id, responsible_id, *, notify=True):
    person = db.execute('SELECT * FROM users WHERE id=?', (responsible_id,)).fetchone()
    if member_id == responsible_id or not person or not eligible(db,person):
        raise ValueError('Responsable non éligible : vérifiez son âge, son activité et ses coordonnées.')
    if not db.execute('SELECT 1 FROM users WHERE id=?', (member_id,)).fetchone():
        raise ValueError('Usager inconnu.')
    existing = db.execute('SELECT link_uuid FROM user_family_links WHERE member_id=? AND responsible_id=? AND ended_at IS NULL', (member_id,responsible_id)).fetchone()
    if existing:
        return existing[0]
    key = str(uuid4())
    db.execute('INSERT INTO user_family_links VALUES(?,?,?,?,NULL)', (key,member_id,responsible_id,timestamp()))
    if notify and db.execute("SELECT 1 FROM sqlite_schema WHERE name='online_events'").fetchone():
        from online_accounts import event
        import time
        event(db,'family_done',key,'admin',int(time.time()))
    return key


def reciprocal(db, user_id, key):
    """Add the reverse direction only for a current link between eligible adults."""
    relation=db.execute("""SELECT member_id,responsible_id FROM user_family_links
        WHERE link_uuid=? AND ended_at IS NULL AND (member_id=? OR responsible_id=?)""",
        (key,user_id,user_id)).fetchone()
    if not relation:
        raise ValueError('Rattachement déjà terminé ou inconnu.')
    today=local_day(db)
    for uid in relation:
        person=db.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
        if not person or (age(person,today) or 0)<18 or not eligible(db,person,today):
            raise ValueError('Deux adultes actifs et admissibles sont nécessaires.')
    return link(db,relation[1],relation[0])


def end_link(db, key, user_id):
    changed = db.execute('UPDATE user_family_links SET ended_at=? WHERE link_uuid=? AND (member_id=? OR responsible_id=?) AND ended_at IS NULL', (timestamp(),key,user_id,user_id))
    if changed.rowcount != 1:
        raise ValueError('Rattachement déjà terminé ou inconnu.')


def apply_details(db, user_id, values, *, notify_links=True):
    db.execute('UPDATE users SET birth_date=?,birth_precision=? WHERE id=?',
               (values.get('birth_date'), 'exact' if values.get('birth_date') else 'year', user_id))
    for responsible_id in values.get('responsible_ids',[]):
        link(db,user_id,responsible_id,notify=notify_links)
    user=db.execute('SELECT * FROM users WHERE id=?',(user_id,)).fetchone()
    db.execute('INSERT OR IGNORE INTO family_age_observations(user_id,was_responsible) VALUES(?,?)',
               (user_id,int(state(db,user)=='responsible')))


def validate_form(db, form, data, errors, current_id=None, public=False, *, online_guardian=None, role=None):
    """Only new records are required to comply; historical accounts remain usable."""
    current = db.execute('SELECT * FROM users WHERE id=?',(current_id,)).fetchone() if current_id else None
    exact = str(form.get('birth_date','')).strip()
    if current and 'birth_date' not in form:
        exact = current['birth_date'] or ''
    if form.get('is_minor')=='1' and not exact:
        errors.append('La date de naissance complète est obligatoire pour un mineur.')
    if exact:
        try:
            born = date.fromisoformat(exact)
            if born > local_day(db) or born.year < 1900:
                raise ValueError
            data['birth_year'] = born.year
        except ValueError:
            errors.append('Date de naissance invalide.')
            exact = ''
    data['birth_date'] = exact or None
    data['birth_precision'] = 'exact' if exact else 'year'
    data['responsible_ids'] = []
    raw_ids = form.getlist('responsible_ids') if hasattr(form,'getlist') else form.get('responsible_ids',[])
    if isinstance(raw_ids,str):
        raw_ids = [raw_ids]
    for value in raw_ids:
        try:
            key = int(value)
            responsible = db.execute('SELECT * FROM users WHERE id=?',(key,)).fetchone()
            if not responsible or not eligible(db,responsible) or key==current_id:
                raise ValueError
            if public:
                from enrollment_privacy import guardian_id
                if key != (online_guardian if online_guardian is not None else guardian_id(db)):
                    raise ValueError
            data['responsible_ids'].append(key)
        except (ValueError,TypeError):
            errors.append('Rattachement non autorisé ou responsable non éligible.')
    if not current_id:
        if data.get('birth_year') and local_day(db).year-int(data['birth_year'])<18 and not exact:
            errors.append('Pour un nouvel usager mineur, cochez « Je suis mineur » et indiquez sa date de naissance.')
        if state(db,data)=='dependent' and not data['responsible_ids']:
            errors.append('Choisissez au moins un responsable rattaché avant de créer cette fiche.')
        from data_collection import may_override, missing_contact
        missing = missing_contact(db,data,data['responsible_ids'])
        if missing:
            if not public and may_override(db,role) and form.get('collection_contact_override')=='1':
                data['collection_contact_exception']=True
            else:
                errors.append('Coordonnées obligatoires : '+', '.join(missing)+'.')


def observe_ages(db, today=None, notify=None):
    """At-most-once durable claim before delivery; never replay uncertain sends.

Inactive integration leaves a pending transition for a later enabled check.
No birthdays are sent for already-eligible migration baselines. One local-day
scan marker, plus per-user claims, protects concurrent workers/restarts.
"""
    today = today or local_day(db)
    if setting(db,'family_age_checked_on') == today.isoformat():
        return
    db.commit()
    db.execute('BEGIN IMMEDIATE')
    if setting(db,'family_age_checked_on') == today.isoformat():
        db.rollback(); return
    notifications = []
    for user in db.execute('SELECT * FROM users WHERE active=1').fetchall():
        row = db.execute('SELECT * FROM family_age_observations WHERE user_id=?',(user['id'],)).fetchone()
        reached = state(db,user,today)=='responsible'
        if row is None:
            # New adult accounts are not age transitions.
            db.execute('INSERT INTO family_age_observations(user_id,was_responsible) VALUES(?,?)',(user['id'],int(reached)))
            continue
        if reached and not row['was_responsible']:
            missing = missing_contacts(setting(db,'family_contact_responsible','both'),user)
            if missing and notify and not row['notified_at']:
                message = ('🎂 Usager devenu responsable possible\n'+user['first_name']+' '+user['last_name']
                           +' a atteint le seuil permettant d’être responsable.\nCoordonnées à compléter : '
                           +', '.join(missing)+'.\nLes rattachements sont conservés à titre informatif.')
                db.execute("UPDATE family_age_observations SET notified_at=?,notification_state='claimed',was_responsible=1 WHERE user_id=? AND notified_at IS NULL",(timestamp(),user['id']))
                notifications.append((user['id'],message))
            elif not missing:
                db.execute('UPDATE family_age_observations SET was_responsible=1 WHERE user_id=?',(user['id'],))
    db.execute("INSERT INTO app_settings(key,value) VALUES('family_age_checked_on',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(today.isoformat(),))
    db.commit()
    for user_id,message in notifications:
        try:
            notify(message)
            result='sent'
        except (OSError,ValueError):
            result='uncertain'
        db.execute('UPDATE family_age_observations SET notification_state=? WHERE user_id=?',(result,user_id))
        db.commit()
