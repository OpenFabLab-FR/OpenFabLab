"""Isolated qualification for organization, statistics, MCP and opening day."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest import TestCase, mock

from tests import test_families as fixture
from tests import test_openfablab_mcp as connector
import activity_metrics
import animation_organization as organization
import family_reservations as reservations
import territory_statistics as geo
from family_model import timestamp
from outbound_actions import public_catalogue, transaction
from reservation_overview import report


class Operations(TestCase):
    def setUp(self):
        self.f=fixture.FamilyTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db=self.f.db

    def test_reference_is_private_and_ambiguity_is_not_guessed(self):
        national=[
            ['35001','Village fictif',['35000'],'100000001'],
            ['35002','Village fictif',['35001'],'100000002'],
            ['35003','Autre lieu',['35100'],'100000003'],
        ]
        with self.db:
            geo.cache_reference(self.db,{'catalogue':national},'2026-11-30')
            self.db.execute("INSERT INTO app_settings VALUES('territory_epci_codes','100000001 100000002')")
            for key,city,postal in [(self.f.a,'Village fictif','35000'),(self.f.b,'Village fictif',''),
                                   (self.f.c,'Autre lieu','35100'),(self.f.d,'','')]:
                self.db.execute('UPDATE users SET city=?,postal_code=? WHERE id=?',(city,postal,key))
                self.db.execute("INSERT INTO sessions(user_id,check_in,entry_method) VALUES(?,'2026-11-15T10:00:00+00:00','manual')",(key,))
        result=geo.aggregate(self.db,'people','2026-11-01','2026-11-30')
        self.assertEqual(result['total'],4)
        self.assertEqual({r['code']:r['count'] for r in result['territories']},
                         {'100000001':1,'100000002':0,'other':1,'blank':1,'unresolved':1})
        self.f.f.login_admin()
        response=self.f.client.get('/admin/statistiques/rayonnement.csv?debut=2026-11-01&fin=2026-11-30')
        self.assertEqual(response.status_code,200)
        self.assertNotIn('Village fictif',response.get_data(as_text=True))

    def test_private_organization_does_not_alter_program_or_booking(self):
        service=self.f.service
        with transaction(self.db):
            people=organization.speakers(self.db,'2001','Atelier extérieur')
            value=organization.save(self.db,service,'Vérifier le stock\nApporter les outils.',people,'')
        self.assertEqual(len(value['speakers']),2)
        self.assertFalse(self.db.execute('SELECT 1 FROM animation_bookings WHERE service_id=?',(service,)).fetchone())
        self.assertNotIn('Vérifier le stock',str(public_catalogue(self.db,'production')))
        self.assertNotIn('Atelier extérieur',str(public_catalogue(self.db,'production')))
        with self.assertRaisesRegex(ValueError,'a changé'),transaction(self.db):
            organization.save(self.db,service,'Autre note',people,'')
        self.f.f.login_admin()
        self.assertIn('Vérifier le stock',self.f.client.get(f'/admin/animations/{service}/modifier').get_data(as_text=True))

    def test_distinguishes_accounts_first_visits_and_returning(self):
        key=self.f.a
        with self.db:
            self.db.execute("UPDATE users SET created_at='2026-11-05T11:00:00+00:00', created_source='admin' WHERE id=?",(key,))
            for stamp in ('2026-10-14','2026-11-07','2026-11-08'):
                self.db.execute("INSERT INTO sessions(user_id,check_in,check_out,entry_method) VALUES(?,?,?,'manual')",
                                (key,stamp+'T12:00:00+00:00',stamp+'T13:00:00+00:00'))
        result=activity_metrics.figures(self.db,'2026-11-01','2026-11-30',regular=2)
        self.assertEqual([result[k] for k in ('new_accounts','first_visits','returning','regular','people','identified')],[1,0,1,1,1,2])
        self.assertIsNone(activity_metrics.delta(0,20)['percent'])

    def test_opening_fixture_sixteen_animations_and_concurrent_guest_limits(self):
        starts=datetime(2026,12,1,8,0,tzinfo=timezone.utc)
        capacity=(5,4,5,5,5,4,4,3,6,5,4,3,4,4,5,4)
        services={}
        with self.db:
            for n,seats in enumerate(capacity):
                service=self.db.execute("""INSERT INTO fablab_services(service_type,title,service_date,start_time,end_time,
                    minimum_age,expected_participants,created_at,updated_at) VALUES('animation',?,?,'15:00','16:00',10,?,?,?)""",
                    (f'Atelier d’essai {n+1}',f'2026-12-{14+n%6:02d}',seats,timestamp(),timestamp())).lastrowid
                self.db.execute("""INSERT INTO animation_reservation_config(service_id,enabled,environment,capacity,waitlist_enabled,
                    waitlist_limit_mode,waitlist_limit_value,signup_open_at,updated_at) VALUES(?,1,'production',?,1,'custom',2,?,?)""",
                    (service,seats,starts.isoformat(),timestamp()))
                services[service]=seats
        class Clock(datetime):
            instant=starts-timedelta(seconds=1)
            @classmethod
            def now(cls,tz=None):
                return cls.instant.astimezone(tz) if tz else cls.instant.replace(tzinfo=None)
        def submit(job):
            sid,n=job
            request_key=f'fictitious-opening-{sid:06d}-{n:02d}'
            info=dict(first_name='Personne',last_name=f'Fictive {n}',birth_date='1985-04-22',
                      email=f'test-{sid}-{n}@example.invalid',phone='')
            db=self.f.f.database()
            try:
                return reservations.reserve_guest(db,info,sid,None,request_key)['status']
            except ValueError as exc:
                return 'rejected:'+str(exc)
            finally:db.close()
        jobs=[(sid,n) for sid,seats in services.items() for n in range(seats+4)]
        with mock.patch('family_reservations.datetime',Clock),mock.patch('family_model.timestamp',side_effect=lambda:Clock.instant.isoformat()):
            before=report(self.db,'2026-12-14','2026-12-19',now=Clock.instant)
            self.assertEqual(before['summary']['capacity'],70)
            self.assertEqual(before['summary']['full'],0)
            self.assertTrue(all(row['state']=='not_open' for row in before['rows']))
            self.assertTrue(all('closes' in submit((sid,0)) for sid in services))
            self.assertEqual(sum(row['availability_state']=='not_open' for row in public_catalogue(self.db,'production',include_limits=True,current=Clock.instant)),16)
            Clock.instant=starts
            with ThreadPoolExecutor(max_workers=8) as pool:
                results=list(pool.map(submit,jobs))
            self.assertEqual(results.count('confirmed'),70)
            self.assertEqual(results.count('waitlisted'),32)
            self.assertEqual(sum(result.startswith('rejected:') and 'ne peut plus accueillir' in result for result in results),32)
            Clock.instant=starts+timedelta(minutes=5)
            after=report(self.db,'2026-12-14','2026-12-19',now=Clock.instant)
            self.assertEqual((after['summary']['reserved'],after['summary']['waiting'],after['summary']['full']),(70,32,16))
            self.assertEqual(submit(jobs[0]),results[0])
            self.assertEqual(self.db.execute('SELECT count(*) FROM animation_booking_milestones WHERE first_at IS NOT NULL AND full_at IS NOT NULL').fetchone()[0],16)


class McpOperations(TestCase):
    def setUp(self):
        self.f=connector.ConnectorTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def test_new_permissions_private_approval_and_successive_undo(self):
        old=self.f.configure(('animations.read',))
        tools=self.f.request(old,'tools/list').json['result']['tools']
        self.assertNotIn('animation_internal_notes',{row['name'] for row in tools})
        token=self.f.configure(('animations.create','animations.notes.read','animations.notes.edit'),True)
        created=self.f.call(token,'animation_create',request_key='creation',fields=self.f.fields())
        self.f.admin_action(created['operation_id'],'approve')
        key=self.f.call(token,'animation_create',request_key='creation',fields=self.f.fields())['animation_id']
        ops=[]
        for i in range(2):
            result=self.f.call(token,'animation_internal_notes_edit',request_key='note-'+str(i),animation_id=key,fields={'notes':f'Préparation fictive {i}'})
            self.assertEqual(result['status'],'pending')
            self.assertEqual(self.f.admin_action(result['operation_id'],'approve').status_code,200)
            self.assertEqual(self.f.call(token,'animation_internal_notes',animation_id=key),{'notes':f'Préparation fictive {i}'})
            self.assertNotIn('Préparation fictive',str(self.f.call(old,'animation_details',animation_id=key)))
            ops.append(result['operation_id'])
        for idx in [1,0]:
            self.f.admin_action(ops[idx],'undo')
        self.assertEqual(self.f.call(token,'animation_internal_notes',animation_id=key),{'notes':''})

    def test_new_permissions_can_be_granted_from_admin_settings(self):
        from werkzeug.datastructures import MultiDict
        from openfablab_mcp import PERMISSIONS,authenticate
        token=self.f.configure(('animations.read',))
        self.f.fixture.login_admin()
        page=self.f.client.get('/admin/reglages/mcp')
        self.assertEqual(page.status_code,200)
        for scope in PERMISSIONS:
            self.assertIn('value="'+scope+'"',page.get_data(as_text=True))
        with self.f.client.session_transaction() as session:
            csrf=session['evolution_csrf']
        with self.f.app.app_context():
            client_id=authenticate(self.f.db(),token)['id']
        form=MultiDict(dict(evolution_csrf=csrf,client_id=client_id,action='permissions',
                            approvals_present='1',approval_resources_present='1',approve_resources='1'))
        for scope in ('calendar.read','statistics.read','maintenance.read'):form.add('permissions',scope)
        response=self.f.client.post('/admin/reglages/mcp',data=form)
        self.assertEqual(response.status_code,302)
        tools={row['name'] for row in self.f.request(token,'tools/list').json['result']['tools']}
        self.assertIn('statistics_period',tools)
        self.assertIn('calendar_availability',tools)
        self.assertNotIn('animation_details',tools)

    def test_aggregate_rejects_small_periods_and_hides_small_counts(self):
        token=self.f.configure(('statistics.read',))
        result=self.f.call(token,'statistics_period',from_date='2026-10-02',to_date='2026-10-03')
        self.assertEqual(result['code'],'DATE_RANGE')
        result=self.f.call(token,'statistics_period',from_date='2026-10-01',to_date='2026-10-31')
        self.assertIsNone(result['values']['people'])
        self.assertIsNone(result['values']['first_visits'])

    def test_calendar_and_maintenance_do_not_expose_notes_or_change_machine_condition(self):
        from app import write_setting
        from resource_booking import save_resource
        from machine_maintenance import set_condition
        token=self.f.configure(('calendar.read','maintenance.read','maintenance.intervention.edit','maintenance.plan.edit'),False)
        with self.f.app.app_context():
            db=self.f.db()
            write_setting(db,'module_maintenance','1')
            key=save_resource(db,dict(name='Machine fictive',type_key='machine',active='1'),'admin')
            set_condition(db,key,{'status':'maintenance'},'admin','fixture')
            db.commit()
        record=self.f.call(token,'maintenance_record',request_key='entretien',resource_id=key,
                           fields={'performed_on':'2026-10-06','kind':'care','description':'Observation technique interne'})
        self.assertEqual(record['status'],'applied')
        plan=self.f.call(token,'maintenance_plan',request_key='plan',resource_id=key,
                         fields={'starts_on':'2026-11-13','ends_on':'2026-11-13','starts_time':'09:00','ends_time':'11:00','title':'Planning privé'})
        self.assertEqual(plan['status'],'applied')
        maintenance=self.f.call(token,'maintenance_operations',resource_id=key)
        self.assertEqual(maintenance['status'],'maintenance')
        self.assertNotIn('Observation technique',str(maintenance))
        self.assertNotIn('Planning privé',str(maintenance))
        result=self.f.call(token,'calendar_availability',from_date='2026-11-12',to_date='2026-11-14')
        self.assertEqual(len(result['days']),3)
        self.assertNotIn('Planning privé',str(result))
        self.f.admin_action(plan['operation_id'],'undo')
        self.f.admin_action(record['operation_id'],'undo')
        self.assertEqual(self.f.call(token,'maintenance_operations',resource_id=key)['status'],'maintenance')
