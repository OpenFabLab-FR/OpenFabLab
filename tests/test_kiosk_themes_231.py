import io
import json
import re
import stat
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

from PIL import Image
from tests import test_app
from app import write_setting
from family_model import setting
import kiosk_themes as themes


def sample(version='1.0',items=('limpide','aurore'),**fields):
    preview=io.BytesIO()
    Image.new('RGBA',(60,45),(28,120,125,255)).save(preview,'PNG')
    description={'format':1,'id':'essai-azur','name':'Azur fictif','version':version,'author':'Démonstration',
        'license':'CC0-1.0','preview':'media/test.png','default':items[0],
        'ambiances':[{'id':k,'name':k,'background':'media/test.png',
            'decorations':[{'image':'media/test.png','screen':'home','layer':'front','x':30,'y':60,'width':7,
                 'duration_ms':2000,'frames':['media/test.png'],'move_x':10}] if k=='aurore' else []} for k in items]}|fields
    stream=io.BytesIO()
    with ZipFile(stream,'w') as archive:
        archive.writestr('theme.json',json.dumps(description))
        archive.writestr('media/test.png',preview.getvalue())
    return stream.getvalue()


class KioskThemes(unittest.TestCase):
    def setUp(self):
        self.f=test_app.OpenFabLabTestCase()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)
        self.client=self.f.client
        self.db=self.f.database()
        self.addCleanup(self.db.close)
        with self.db:write_setting(self.db,'setup_completed','1')
        self.assertEqual(self.f.login_admin().status_code,200)
        self.path='/admin/reglages/affichage/themes/importer'

    def csrf(self):
        with self.client.session_transaction() as state:return state['evolution_csrf']

    def upload(self,raw,proof=None):
        data=dict(theme_file=(io.BytesIO(raw),'test.zip'),evolution_csrf=self.csrf())
        if proof is not None:data.update(proof=proof,step='apply')
        return self.client.post(self.path,data=data)

    def confirm(self,raw):
        response=self.upload(raw)
        self.assertEqual(response.status_code,200,response.text[:300])
        token=re.search(r'name="proof" value="([^"]+)"',response.text)[1]
        result=self.upload(raw,token)
        self.assertEqual(result.status_code,302)
        return token

    def test_import_confirmation_then_select_export_replace_and_delete(self):
        v1=sample()
        page=self.upload(v1)
        self.assertIn('Azur fictif',page.text)
        self.assertIsNone(themes.installed(self.f.database_path,'essai-azur'))
        self.confirm(v1)
        self.assertNotEqual(setting(self.db,'home_theme'),'essai-azur')
        picker=self.client.get('/admin/reglages/affichage')
        self.assertEqual(picker.status_code,200)
        self.assertEqual(len(re.findall(r'name="home_theme"',picker.text)),10)
        form={'display_card':'theme','home_theme':'essai-azur','evolution_csrf':self.csrf(),
              'theme_options_present':'1','theme_ambiance_essai-azur':'aurore','theme_motion_essai-azur':'1'}
        self.assertEqual(self.client.post('/admin/reglages/affichage/enregistrer',data=form).status_code,302)
        self.assertEqual(setting(self.db,'kiosk_theme_ambiance'),'aurore')
        for path in ('/','/identification'):
            response=self.client.get(path)
            self.assertIn('ofl-imported-kiosk-theme',response.text)
            self.assertIn('"motion": true',response.text)
        self.assertIn('nosniff',self.client.get('/habillage/ressource/essai-azur/media/test.png').headers.get('X-Content-Type-Options',''))
        success='/admin/reglages/affichage/themes/essai-azur/'
        exported=self.client.get(success+'exporter')
        self.assertEqual(exported.mimetype,'application/zip')
        self.assertEqual(themes.validate(exported.data)[0]['id'],'essai-azur')
        exported.close()
        wrong=self.upload(sample('1.1'))
        token=re.search(r'name="proof" value="([^"]+)"',wrong.text)[1]
        self.upload(sample('1.2'),token)
        self.assertEqual(themes.installed(self.f.database_path,'essai-azur')['version'],'1.0')
        self.confirm(sample('1.1'))
        self.assertEqual(setting(self.db,'kiosk_theme_ambiance'),'aurore')
        self.confirm(sample('1.2',items=('limpide',)))
        self.assertEqual(setting(self.db,'kiosk_theme_ambiance'),'limpide')
        self.assertIn('"motion": false',self.client.get('/').text)
        self.assertEqual(self.client.post(success+'supprimer',data={'evolution_csrf':self.csrf(),'confirm_version':'1.1'}).status_code,409)
        self.assertEqual(self.client.post(success+'supprimer',data={'evolution_csrf':self.csrf(),'confirm_version':'1.2'}).status_code,302)
        self.assertEqual(setting(self.db,'home_theme'),'classic')
        self.assertEqual(self.client.get('/habillage/ressource/essai-azur/media/test.png').status_code,404)

    def test_moderator_can_choose_not_manage_and_builtin_is_reserved(self):
        self.confirm(sample())
        with self.client.session_transaction() as s:s['access_role']='moderator'
        self.assertEqual(self.client.get('/admin/themes').status_code,200)
        refused=self.client.get('/admin/reglages/affichage/themes/essai-azur/exporter')
        self.assertIn(refused.status_code,(302,403))
        self.assertNotEqual(refused.mimetype,'application/zip')
        self.assertIn(self.upload(sample('2.0')).status_code,(302,403))
        self.assertEqual(themes.installed(self.f.database_path,'essai-azur')['version'],'1.0')
        response=self.client.post('/admin/themes',data={'evolution_csrf':self.csrf(),'home_theme':'essai-azur',
            'theme_ambiance_essai-azur':'limpide','retention_deletion_years':'99'})
        self.assertEqual(response.status_code,302)
        self.assertEqual(setting(self.db,'home_theme'),'essai-azur')
        self.assertNotEqual(setting(self.db,'retention_deletion_years'),'99')
        with self.assertRaises(ValueError):themes.validate(sample(id='classic'))

    def test_paths_symlinks_mime_limits_and_styles_rejected(self):
        illicit=('../secret','/media/x.png','media/allowed.svg','media/one.zip','theme.json','media/not-used.png')
        for name in illicit:
            with self.subTest(name=name),self.assertRaises(ValueError):
                output=io.BytesIO(sample())
                with ZipFile(output,'a') as z:z.writestr(name,b'x')
                themes.validate(output.getvalue())
        for fields in ({'preview':'https://example.invalid/x.png'},{'css':'body{}'},
            {'ambiances':[{'id':'limpide','name':'Limpide','colors':{'text':'#FFFFFF'}}]},
            {'format':True},{'min_app':'99.0'}):
            with self.subTest(fields=fields),self.assertRaises(ValueError):themes.validate(sample(**fields))
        for mode,body in ((stat.S_IFLNK,b'theme.json'),(stat.S_IFREG,b'not an image')):
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                output=io.BytesIO()
                with ZipFile(io.BytesIO(sample())) as src, ZipFile(output,'w') as z:
                    z.writestr('theme.json',src.read('theme.json'))
                    info=ZipInfo('media/test.png'); info.external_attr=(mode|0o600)<<16
                    z.writestr(info,body)
                themes.validate(output.getvalue())

    def test_private_backups_include_imported_theme_without_sqlite_migration(self):
        source_schema=self.db.execute('PRAGMA user_version').fetchone()[0]
        self.confirm(sample())
        from private_backup import create_backup,restore_backup
        path=Path(self.f.database_path)
        with self.db:write_setting(self.db,'home_theme','essai-azur')
        with TemporaryDirectory(dir=path.parent.parent) as scratch:
            for kind in ('complete','test'):
                dest=Path(scratch)/f'themes-backup-{kind}.zip'
                create_backup(path,dest,kind=kind)
                restored=Path(scratch)/f'clone-{kind}'/'openfablab.db'
                restored.parent.mkdir()
                restore_backup(dest,restored)
                self.assertEqual(themes.installed(restored,'essai-azur')['version'],'1.0')
                import sqlite3
                with sqlite3.connect(restored) as db:
                    self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],source_schema)
                    self.assertEqual(setting(db,'home_theme'),'essai-azur')
