from io import BytesIO
import unittest
from werkzeug.datastructures import FileStorage,MultiDict
from PIL import Image

import resource_profile as profiles
from resource_booking import save_resource
from tests import test_app as fixtures
import update_preferences


class NewFeatures(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.OpenFabLabTestCase()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.addCleanup(self.fixture.tearDown)
        self.fixture.login_admin()
        self.client=self.fixture.client

    def test_resource_visibility_links_order_and_qr(self):
        import app
        with self.fixture.app.app_context():
            db=app.get_database()
            key=save_resource(db,dict(name='Machine fictive',type_key='machine',active='1'),'admin')
            from machine_maintenance import set_condition
            app.write_setting(db,'module_maintenance','1')
            set_condition(db,key,dict(status='operational',announce='1',public_listed='1'),'admin','test')
            db.execute('UPDATE machine_condition SET announce=1,public_listed=1 WHERE resource_uuid=?',(key,))
            app.write_setting(db,'resource_public_pages_enabled','1')
            data=MultiDict([('manufacturer','Atelier fictif'),('spec_label','Puissance'),('spec_value','9 W'),
                            ('spec_label','Tension'),('spec_value','12 V'),('link_label','Manuel fictif'),
                            ('link_kind','manual'),('link_url','https://guide.example.invalid/manuel'),('link_note','Notices')])
            image=BytesIO()
            Image.new('RGB',(24,32),'blue').save(image,format='PNG')
            image.seek(0)
            profiles.save(db,key,data,FileStorage(image,filename='fictive.png'))
            db.commit()
            self.assertEqual(profiles.public_projection(db,key),{})
            self.assertEqual(db.execute('SELECT substr(photo,1,4) FROM resource_profiles').fetchone()[0],b'RIFF')
        self.assertEqual(self.client.get('/r/'+key+'/photo.webp').status_code,404)
        page=self.client.get('/admin/ressources/'+key+'/fiche')
        self.assertEqual(page.status_code,200)
        self.assertIn('Présentation et documentation',page.get_data(as_text=True))
        with self.fixture.app.app_context():
            db=app.get_database()
            data.add('publish_profile','1')
            profiles.save(db,key,data,None);db.commit()
            self.assertEqual([row['label'] for row in profiles.public_projection(db,key)['specs']],['Puissance','Tension'])
        page=self.client.get('/r/'+key)
        self.assertEqual(page.status_code,200)
        self.assertIn('Atelier fictif',page.get_data(as_text=True))
        self.assertEqual(self.client.get('/r/'+key+'/photo.webp').mimetype,'image/webp')
        with self.assertRaises(ValueError):profiles.link('http://example.invalid/')

    def test_release_check_is_read_only_configurable_and_cached(self):
        import app
        calls=[]
        def agent(operation,payload):
            calls.append((operation,payload));return {'version':'2.19'}
        with self.fixture.app.app_context():
            db=app.get_database()
            self.assertEqual(update_preferences.options(db),(True,24))
            now=2_000_000_000
            self.assertEqual(update_preferences.discover(db,agent,automatic=True,periodic=True,now=now)['last_checked'],now)
            cached=update_preferences.discover(db,agent,automatic=True,periodic=True,now=now+3600)
            self.assertEqual(cached['last_checked'],now)
            self.assertTrue(cached['cached'])
            self.assertNotIn('cached',update_preferences.metadata(db))
            self.assertEqual(calls,[('discover',{})])
            update_preferences.remember(db,'update_check_enabled','0')
            db.commit()
            update_preferences.discover(db,agent,automatic=True,periodic=True,now=now+2*86400)
            self.assertEqual(len(calls),1)
            update_preferences.discover(db,agent,now=now+2*86400)
            self.assertEqual(len(calls),2)

    def test_appearance_forms_write_independent_preferences(self):
        import app
        path='/admin/reglages/affichage/enregistrer'
        self.assertEqual(self.client.get('/admin/reglages/affichage').status_code,200)
        with self.client.session_transaction() as session:csrf=session['evolution_csrf']
        def save(**values):
            return self.client.post(path,data={'evolution_csrf':csrf,**values})
        with self.fixture.app.app_context():
            db=app.get_database()
            app.write_setting(db,'online_header_tasks','0')
            app.write_setting(db,'attendance_reference','32')
            app.write_setting(db,'calendar_display_start','10:00')
            db.commit()
        self.assertEqual(save(display_card='theme',home_theme='dark',attendance_reference='1').status_code,302)
        self.assertEqual(save(display_card='attendance',attendance_reference='46',
            anonymous_visitor_color='#145566',openlab_attendance_show_decimals='1',home_theme='classic').status_code,302)
        with self.fixture.app.app_context():
            db=app.get_database()
            self.assertEqual(app.read_setting(db,'home_theme'),'dark')
            self.assertEqual(app.read_setting(db,'attendance_reference'),'46')
            self.assertEqual(app.read_setting(db,'online_header_tasks'),'0')
            self.assertEqual(app.read_setting(db,'calendar_display_start'),'10:00')
