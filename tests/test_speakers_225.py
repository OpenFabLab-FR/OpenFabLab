from unittest import TestCase

from tests.test_families import FamilyTests
from app import write_setting
from animation_organization import save, snapshot
from outbound_actions import public_catalogue, transaction


class Speakers(TestCase):
    def setUp(self):
        state=FamilyTests()
        state.setUp()
        self.addCleanup(state.doCleanups)
        self.fixture=state
        self.client=state.client
        with state.db:
            write_setting(state.db,'setup_completed','1')
            for user,first,last in ((state.a,'Éric','Démonstration'),(state.b,'Érika','Exemple'),(state.c,'Chloé','Fictive')):
                state.db.execute('UPDATE users SET first_name=?,last_name=? WHERE id=?',(first,last,user))

    def test_staff_search_returns_only_minimal_ordered_matches(self):
        path='/admin/animations/intervenants/recherche'
        self.assertEqual(self.client.get(path+'?q=eri').status_code,302)
        self.fixture.f.login_admin('8642')
        self.assertEqual(self.client.get(path+'?q=eri').status_code,302)
        with self.client.session_transaction() as session:
            session.clear()
        self.fixture.f.login_admin()
        response=self.client.get(path+'?q=eRI')
        self.assertEqual(response.headers['Cache-Control'],'private, no-store')
        self.assertEqual([item['name'] for item in response.json],['Éric Démonstration','Érika Exemple'])
        self.assertEqual(set(response.json[0]),{'code','name','detail'})
        self.assertEqual(self.client.get(path+'?q=demons').json[0]['name'],'Éric Démonstration')
        self.assertEqual(self.client.get(path+'?q=2003').json[0]['name'],'Chloé Fictive')
        self.assertEqual(self.client.get(path+'?q=e').json,[])
        for href in ('/admin/animations/nouveau',f'/admin/animations/{self.fixture.service}/modifier'):
            self.assertIn('data-speaker-picker',self.client.get(href).text)

    def test_picker_preserves_private_data_and_deduplicates(self):
        import re
        state=self.fixture
        with transaction(state.db):
            stored=save(state.db,state.service,'Inventaire fictif',[(state.a,None),(None,'Prestataire fictif')],'')
        self.fixture.f.login_admin()
        path=f'/admin/animations/{state.service}/modifier'
        page=self.client.get(path).text
        token=re.search(r'name="evolution_csrf" value="([^"]+)"',page)[1]
        self.assertIn('Éric Démonstration',page)
        def persist(codes, revision):
            response=self.client.post(path,data={
                'service_type':'animation','service_date': state.day,'start_time':'10:00','end_time':'12:00',
                'title':'Atelier fictif','description':'Description fictive','minimum_age':'0','expected_participants':'4',
                'evolution_csrf':token, 'organization_form':'1','internal_revision':revision,
                'internal_notes':'Inventaire fictif','internal_external':'Prestataire fictif','internal_codes':codes})
            self.assertEqual(response.status_code,302)
            return snapshot(state.db,state.service)
        updated=persist('2001 2002 2002 2003',stored['revision'])
        self.assertEqual([p['public_id'] for p in updated['speakers']],['2001','2002','2003',None])
        latest=persist('2001 2003',updated['revision'])
        self.assertEqual([p['public_id'] for p in latest['speakers']],['2001','2003',None])
        self.assertEqual(latest['notes'],'Inventaire fictif')
        reopened=self.client.get(path).text
        self.assertIn('Chloé Fictive',reopened)
        self.assertNotIn('Érika Exemple',reopened)
        catalogue=str(public_catalogue(state.db,'production'))
        self.assertNotIn('Prestataire fictif',catalogue)
        self.assertNotIn('Inventaire fictif',catalogue)
        self.assertEqual(state.db.execute('SELECT COUNT(*) from animation_bookings').fetchone()[0],0)
        self.assertEqual(state.db.execute('SELECT COUNT(*) from sessions').fetchone()[0],0)
