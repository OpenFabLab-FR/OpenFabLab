"""MCP qualification with an isolated database and fictional content."""
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import family_model
import mcp_schema
import openfablab_mcp as domain
from tests import test_app as fixtures


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.OpenFabLabTestCase()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.addCleanup(self.fixture.doCleanups)
        self.client=self.fixture.client
        self.app=self.fixture.app
        self.headers={'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'}

    def db(self):
        import app
        return app.get_database()

    def configure(self, rights=(), approval=True):
        with self.app.app_context():
            db=self.db()
            db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',
                           [('mcp_url','http://localhost/mcp'),('mcp_enabled','1')])
            token=domain.new_client(db,'Client fictif',rights,approval)
            db.commit()
            return token

    def request(self, token, method, params=None, **kw):
        headers=self.headers | {'Authorization':'Bearer '+token} | kw.pop('headers',{})
        return self.client.post('/mcp',json={'jsonrpc':'2.0','id':1,'method':method,'params':params or {}},
                                headers=headers,**kw)

    def call(self, token, tool, **args):
        response=self.request(token,'tools/call',{'name':tool,'arguments':args})
        self.assertEqual(response.status_code,200,response.get_data(as_text=True))
        return response.json['result']['structuredContent']

    def fields(self, number=0):
        return dict(title=f'Animation fictive {number + 1}',service_date=f'2099-12-{14+(number%7):02d}',
                    start_time='14:00',end_time='15:00',expected_participants=12,minimum_age=12,
                    description='Programme fictif et indépendant.')

    def admin_action(self, op, action):
        with self.client.session_transaction() as session:
            logged_in=session.get('access_role')=='admin'
        if not logged_in:self.fixture.login_admin()
        page=self.client.get('/admin/reglages/mcp/historique')
        self.assertEqual(page.status_code,200,page.get_data(as_text=True))
        with self.client.session_transaction() as session:
            csrf=session['evolution_csrf']
        return self.client.post('/admin/reglages/mcp/historique',
            data={'evolution_csrf':csrf,'operation':op,'action':action},follow_redirects=True)

    def test_disabled_permissions_and_network(self):
        self.assertEqual(self.request('','ping').status_code,404)
        token=self.configure()
        self.assertEqual(self.request('','ping').status_code,401)
        self.assertEqual(self.request(token,'ping',headers={'Origin':'https://example.invalid'}).status_code,403)
        self.assertEqual(self.request(token,'ping',base_url='http://site.invalid').status_code,403)
        self.assertEqual(self.request(token,'ping',environ_overrides={'REMOTE_ADDR':'203.0.113.7'}).status_code,403)
        hello=self.request(token,'initialize',{'protocolVersion':'2025-11-25'}).json
        from openfablab import __version__
        self.assertEqual(hello['result']['serverInfo']['version'],__version__)
        self.assertEqual(self.request(token,'tools/list').json['result']['tools'],[])
        self.assertEqual(self.call(token,'animation_create',request_key='one',fields=self.fields())['code'],'PERMISSION')
        with self.app.app_context():
            db=self.db()
            self.assertNotEqual(db.execute('SELECT token_digest FROM mcp_clients').fetchone()[0],token)
            db.execute('UPDATE mcp_clients SET revoked_at=?',(int(time.time()),));db.commit()
        self.assertEqual(self.request(token,'ping').status_code,401)

    def test_sixteen_animations_replay_and_no_publication(self):
        token=self.configure(('animations.read','animations.create','animations.capacity'),False)
        missing=self.call(token,'animation_prepare',fields={})
        self.assertEqual(missing['code'],'MISSING_FIELDS')
        self.assertIn('service_date',missing['missing'])
        ids=set()
        for i in range(16):
            args=dict(request_key=f'week-{i}',group_key='week-fiction',fields=self.fields(i))
            made=self.call(token,'animation_create',**args)
            self.assertEqual(made.get('status'),'applied',made)
            self.assertEqual(self.call(token,'animation_create',**args)['animation_id'],made['animation_id'])
            ids.add(made['animation_id'])
        self.assertEqual(len(ids),16)
        self.assertEqual(self.call(token,'animation_create',request_key='other',fields=self.fields())['code'],'DUPLICATE')
        listing=self.call(token,'animations_list',from_date='2099-12-14',to_date='2099-12-20')
        self.assertEqual(len(listing['animations']),16)
        detail=self.call(token,'animation_details',animation_id=min(ids))
        self.assertEqual(detail['capacity'],12)
        self.assertFalse(detail['published'])
        with self.app.app_context():
            db=self.db()
            self.assertEqual(db.execute("SELECT count(*) FROM mcp_operations WHERE group_key='week-fiction'").fetchone()[0],16)

    def test_approval_edit_undo_and_conflict(self):
        token=self.configure(('animations.create','animations.edit','animations.read'))
        pending=self.call(token,'animation_create',request_key='create',fields=self.fields())
        self.assertEqual(pending['status'],'pending')
        self.assertEqual(self.admin_action(pending['operation_id'],'approve').status_code,200)
        made=self.call(token,'animation_create',request_key='create',fields=self.fields())
        self.assertEqual(made['status'],'applied',made)
        target=made['animation_id']
        edit=self.call(token,'animation_edit',request_key='edit',animation_id=target,fields={'description':'Changement fictif'})
        self.assertEqual(edit['status'],'pending')
        self.admin_action(edit['operation_id'],'approve')
        self.assertEqual(self.call(token,'animation_details',animation_id=target)['description'],'Changement fictif')
        self.admin_action(edit['operation_id'],'undo')
        self.assertEqual(self.call(token,'animation_details',animation_id=target)['description'],self.fields()['description'])
        with self.app.app_context():
            db=self.db()
            db.execute("UPDATE fablab_services SET title='Retouche faite par l’équipe' WHERE id=?",(target,));db.commit()
        refused=self.admin_action(pending['operation_id'],'undo').get_data(as_text=True)
        self.assertIn('Rien n’a été remplacé',refused)
        self.assertEqual(self.call(token,'animation_details',animation_id=target)['title'],'Retouche faite par l’équipe')

    def test_initial_migration_is_additive_and_rolls_back(self):
        import resource_profile
        import update_preferences
        with self.app.app_context():
            db=self.db()
            for table in reversed((*mcp_schema.TABLES,resource_profile.TABLE,update_preferences.TABLE)):
                db.execute('DROP TABLE '+table)
            db.execute('PRAGMA user_version=29')
            db.commit()
            before=list(db.iterdump())
            def fail(_db):raise RuntimeError('simulation')
            with self.assertRaisesRegex(RuntimeError,'simulation'):
                family_model.migrate(db,fail_after=fail)
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],29)
            self.assertEqual(list(db.iterdump()),before)
            family_model.migrate(db)
            from family_model import SCHEMA
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA)
            mcp_schema.validate(db)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])
            for line in before:self.assertIn(line,list(db.iterdump()))

    def test_duplicate_uses_new_date_and_undo_keeps_source(self):
        token=self.configure(('animations.create','animations.read'),False)
        made=self.call(token,'animation_create',request_key='source',fields=self.fields())
        source=made['animation_id']
        copied=self.call(token,'animation_duplicate',request_key='copy',animation_id=source,fields={'service_date':'2099-12-24'})
        self.assertEqual(copied.get('status'),'applied',copied)
        copy=self.call(token,'animation_details',animation_id=copied['animation_id'])
        self.assertFalse(copy['published'])
        self.assertEqual(self.call(token,'animation_duplicate',request_key='copy',animation_id=source,fields={'service_date':'2099-12-24'})['animation_id'],copied['animation_id'])
        self.admin_action(copied['operation_id'],'undo')
        self.assertEqual(self.call(token,'animation_details',animation_id=source)['id'],source)
        self.assertNotIn('id',self.call(token,'animation_details',animation_id=copied['animation_id']))

    def test_group_undo_is_atomic_and_purges_without_removing_animations(self):
        token=self.configure(('animations.create','animations.read'),False)
        first=self.call(token,'animation_create',request_key='one',group_key='two-drafts',fields=self.fields())
        second=self.call(token,'animation_create',request_key='two',group_key='two-drafts',fields=self.fields(1))
        with self.app.app_context():
            db=self.db()
            db.execute("UPDATE fablab_services SET title='Retouche manuelle fictive' WHERE id=?",(first['animation_id'],));db.commit()
        self.assertIn('Rien n’a été remplacé',self.admin_action(first['operation_id'],'undo_group').get_data(as_text=True))
        self.assertEqual(self.call(token,'animation_details',animation_id=second['animation_id'])['id'],second['animation_id'])
        with self.app.app_context():
            db=self.db()
            domain.purge(db,int(time.time())+31*86400);db.commit()
            self.assertEqual(db.execute("SELECT count(*) FROM mcp_operations WHERE submitted IS NOT NULL").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT count(*) FROM mcp_events").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT count(*) FROM fablab_services WHERE id IN (?,?)",(first['animation_id'],second['animation_id'])).fetchone()[0],2)

    def test_resource_change_uses_maintenance_and_can_be_undone(self):
        from machine_maintenance import set_condition
        from resource_booking import save_resource
        token=self.configure(('resources.read','resources.edit'),False)
        with self.app.app_context():
            db=self.db()
            db.execute("INSERT OR REPLACE INTO app_settings VALUES ('module_maintenance','1')")
            key=save_resource(db,dict(name='Machine fictive',type_key='machine',active='1'),'admin')
            set_condition(db,key,dict(status='operational'),'admin','test')
            db.commit()
        response=self.call(token,'resource_set_availability',request_key='change',resource_id=key,fields={'status':'unavailable'})
        self.assertEqual(response.get('status'),'applied',response)
        result=self.call(token,'resource_details',resource_id=key)
        self.assertEqual(result['status'],'unavailable')
        self.assertEqual(set(result),{'id','title','category','status','available','documentation'})
        self.admin_action(response['operation_id'],'undo')
        self.assertEqual(self.call(token,'resource_details',resource_id=key)['status'],'operational')
        with self.app.app_context():
            db=self.db()
            set_condition(db,key,dict(status='maintenance'),'admin','test');db.commit()
        blocked=self.call(token,'resource_set_availability',request_key='change-again',resource_id=key,fields={'status':'operational'})
        self.assertEqual(blocked['code'],'MAINTENANCE_WORKFLOW')

    def test_profile_requires_approval_and_never_switches_visibility_or_photo(self):
        from resource_booking import save_resource
        from resource_profile import save,read
        from werkzeug.datastructures import MultiDict
        token=self.configure(('resources.profile.edit',),False)
        with self.app.app_context():
            db=self.db()
            key=save_resource(db,dict(name='Machine fictive',type_key='machine',active='1'),'admin')
            save(db,key,MultiDict(dict(publish_profile='1',manufacturer='Atelier fictif',summary='Description initiale.')),None)
            db.execute("UPDATE resource_profiles SET photo=x'01' WHERE resource_uuid=?",(key,))
            db.commit()
        tool='resource_profile_propose'
        denied=self.call(token,tool,request_key='private',resource_id=key,fields={'published':False})
        self.assertEqual(denied['code'],'INVALID_ARGUMENT')
        proposed=self.call(token,tool,request_key='update',resource_id=key,
            fields={'summary':'Description proposée.','specs':[{'label':'Puissance','value':'20 W'}],
                    'links':[{'kind':'tutorial','label':'Tutoriel','url':'https://example.invalid/tutoriel'}]})
        self.assertEqual(proposed['status'],'pending')
        with self.app.app_context():self.assertEqual(read(self.db(),key)['summary'],'Description initiale.')
        self.admin_action(proposed['operation_id'],'approve')
        with self.app.app_context():
            profile=read(self.db(),key)
            self.assertEqual(profile['summary'],'Description proposée.')
            self.assertTrue(profile['published'] and profile['has_photo'])
        self.admin_action(proposed['operation_id'],'undo')
        with self.app.app_context():
            profile=read(self.db(),key)
            self.assertEqual(profile['summary'],'Description initiale.')
            self.assertTrue(profile['published'] and profile['has_photo'])
            self.db().execute('UPDATE resource_profiles SET published=0 WHERE resource_uuid=?',(key,));self.db().commit()
        blocked=self.call(token,tool,request_key='draft-profile',resource_id=key,fields={'summary':'Brouillon'})
        self.assertEqual(blocked['code'],'RESOURCE_PROFILE_PRIVATE')

    def test_discord_is_generic_and_coalesced_by_group(self):
        from reservation_notifications import message
        token=self.configure(('animations.create',),False)
        with self.app.app_context():
            db=self.db()
            db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',
                           [('discord_notifications_enabled','1'),('module_discord','1'),
                            ('discord_reservation_mcp_group','1')]);db.commit()
        with patch('app.read_discord_webhook',return_value='fixture'):
            for i in range(3):
                self.assertEqual(self.call(token,'animation_create',request_key=f'draft-{i}',
                                          group_key='project-fiction',fields=self.fields(i))['status'],'applied')
        with self.app.app_context():
            db=self.db()
            notices=db.execute("SELECT * FROM reservation_discord_events WHERE event_type='mcp_group'").fetchall()
            self.assertEqual(len(notices),1)
            self.assertIsNone(notices[0]['service_id'])
            self.assertNotIn('fictive',message(db,notices[0]))

    def test_successive_undo_preserves_history_and_removes_dead_links(self):
        rights=('animations.read','animations.create','animations.edit','animations.capacity')
        token=self.configure(rights,False)
        create=self.call(token,'animation_create',request_key='root',fields=self.fields())
        target=create['animation_id']
        first=self.call(token,'animation_edit',request_key='first',animation_id=target,fields={'expected_participants':8})
        second=self.call(token,'animation_edit',request_key='second',animation_id=target,fields={'end_time':'16:00','minimum_age':9})
        self.assertIn('plus récente',self.admin_action(first['operation_id'],'undo').get_data(as_text=True))
        self.admin_action(second['operation_id'],'undo')
        detail=self.call(token,'animation_details',animation_id=target)
        self.assertEqual((detail['end_time'],detail['capacity'],detail['minimum_age']),('15:00',8,12))
        self.admin_action(first['operation_id'],'undo')
        self.assertEqual(self.call(token,'animation_details',animation_id=target)['capacity'],12)
        page=self.admin_action(create['operation_id'],'undo').get_data(as_text=True)
        self.assertEqual(self.call(token,'animation_details',animation_id=target)['code'],'NOT_FOUND')
        self.assertIn('Création annulée',page)
        self.assertIn('Modification annulée',page)
        self.assertIn('Fiche supprimée',page)
        with self.app.app_context():
            self.assertEqual(self.db().execute("SELECT count(*) FROM mcp_operations WHERE status='undone'").fetchone()[0],3)

    def test_same_business_values_saved_manually_still_break_revision(self):
        import app
        from outbound_actions import transaction
        token=self.configure(('animations.create','animations.edit'),False)
        create=self.call(token,'animation_create',request_key='root',fields=self.fields())
        target=create['animation_id']
        edit=self.call(token,'animation_edit',request_key='edit',animation_id=target,fields={'minimum_age':10})
        self.admin_action(edit['operation_id'],'undo')
        with self.app.app_context():
            db=self.db()
            with transaction(db):app.save_animation_form(db,domain.form_from_state(domain.snapshot(db,target)),target)
        page=self.admin_action(create['operation_id'],'undo').get_data(as_text=True)
        self.assertIn('Rien n’a été remplacé',page)

    def test_pending_or_linked_data_protect_an_animation(self):
        token=self.configure(('animations.create','animations.edit'))
        create=self.call(token,'animation_create',request_key='root',fields=self.fields())
        self.admin_action(create['operation_id'],'approve')
        target=self.call(token,'animation_create',request_key='root',fields=self.fields())['animation_id']
        edit=self.call(token,'animation_edit',request_key='edit',animation_id=target,fields={'minimum_age':10})
        self.assertEqual(edit['status'],'pending')
        self.assertIn('attend une décision',self.admin_action(create['operation_id'],'undo').get_data(as_text=True))
        self.admin_action(edit['operation_id'],'reject')
        with self.app.app_context():
            db=self.db()
            db.execute("INSERT INTO animation_walkins(service_id,quantity,updated_at) VALUES (?,1,'2000-01-01')",(target,));db.commit()
        self.assertIn('données sont liées',self.admin_action(create['operation_id'],'undo').get_data(as_text=True))

    def test_discord_approval_defaults_dedupe_and_explicit_choice(self):
        import reservation_notifications as discord
        token=self.configure(('animations.create',),True)
        with self.app.app_context():
            db=self.db()
            db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',[
                ('discord_notifications_enabled','1'),('module_discord','1'),('discord_reservation_mcp_change','0'),
                ('discord_reservation_message_mcp_approval','Validation fictive requise.')]);db.commit()
        with patch('app.read_discord_webhook',return_value=''):
            self.call(token,'animation_create',request_key='no-hook',fields=self.fields())
        with patch('app.read_discord_webhook',return_value='fixture'):
            for i in (1,2,2):
                self.call(token,'animation_create',request_key='approval'+str(i),group_key='group',fields=self.fields(i))
            with self.app.app_context():
                db=self.db()
                self.assertEqual(discord.mcp_discord_status(db)['count'],6)
                events=db.execute('SELECT * FROM reservation_discord_events').fetchall()
                self.assertEqual([(e['event_type'],e['state'],e['service_id']) for e in events],[('mcp_approval','pending',None)])
                payload=[]
                self.assertEqual(discord.deliver(db,self.app.config['DATABASE'],sender=payload.append,
                                               now=datetime.now(timezone.utc)+timedelta(seconds=30)),1)
                self.assertEqual(payload,['Validation fictive requise. · 2 opérations'])
                db.execute("INSERT INTO app_settings VALUES ('discord_reservation_mcp_approval','0')");db.commit()
            self.call(token,'animation_create',request_key='disabled',fields=self.fields(3))
            with self.app.app_context():
                db=self.db()
                self.assertEqual(db.execute('SELECT count(*) FROM reservation_discord_events').fetchone()[0],1)

    def test_reservation_options_and_permission_refresh(self):
        rights=('animations.read','animations.create','animations.edit','animations.capacity')
        token=self.configure(rights,False)
        with self.app.app_context():
            db=self.db()
            db.execute("INSERT OR REPLACE INTO app_settings VALUES ('module_public_reservations','1')");db.commit()
        fields=self.fields()|dict(signup_open_at='2099-12-07T14:30:00+01:00',close_minutes=45,online_audience='all',
                                   hide_before_opening=True,waitlist_enabled=False,waitlist_limit_mode='custom',waitlist_limit_value=2)
        made=self.call(token,'animation_create',request_key='options',fields=fields)
        edit=self.call(token,'animation_edit',request_key='changes',animation_id=made['animation_id'],fields={'close_minutes':30})
        self.assertEqual(edit['status'],'applied')
        detail=self.call(token,'animation_details',animation_id=made['animation_id'])
        self.assertEqual(detail['pricing'],'not_managed')
        self.assertIsNone(detail['amount_cents'])
        self.assertFalse(detail['published'])
        self.assertEqual(detail['reservation']['signup_open_at'],'2099-12-07T13:30:00+00:00')
        self.assertEqual((detail['reservation']['close_minutes'],detail['reservation']['waitlist_limit_value']),(30,2))
        self.assertTrue(detail['reservation']['hide_before_opening'])
        def names():return {t['name'] for t in self.request(token,'tools/list').json['result']['tools']}
        self.assertIn('animation_edit',names())
        with self.app.app_context():
            db=self.db();db.execute("UPDATE mcp_clients SET permissions='[\"animations.read\"]'");db.commit()
        self.assertNotIn('animation_edit',names())
        self.assertEqual(self.call(token,'animation_edit',request_key='revoked',animation_id=made['animation_id'],fields={'close_minutes':35})['code'],'PERMISSION')

    def test_rate_limit_ignores_cookie_identity(self):
        token=self.configure(('animations.read',))
        self.fixture.login_admin()
        self.assertEqual(self.request('','ping').status_code,401)
        for _ in range(90):
            self.assertEqual(self.request(token,'ping').status_code,200)
        self.assertEqual(self.request(token,'ping').status_code,429)

    def test_publication_always_requires_distinct_permission_and_approval(self):
        token=self.configure(('animations.read','animations.create','animations.edit'),False)
        with self.app.app_context():
            db=self.db()
            db.execute("INSERT OR REPLACE INTO app_settings VALUES ('module_public_reservations','1')")
            db.commit()
        made=self.call(token,'animation_create',request_key='draft',fields=self.fields())
        target=made['animation_id']
        args=dict(request_key='publish',animation_id=target)
        self.assertEqual(self.call(token,'animation_publish',**args)['code'],'PERMISSION')
        with self.app.app_context():
            db=self.db()
            client=domain.authenticate(db,token)
            rights=['animations.read','animations.create','animations.publish']
            db.execute('UPDATE mcp_clients SET permissions=? WHERE id=?',(domain.dump(rights),client['id']));db.commit()
        pending=self.call(token,'animation_publish',**args)
        self.assertEqual(pending['status'],'pending')
        self.assertFalse(self.call(token,'animation_details',animation_id=target)['published'])
        self.admin_action(pending['operation_id'],'approve')
        self.assertTrue(self.call(token,'animation_details',animation_id=target)['published'])
        from outbound_actions import public_catalogue
        with self.app.app_context():
            db=self.db()
            db.execute('UPDATE fablab_services SET description=NULL WHERE id=?',(target,))
            self.assertEqual(next(row for row in public_catalogue(db,'production') if row['service_id']==target)['description'],'')
