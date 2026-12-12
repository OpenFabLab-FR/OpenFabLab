import re
import unittest
from unittest import mock
from tests import test_openfablab_mcp as fixture


class RemoteMCP(unittest.TestCase):
    def setUp(self):
        self.f=fixture.ConnectorTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.token=self.f.configure(('animations.read','animations.create'),approval=False)
        self.proxy='172.18.11.9'
        self.target='https://fablab.example.invalid:5443/services/connecteur'
        self.key='e'*64
        patch=mock.patch.dict('os.environ',{'OPENFABLAB_MCP_TRUSTED_PROXY':self.proxy,
            'OPENFABLAB_MCP_PROXY_KEY':self.key,'OPENFABLAB_MCP_ALLOWED_LAN':'172.20.13.0/24'})
        patch.start()
        self.addCleanup(patch.stop)
        self.settings(mcp_url=self.target)
        self.headers={'X-OpenFabLab-Proxy-Key':self.key,'X-Forwarded-Proto':'https',
            'X-Forwarded-Host':'fablab.example.invalid:5443','X-Forwarded-Port':'5443',
            'X-OpenFabLab-MCP-Path':'/services/connecteur'}

    def settings(self,**settings):
        with self.f.app.app_context():
            with self.f.db() as db:
                db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',settings.items())

    def rpc(self,method,eff='8.8.8.8',peer=None,headers=None,token=None,params=None):
        return self.f.request(self.token if token is None else token,method,params,
          headers=self.headers|{'X-Forwarded-For':eff}|(headers or {}),
          environ_overrides={'REMOTE_ADDR':peer or self.proxy})

    def test_explicit_cidrs_parity_permissions_and_reset(self):
        self.assertEqual(self.rpc('ping').status_code,403)
        local=self.rpc('tools/list',eff='172.20.13.24')
        self.assertEqual(local.status_code,200)
        self.settings(mcp_remote_mode='filtered',mcp_remote_cidrs='8.8.8.0/24')
        self.assertEqual(self.rpc('tools/list').json,local.json)
        self.assertEqual(self.rpc('ping',eff='9.9.9.1').status_code,403)
        self.assertEqual(self.rpc('ping',token='invalid').status_code,401)
        args={'name':'animation_create','arguments':dict(request_key='remote-fixture',fields=self.f.fields())}
        made=self.rpc('tools/call',params=args).json['result']['structuredContent']
        self.assertEqual(made['status'],'applied')
        self.assertEqual(self.rpc('tools/call',eff='172.20.13.24',params=args)
            .json['result']['structuredContent']['animation_id'],made['animation_id'])
        listing=self.rpc('tools/list').json['result']['tools']
        self.assertNotIn('resource_set_availability',{tool['name'] for tool in listing})
        self.assertNotEqual(self.f.client.get('/admin/reglages/mcp/historique',
            headers={'Authorization':'Bearer '+self.token}).status_code,200)
        self.settings(mcp_remote_mode='disabled')
        self.assertEqual(self.rpc('ping').status_code,403)
        self.assertEqual(self.rpc('ping',eff='172.20.13.24').status_code,200)

    def test_dynamic_still_enforces_proxy_key_header_path_port_and_origin(self):
        self.settings(mcp_remote_mode='dynamic')
        for ip in ('8.8.8.8','9.9.9.9','2606:4700:4700::1111'):
            self.assertEqual(self.rpc('ping',eff=ip).status_code,200)
        self.assertEqual(self.rpc('ping',eff='239.12.3.4').status_code,403)
        self.assertEqual(self.rpc('ping',peer='172.18.11.10').status_code,403)
        self.assertEqual(self.rpc('ping',eff='8.8.8.8, 172.22.13.7').status_code,403)
        for headers in ({'X-Forwarded-Port':'443'},{'X-Forwarded-Host':'fablab.example.invalid:443'},
                        {'X-Forwarded-Proto':'https,http'},{'X-OpenFabLab-Proxy-Key':'a'*64},
                        {'X-OpenFabLab-MCP-Path':'/mcp'},{'Origin':'https://fablab.example.invalid'},
                        {'Origin':'https://other.invalid:5443'}):
            with self.subTest(headers=list(headers)):
                self.assertEqual(self.rpc('ping',headers=headers).status_code,403)
        self.assertEqual(self.rpc('ping',headers={'Origin':'https://fablab.example.invalid:5443'}).status_code,200)
        self.assertEqual(self.f.request(self.token,'ping',base_url='https://fablab.example.invalid:5443',
            environ_overrides={'REMOTE_ADDR':'8.8.8.8'}).status_code,403)
        with self.f.app.app_context():
            with self.f.db() as db:db.execute('UPDATE mcp_clients SET revoked_at=1')
        self.assertEqual(self.rpc('ping').status_code,401)

    def test_admin_requires_explicit_confirmation_and_rejects_broad_cidr(self):
        self.f.fixture.login_admin()
        path='/admin/reglages/mcp'
        response=self.f.client.get(path)
        self.assertEqual(response.status_code,200)
        csrf=re.search(r'name="evolution_csrf" value="([^"]+)"',response.text)[1]
        data={'evolution_csrf':csrf,'action':'settings','enabled':'1','url':self.target}
        unconfirmed=self.f.client.post(path,data=data|{'remote_mode':'dynamic'})
        self.assertIn('Confirmez l’accès',unconfirmed.text)
        self.assertEqual(self.rpc('ping').status_code,403)
        wide=self.f.client.post(path,data=data|{'remote_mode':'filtered','remote_cidrs':'0.0.0.0/0'})
        self.assertIn('format CIDR',wide.text)
        self.assertEqual(self.rpc('ping').status_code,403)
        self.assertEqual(self.f.client.post(path,data=data|{'remote_mode':'dynamic','confirm_dynamic':'1'}).status_code,302)
        self.assertEqual(self.rpc('ping').status_code,200)

    def test_renewal_invalidates_old_token_without_changing_permissions(self):
        self.f.fixture.login_admin()
        path='/admin/reglages/mcp'
        response=self.f.client.get(path)
        csrf=re.search(r'name="evolution_csrf" value="([^"]+)"',response.text)[1]
        data={'evolution_csrf':csrf,'action':'renew','client_id':self.token.split('_')[1],'renew_confirm':'1'}
        headers=self.headers|{'X-Forwarded-For':'172.20.13.10'}
        expected=self.rpc('tools/list',eff='172.20.13.10').json
        response=self.f.client.post(path,data=data,headers=headers,environ_overrides={'REMOTE_ADDR':self.proxy})
        token=re.search(r'id="mcp-new-token"[^>]*value="([^"]+)"',response.text)[1]
        self.assertNotEqual(token,self.token)
        self.assertEqual(self.rpc('ping',eff='172.20.13.10').status_code,401)
        self.assertEqual(self.rpc('tools/list',eff='172.20.13.10',token=token).json,expected)
        self.assertNotIn(token,self.f.client.get(path).text)
