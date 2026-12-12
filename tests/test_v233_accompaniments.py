"""Regression checks for the shared directory and ordinary exchange workflow."""

import unittest

from accompaniments import row, save_project, save_structure, structure_reference
from accompaniments_reporting import dashboard, directory
from app import upsert_billing_client
from client_categories import import_registry
from tests import test_mcp_business_231 as mcp_fixture
from tests import test_v232_directory as ui_fixture


class SharedDirectory233(unittest.TestCase):
    def setUp(self):
        self.lab=ui_fixture.CommonDirectoryTests()
        self.lab.setUp()
        self.addCleanup(self.lab.doCleanups)
        self.db=self.lab.db

    def structure(self, **values):
        with self.db:
            return save_structure(self.db,dict(name=self.lab.fields['client_structure'],type_key='other_type',
                 billing_client_id=self.lab.client_id)|values)

    def test_historical_empty_link_uses_billing_without_writing_existing_data(self):
        key=self.structure()
        self.assertEqual(self.db.execute('SELECT count(*) FROM support_client_references').fetchone()[0],0)
        view=structure_reference(self.db,row(self.db,'structures',key),details=True)
        self.assertEqual((view['type_name'],view['address'],view['contact'],view['email']),
                         ('Artiste-auteur',self.lab.fields['address_line'],
                          self.lab.fields['client_contact'],self.lab.fields['email']))
        self.assertFalse(view['separate_address'])
        edit=self.lab.client.get(ui_fixture.BASE+f'/structure/{key}/modifier')
        self.assertEqual(edit.status_code,200)
        self.assertIn(self.lab.fields['address_line'],edit.text)
        self.assertIn(self.lab.fields['client_contact'],edit.text)
        self.assertNotRegex(edit.text,r'name="separate_address"[^>]+checked')
        self.assertEqual(directory(self.db,kind='artist_author_type')[0]['id'],key)
        self.assertEqual(row(self.db,'structures',key)['address'],'')
        with self.db:
            upsert_billing_client(self.db,self.lab.fields|{'address_line':'Adresse propre à un document'},self.lab.client_id)
        self.assertEqual(structure_reference(self.db,row(self.db,'structures',key))['address'],
                         self.lab.fields['address_line'])

    def test_legacy_conflict_keeps_both_values_until_explicit_choice(self):
        key=self.structure(city='Commune historique',address='Bâtiment fictif distinct')
        view=structure_reference(self.db,row(self.db,'structures',key),details=True)
        self.assertEqual(view['reference_conflicts']['city'],('Commune historique','Port-Louis'))
        self.assertEqual(view['address'],'Bâtiment fictif distinct')
        edit=self.lab.client.get(ui_fixture.BASE+f'/structure/{key}/modifier')
        self.assertIn('Coordonnées à vérifier',edit.text)
        data=dict(evolution_csrf=self.lab.csrf,revision=1,share_reference='1')
        saved=self.lab.client.post(ui_fixture.BASE+f'/structure/{key}/modifier',data=data)
        self.assertEqual(saved.status_code,302)
        self.assertEqual(structure_reference(self.db,row(self.db,'structures',key))['city'],'Port-Louis')
        self.assertEqual(row(self.db,'structures',key)['city'],'Commune historique')

    def test_new_link_becomes_shared_and_prefilled_project_validates_structure(self):
        created=self.lab.client.post(ui_fixture.BASE+'/structure/nouvelle',data=dict(
            name=self.lab.fields['client_structure'],billing_client_id=self.lab.client_id,evolution_csrf=self.lab.csrf))
        self.assertEqual(created.status_code,302)
        key=self.db.execute('SELECT structure_id FROM support_client_references').fetchone()[0]
        with self.db:
            p=save_project(self.db,dict(title='Projet fictif',started_on=str(self.lab.day)),key)
        base=ui_fixture.BASE+'/echange/nouveau'
        page=self.lab.client.get(base+f'?project_id={p}&structure_id={key}')
        self.assertIn(f'value="{p}" data-structure="{key}" selected',page.text)
        self.assertIn(self.lab.fields['client_structure'],page.text)
        self.assertNotRegex(page.text,r'value="selection"')
        self.assertEqual(self.lab.client.get(base+f'?project_id={p}&structure_id={key+1}').status_code,404)


class SupportTools233(unittest.TestCase):
    def setUp(self):
        self.lab=mcp_fixture.BusinessMCP()
        self.lab.setUp()
        self.addCleanup(self.lab.doCleanups)
        self.lab.settings(module_billing='1')

    def test_billing_access_is_explicit_and_exchange_summary_is_revision_safe(self):
        with self.lab.f.app.app_context(), self.lab.f.db() as db:
            import_registry(db,[dict(category_key='artist_example',name='Artiste-auteur',active=1,sort_order=50)])
            bill=upsert_billing_client(db,dict(client_contact='Contact fictif interne',client_structure='Ébénisterie démo',
                client_category='artist_example',address_line='9 voie fictive privée',postal_code='56290',
                city='Port-Louis',email='fixture@example.invalid',phone=''))
        search=dict(query='EBEN 56290',include_billing=True)
        self.assertEqual(self.lab.call('support_structures',**search)['code'],'PERMISSION')
        fields=dict(billing_client_id=bill,exchanged_on='2026-01-19',subject='Sollicitation fictive',
                    direction='received',summary='Résumé fictif',answer='Aide historique',result='Suite historique')
        self.assertEqual(self.lab.call('support_exchange_save',request_key='refuse',fields=fields)['code'],'PERMISSION')
        token=self.lab.f.configure((*self.lab.rights,'accompaniments.directory.link'),False)
        ident=token.split('_')[1]
        self.lab.settings(**{'mcp_approval_'+ident+'_support':'0'})
        def call(tool,**args):return self.lab.f.call(token,tool,**args)
        candidates=call('support_structures',**search)['billing_candidates']
        self.assertEqual(candidates,[dict(billing_client_id=bill,name='Ébénisterie démo',postal='56290',
                                         city='Port-Louis',type_key='artist_author_type')])
        first=call('support_exchange_save',request_key='first',fields=fields)
        self.assertEqual(first['status'],'applied',first)
        self.assertEqual(call('support_exchange_save',request_key='first',fields=fields),first)
        self.assertEqual(call('support_structures',**search)['billing_candidates'],[])
        key=first['record_id']
        updated=call('support_exchange_save',request_key='edit',fields={'id':key,'revision':1,'summary':'Résumé actualisé'})
        self.assertEqual(updated['status'],'applied',updated)
        call('support_exchange_save',request_key='edit2',fields={'id':key,'revision':2,'subject':'Objet actualisé'})
        period=dict(from_date='2026-01-01',to_date='2026-01-31')
        exchange=call('support_exchanges',**period)['exchanges'][0]
        self.assertEqual((exchange['summary'],exchange['answer'],exchange['result']),
                         ('Résumé actualisé','Aide historique','Suite historique'))
        self.assertEqual(call('support_internal_report',**period)['counts']['received'],1)
        with self.lab.f.app.app_context():
            db=self.lab.f.db()
            self.assertEqual(len(directory(db)),1)
            self.assertEqual(dashboard(db,'2026-01-01','2026-01-31')['counts']['structures'],1)
