import re
import json
from html import unescape
from unittest import TestCase
from xml.etree import ElementTree

from tests.test_families import FamilyTests
from app import write_setting
from territory_statistics import cache_reference


class Presentation(TestCase):
    def setUp(self):
        state=FamilyTests()
        state.setUp()
        self.addCleanup(state.doCleanups)
        self.state=state
        self.client=state.client
        self.db=state.db
        with self.db:
            write_setting(self.db,'setup_completed','1')
        self.assertEqual(state.f.login_admin().status_code,200)

    def csrf(self,response):
        return re.search(r'name="evolution_csrf"[^>]*value="([^"]+)"',response.text)[1]

    def test_select_search_save_and_remove_territories(self):
        path='/admin/reglages/structure/territoires'
        page=self.client.get(path)
        self.assertEqual(page.status_code,200)
        results=self.client.get(path+'/recherche?q=fougeres%20agglo').json
        self.assertEqual(results[0]['code'],'200072452')
        self.assertEqual(results[0]['departments'],['35'])
        self.assertEqual(self.client.get(path+'/recherche?q=COUESNON').json[0]['code'],'200070688')
        self.assertEqual(self.client.get(path+'/recherche?q=R').json,[])
        for codes in ('200072452 200070688 243500139','200072452 243500139'):
            response=self.client.post('/admin/statistiques/rayonnement/reglages',data={
                'evolution_csrf':self.csrf(page),'codes':codes,'action':'save'},follow_redirects=True)
            self.assertEqual(response.status_code,200)
            selected=json.loads(unescape(re.search(r'data-initial="([^"]+)"',response.text)[1]))
            self.assertEqual(selected[0]['name'],'CA Fougères Agglomération')
            stored=self.db.execute("SELECT value FROM app_settings WHERE key='territory_epci_codes'").fetchone()[0]
            self.assertEqual(stored,codes)
        self.assertNotIn('200070688',[item['code'] for item in selected])

    def test_svg_protects_small_numbers_and_has_metadata(self):
        polygon=[[[[-1,48],[0,48],[0,49],[-1,48]]]]
        territory={'name':'Intercommunalité fictive','polygons':polygon,
                   'towns':[{'code':'35001','name':'Commune fictive','polygons':polygon}]}
        with self.db:
            write_setting(self.db,'territory_epci_codes','200072452')
            cache_reference(self.db,{'200072452':territory,'catalogue':[['35001','Commune fictive',['35000'],'200072452']]},'2025-11-30')
            self.db.execute('UPDATE users SET city=?,postal_code=? WHERE id=?',('Commune fictive','35000',self.state.a))
        url='/admin/statistiques/rayonnement.svg?debut=2025-11-01&fin=2025-11-30&indicateur=people'
        zero=self.client.get(url)
        self.assertEqual(zero.mimetype,'image/svg+xml')
        with self.db:
            self.db.execute("INSERT INTO sessions(user_id,check_in,entry_method) VALUES(?,'2025-11-09T12:00:00+00:00','manual')",(self.state.a,))
        one=self.client.get(url)
        self.assertEqual(zero.data,one.data,'A single record must leave no trace in the export.')
        svg=ElementTree.fromstring(one.data)
        self.assertGreater(len(svg),8)
        for text in ('0–2','3–4','2025-11-01','Licence Ouverte','Commune fictive'):
            self.assertIn(text,one.text)
        for text in ('data-count','data-share','<script','foreignObject'):
            self.assertNotIn(text,one.text)

    def test_inherited_settings_unchanged_and_retention_by_treatment(self):
        with self.db:
            for key,value in {'family_responsible_age':'20','family_contact_autonomous':'either',
                'collection_notice_purposes':'Texte fictif à conserver.',
                'retention_contact_years':'7','retention_deletion_years':'0'}.items():write_setting(self.db,key,value)
        path='/admin/reglages/informations-collectees'
        page=self.client.get(path)
        self.assertIn('De 18 à 19 ans',page.text)
        self.assertIn('E-mail ou téléphone obligatoire',page.text)
        self.assertNotIn('Conserver les règles actuelles',page.text)
        self.assertIn('effacement des coordonnées (7 an(s))',page.text)
        response=self.client.post(path,data={
            'evolution_csrf':self.csrf(page),'city':'inherit','postal_code':'required','gender':'optional',
            'nationality':'optional','notice_purposes':'Texte fictif à conserver.',
            'notice_charter_url':'https://example.invalid/charte','notice_controller':'Association fictive',
            'notice_contact':'privacy@example.invalid','notice_url':'https://example.invalid/confidentialite'})
        self.assertEqual(response.status_code,302)
        from data_collection import configured_adult_contact, field_modes
        self.assertEqual(configured_adult_contact(self.db),'')
        self.assertEqual(field_modes(self.db)['city'],'required')
        self.assertEqual(field_modes(self.db,public=True)['city'],'optional')
        notice=self.client.get('/gestion-des-donnees')
        self.assertIn('Association fictive',notice.text)
        self.assertIn('https://example.invalid/charte',notice.text)
        self.assertIn('Texte fictif à conserver.',notice.text)
        self.assertIn('Effacement de l’e-mail et du téléphone : 7 an(s)',notice.text)
