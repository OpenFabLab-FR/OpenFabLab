import hashlib
import io
import json
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

from app import write_setting
from family_model import setting
from kiosk_themes import OFFICIAL_PATH, has_motion, install, installed, manifest, official, sound_bytes, validate
from tests import test_kiosk_themes_231 as fixture_module
from tools.build_autumn_theme import build


class AutumnFormatTests(unittest.TestCase):
    def test_exact_assets_up_to_four_natural_steps_shared_by_both_variants(self):
        theme, refs=official()
        a,b=theme['ambiances']
        self.assertEqual(a['countdown_steps'],b['countdown_steps'])
        self.assertEqual({name for name,kind in refs.items() if kind=='step'},set(a['countdown_steps']))
        self.assertEqual(len(a['countdown_steps']),4)
        self.assertTrue(has_motion(a))
        self.assertFalse(has_motion(b))
        originals=set()
        for name in a['countdown_steps']:
            data=(OFFICIAL_PATH/name).read_bytes()
            self.assertEqual(sound_bytes(data,step=True),data)
            originals.add(hashlib.sha256(data).hexdigest())
            with wave.open(io.BytesIO(data)) as wav:
                self.assertEqual((wav.getnchannels(),wav.getsampwidth(),wav.getframerate()),(1,2,24000))
                self.assertIn(wav.getnframes(),(14400,15360))
                samples=wav.readframes(wav.getnframes())
                self.assertEqual(samples[:2],b'\0\0')
                self.assertEqual(samples[-2:],b'\0\0')
        self.assertEqual(len(originals),4)
        self.assertIn('Joseph Sardin',theme['sound_credit'])
        self.assertIn('CC0',(OFFICIAL_PATH/'LICENSE.txt').read_text())

    def test_rejects_bad_sound_lists_and_tracks(self):
        theme=json.loads((OFFICIAL_PATH/'theme.json').read_text())|{'id':'essai'}
        for invalid in ([],['media/step.wav']*2,['media/apercu.webp','media/abc.wav'],['https://example.test/a.wav','media/abc.wav']):
            changed=theme|{'ambiances':[theme['ambiances'][0]|{'countdown_steps':invalid}]}
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                manifest(json.dumps(changed))
        a=theme['ambiances'][0]
        a['decorations'][2]['tracks']['normal'][1]['at']=0
        with self.assertRaises(ValueError):
            manifest(json.dumps(theme))
        clip=io.BytesIO()
        with wave.open(clip,'wb') as wav:
            wav.setparams((1,2,8000,800,'NONE','not compressed'));wav.writeframes(b'\0'*1600)
        with self.assertRaises(ValueError):
            sound_bytes(clip.getvalue(),step=True)

    def test_import_uses_distinct_id_and_references_only_allowlisted_assets(self):
        with self.assertRaises(ValueError):
            build('1.0',key='autumn')
        archive=build('1.0')
        self.assertEqual(validate(archive)[0]['id'],'automne-frida')
        with ZipFile(io.BytesIO(archive)) as zipped:
            self.assertEqual(len([s for s in zipped.namelist() if s.endswith('.wav')]),4)
            self.assertEqual(set(zipped.namelist()),{'theme.json','LICENSE.txt',*official()[1]})


class AutumnInterfaceTests(unittest.TestCase):
    def setUp(self):
        fixture=fixture_module.KioskThemes()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.f=fixture

    def test_official_selection_both_variants_and_private_import_export_replace(self):
        f=self.f
        common={'display_card':'theme','home_theme':'autumn','evolution_csrf':f.csrf(),'theme_options_present':'1'}
        for ambiance in ('foret-animee','chemin-fixe'):
            form=common|{'theme_ambiance_autumn':ambiance,'theme_motion_autumn':'1'}
            self.assertEqual(f.client.post('/admin/reglages/affichage/enregistrer',data=form).status_code,302)
            self.assertEqual(setting(f.db,'kiosk_theme_ambiance'),ambiance)
            self.assertIn(f'"id": "{ambiance}"',f.client.get('/').text)
            self.assertIn(f'"id": "{ambiance}"',f.client.get('/identification').text)
            self.assertIn('Joseph Sardin',f.client.get('/admin/reglages/affichage').text)
        self.assertEqual(f.client.get('/habillage/ressource/autumn/media/pas-feuilles-1.wav').mimetype,'audio/wav')
        self.assertEqual(f.client.get('/habillage/ressource/autumn/media/synthetic.wav').status_code,404)
        f.confirm(build('1.0'))
        f.confirm(build('1.1'))
        response=f.client.get('/admin/reglages/affichage/themes/automne-frida/exporter')
        self.assertEqual(validate(response.data)[0]['version'],'1.1')
        response.close()

    def test_one_of_two_concurrent_replacements_can_commit(self):
        path=self.f.f.database_path
        install(path,'automne-frida',build('1.0'),'')
        from kiosk_themes import fingerprint, location
        expected=fingerprint(location(path,'automne-frida'))
        packages=[build('1.1'),build('1.2')]
        def attempt(raw):
            try:install(path,'automne-frida',raw,expected)
            except ValueError:return False
            return True
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(attempt,packages),[True,False])
        self.assertIn(installed(path,'automne-frida')['version'],('1.1','1.2'))
