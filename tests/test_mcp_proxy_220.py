"""One-time host pairing, SQLite 30 and unchanged forwarding restrictions."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json
from unittest import mock
from tests import test_mcp_proxy_219 as earlier
from mcp_routes import PROXY_FILE,parse_proxy_file,proxy_file
import mcp_proxy_operator as operator
from private_backup import create_backup,validate_backup


class LocalPairing(earlier.TestCase):
    def setUp(self):
        self.p=earlier.ProxyTests()
        self.p.setUp()
        self.addCleanup(self.p.doCleanups)
        self.database=Path(self.p.f.app.config['DATABASE'])
        self.target=self.database.parent/PROXY_FILE
        self.backup=self.database.parent/operator.BACKUP
        self.record=dict(format=1,endpoint=self.p.target,peer=self.p.proxy,lan='172.20.13.0/24',
                         key_sha256=sha256(self.p.key.encode()).hexdigest())
        self.ping=self.p.ping
        self.forward=self.p.forward
        env=mock.patch.dict('os.environ',{name:'' for name in operator.ENV_KEYS})
        env.start();self.addCleanup(env.stop)
        self.status=mock.Mock(return_value={'phase':'idle','agent_version':'1.2'})

    def configure(self,value=None):return operator.update(self.database,'install',self.status,
                                                         operator.encode(value or self.record))

    def test_install_over_local_admin_uses_file_and_not_the_request(self):
        self.assertEqual(operator.update(self.database,'check',self.status),'PROXY_PRET_A_CONFIGURER')
        self.assertFalse(self.target.exists())
        self.assertEqual(self.ping(self.p.proxy,self.forward).status_code,403)
        self.assertEqual(self.configure(),'PROXY_CONFIGURATION_INSTALLEE')
        self.assertEqual(self.target.stat().st_mode&0o777,0o600)
        self.assertNotIn(self.p.key,self.target.read_text())
        self.assertEqual(self.configure(),'PROXY_DEJA_CONFIGURE')
        self.assertEqual(self.ping(self.p.proxy,self.forward).status_code,200)
        self.assertEqual(self.ping(self.p.proxy).status_code,403)
        naked={k:v for k,v in self.forward.items() if k!='X-OpenFabLab-Proxy-Key'}
        self.assertEqual(self.ping(self.p.proxy,naked).status_code,403)
        self.assertEqual(self.ping('172.18.0.2',self.forward).status_code,403)
        self.assertEqual(self.ping(self.p.proxy,self.forward|{'X-Forwarded-For':'172.20.13.20, 203.0.113.8'}).status_code,403)
        with self.p.f.app.app_context():
            db=self.p.f.db()
            db.execute("UPDATE app_settings SET value='https://wrong.example.invalid/mcp' WHERE key='mcp_url'")
            db.commit()
        self.assertEqual(self.ping(self.p.proxy,self.forward).status_code,403)

    def test_rollback_verified_and_restores_previous_or_absence(self):
        self.configure()
        self.assertEqual(operator.update(self.database,'rollback',self.status),'PROXY_CONFIGURATION_RETABLIE')
        self.assertFalse(self.target.exists())
        self.configure()
        other=self.record|{'lan':'172.20.13.0/25'}
        self.configure(other)
        self.assertEqual(operator.update(self.database,'rollback',self.status),'PROXY_CONFIGURATION_RETABLIE')
        self.assertEqual(proxy_file(self.database),self.record)
        with self.assertRaisesRegex(operator.OperatorRefusal,'PROXY_FICHIER_ACTUEL_DIFFERENT'):
            operator.update(self.database,'rollback',self.status)

    def test_refuses_unsafe_files_environment_override_and_pending_ota(self):
        self.status.return_value={'phase':'ready','result':'ready','agent_version':'1.2'}
        with self.assertRaisesRegex(operator.OperatorRefusal,'PROXY_OTA_EN_COURS'):
            self.configure()
        self.assertFalse(self.target.exists())
        self.status.return_value={'phase':'idle','agent_version':'1.2'}
        with self.assertRaisesRegex(operator.OperatorRefusal,'PROXY_ADRESSE_NON_ENREGISTREE'):
            self.configure(self.record|{'endpoint':'https://wrong.example.invalid/mcp'})
        for value in (self.record|{'lan':'0.0.0.0/0'},self.record|{'key':'faux'},self.record|{'peer':'203.0.113.8'}):
            with self.assertRaises(ValueError):parse_proxy_file(operator.encode(value))
        self.configure()
        self.target.chmod(0o644)
        self.assertEqual(self.ping(self.p.proxy,self.forward).status_code,403)
        self.target.rename(self.target.with_suffix('.json.original'))
        self.target.symlink_to(self.target.with_suffix('.json.original'))
        self.assertEqual(self.ping(self.p.proxy,self.forward).status_code,403)
        self.target.unlink()
        with mock.patch.dict('os.environ',OPENFABLAB_MCP_TRUSTED_PROXY='172.18.0.1'):
            with self.assertRaisesRegex(operator.OperatorRefusal,'PROXY_VARIABLES_EXISTANTES_PRIORITAIRES'):
                self.configure()

    def test_full_backup_keeps_trust_and_test_backup_neutralizes(self):
        import tempfile
        self.configure()
        with tempfile.TemporaryDirectory() as root:
            root=Path(root)
            for kind in ('complete','test'):
                path=root/(kind+'.zip')
                create_backup(self.database,path,kind=kind)
                extracted=root/kind
                validate_backup(path,extracted)
                self.assertEqual((extracted/PROXY_FILE).exists(),kind=='complete')
                self.assertEqual((extracted/operator.BACKUP).exists(),kind=='complete')
