"""Offline tests of the legacy and independently provisioned MCP issuance policies."""

import hashlib
import re
import secrets
import unittest
from unittest.mock import patch

from family_model import SCHEMA
from mcp_routes import CONNECTION_ERRORS, MANAGEMENT_ERRORS, MANAGEMENT_PROOF
from tests import test_openfablab_mcp as fixtures


class ManagementMCP233(unittest.TestCase):
    settings_path = '/admin/reglages/mcp'
    mcp_authority = 'atelier.example.invalid:9444'
    separate_authority = 'atelier.example.invalid:9443'
    proxy_peer = '172.18.11.9'
    lan_peer = '172.20.13.24'

    def setUp(self):
        self.lab = fixtures.ConnectorTests()
        self.lab.setUp()
        self.addCleanup(self.lab.doCleanups)
        self.client = self.lab.client
        self.old = self.lab.configure(('animations.read',), approval=False)
        self.old_id = self.old.split('_', 2)[1]
        self.proxy_proof = secrets.token_hex(32)
        target = 'https://' + self.mcp_authority + '/mcp'
        record = dict(format=1, endpoint=target, peer=self.proxy_peer, lan='172.20.13.0/24',
                      key_sha256=hashlib.sha256(self.proxy_proof.encode('ascii')).hexdigest())
        env = patch.dict('os.environ', {
            'OPENFABLAB_MCP_TRUSTED_PROXY': '',
            'OPENFABLAB_MCP_PROXY_KEY': '',
            'OPENFABLAB_MCP_ALLOWED_LAN': '',
        })
        env.start()
        self.addCleanup(env.stop)
        # Model only the record returned by the existing verified-file reader.
        # No proxy operator, host file or real network is used by this test.
        trust = patch('mcp_routes.proxy_file', return_value=record)
        trust.start()
        self.addCleanup(trust.stop)
        with self.lab.app.app_context(), self.lab.db() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], SCHEMA)
            db.execute("UPDATE app_settings SET value=? WHERE key='mcp_url'", (target,))

    def forwarding(self, authority, **extra):
        return {
            'X-OpenFabLab-Proxy-Key': self.proxy_proof,
            'X-Forwarded-Proto': 'https',
            'X-Forwarded-Host': authority,
            'X-Forwarded-Port': authority.rsplit(':', 1)[1],
            'X-Forwarded-For': self.lan_peer,
            'Origin': 'https://' + authority,
        } | extra

    def credentials_state(self):
        with self.lab.app.app_context(), self.lab.db() as db:
            return tuple(tuple(row) for row in db.execute(
                'SELECT id, token_digest, permissions, require_approval, revoked_at FROM mcp_clients ORDER BY id'))

    def login_admin(self):
        self.lab.fixture.login_admin()
        page = self.client.get(self.settings_path)
        self.assertEqual(page.status_code, 200)
        with self.client.session_transaction() as session:
            self.csrf = session['evolution_csrf']

    def submit(self, action, authority=None, *, extra=None, peer=None, **data):
        payload = {'action': action, 'evolution_csrf': getattr(self, 'csrf', ''),
                   'label': 'Client de qualification fictif'} | data
        return self.client.post(self.settings_path, data=payload,
                                headers=self.forwarding(authority or self.mcp_authority, **(extra or {})),
                                environ_overrides={'REMOTE_ADDR': peer or self.proxy_peer})

    def rpc(self, token, method='ping', authority=None):
        return self.lab.request(token, method, headers=self.forwarding(authority or self.mcp_authority),
                                environ_overrides={'REMOTE_ADDR': self.proxy_peer})

    def issued(self, response):
        self.assertEqual(response.status_code, 200)
        match = re.search(r'id="mcp-new-token"[^>]*value="([^"]+)"', response.text)
        self.assertIsNotNone(match, 'Le formulaire ne contient pas de nouveau jeton fictif.')
        return match[1]

    def test_baseline_separate_https_authority_refuses_add_and_renew_without_mutation(self):
        self.login_admin()
        before = self.credentials_state()
        for action in ('add', 'renew'):
            with self.subTest(action=action):
                reply = self.submit(action, self.separate_authority,
                                    client_id=self.old_id, renew_confirm='1')
                self.assertEqual(reply.status_code, 200)
                self.assertIn(CONNECTION_ERRORS['HOST'], reply.text)
                self.assertNotIn('id="mcp-new-token"', reply.text)
        self.assertTrue(self.credentials_state() == before)
        self.assertEqual(self.rpc(self.old).status_code, 200)
        self.assertEqual(self.rpc(self.old, authority=self.separate_authority).status_code, 403)

    def test_current_path_creates_client_and_renews_existing_permissions_and_approvals(self):
        self.login_admin()
        created = self.issued(self.submit('add'))
        self.assertEqual(self.rpc(created, 'tools/list').json['result']['tools'], [])
        denied = self.submit('renew', client_id=self.old_id)
        self.assertNotIn('id="mcp-new-token"', denied.text)
        expected = self.rpc(self.old, 'tools/list').json
        self.assertTrue(expected['result']['tools'])
        row_before = next(row for row in self.credentials_state() if row[0] == self.old_id)
        renewed = self.issued(self.submit('renew', client_id=self.old_id, renew_confirm='1'))
        row_after = next(row for row in self.credentials_state() if row[0] == self.old_id)
        self.assertTrue(row_before[1] != row_after[1])
        self.assertTrue(row_before[2:] == row_after[2:])
        self.assertEqual(self.rpc(self.old).status_code, 401)
        self.assertEqual(self.rpc(renewed, 'tools/list').json, expected)
        self.assertFalse(renewed in self.client.get(self.settings_path).text)

    def test_sessions_csrf_and_proxy_checks_remain_required(self):
        before = self.credentials_state()
        anonymous = self.submit('add')
        self.assertEqual(anonymous.status_code, 302)
        self.assertTrue(anonymous.headers['Location'].endswith('/admin/connexion'))
        self.lab.fixture.login_admin(pin='8642')
        with self.client.session_transaction() as session:
            self.assertEqual(session['access_role'], 'moderator')
        moderated = self.submit('add')
        self.assertEqual(moderated.status_code, 302)
        self.assertTrue(moderated.headers['Location'].endswith('/admin'))
        self.client.post('/admin/deconnexion')
        self.login_admin()
        for action in ('add', 'renew'):
            with self.subTest(action=action):
                data = dict(client_id=self.old_id, renew_confirm='1')
                self.assertEqual(self.submit(action, **data, evolution_csrf='').status_code, 400)
                for extra, peer, refusal in (
                    ({}, '172.18.11.10', 'PROXY_UNVERIFIED'),
                    ({'X-OpenFabLab-Proxy-Key': ''}, None, 'PROXY_UNVERIFIED'),
                    ({'X-Forwarded-Proto': 'http'}, None, 'PROXY_HEADERS'),
                    ({'X-Forwarded-Port': '443'}, None, 'PROXY_HEADERS'),
                ):
                    reply = self.submit(action, extra=extra, peer=peer, **data)
                    self.assertEqual(reply.status_code, 200)
                    self.assertIn(CONNECTION_ERRORS[refusal], reply.text)
                    self.assertNotIn('id="mcp-new-token"', reply.text)
        self.assertTrue(self.credentials_state() == before)

    def management_env(self, proof):
        return {'OPENFABLAB_MANAGEMENT_ORIGIN':'https://'+self.separate_authority,
                'OPENFABLAB_MANAGEMENT_PROXY':self.proxy_peer,
                'OPENFABLAB_MANAGEMENT_PROOF_SHA256':hashlib.sha256(proof.encode('ascii')).hexdigest(),
                'OPENFABLAB_MANAGEMENT_ALLOWED_LAN':'172.20.13.0/24'}

    def test_distinct_issuance_with_no_permission_leak_and_intact_transport_pin(self):
        self.login_admin()
        proof=secrets.token_hex(32)
        with patch.dict('os.environ',self.management_env(proof)):
            form=self.submit('add',self.separate_authority,extra={MANAGEMENT_PROOF:proof})
            created=self.issued(form)
            self.assertIn('no-store',form.headers['Cache-Control'])
            self.assertEqual(self.rpc(created,'tools/list').json['result']['tools'],[])
            self.assertEqual(self.rpc(created,authority=self.separate_authority).status_code,403)
            expected=self.rpc(self.old,'tools/list').json
            row_before=next(row for row in self.credentials_state() if row[0]==self.old_id)
            renewed=self.issued(self.submit('renew',self.separate_authority,client_id=self.old_id,
                renew_confirm='1',extra={MANAGEMENT_PROOF:proof}))
            self.assertEqual(self.rpc(self.old).status_code,401)
            self.assertEqual(self.rpc(renewed,'tools/list').json,expected)
            row_after=next(row for row in self.credentials_state() if row[0]==self.old_id)
            self.assertTrue(row_before[1]!=row_after[1] and row_before[2:]==row_after[2:])
            with self.lab.app.app_context(), self.lab.db() as db:
                db.execute("UPDATE app_settings SET value='https://atelier.example.invalid:9999/mcp' WHERE key='mcp_url'")
            refused=self.submit('add',self.separate_authority,extra={MANAGEMENT_PROOF:proof})
            self.assertIn(MANAGEMENT_ERRORS['MCP_PIN'],refused.text)
            self.assertNotIn('id="mcp-new-token"',refused.text)
            self.assertEqual(self.rpc(renewed).status_code,403)

    def test_missing_incorrect_duplicate_and_untrusted_proofs_fail_closed(self):
        self.login_admin()
        before=self.credentials_state()
        proof=secrets.token_hex(32)
        denied=CONNECTION_ERRORS|MANAGEMENT_ERRORS
        valid={MANAGEMENT_PROOF:proof}
        with patch.dict('os.environ',self.management_env(proof)):
            for action in ('add','renew'):
                data={'client_id':self.old_id,'renew_confirm':'1'}
                for extra, peer, code in (
                    ({},None,'MANAGEMENT_PROOF'),
                    ({MANAGEMENT_PROOF:self.proxy_proof},None,'MANAGEMENT_PROOF'),
                    ({MANAGEMENT_PROOF:proof+','+proof},None,'MANAGEMENT_PROOF'),
                    (valid,'172.18.11.10','MANAGEMENT_PROOF'),
                    (valid|{'Origin':'https://'+self.mcp_authority},None,'MANAGEMENT_ORIGIN'),
                    (valid|{'X-Forwarded-Host':self.mcp_authority,'X-Forwarded-Port':'9444'},None,'MANAGEMENT_ORIGIN'),
                    (valid|{'X-Forwarded-Port':'443'},None,'PROXY_HEADERS'),
                    (valid|{'X-Forwarded-For':'172.18.11.10'},None,'OUTSIDE_LAN'),
                ):
                    with self.subTest(action=action,code=code):
                        reply=self.submit(action,self.separate_authority,extra=extra,peer=peer,**data)
                        self.assertIn(denied[code],reply.text)
                        self.assertNotIn('id="mcp-new-token"',reply.text)
                self.assertEqual(self.submit(action,self.separate_authority,extra=valid,
                    evolution_csrf='',**data).status_code,400)
        with patch.dict('os.environ',{'OPENFABLAB_MANAGEMENT_ORIGIN':''}):
            reply=self.submit('add',self.mcp_authority)
            self.assertIn(denied['MANAGEMENT_SETTINGS'],reply.text)
        with patch.dict('os.environ',self.management_env(self.proxy_proof)):
            reply=self.submit('add',self.separate_authority,extra={MANAGEMENT_PROOF:self.proxy_proof})
            self.assertIn(denied['MANAGEMENT_SETTINGS'],reply.text)
        self.assertTrue(self.credentials_state()==before)

    def test_environment_proxy_cannot_replace_gestion_session_or_enable_a_disabled_connector(self):
        proof=secrets.token_hex(32)
        edge=self.management_env(proof)|{'OPENFABLAB_MCP_TRUSTED_PROXY':self.proxy_peer,
            'OPENFABLAB_MCP_PROXY_KEY':self.proxy_proof,'OPENFABLAB_MCP_ALLOWED_LAN':'172.20.13.0/24'}
        with patch.dict('os.environ',edge):
            headers={MANAGEMENT_PROOF:proof}
            before=self.credentials_state()
            self.assertTrue(self.submit('add',self.separate_authority,extra=headers)
                            .headers['Location'].endswith('/admin/connexion'))
            self.lab.fixture.login_admin(pin='8642')
            self.assertTrue(self.submit('add',self.separate_authority,extra=headers)
                            .headers['Location'].endswith('/admin'))
            self.client.post('/admin/deconnexion')
            self.login_admin()
            with self.lab.app.app_context(), self.lab.db() as db:
                db.execute("UPDATE app_settings SET value='0' WHERE key='mcp_enabled'")
            self.assertIn(CONNECTION_ERRORS['DISABLED'],
                          self.submit('add',self.separate_authority,extra=headers).text)
            self.assertTrue(self.credentials_state()==before)
            with self.lab.app.app_context(), self.lab.db() as db:
                db.execute("UPDATE app_settings SET value='1' WHERE key='mcp_enabled'")
            self.assertEqual(self.rpc(self.issued(self.submit('add',self.separate_authority,extra=headers))).status_code,200)
