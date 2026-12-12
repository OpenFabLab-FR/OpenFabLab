import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import sqlite3

from app import run_automatic_backup, load_automatic_backup_settings, write_setting
from family_model import setting
from tests import test_kiosk_themes_231 as fixture


class AppearanceAndStorageTests(unittest.TestCase):
    def setUp(self):
        self.f = fixture.KioskThemes()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def test_motion_setting_only_changes_for_an_editable_active_variant(self):
        f = self.f
        route = '/admin/reglages/affichage/enregistrer'
        inputs = {'evolution_csrf': f.csrf(), 'display_card': 'theme', 'home_theme': 'autumn'}
        motion = 'kiosk_theme_motion'
        with f.db:
            write_setting(f.db, motion, '1')
        # A non-scripted theme change does not submit the motion widget.
        self.assertEqual(f.client.post(route, data=inputs).status_code, 302)
        self.assertEqual(setting(f.db, motion), '1')
        # Explicitly unchecking the widget still works.
        active = inputs | {'theme_ambiance_autumn': 'foret-animee', 'theme_motion_present_autumn': '1'}
        self.assertEqual(f.client.post(route, data=active).status_code, 302)
        self.assertEqual(setting(f.db, motion), '0')
        # Fixed path never changes the preference for animated variants.
        fixed = active | {'theme_ambiance_autumn': 'chemin-fixe', 'theme_motion_autumn': '1'}
        self.assertEqual(f.client.post(route, data=fixed).status_code, 302)
        self.assertEqual(setting(f.db, motion), '0')

    def test_location_probe_only_for_admin_and_does_not_change_archive_or_state(self):
        f = self.f
        probe = '/admin/reglages/donnees/test-sauvegarde'
        app = f.f.app
        root = Path(app.config['BACKUP_ROOT']).resolve()
        destination = root / 'Projet' / 'SQLite'
        with f.db:
            write_setting(f.db, 'automatic_backup_subdirectory', 'Projet/SQLite')
            write_setting(f.db, 'automatic_backup_enabled', '1')
        archive = run_automatic_backup(f.db, app, force=True)
        self.assertEqual(Path(archive).parent, destination)
        original = Path(archive).read_bytes()
        with sqlite3.connect(archive) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        before = load_automatic_backup_settings(f.db, app)
        self.assertEqual(f.client.post(probe, data={}).status_code, 400)
        secret = {'evolution_csrf': f.csrf()}
        html = f.client.post(probe, data=secret | {'automatic_backup_subdirectory': 'ailleurs'},
                             follow_redirects=True).text
        self.assertIn('Écriture vérifiée', html)
        self.assertIn('/server/backups/Projet/SQLite', html)
        self.assertEqual(list(destination.iterdir()), [Path(archive)])
        self.assertEqual(Path(archive).read_bytes(), original)
        self.assertEqual(load_automatic_backup_settings(f.db, app), before)
        app.config['BACKUP_DISPLAY_ROOT'] = ''
        self.assertNotIn('/server/backups', f.client.get('/admin/reglages/donnees').text)
        with f.client.session_transaction() as state:
            state['access_role'] = 'moderator'
        with mock.patch('app.probe_automatic_backup_directory') as forbidden:
            response = f.client.post(probe, data=secret)
        self.assertIn(response.status_code, (302, 403))
        forbidden.assert_not_called()

    def test_missing_unsafe_and_unwritable_destinations_are_refused(self):
        f = self.f
        root = Path(f.f.app.config['BACKUP_ROOT'])
        root.mkdir(exist_ok=True)
        probe = '/admin/reglages/donnees/test-sauvegarde'
        data = {'evolution_csrf': f.csrf()}
        with tempfile.TemporaryDirectory() as external:
            (root / 'Lien').symlink_to(external, target_is_directory=True)
            for name, message in (('Absent', 'n’existe pas'), ('Lien', 'n’est pas accessible en écriture')):
                with f.db:
                    write_setting(f.db, 'automatic_backup_subdirectory', name)
                self.assertIn(message, f.client.post(probe, data=data, follow_redirects=True).text)
            self.assertEqual(list(Path(external).iterdir()), [])
        self.assertFalse((root / 'Absent').exists())
        (root / 'Interdit').mkdir()
        with f.db:
            write_setting(f.db, 'automatic_backup_subdirectory', 'Interdit')
        original = os.open
        def refuse(path, flags, *args, **kwargs):
            if flags & os.O_CREAT:
                raise PermissionError('test')
            return original(path, flags, *args, **kwargs)
        with mock.patch('app.os.open', side_effect=refuse):
            html = f.client.post(probe, data=data, follow_redirects=True).text
            self.assertIn('n’est pas accessible en écriture', html)
        self.assertEqual(list((root / 'Interdit').iterdir()), [])
