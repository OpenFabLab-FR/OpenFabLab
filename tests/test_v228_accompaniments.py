"""Use fictional organizations, no external communications or live records."""
import unittest
from unittest.mock import patch
from datetime import date
from io import BytesIO
import sqlite3

import accompaniments as core
from accompaniments_reporting import dashboard,diffusion,directory
from outbound_actions import transaction
import territory_statistics
from tests import test_animation_slots
from tests import test_openfablab_mcp

BASE='/admin/activites/accompagnements'


class AccompanimentTests(unittest.TestCase):
    def setUp(self):
        self.f=test_animation_slots.AnimationSlotTests()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)
        self.f.login_admin()
        self.date=patch('accompaniments.local_day',return_value=date(2027,1,1))
        self.date.start()
        self.addCleanup(self.date.stop)

    def structure(self,db,name='Établissement fictif',**kwargs):
        return core.save_structure(db,dict(name=name,type_key='business',**kwargs))

    def exchange(self,db,sid,exchanged_on='2026-03-19',category=(),**kwargs):
        values=dict(structure_id=sid,exchanged_on=exchanged_on,channel_key='phone',
                    subject='Appel de démonstration')|kwargs
        return core.save_exchange(db,values,categories=category)

    def test_multiple_calls_and_projects_without_fabricated_time_or_counts(self):
        with self.f.database() as db,transaction(db):
            user_count=db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
            sid=self.structure(db)
            first=self.exchange(db,sid,category=['advice','prototype'])
            self.exchange(db,sid,exchanged_on='2026-04-04',direction='follow_up',minutes='0',category=['prototype'])
            self.assertIsNone(core.row(db,'exchanges',first)['minutes'])
            self.assertIsNone(core.row(db,'exchanges',first)['project_id'])
            project=core.save_project(db,dict(title='Étude fictive',started_on='2026-02-01'),sid)
            core.attach(db,first,project,1)
            row=core.row(db,'exchanges',first)
            self.assertEqual((row['exchanged_on'],row['subject']),('2026-03-19','Appel de démonstration'))
            self.exchange(db,sid,exchanged_on='2026-04-05',project_id=project,minutes='20')
            self.exchange(db,sid,exchanged_on='2026-04-15',new_project='Deuxième projet')
            core.save_project(db,dict(title='Étude fictive',started_on='2026-02-01',closed_on='2026-05-01',state='done',revision=1),sid,project)
            referral=core.save_project(db,dict(title='Orientation fictive',started_on='2026-04-01',closed_on='2026-04-03',state='referred'),sid)
            report=dashboard(db,'2026-03-01','2026-04-30')
            self.assertEqual(report['counts'],dict(structures=1,solicited=1,businesses=1,new=1,received=3,
                exchanges=4,opened=2,helped=2,ongoing=1,done=0,minutes=20,timed=2,located=0))
            self.assertEqual(sum(report['categories'].values()),3)
            self.assertEqual(dashboard(db,'2026-05-01','2026-05-31')['counts']['done'],1)
            self.assertNotIn(referral,{core.row(db,'exchanges',e['id'])['project_id'] for e in report['exchanges']})
            self.assertIsNone(dashboard(db,'2026-03-19','2026-03-19')['counts']['minutes'])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0],user_count)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM animation_bookings').fetchone()[0],0)
            self.assertIsNone(diffusion(report)['counts']['structures'])

    def test_taxonomy_and_accent_search_do_not_merge_structures(self):
        with self.f.database() as db,transaction(db):
            a=self.structure(db,'Ébénisterie Fictive')
            alias=self.structure(db,'Ebénisterie Fictive',city='Autreville')
            self.assertNotEqual(a,alias)
            self.assertEqual(len(directory(db,'EBENIST')),2)
            key=self.exchange(db,a,category=['advice'])
            core.save_taxonomy(db,dict(kind='category',key='advice',name='Conseil atelier',position=14,active='0'))
            self.assertEqual(core.assigned(db,'exchange',key),['advice'])
            self.assertEqual(dashboard(db,'2026-03-01','2026-04-30')['categories'],{'Conseil atelier':1})
        with self.f.database() as db:
            with self.assertRaises(ValueError),transaction(db):
                self.exchange(db,a,category=['advice'])

    def test_isolated_geography_does_not_infer_verified_points(self):
        # A fictitious geographic fixture tests mechanisms; not published data.
        with self.f.database() as db,transaction(db):
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('territory_epci_codes','400000111')")
            polygons=[[[[-2,48],[-1,48],[-1,49],[-2,49],[-2,48]]]]
            territory_statistics.cache_reference(db,{
                'catalogue':[['35001','Ville Fictive',['35000'],'400000111']],
                '400000111':dict(name='EPCI fictif',polygons=polygons,towns=[
                    dict(code='35001',name='Ville Fictive',polygons=polygons),
                    dict(code='35002',name='Sans échange',polygons=polygons)]),
            },'2026-01-01')
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('support_precise_locations','1')")
            commune=self.structure(db,'Localisation communale',city='VILLE FICTIVE',postal='35000')
            point=self.structure(db,'Site pro fictif',city='Ville Fictive',postal='35000',address='1 voie exemple',
                                 lat='48.4',lon='-1.6',verified_site='1')
            unknown=self.structure(db,'Structure non localisée')
            for key in (commune,point,unknown): self.exchange(db,key)
            report=dashboard(db,'2026-01-01','2026-12-31',with_map=True,precise=True)
            self.assertEqual((report['counts']['located'],report['territories']['unknown']),(2,1))
            self.assertEqual(report['geo']['pins'][0]['ids'],[point])
            self.assertEqual(next(r['count'] for r in report['geo']['commune'] if r['code']=='35002'),0)
            self.assertNotIn('Ville Fictive',str(diffusion(report)))
            self.assertEqual(dashboard(db,'2026-01-01','2026-12-31',with_map=True)['geo']['pins'],[])

    def test_routes_access_and_spreadsheet_injection_protection(self):
        c=self.f.client
        self.assertEqual(c.get(BASE).status_code,404)
        with self.f.database() as db,transaction(db):
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('module_accompaniments','1')")
            sid=self.structure(db,'=Exemple',contact='contact-secret@example.invalid',notes='Note non exportée')
            other=core.save_structure(db,dict(name='Association fictive',type_key='association'))
            self.exchange(db,sid,subject='=1+1',notes='Note interne')
            self.exchange(db,other,subject='Hors périmètre')
        html=c.get(BASE+'?debut=2026-01-01&fin=2026-12-31')
        self.assertEqual(html.status_code,200)
        self.assertIn('text/html',html.content_type)
        self.assertIn('Bilan descriptif',html.get_data(as_text=True))
        self.assertEqual(html.get_data(as_text=True).count('class="support-definition"'),4)
        for suffix in ('/structures',f'/structure/{sid}',f'/echange/nouveau?structure_id={sid}',
                       f'/structure/{sid}/projet/nouveau','/categories','/cartographie','/synthese'):
            self.assertEqual(c.get(BASE+suffix).status_code,200,suffix)
        response=c.get(BASE+'/export/exchanges.csv?debut=2026-01-01&fin=2026-12-31&type=business')
        content=response.get_data(as_text=True)
        self.assertEqual(response.status_code,200)
        self.assertIn("'=1+1",content)
        self.assertIn('no-store',response.headers['Cache-Control'])
        for phrase in ('Hors périmètre','Note interne','contact-secret'):self.assertNotIn(phrase,content)
        self.assertEqual(c.post(BASE+'/echange/nouveau',data={}).status_code,400)
        with c.session_transaction() as session:session['access_role']='moderator'
        self.assertIn(c.get(BASE).status_code,(302,403))
        self.assertIn(c.get(BASE+'/export/exchanges.csv').status_code,(302,403))
        with self.f.database() as db,transaction(db):
            db.execute("UPDATE app_settings SET value='0' WHERE key='module_accompaniments'")
            self.assertEqual(db.execute('SELECT COUNT(*) FROM support_exchanges').fetchone()[0],2)

    def test_existing_billing_client_explicitly_links_without_changing_client(self):
        with self.f.database() as db,transaction(db):
            key=db.execute("""INSERT INTO billing_clients(contact_name,contact_name_normalized,structure_name,
                 address_line,postal_code,city,created_at,updated_at) VALUES('Contact fictif','contact fictif',
                 'Structure fictive','adresse fictive','12345','Ville Fictive','2026-01-01','2026-01-01')""").lastrowid
            sid=self.structure(db,'Structure fictive',billing_client_id=key)
            self.exchange(db,sid)
            self.assertEqual(core.row(db,'structures',sid)['billing_client_id'],key)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM billing_clients').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM billing_records').fetchone()[0],0)

    def test_replacement_does_not_duplicate_projects_or_exchanges(self):
        with self.f.database() as db,transaction(db):
            sid=self.structure(db)
            project=core.save_project(db,dict(title='Projet fictif',started_on='2026-03-01'),sid,categories=['advice','prototype'])
            exchange=self.exchange(db,sid,category=['advice','prototype'],project_id=project,minutes='20')
            with self.assertRaisesRegex(ValueError,'est utilisée'):
                core.manage_taxonomy(db,dict(key='advice',manage='delete',confirmed='1'))
            with self.assertRaisesRegex(ValueError,'nombre d’utilisations'):
                core.manage_taxonomy(db,dict(key='advice',manage='replace',replacement='prototype',uses='1',confirmed='1'))
            core.manage_taxonomy(db,dict(key='advice',manage='replace',replacement='prototype',uses='2',confirmed='1'))
            self.assertEqual(core.assigned(db,'project',project),['prototype'])
            self.assertEqual(core.assigned(db,'exchange',exchange),['prototype'])
            self.assertEqual(core.row(db,'exchanges',exchange)['minutes'],20)
            self.assertEqual(tuple(db.execute("SELECT source_key,replacement_key,uses FROM support_taxonomy_events WHERE action='replace'").fetchone()),('advice','prototype',2))

    def test_in_year_mcp_snapshot_is_immutable_and_requires_enough_sites(self):
        from accompaniments_reporting import release_current_year, mcp_year
        from openfablab_mcp import Refused
        with self.f.database() as db,transaction(db),patch('family_model.local_day',return_value=date(2026,6,2)):
            with self.assertRaisesRegex(ValueError,'Effectif insuffisant'):release_current_year(db)
            for idx in range(5):
                sid=self.structure(db,f'Organisation privée {idx}')
                self.exchange(db,sid,subject=f'Objet interne {idx}')
            release_current_year(db)
            value=mcp_year(db,2026)
            self.assertEqual(value['reference_date'],'2026-05-31')
            self.assertEqual(set(value['counts']),{'structures','received','helped'})
            self.assertIsNone(value['counts']['helped'])
            self.assertNotIn('Objet interne',str(value))
            self.exchange(db,self.structure(db,'Organisation fictive suivante'))
            self.assertEqual(mcp_year(db,2026),value)
            with self.assertRaisesRegex(Refused,'périmètre figé'):mcp_year(db,2026,True)
            with self.assertRaisesRegex(ValueError,'déjà disponible'):release_current_year(db)

    def test_summary_shortcuts_follow_module_and_role(self):
        c=self.f.client
        with self.f.database() as db,transaction(db):
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('module_accompaniments','1')")
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('setup_completed','1')")
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('module_public_reservations','1')")
        html=c.get('/admin').get_data(as_text=True)
        self.assertIn('Suivi des accompagnements',html)
        with c.session_transaction() as session:session['access_role']='moderator'
        self.assertNotIn('Suivi des accompagnements',c.get('/admin').get_data(as_text=True))
        with c.session_transaction() as session:session['access_role']='admin'
        with self.f.database() as db,transaction(db):
            db.execute("UPDATE app_settings SET value='0' WHERE key='module_accompaniments'")
        html=c.get('/admin').get_data(as_text=True)
        self.assertNotIn('Suivi des accompagnements',html)
        self.assertTrue('Suivi des réservations' in html)

    def test_photograph_is_private_reencoded_and_in_database_backup(self):
        from PIL import Image
        c=self.f.client
        with self.f.database() as db,transaction(db):
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('module_accompaniments','1')")
            sid=self.structure(db)
            project=core.save_project(db,dict(title='Photo fictive',started_on='2026-01-01'),sid)
        c.get(f'{BASE}/structure/{sid}/projet/{project}')
        with c.session_transaction() as session: token=session['evolution_csrf']
        upload=BytesIO()
        meta=Image.Exif();meta[270]='metadata-fictive'
        Image.new('RGB',(16,16),'blue').save(upload,format='JPEG',exif=meta)
        upload.seek(0)
        path=f'{BASE}/projet/{project}/photo'
        self.assertEqual(c.post(path,data=dict(evolution_csrf=token,photo=(upload,'fictive.jpg'))).status_code,302)
        with self.f.database() as db,sqlite3.connect(':memory:') as backup:
            db.backup(backup)
            photo,contents=backup.execute('SELECT id,photo FROM support_photos').fetchone()
            with Image.open(BytesIO(contents)) as image:
                self.assertEqual(image.format,'WEBP')
                self.assertEqual(dict(image.getexif()),{})
        result=c.get(path+'/'+str(photo))
        self.assertEqual(result.content_type,'image/webp')
        self.assertIn('no-store',result.headers['Cache-Control'])
        self.assertEqual(result.data,contents)
        with c.session_transaction() as session:session['access_role']='moderator'
        self.assertIn(c.get(path+'/'+str(photo)).status_code,(302,403))
        with c.session_transaction() as session:session['access_role']='admin'
        remove=path+'/'+str(photo)+'/retirer'
        self.assertEqual(c.post(remove,data=dict(evolution_csrf=token)).status_code,400)
        self.assertEqual(c.post(remove,data=dict(evolution_csrf=token,confirmed='1')).status_code,302)
        self.assertEqual(c.get(path+'/'+str(photo)).status_code,404)

    def test_mcp_requires_individual_and_module_opt_in_and_revokes_immediately(self):
        fixture=test_openfablab_mcp.ConnectorTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        name='accompaniments_annual_statistics'
        with patch('family_model.local_day',return_value=date(2027,1,1)):
            token=fixture.configure(('accompaniments.statistics',),False)
            self.assertEqual(fixture.call(token,name,year=2026)['code'],'PERMISSION')
            with fixture.app.app_context():
                db=fixture.db()
                with transaction(db):
                    db.executemany("INSERT OR REPLACE INTO app_settings VALUES(?,?)",
                        [('module_accompaniments','1'),('support_mcp_aggregate','1')])
                    sid=self.structure(db,'Nom technique privé',contact='contact-secret@example.invalid')
                    self.exchange(db,sid,subject='Secret technique de test')
            listed=fixture.request(token,'tools/list').json['result']['tools']
            self.assertEqual([x['name'] for x in listed],[name])
            self.assertTrue(listed[0]['annotations']['readOnlyHint'])
            value=fixture.call(token,name,year=2026,businesses_only=True)
            self.assertIsNone(value['counts']['exchanges'])
            for secret in ('Nom technique privé','contact-secret','Secret technique de test'):
                self.assertNotIn(secret,str(value))
            self.assertEqual(fixture.call(token,name,year=2027)['code'],'FILTER')
            with fixture.app.app_context():
                db=fixture.db()
                with transaction(db): db.execute("UPDATE mcp_clients SET permissions='[]'")
            self.assertEqual(fixture.call(token,name,year=2026)['code'],'PERMISSION')
