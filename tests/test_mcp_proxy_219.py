"""Defensive checks on a fictional deployment, including a shared TCP peer."""
from unittest import TestCase,mock
import re
from tests import test_openfablab_mcp as fixture


class ProxyTests(TestCase):
    def setUp(self):
        self.f=fixture.ConnectorTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.client=self.f.client
        self.token=self.f.configure(('animations.read',),False)
        self.target='https://fablab.example.invalid/mcp'
        self.proxy='172.18.0.1'
        self.key='f'*64
        patch=mock.patch.dict('os.environ',{'OPENFABLAB_MCP_TRUSTED_PROXY':self.proxy,
            'OPENFABLAB_MCP_PROXY_KEY':self.key,'OPENFABLAB_MCP_ALLOWED_LAN':'172.20.13.0/24'})
        patch.start()
        self.addCleanup(patch.stop)
        with self.f.app.app_context():
            db=self.f.db()
            db.execute("UPDATE app_settings SET value=? WHERE key='mcp_url'",(self.target,))
            db.commit()
        self.forward={'X-OpenFabLab-Proxy-Key':self.key,'X-Forwarded-Proto':'https',
                      'X-Forwarded-Host':'fablab.example.invalid:443','X-Forwarded-For':'172.20.13.20'}

    def ping(self,peer,headers=None,base='http://upstream.example.invalid:5080'):
        return self.f.request(self.token,'ping',headers=headers or {},
                              base_url=base,environ_overrides={'REMOTE_ADDR':peer})

    def test_authenticates_exact_proxy_and_last_verified_forwarder(self):
        self.assertEqual(self.ping(self.proxy,self.forward).status_code,200)
        self.assertEqual(self.ping(self.proxy,self.forward|{'X-Forwarded-For':'203.0.113.8, 172.20.13.20'}).status_code,200)
        for headers in (self.forward|{'X-Forwarded-For':'172.20.13.20, 172.20.14.20'},
                        self.forward|{'X-Forwarded-For':'203.0.113.8'},
                        self.forward|{'X-Forwarded-Host':'invalid.example.invalid'},
                        self.forward|{'X-Forwarded-Host':'fablab.example.invalid,fablab.example.invalid'},
                        self.forward|{'X-Forwarded-Proto':'http, https'},
                        self.forward|{'X-Forwarded-For':'172.20.13.20,'}):
            self.assertEqual(self.ping(self.proxy,headers).status_code,403)

    def test_direct_http_shared_peer_and_forged_headers_are_refused(self):
        self.assertEqual(self.ping(self.proxy).status_code,403)
        for headers in ({k:v for k,v in self.forward.items() if k!='X-OpenFabLab-Proxy-Key'},
                        self.forward|{'X-OpenFabLab-Proxy-Key':'a'*64}):
            self.assertEqual(self.ping(self.proxy,headers).status_code,403)
            self.assertEqual(self.ping(self.proxy,headers,base='https://fablab.example.invalid').status_code,403)
        self.assertEqual(self.ping('172.18.0.2',self.forward).status_code,403)
        self.assertEqual(self.ping('172.20.13.21',base='https://fablab.example.invalid').status_code,200)
        self.assertEqual(self.ping('172.20.13.21').status_code,403)
        self.assertEqual(self.ping('172.20.14.21',base='https://fablab.example.invalid').status_code,403)

    def test_token_creation_uses_same_proxy_policy_and_ui_does_not_show_key(self):
        self.f.fixture.login_admin()
        path='/admin/reglages/mcp'
        self.client.get(path)
        with self.client.session_transaction() as session:csrf=session['evolution_csrf']
        def post(headers,peer):
            return self.client.post(path,headers=headers,environ_overrides={'REMOTE_ADDR':peer},
                data=dict(action='add',label='Client fictif DSM',evolution_csrf=csrf)).text
        refused=post({'X-Forwarded-Proto':'https'},self.proxy)
        self.assertIn('Le proxy inversé n’est pas reconnu',refused)
        self.assertNotIn('id="mcp-new-token"',refused)
        refused=post(self.forward|{'X-Forwarded-For':'172.20.14.5'},self.proxy)
        self.assertIn('ne vient pas d’un réseau autorisé',refused)
        granted=post(self.forward,self.proxy)
        token=re.search(r'id="mcp-new-token"[^>]*value="([^"]+)"',granted)[1]
        self.assertNotIn(self.key,granted)
        self.assertNotIn(token,self.client.get(path).text)
        with self.f.app.app_context():
            db=self.f.db()
            db.execute("UPDATE app_settings SET value='0' WHERE key='mcp_enabled'")
            db.commit()
        self.assertIn('Le connecteur est désactivé',post(self.forward,self.proxy))

    def test_ota_refuses_a_second_219_before_touching_the_installed_web(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from updater_agent.engine import Engine
        from updater_agent.security import Refused
        with TemporaryDirectory() as state:
            executor=mock.Mock()
            executor.inspect.return_value=dict(version='2.19',schema=30)
            local=mock.Mock()
            local.latest.return_value=dict(version='2.19',notes='Candidate corrigée')
            operation=Engine(dict(enabled=True,state=Path(state)),mock.Mock(),executor)
            with self.assertRaises(Refused) as stopped:operation.prepare(local=local)
            self.assertEqual(stopped.exception.code,'LOCAL_ZIP_VERSION_NOT_NEWER')
            local.download.assert_not_called()
            executor.preflight.assert_not_called()
            self.assertFalse(operation.status()['production_stop_attempted'])
