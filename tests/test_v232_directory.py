import sqlite3
import unittest
from unittest.mock import patch
from datetime import timedelta

from app import upsert_billing_client, write_setting
from accompaniments import row, save_project, save_structure, save_exchange
from accompaniments_reporting import directory, dashboard
from client_categories import import_registry
from outbound_actions import transaction
from tests.test_v231_summary import Summary

BASE='/admin/activites/accompagnements'


class CommonDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=Summary()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.client,self.db=self.fixture.client,self.fixture.db
        self.day=self.fixture.day
        with self.db:
            write_setting(self.db,'module_billing','1')
            import_registry(self.db,[dict(category_key='artist_example',name='Artiste-auteur',active=1,sort_order=50)])
            self.fields=dict(client_contact='Contact fictif',client_structure='Ébénisterie fictive',
                client_category='artist_example',address_line='10 voie de démonstration',
                postal_code='56290',city='Port-Louis',email='fixture@example.invalid',phone='')
            self.client_id=upsert_billing_client(self.db,self.fields)
        self.csrf=self.token()

    def test_private_followup_summary_and_completion(self):
        with self.db:
            sid=save_structure(self.db,dict(name='Atelier fictif',type_key='other_type'))
            values=dict(structure_id=sid,exchanged_on=str(self.day),direction='received',channel_key='phone',
                        subject='Question',next_action='Relance fictive',due=str(self.day))
            key=save_exchange(self.db,values,categories=[])
        self.assertIn('Relance fictive',self.client.get('/admin').get_data(as_text=True))
        with self.db:
            self.db.execute('UPDATE support_followups SET done=1 WHERE exchange_id=?',(key,))
        self.assertNotIn('Relance fictive',self.client.get('/admin').get_data(as_text=True))

    def token(self):
        with self.client.session_transaction() as state:return state['evolution_csrf']

    def post(self, **fields):
        return self.client.post(BASE+'/echange/nouveau',data={'exchanged_on':str(self.day),
            'subject':'Essai fictif','evolution_csrf':self.csrf}|fields)

    def test_search_and_use_client_then_update_reference_without_overwriting_address_snapshot(self):
        seen=self.client.get(BASE+'/structures/suggestions?q=EBENIST%2056290').json['items']
        self.assertEqual(len(seen),1)
        self.assertEqual((seen[0]['key'],seen[0]['kind']),(f'c:{self.client_id}','Artiste-auteur'))
        self.assertNotIn('fixture@example.invalid',str(seen))
        saved=self.post(client_ref=self.client_id,summary='Le besoin et la suite.',channel_key='social_media')
        self.assertEqual(saved.status_code,302)
        sid=self.db.execute('SELECT structure_id FROM support_client_references').fetchone()[0]
        self.assertEqual(self.db.execute('SELECT summary FROM support_exchange_details').fetchone()[0],'Le besoin et la suite.')
        self.assertEqual(directory(self.db,'port 56290')[0]['type_name'],'Artiste-auteur')
        self.assertEqual([x['key'] for x in self.client.get(BASE+'/structures/suggestions?q=ebenist').json['items']],[f's:{sid}'])
        with self.db:
            upsert_billing_client(self.db,self.fields|{'address_line':'Adresse propre à un devis'},self.client_id)
            self.assertEqual(self.db.execute('SELECT address_line FROM billing_clients WHERE id=?',(self.client_id,)).fetchone()[0],
                self.fields['address_line'])
            upsert_billing_client(self.db,self.fields|{'client_structure':'Nom volontairement actualisé'},
                                  self.client_id,directory_edit=True)
        self.assertIn('Nom volontairement actualisé',self.client.get(BASE+f'/structure/{sid}').text)
        self.assertEqual(row(self.db,'structures',sid)['name'],'Ébénisterie fictive')

    def test_quick_name_only_with_project_and_rollback_on_otherwise_invalid_exchange(self):
        refused=self.post(structure_source='new',quick_name='Nouvelle structure fictive',new_project='Projet A',
                          subject='')
        self.assertEqual(refused.status_code,400)
        self.assertFalse(directory(self.db,'nouvelle'))
        self.assertFalse(self.db.execute('SELECT 1 FROM support_projects').fetchone())
        ok=self.post(structure_source='new',quick_name='Nouvelle structure fictive',new_project='Projet A')
        self.assertEqual(ok.status_code,302)
        linked=self.db.execute('SELECT e.project_id,p.title FROM support_exchanges e JOIN support_projects p ON p.id=e.project_id').fetchone()
        self.assertEqual(linked['title'],'Projet A')
        duplicate=self.post(structure_source='new',quick_name='Nouvélle structure fictive')
        self.assertEqual(duplicate.status_code,400)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM support_structures').fetchone()[0],1)

    def test_separate_address_and_no_unrequested_legacy_merge(self):
        with self.db:
            sid=save_structure(self.db,dict(name='Ancienne référence',type_key='business',billing_client_id=self.client_id,
                address='Atelier distinct',city='Commune historique',contact='Ancien contact'))
        self.assertEqual(directory(self.db)[0]['name'],'Ancienne référence')
        page=self.client.post(BASE+f'/structure/{sid}/modifier',data=dict(evolution_csrf=self.csrf,
            name='Ancienne référence',type_key='business',billing_client_id=self.client_id,share_reference='1',separate_address='1',
            address='Atelier distinct',city='Commune historique',contact='Ancien contact',revision=1))
        self.assertEqual(page.status_code,302)
        effective=directory(self.db)[0]
        self.assertEqual((effective['name'],effective['address'],effective['city']),
            ('Ébénisterie fictive','Atelier distinct','Commune historique'))
        self.assertEqual(row(self.db,'structures',sid)['contact'],'Ancien contact')

    def test_permission_and_shared_commune_catalogue(self):
        from territory_statistics import cache_reference
        with self.db:
            cache_reference(self.db,{'catalogue':[['56181','Port-Louis',['56290'],'200042174']]},'2026-01-01')
        with patch('app.load_communes_by_postal_code',side_effect=AssertionError('no network')):
            self.assertEqual(self.client.get('/admin/api/communes?code_postal=56290').json['communes'],['Port-Louis'])
        self.assertEqual(self.client.get(BASE+'/communes?q=Port-Louis&postal=56290').json['items'][0]['name'],'Port-Louis')
        with self.client.session_transaction() as session:session['access_role']='moderator'
        self.assertNotEqual(self.client.get(BASE+'/structures/suggestions?q=ebenist').status_code,200)
        self.assertNotEqual(self.post(client_ref=self.client_id).status_code,200)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM support_structures').fetchone()[0],0)

    def test_actual_summary_windows_exclude_previous_exchanges_but_keep_ongoing_old_projects(self):
        with self.db:
            sid=save_structure(self.db,dict(name='Atelier fictif',type_key='association'))
            last_year=str(self.day.replace(month=1,day=1)-timedelta(days=1))
            save_project(self.db,dict(title='Projet toujours ouvert',started_on=last_year),sid)
            save_exchange(self.db,dict(structure_id=sid,exchanged_on=last_year,subject='Sollicitation historique',direction='received'))
            for direction in ('received','response','initiative','unclassified'):
                save_exchange(self.db,dict(structure_id=sid,exchanged_on=str(self.day),subject='Échange '+direction,direction=direction))
        from admin_summary import build
        from app import load_modules
        with self.fixture.f.app.test_request_context('/admin'):
            result=build(self.db,load_modules(self.db),'admin')['support']
        self.assertEqual((result['structures'],result['received'],result['ongoing'],len(result['exchanges'])),(1,1,1,3))
        self.assertEqual(dashboard(self.db,str(self.day),str(self.day))['counts']['received'],1)
