"""V2.34: fictitious profile, backup lifecycle and isolated MCP business checks."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import app
import mcp_routes as routes
import private_backup as backups
from mcp_231 import THEME_KEYS
from openfablab import __version__
from runtime_policy import TEST_MARKER
from tests import test_mcp_management_233 as policy_tests
from tests import test_openfablab_mcp as mcp_tests


def profile(marker='0'*64):
    return dict(version=1,origin='https://atelier.example.invalid:9443',proxy_peer='172.18.11.9',
                proof_sha256=hashlib.sha256(marker.encode()).hexdigest(),allowed_lan='172.20.13.0/24')


def atomic(root,value,mode=0o600):
    fd,tmp=tempfile.mkstemp(prefix='profile-',dir=root)
    with os.fdopen(fd,'wb') as stream:
        os.fchmod(stream.fileno(),mode)
        stream.write(json.dumps(value).encode() if isinstance(value,dict) else value)
    target=root/routes.MANAGEMENT_FILE
    os.replace(tmp,target)
    return target


class Loader(unittest.TestCase):
    def setUp(self):
        area=tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root=Path(area.name)
        self.db=self.root/'openfablab.db'

    def test_absence_then_valid_file_then_removal_and_environment(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(routes.configured_management_values(self.db))
            value=profile()
            wanted=tuple(value[k] for k in ('origin','proxy_peer','proof_sha256','allowed_lan'))
            with patch.dict(os.environ,dict(zip(routes.MANAGEMENT_SETTINGS,wanted))):
                self.assertEqual(routes.configured_management_values(self.db),wanted)
            path=atomic(self.root,value,0o400)
            self.assertEqual(routes.configured_management_values(self.db),wanted)
            with patch.dict(os.environ,{routes.MANAGEMENT_SETTINGS[0]:''}):
                with self.assertRaises(ValueError):routes.configured_management_values(self.db)
            replaced=atomic(self.root,value|{'allowed_lan':'172.20.14.0/24'})
            self.assertEqual(routes.configured_management_values(self.db)[-1],'172.20.14.0/24')
            self.assertEqual(path,replaced)
            path.unlink()
            self.assertIsNone(routes.configured_management_values(self.db))

    def test_size_encoding_schema_and_duplicate_keys(self):
        raw=json.dumps(profile()).encode()
        atomic(self.root,raw.ljust(4096,b' '))
        self.assertEqual(len(routes.management_file(self.db)),4)
        for value in (b'',b'\xff',raw.ljust(4097,b' '),b'{"version":1,"version":1}',
                      raw[:-1]+b',"origin":"https://other.invalid"}',
                      profile()|{'version':True},profile()|{'version':2},profile()|{'token':'fictif'},
                      profile()|{'proxy_peer':None},{'version':1},[],b'{"truncated"'):
            with self.subTest(kind=type(value).__name__):
                atomic(self.root,value if isinstance(value,(dict,bytes)) else json.dumps(value).encode())
                with self.assertRaises(ValueError):routes.management_file(self.db)

    def test_modes_links_owner_and_unreadable_profile(self):
        path=atomic(self.root,profile(),0o644)
        with self.assertRaises(ValueError):routes.management_file(self.db)
        path.chmod(0o600)
        self.root.chmod(0o770)
        with self.assertRaises(ValueError):routes.management_file(self.db)
        self.root.chmod(0o700)
        inode_dir,inode_file=self.root.stat().st_ino,path.stat().st_ino
        real_fstat=os.fstat
        for inode in (inode_dir,inode_file):
            def unauthorised(fd):
                st=real_fstat(fd)
                return (SimpleNamespace(st_mode=st.st_mode,st_nlink=st.st_nlink,st_size=st.st_size,
                                         st_uid=os.geteuid()+1) if st.st_ino==inode else st)
            with patch('mcp_routes.os.fstat',side_effect=unauthorised):
                with self.assertRaises(ValueError):routes.management_file(self.db)
        link=self.root/'second-hardlink'
        os.link(path,link)
        with self.assertRaises(ValueError):routes.management_file(self.db)
        link.unlink()
        path.unlink()
        path.symlink_to(self.root/'not-there')
        with self.assertRaises(OSError):routes.management_file(self.db)
        path.unlink()
        os.mkfifo(path,0o600)
        with self.assertRaises(ValueError):routes.management_file(self.db)
        path.unlink()
        path.mkdir()
        with self.assertRaises(ValueError):routes.management_file(self.db)
        path.rmdir()
        atomic(self.root,profile())
        alias=self.root/'data-alias'
        alias.symlink_to(self.root)
        with self.assertRaises(OSError):routes.management_file(alias/'openfablab.db')
        with patch('mcp_routes.os.lstat',side_effect=PermissionError):
            with self.assertRaises(PermissionError):routes.configured_management_values(self.db)


class FlaskProfile(unittest.TestCase):
    def test_profile_hot_replace_remove_and_refusals_without_affecting_mcp(self):
        lab=policy_tests.ManagementMCP233()
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        root=Path(lab.lab.app.config['DATABASE']).parent
        marker=secrets.token_hex(32)
        headers={routes.MANAGEMENT_PROOF:marker}
        atomic(root,profile(marker))
        denied=lab.submit('add',lab.separate_authority,extra=headers)
        self.assertEqual(denied.status_code,302)
        lab.login_admin()
        self.assertEqual(lab.submit('add',lab.separate_authority,extra=headers,evolution_csrf='').status_code,400)
        before=lab.credentials_state()
        for proof,peer in (({},None),(headers,'172.18.11.10')):
            refused=lab.submit('add',lab.separate_authority,extra=proof,peer=peer)
            self.assertIn(routes.MANAGEMENT_ERRORS['MANAGEMENT_PROOF'],refused.text)
        self.assertEqual(before,lab.credentials_state())
        made=lab.issued(lab.submit('add',lab.separate_authority,extra=headers))
        self.assertEqual(lab.rpc(made,'tools/list').json['result']['tools'],[])
        self.assertEqual(lab.rpc(lab.old).status_code,200)
        self.assertEqual(lab.rpc(lab.old,authority=lab.separate_authority).status_code,403)
        replacement=secrets.token_hex(32)
        file=atomic(root,profile(replacement))
        self.assertIn(routes.MANAGEMENT_ERRORS['MANAGEMENT_PROOF'],lab.submit('add',lab.separate_authority,extra=headers).text)
        renewed=lab.issued(lab.submit('renew',lab.separate_authority,client_id=lab.old_id,renew_confirm='1',
                                    extra={routes.MANAGEMENT_PROOF:replacement}))
        self.assertEqual(lab.rpc(lab.old).status_code,401)
        self.assertGreater(len(lab.rpc(renewed,'tools/list').json['result']['tools']),0)
        lab.submit('revoke',lab.separate_authority,client_id=lab.old_id)
        self.assertEqual(lab.rpc(renewed).status_code,401)
        atomic(root,b'invalid')
        self.assertIn(routes.MANAGEMENT_ERRORS['MANAGEMENT_SETTINGS'],lab.submit('add').text)
        file.unlink()
        self.assertEqual(lab.rpc(lab.issued(lab.submit('add'))).status_code,200)


class ProfileBackup(unittest.TestCase):
    def setUp(self):
        self.lab=mcp_tests.ConnectorTests();self.lab.setUp();self.addCleanup(self.lab.doCleanups)
        self.lab.configure(('diagnostic.read',))
        self.db=Path(self.lab.app.config['DATABASE'])
        self.path=atomic(self.db.parent,profile(),0o400)
        self.area=tempfile.TemporaryDirectory();self.addCleanup(self.area.cleanup)
        self.root=Path(self.area.name)
        self.raw=self.path.read_bytes()

    def assert_no_profile(self,archive):
        with ZipFile(archive) as zip:
            self.assertFalse(any(routes.MANAGEMENT_FILE in n for n in zip.namelist()))
            self.assertNotIn(routes.MANAGEMENT_FILE.encode(),zip.read(backups.MANIFEST))
        manifest=backups.validate_backup(archive,self.root/(archive.stem+'-extract'))
        self.assertEqual(manifest['kind'],'test')
        self.assertFalse((self.root/(archive.stem+'-extract')/routes.MANAGEMENT_FILE).exists())

    def test_manual_full_archive_and_restore_then_test_archive(self):
        client=self.lab.client
        with client.session_transaction() as s:s['access_role']='admin';s['pin_csrf']='fixture-nonce'
        for kind in ('complete','test'):
            response=client.post('/admin/sauvegarde/privee/'+kind,data={'csrf_token':'fixture-nonce','sensitive_ack':'1'})
            self.assertEqual(response.status_code,200)
            archive=self.root/(kind+'.zip');archive.write_bytes(response.data)
            if kind=='test':
                self.assert_no_profile(archive)
            else:
                manifest=backups.validate_backup(archive)
                item=next(f for f in manifest['files'] if f['path']==routes.MANAGEMENT_FILE)
                self.assertEqual(item['sha256'],hashlib.sha256(self.raw).hexdigest())
                db=self.root/'restored'/'openfablab.db'
                backups.restore_backup(archive,db)
                restored=db.parent/routes.MANAGEMENT_FILE
                self.assertTrue(restored.read_bytes()==self.raw)
                self.assertEqual(stat.S_IMODE(restored.stat().st_mode),0o400)
        self.assertTrue(self.path.read_bytes()==self.raw)

    def test_complete_restored_into_test_stays_neutralized(self):
        complete=self.root/'source.zip'
        backups.create_backup(self.db,complete)
        (self.db.parent/TEST_MARKER).write_text('{}')
        sanitized=self.root/'from-test.zip'
        backups.create_backup(self.db,sanitized,kind='complete')
        self.assert_no_profile(sanitized)
        manifest,safety=backups.restore_backup(complete,self.db)
        self.assertEqual(manifest['kind'],'test')
        self.assert_no_profile(safety/'before-restore.zip')
        self.assertFalse(self.path.exists())
        self.assertEqual(backups.sqlite_check(self.db),35)
        self.assertTrue((self.db.parent/TEST_MARKER).exists())
        with self.lab.app.app_context():
            self.assertEqual(self.lab.db().execute("SELECT value FROM app_settings WHERE key='mcp_enabled'").fetchone()[0],'0')

    def test_unsafe_permissions_and_tampered_backup_cannot_reactivate_profile(self):
        archive=self.root/'source.zip'
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):backups.create_backup(self.db,archive)
        self.path.chmod(0o600)
        backups.create_backup(self.db,archive)
        with ZipFile(archive) as z:entries={n:z.read(n) for n in z.namelist()}
        key='persistent/'+routes.MANAGEMENT_FILE
        for changed in ('bytes','kind'):
            bad=self.root/(changed+'.zip')
            with ZipFile(bad,'w') as z:
                for n,data in entries.items():
                    if changed=='bytes' and n==key:data+=b' '
                    if changed=='kind' and n==backups.MANIFEST:data=json.dumps(json.loads(data)|{'kind':'test'}).encode()
                    z.writestr(n,data)
            with self.assertRaises(ValueError):backups.validate_backup(bad)

    def test_automatic_backup_is_sqlite_only_and_does_not_touch_the_profile(self):
        with self.lab.app.app_context():
            self.lab.app.config['BACKUP_ROOT']=str(self.root)
            db=self.lab.db()
            app.write_setting(db,'automatic_backup_enabled','1')
            db.commit()
            target=app.run_automatic_backup(db,self.lab.app,force=True)
            self.assertIsNotNone(target)
            self.assertEqual(backups.sqlite_check(target),35)
            self.assertTrue(target.name.endswith('-V'+__version__+'.db'))
            self.assertFalse((target.parent/routes.MANAGEMENT_FILE).exists())
        self.assertTrue(self.path.read_bytes()==self.raw)


class DiagnosticAndTheme(unittest.TestCase):
    def setUp(self):
        self.lab=mcp_tests.ConnectorTests();self.lab.setUp();self.addCleanup(self.lab.doCleanups)

    def test_readonly_diagnostic_and_tool_catalogue(self):
        # Frozen public v2.37 catalogue: same names and mandatory rights.
        previous={
            "account_requests": "accounts.requests.read",
            "account_request_decide": "accounts.requests.decide",
            "support_options": "accompaniments.structures.read",
            "support_structures": "accompaniments.structures.read",
            "support_exchanges": "accompaniments.exchanges.read",
            "support_projects": "accompaniments.projects.read",
            "support_internal_report": "accompaniments.internal_report",
            "support_structure_save": "accompaniments.structures.edit",
            "support_exchange_save": "accompaniments.exchanges.edit",
            "support_project_save": "accompaniments.projects.edit",
            "kiosk_theme_select": "themes.edit",
            "maintenance_release": "maintenance.release",
            "accompaniments_annual_statistics": "accompaniments.statistics",
            "resource_profile_propose": "resources.profile.edit",
            "animations_list": "animations.read",
            "animation_details": "animations.read",
            "animation_prepare": "animations.create",
            "animation_create": "animations.create",
            "animation_duplicate": "animations.create",
            "animation_edit": "animations.edit",
            "animation_publish": "animations.publish",
            "animation_unpublish": "animations.unpublish",
            "resources_list": "resources.read",
            "resource_details": "resources.read",
            "reservation_overview": "animations.booking_status",
            "resource_set_availability": "resources.edit",
            "summary_indicators": "summary.read",
            "technical_status": "diagnostic.read",
            "kiosk_themes_list": "themes.read",
            "summary_tasks": "tasks.read",
            "statistics_period": "statistics.read",
            "statistics_territorial": "statistics.territory",
            "calendar_availability": "calendar.read",
            "animation_internal_notes": "animations.notes.read",
            "animation_internal_notes_edit": "animations.notes.edit",
            "animation_speakers": "animations.speakers.read",
            "animation_external_speakers_edit": "animations.speakers.edit",
            "maintenance_operations": "maintenance.read",
            "maintenance_record": "maintenance.intervention.edit",
            "maintenance_reminder_create": "maintenance.reminder.create",
            "maintenance_plan": "maintenance.plan.edit"
        }
        self.assertEqual(len(previous),41)
        self.assertEqual({name:routes.TOOLS[name][0] for name in previous},previous)
        self.assertEqual(len(routes.TOOLS),66)
        token=self.lab.configure(('diagnostic.read',))
        result=self.lab.request(token,'initialize',{'protocolVersion':'2025-11-25'}).json['result']
        self.assertEqual(result['serverInfo']['version'],__version__)
        self.assertEqual([x['name'] for x in self.lab.request(token,'tools/list').json['result']['tools']],['technical_status'])
        status=self.lab.call(token,'technical_status')
        self.assertEqual((status['application'],status['sqlite_schema']),(__version__,35))
        self.assertEqual(self.lab.call(token,'kiosk_theme_select',request_key='denied',fields={'theme':'autumn'})['code'],'PERMISSION')

    def preferences(self):
        with self.lab.app.app_context():
            db=self.lab.db()
            return {k:db.execute('SELECT value FROM app_settings WHERE key=?',(k,)).fetchone()[0] for k in THEME_KEYS}

    def manual(self,**changes):
        with self.lab.app.app_context(), self.lab.db() as db:
            db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',changes.items())

    def state(self,op):
        with self.lab.app.app_context():
            return self.lab.db().execute('SELECT status FROM mcp_operations WHERE id=?',(op,)).fetchone()[0]

    def test_approved_theme_transitions_undo_order_and_manual_aba_conflict(self):
        self.manual(**(THEME_KEYS|{'winter_intensity':'light','winter_motion':'0','kiosk_theme_motion':'0'}))
        token=self.lab.configure(('themes.read','themes.edit'),True)
        initial=self.preferences()
        self.assertEqual(self.lab.call(token,'kiosk_themes_list')['active'],initial['home_theme'])
        def request(key,**fields):
            given=self.preferences()
            result=self.lab.call(token,'kiosk_theme_select',request_key=key,fields=fields)
            self.assertEqual(result['status'],'pending')
            op=result['operation_id']
            self.assertEqual(self.preferences(),given)
            self.assertEqual(self.lab.admin_action(op,'approve').status_code,200)
            self.assertEqual(self.state(op),'applied')
            return op
        a=request('first',theme='autumn',ambiance='foret-animee',motion=True)
        after=self.preferences()
        value=self.lab.call(token,'kiosk_themes_list')
        self.assertEqual((value['active'],value['ambiance'],value['motion']),('autumn','foret-animee',True))
        self.manual(winter_motion='1')
        self.assertIn('préférences ont changé',self.lab.admin_action(a,'undo').text)
        self.assertEqual(self.state(a),'applied')
        self.manual(winter_motion=after['winter_motion'])
        b=request('second',theme='christmas',ambiance='light',motion=True)
        self.assertIn('plus récente',self.lab.admin_action(a,'undo').text)
        self.lab.admin_action(b,'undo')
        self.assertEqual(self.preferences(),after)
        self.assertEqual(self.state(b),'undone')
        self.assertIn('préférences ont changé',self.lab.admin_action(a,'undo').text)
        self.assertEqual(self.state(a),'applied')
        self.assertEqual(self.preferences(),after)
        c=request('third',theme='christmas',ambiance='light',motion=True)
        d=request('fourth',theme='classic')
        self.lab.admin_action(d,'undo')
        self.lab.admin_action(c,'undo')
        self.assertEqual([self.state(i) for i in (c,d)],['undone','undone'])
        self.assertEqual(self.preferences(),after)
        e=request('fifth',theme='christmas',ambiance='light',motion=True)
        self.manual(kiosk_theme_motion='0')
        self.manual(kiosk_theme_motion=after['kiosk_theme_motion'])
        self.assertIn('préférences ont changé',self.lab.admin_action(e,'undo').text)
        self.assertEqual(self.state(e),'applied')
