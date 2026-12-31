"""Optional, offline check on an extracted trusted server and a disposable SQLite copy.

The version string is not an authorization. The station still enforces the signed
host contract and maintenance lock before any operation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing

SCHEMA = 36
ENGINE = '80b34f321fee780eb536cad1f12b3ddd1b0fe098eb6bac7be281c11b4c041d08'
FILES = (
    'admin_search.py',
    'animation_attendance.py',
    'animation_lifecycle.py',
    'animation_program.py',
    'animation_slots.py',
    'app.py',
    'billing.py',
    'booking_account_links.py',
    'booking_presentation.py',
    'booking_quota.py',
    'enrollment_feedback.py',
    'enrollment_privacy.py',
    'evolution_routes.py',
    'evolution_schema.py',
    'family_model.py',
    'family_reservation_routes.py',
    'family_reservations.py',
    'family_waitlist.py',
    'i18n.py',
    'kiosk_feedback.py',
    'memberships.py',
    'online_accounts.py',
    'online_admin.py',
    'outbound_actions.py',
    'pin_security.py',
    'reservation_email_templates.py',
    'reservation_notifications.py',
    'reservations_sync.py',
    'resource_booking.py',
    'resource_lifecycle.py',
    'resource_loans.py',
    'retention_notices.py',
    'runtime_policy.py',
    'statistics_quality.py',
    'waitlist_limits.py',
)
CAPABILITIES = {
    'access': {'app_settings': 'key value', 'users': 'id public_id active first_name last_name'},
    'attendance': {'sessions': 'id user_id check_in check_out entry_method exit_method',
                   'visitors': 'id created_at', 'attendance_corrections': 'id',
                   'membership_session_links': 'session_id review_required',
                   'animation_attendance_origin': 'session_id'},
    'activities': {'fablab_services': 'id service_type title description service_date',
                   'animation_bookings': 'external_uuid status service_id user_id',
                   'animation_cancellations': 'service_id was_public'},
    'management': {'resource_bookings': 'booking_uuid resource_uuid status',
                   'resources': 'resource_uuid type_key name description',
                   'billing_records': 'id quote_number invoice_number paid_at'},
}


def verify(root, database):
    files = {}
    for name in FILES:
        path = root / name
        if not path.is_file() or path.is_symlink():
            raise ValueError('Module manquant ou indirect : ' + name)
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    digest = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    if digest != ENGINE:
        raise ValueError('Empreintes du moteur différentes : vérifier le contrat signé avant déploiement.')
    if database.is_symlink() or not database.is_file():
        raise ValueError('Copie SQLite introuvable ou indirecte.')
    with closing(sqlite3.connect(database.absolute().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        if db.execute('PRAGMA user_version').fetchone()[0] != SCHEMA:
            raise ValueError('Schéma SQLite incompatible.')
        for capability, tables in CAPABILITIES.items():
            for table, fields in tables.items():
                cols = {row[1] for row in db.execute('PRAGMA table_info('+table+')')}
                if not set(fields.split()) <= cols:
                    raise ValueError('Contrat incomplet : '+capability+' / '+table)
    return dict(schema=SCHEMA, contract=digest, capabilities=sorted(CAPABILITIES))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime', type=Path)
    parser.add_argument('copy', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.runtime, args.copy)))
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise SystemExit(str(exc) if isinstance(exc, ValueError) else 'Contrôle local impossible.')
