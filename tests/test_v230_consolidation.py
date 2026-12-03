import csv
import io
from datetime import date
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
from zipfile import ZipFile

from app import write_setting
from report_territory import protected_map, vector_map, docx_map
from technical_diagnostic import archive, report
from territory_statistics import cache_reference, coarse, default_periods, diffusion_range, share_band
from tests import test_families


class Consolidation(unittest.TestCase):
    def setUp(self):
        state=test_families.FamilyTests()
        state.setUp()
        self.addCleanup(state.doCleanups)
        self.state,self.client,self.db=state,state.client,state.db
        with self.db:
            write_setting(self.db,'setup_completed','1')
        self.assertEqual(state.f.login_admin().status_code,200)

    def csrf(self):
        with self.client.session_transaction() as state:
            return state['evolution_csrf']

    def test_exact_colour_boundaries_and_separate_disclosure_policies(self):
        self.assertEqual([share_band(i,1000) for i in [0,1,19,20,49,50,99,100,199,200,399,400]],
                         [0,1,1,2,2,3,3,4,4,5,5,6])
        self.assertEqual([share_band(49,998),share_band(50,999)],[2,3])
        self.assertEqual([diffusion_range(i) for i in range(7)],[None,None,None,[3,4],[3,4],[5,9],[5,9]])
        self.assertEqual([coarse(i) for i in range(7)],[None,None,None,None,None,[5,9],[5,9]])

    def test_new_accounts_default_and_dynamic_all_period(self):
        with self.db:
            self.db.execute("UPDATE users SET created_at='2025-01-03T23:30:00+00:00',created_source='admin',active=0 WHERE id=?",
                            (self.state.a,))
        self.assertEqual(default_periods(self.db)['tout'][0],'2025-01-04')
        path='/admin/statistiques/rayonnement'
        page=self.client.get(path)
        self.assertEqual(page.status_code,200)
        self.assertIn('value="created" selected',page.text)
        self.assertIn('value="2025-01-04"',page.text)
        from territory_statistics import aggregate
        interval=('2025-01-04','2025-01-05')
        self.assertEqual(aggregate(self.db,'created',*interval)['total'],1)
        self.assertEqual(aggregate(self.db,'people',*interval)['total'],0)
        self.assertIn('value="2025-02-01"',self.client.get(path+'?debut=2025-02-01&fin=2025-02-02').text)

    def test_registered_counts_include_all_origins_but_not_undated_in_a_fixed_period(self):
        from activity_metrics import figures
        from territory_statistics import aggregate
        polygon=[[[[-1,48],[0,48],[0,49],[-1,48]]]]
        epci='200072452'
        towns=[dict(code='35001',name='Val fictif',polygons=polygon),dict(code='35002',name='Bois fictif',polygons=polygon)]
        people=self.state.people
        self.assertEqual(len(people),7)
        with self.db:
            self.db.execute('DELETE FROM users WHERE id NOT IN (?,?,?,?,?,?,?)',people)
            write_setting(self.db,'territory_epci_codes',epci)
            cache_reference(self.db,{epci:dict(name='Territoire fictif',polygons=polygon,towns=towns),
                'catalogue':[[x['code'],x['name'],['35001'],epci] for x in towns]},'2025-12-01')
            for key,source,stamp,city,category,active in zip(people,
                ['historical','historical','admin','kiosk','online','import','historical'],
                ['2024-12-21','','2025-11-01T10:00:00+00:00','2025-11-02T10:00:00+00:00','2025-11-03T10:00:00+00:00','2025-11-04','2025-11-04'],
                ['Val fictif','Val fictif','Val fictif','Bois fictif','Nom introuvable','','Val fictif'],
                ['volunteer','volunteer','user','user','user','user','user'],[0,1,1,1,1,1,1]):
                self.db.execute('UPDATE users SET created_source=?,created_at=?,city=?,category=?,active=? WHERE id=?',(source,stamp,city,category,active,key))
            gone=people[-1]
            self.db.execute("INSERT INTO sessions(user_id,check_in,entry_method) VALUES(?,'2025-11-08T10:00:00+00:00','manual')",(gone,))
            self.db.execute('DELETE FROM users WHERE id=?',(gone,))
        self.assertEqual(default_periods(self.db)['tout'][0],'2024-12-21')
        interval=('2025-01-01','2025-12-31')
        self.assertEqual(figures(self.db,*interval)['new_accounts'],3)
        self.assertEqual(aggregate(self.db,'created',*interval)['total'],4)
        data=aggregate(self.db,'created',*interval,with_geometry=True,all_accounts=True)
        self.assertEqual((data['total'],data['referenced'],data['filled_percent']),(6,2,83.3))
        self.assertEqual({r['code']:r['count'] for r in data['territories']},{epci:4,'other':0,'unresolved':1,'blank':1})
        self.assertEqual({r['name']:r['count'] for r in data['communes']},{'Val fictif':3,'Bois fictif':1})
        self.assertEqual({r['name']:r['share'] for r in data['geo']['commune']},{'Val fictif':50.0,'Bois fictif':16.7})
        self.assertEqual(aggregate(self.db,'created',*interval,'volunteer')['total'],0)
        self.assertEqual(aggregate(self.db,'created',*interval,'volunteer',all_accounts=True)['total'],2)
        self.assertEqual(aggregate(self.db,'created','2024-12-21','2024-12-21')['total'],1)
        path='/admin/statistiques/rayonnement'
        html=self.client.get(path).text
        self.assertIn('rayonnement.csv?',html)
        self.assertIn('periode=tout',html)
        csv_export=self.client.get(path+'.csv?periode=tout').text
        self.assertIn('Val fictif;3–4',csv_export)
        self.assertNotIn('Bois fictif',csv_export)
        self.assertNotIn('Val fictif',self.client.get(path+'.csv?debut=2025-01-01&fin=2025-12-31').text)
        svg=self.client.get(path+'.svg?periode=tout')
        self.assertEqual(svg.mimetype,'image/svg+xml')
        self.assertIn('Tout le répertoire',svg.text)

    def test_three_then_six_without_truncating_csv_and_legacy_view(self):
        with self.db:
            for i in range(1,8):
                self.db.execute("""INSERT INTO fablab_services(service_type,title,service_date,created_at,updated_at)
                  VALUES('animation',?,'2025-01-07','2025-01-01','2025-01-01')""",(f'Atelier fictif {i}',))
        path='/admin/statistiques/bilans'
        dates='debut=2025-01-01&fin=2025-01-31&reference_debut=2024-01-01&reference_fin=2024-01-31'
        old=self.client.get(path+'?vue=benevoles&'+dates)
        self.assertEqual(old.status_code,302)
        self.assertIn('vue=synthese',old.location)
        self.assertIn('debut=2025-01-01',old.location)
        for count,extra in [(3,''),(6,'&afficher=6'),(7,'&afficher=9')]:
            page=self.client.get(path+'?vue=animations&'+dates+extra)
            self.assertEqual(page.status_code,200)
            self.assertEqual(page.text.count('class="ofl-stat-event"'),count)
            self.assertEqual('#ofl-stat-animation-' in page.text,count<7)
        export=self.client.get(path+'.csv?vue=animations&'+dates+'&afficher=3')
        self.assertEqual(export.mimetype,'text/csv')
        self.assertIn('Atelier fictif 7',export.text)

    def test_volunteer_export_uses_distinct_existing_animations(self):
        with self.db:
            self.db.execute("UPDATE users SET category='volunteer' WHERE id=?",(self.state.a,))
            sid=self.db.execute("""INSERT INTO fablab_services(service_type,title,service_date,created_at,updated_at)
              VALUES('animation','Atelier fictif','2025-01-07','2025-01-01','2025-01-01')""").lastrowid
            self.db.execute("INSERT INTO animation_speakers VALUES(?,?,?,?)",(sid,1,self.state.a,None))
        export=self.client.get('/admin/exports/benevoles.csv')
        rows=list(csv.reader(io.StringIO(export.text.removeprefix('\ufeff')),delimiter=';'))
        column=rows[0].index('Animations associées')
        self.assertEqual(rows[1][column],'1')
        self.assertNotIn('Animations associées',self.client.get('/admin/exports/usagers.csv').text)

    def test_annual_sections_and_existing_draft_when_billing_off(self):
        with self.db:
            write_setting(self.db,'module_billing','0')
            self.db.execute("""INSERT INTO annual_activity_reports (year,introduction,additional_notes,created_at,updated_at)
               VALUES(2025,'Contenu initial fictif','Note conservée','2025-01-01','2025-01-01')""")
        path='/admin/rapport-activite/2025/modifier'
        self.assertIn('Contenu initial fictif',self.client.get(path).text)
        self.assertEqual(self.client.post(path,data={'introduction':'Ne pas sauver'}).status_code,400)
        self.assertEqual(self.client.post(path,data={'evolution_csrf':self.csrf(),'annual_report_section_picker':'1',
            'report_section':'billing','introduction':'Contenu modifié par l’équipe'}).status_code,302)
        note=self.db.execute('SELECT additional_notes FROM annual_activity_reports WHERE year=2025').fetchone()[0]
        self.assertEqual(note,'Note conservée')
        exports=self.client.get('/admin/frequentation/exports?year=2025')
        self.assertIn('/admin/frequentation/exports/rapport/2025/modifier',exports.text)
        self.assertTrue(self.client.get('/admin/rapport-activite/2025.pdf').data.startswith(b'%PDF'))
        with ZipFile(io.BytesIO(self.client.get('/admin/rapport-activite/2025.docx').data)) as z:
            xml=z.read('word/document.xml').decode()
            self.assertIn('Note conservée',xml)
            self.assertNotIn('Montant des factures',xml)

    def test_vector_and_docx_map_only_use_band_data(self):
        polygon=[[[[-1,48],[0,48],[0,49],[-1,48]]]]
        territory={'name':'Intercommunalité fictive','polygons':polygon,
                   'towns':[{'code':'35001','name':'Commune fictive','polygons':polygon}]}
        with self.db:
            write_setting(self.db,'territory_epci_codes','200072452')
            cache_reference(self.db,{'200072452':territory,'catalogue':[['35001','Commune fictive',['35000'],'200072452']]},'2025-11-30')
            self.db.execute('UPDATE users SET city=?,postal_code=? WHERE id=?',('Commune fictive','35000',self.state.a))
            self.db.execute("INSERT INTO sessions(user_id,check_in,entry_method) VALUES(?,'2025-11-09T12:00:00+00:00','manual')",(self.state.a,))
        area=protected_map(self.db,dict(selected_first='2025-11-09',selected_last='2025-11-09',period='Fictif'),2025)
        self.assertEqual(area['shapes'][0]['band'],0)
        self.assertEqual(set(area['shapes'][0]),{'name','path','main','band'})
        self.assertEqual([p['name'] for p in area['labels']],['Commune fictive'])
        self.assertTrue(all(set(label)=={'name','x','y'} for label in area['labels']))
        with self.db:
            self.db.execute("DELETE FROM sessions WHERE user_id=?",(self.state.a,))
        no_visits=protected_map(self.db,dict(selected_first='2025-11-09',selected_last='2025-11-09',period='Fictif'),2025)
        self.assertEqual(no_visits['labels'],area['labels'])
        self.assertEqual(no_visits['shapes'],area['shapes'])
        self.assertGreater(len(vector_map(area,450).contents),1)
        self.assertEqual(docx_map(area).read(8),b'\x89PNG\r\n\x1a\n')

    def test_unsaved_annual_report_download_names_and_saved_options(self):
        from annual_sections import build
        from app import load_statistics
        year=2025
        path='/admin/frequentation/exports/rapport/2025'
        page=self.client.get('/admin/frequentation/exports?year=2025').text
        for suffix in ('/modifier','.pdf','.docx'):self.assertIn(path+suffix,page)
        self.assertNotIn(path+'.pdf',self.client.get('/admin/frequentation/exports?year=total').text)
        with mock.patch('family_model.local_day',return_value=date(2026,12,3)):
            for ext in ('pdf','docx'):
                response=self.client.get(path+'.'+ext)
                self.assertEqual(response.status_code,200)
                self.assertIn('20261203_RapportActivite2025.'+ext,response.headers['Content-Disposition'])
        self.assertIsNone(self.db.execute('SELECT 1 FROM annual_activity_reports WHERE year=?',(year,)).fetchone())
        with mock.patch('activity_metrics.figures',return_value=dict(identified=20,anonymous=10,total_visits=30,people=6,new_accounts=5,presence_minutes=66486)):
            section=build(self.db,load_statistics(self.db,year),year,{'frequency':True,'support':True})
            self.assertEqual(section['sections']['frequency'][-1],('Temps de présence','1\u00a0108 h 06 min'))
            self.assertEqual(section['sections']['support'][0][1],None)

    def test_diagnostic_no_personal_or_runtime_values_leak(self):
        marker='secret-fixture@example.invalid'
        with self.db:
            write_setting(self.db,'reservation_wordpress_url','https://example.invalid/'+marker)
            write_setting(self.db,'automatic_backup_last_error',marker)
            write_setting(self.db,'reservation_plugin_production',marker)
        with TemporaryDirectory() as name:
            path=Path(name).resolve()
            value=report(database=path/'base.db',db=self.db,app_version='2.30',
                         agent_status={'phase':'migration','result':marker,'code':marker,'confirmation':marker,
                                       'events':[{'phase':marker,'code':marker},{'phase':'migration','code':marker}]})
            z=ZipFile(io.BytesIO(archive(value)))
            self.addCleanup(z.close)
            self.assertEqual(set(z.namelist()),{'LIRE.txt','diagnostic.json'})
            for member in z.namelist():
                self.assertNotIn(marker.encode(),z.read(member))
                self.assertNotIn(name.encode(),z.read(member))
            self.assertEqual(report(database=path/'absente.db')['sqlite']['etat'],'indisponible')
            standalone=path/'base-fictive.db'
            with sqlite3.connect(standalone) as db:
                db.execute('PRAGMA user_version=33')
                db.execute('CREATE TABLE app_settings(key TEXT,value TEXT)')
                db.execute('INSERT INTO app_settings VALUES(?,?)',('password',marker))
            db.close()
            result=report(database=standalone)
            self.assertEqual((result['sqlite']['schema'],result['sqlite']['integrite'],result['sqlite']['cles_etrangeres']),(33,'ok','ok'))
            (path/'base-fictive.db-wal').touch()
            self.assertEqual(report(database=standalone)['sqlite'],{'etat':'non_lue_journal_present'})
        self.assertEqual(self.client.get('/admin/reglages/donnees/diagnostic-technique.zip').mimetype,'application/zip')

    def test_moderator_can_change_only_winter_options(self):
        url='/admin/themes'
        with self.client.session_transaction() as state:
            state['access_role']='moderator'
        self.assertIn('name="winter_intensity"',self.client.get(url).text)
        self.assertEqual(self.client.post(url,data={'home_theme':'christmas'}).status_code,400)
        self.assertEqual(self.client.post(url,data={'evolution_csrf':self.csrf(),'home_theme':'christmas',
            'winter_present':'1','winter_intensity':'light','retention_deletion_years':'99'}).status_code,302)
        from family_model import setting
        self.assertEqual((setting(self.db,'winter_intensity'),setting(self.db,'winter_motion')),('light','0'))
        self.assertNotEqual(setting(self.db,'retention_deletion_years'),'99')
