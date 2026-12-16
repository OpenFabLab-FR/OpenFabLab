"""Health screen, read-only OTA latency and authority boundaries, fictional data."""
import os
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from tests import test_v214_core as core
from app import write_setting
from update_wire import Refused


class Health(unittest.TestCase):
    setUp = core.NewVersion.setUp
    login = core.NewVersion.login
    data = '/admin/reglages/donnees'
    updates = '/admin/reglages/systeme/mises-a-jour'

    def test_scoped_observations(self):
        for role in (None, 'moderator'):
            if role:
                self.login(role)
            response = self.client.get(self.data+'/observations')
            self.assertNotEqual(response.status_code, 200)
            self.assertNotIn('installation-health-grid', response.text)
        with self.client.session_transaction() as session:
            session.clear()
        self.login()
        with patch('installation_health.diagnostic', side_effect=AssertionError):
            page = self.client.get(self.data)
            self.assertIn('data-observations-url', page.text)
            self.assertIn('guard;dur=', page.headers['Server-Timing'])
        with self.db:
            write_setting(self.db, 'automatic_backup_last_error', 'private sentinel')
        response = self.client.get(self.data+'/observations')
        self.assertIn('health-error', response.json['html'])
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertNotIn('private sentinel', response.text)
        self.assertIn('health-error', self.client.get(self.data+'?diagnostic=1').text)

    def post_read(self, op, csrf):
        return self.client.post(self.updates, headers={'Accept':'application/json'},
                                data=dict(operation=op, evolution_csrf=csrf), buffered=True)

    @patch.dict(os.environ, OPENFABLAB_UPDATE_SOCKET='fake', OPENFABLAB_UPDATE_TOKEN_FILE='fake')
    def test_read_does_not_block_health(self):
        csrf = self.login()
        copy = self.f.f.app.test_client()
        with self.client.session_transaction() as session:
            with copy.session_transaction() as other:
                other.update(session)
        for op in ('status', 'discover'):
            entered = threading.Event()
            done = threading.Event()
            def slow(operation, args):
                self.assertEqual(operation, op)
                entered.set()
                if not done.wait(4):
                    raise AssertionError('agent blocked navigation')
                return {'phase':'idle'}
            with patch('updater_client.request', side_effect=slow), ThreadPoolExecutor(1) as pool:
                reply = pool.submit(self.post_read, op, csrf)
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(copy.get(self.data).status_code, 200)
                finally:
                    done.set()
                self.assertEqual(reply.result().json['value']['phase'], 'idle')

    @patch.dict(os.environ, OPENFABLAB_UPDATE_SOCKET='fake', OPENFABLAB_UPDATE_TOKEN_FILE='fake')
    def test_read_refuses_stale_authority_and_missing_csrf(self):
        csrf = self.login()
        def changed(*args):
            self.f.f.app.secret_key = 'fictional-replacement'
            return {'phase':'idle'}
        with patch('updater_client.request', side_effect=changed) as transport:
            self.assertEqual(self.post_read('status', '').status_code, 400)
            transport.assert_not_called()
            self.assertEqual(self.post_read('status', csrf).json, {'ok':False,'code':'INSTALLATION_CHANGED'})

    @patch.dict(os.environ, OPENFABLAB_UPDATE_SOCKET='fake', OPENFABLAB_UPDATE_TOKEN_FILE='fake')
    def test_unavailable_not_success(self):
        csrf = self.login()
        with patch('updater_client.request', side_effect=Refused('AGENT_UNAVAILABLE_MANUAL_UPDATE_AVAILABLE')):
            self.assertFalse(self.post_read('status', csrf).json['ok'])
            self.assertIn('check_problem', self.post_read('discover', csrf).json['value'])


class OnlineQR(unittest.TestCase):
    def setUp(self):
        from tests.test_online_accounts import Portal
        self.portal = Portal()
        self.portal.setUp()
        self.addCleanup(self.portal.doCleanups)
        self.portal.bind(self.portal.f.a)
        self.db = self.portal.db
        self.messages = []

    def deliver(self):
        import online_mail
        return online_mail.deliver_one(self.db, 'fictional.db', self.portal.now,
            lambda _, msg: self.messages.append(msg), self.portal.conf)

    def verify_email(self):
        import re
        self.portal.call('recover', email='person0@example.invalid')
        self.assertTrue(self.deliver())
        challenge = self.messages[0]
        self.assertFalse(list(challenge.iter_attachments()))
        body = challenge.get_body(('plain',)).get_content()
        self.assertNotIn('2001', body)
        ticket = re.search(r'#ofl-account=([\w-]+)', body)[1]
        self.assertNotIn('2001', str(self.portal.call('confirm', ticket=ticket)))

    def test_verified_online_matches_tablet_and_custom_template(self):
        import welcome_mail
        from reservation_email_templates import key
        with self.db:
            write_setting(self.db, key('online_identifier','subject'), 'Votre code personnel')
            write_setting(self.db, key('online_identifier','body'), 'Code fictif : {identifiant}')
        self.verify_email()
        self.assertTrue(self.deliver())
        final = self.messages[-1]
        self.assertEqual(final['To'], 'person0@example.invalid')
        self.assertEqual(final['Subject'], 'Votre code personnel')
        self.assertIn('Code fictif : 2001', final.get_body(('plain',)).get_content())
        files = list(final.iter_attachments())
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].get_content_type(), 'image/png')
        self.assertEqual(files[0].get_filename(), 'OpenFabLab-QR.png')
        self.assertEqual(files[0].get_payload(decode=True), welcome_mail.qr_png('2001'))
        self.assertFalse(self.deliver())

    def test_ambiguous_after_confirmation_no_delivery(self):
        self.verify_email()
        with self.db:
            self.db.execute("UPDATE users SET email='person0@example.invalid' WHERE id=?", (self.portal.f.b,))
        self.assertFalse(self.deliver())
        self.assertEqual(len(self.messages), 1)
