import csv
import io
from datetime import datetime, timezone
from unittest import TestCase

from tests.test_families import FamilyTests
from animation_attendance import observations,presentation,set_walkins
from activity_metrics import figures,popularity
from territory_statistics import aggregate
from mcp_224 import statistics
from statistics_quality import service_statistics
from reservation_overview import report
from app import write_setting


class Attendance(TestCase):
    def setUp(self):
        state=FamilyTests();state.setUp();self.addCleanup(state.doCleanups)
        self.state=state;self.db=state.db;self.key=state.service;self.client=state.client
        with self.db:
            write_setting(self.db,'setup_completed','1')
            self.db.execute("UPDATE fablab_services SET service_date='2025-11-15' WHERE id=?",(self.key,))
        self.instant=datetime(2025,11,15,12,tzinfo=timezone.utc)

    def build(self,capacity,walkins,statuses):
        with self.db:
            self.db.execute('UPDATE animation_reservation_config SET capacity=? WHERE service_id=?',(capacity,self.key))
            for index,(status,flag) in enumerate(statuses):
                self.db.execute("""INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,status,is_present,user_id,
                    link_status,created_at,updated_at,source) VALUES(?,?,'production','Personne','Fictive',?,?,?,'matched',
                    '2025-11-01T10:00:00+00:00','2025-11-01T10:00:00+00:00','local')""",
                    (f'fixture-226-{index}',self.key,status,flag,self.state.a))
        set_walkins(self.db,self.key,walkins,'admin')

    def facts(self,when=None):
        return report(self.db,'2025-11-01','2025-11-30',now=when or self.instant)['rows'][0]['participation']

    def test_confirmed_and_walkins_are_distinct(self):
        self.build(8,8,[])
        f=self.facts()
        self.assertEqual((f['confirmed'],f['registered_present'],f['anonymous'],f['actual'],f['unoccupied'],f['occupation'],f['reservation_rate']),
                         (0,0,8,8,0,100,0))
        self.assertFalse(f['provisional'])
        self.assertEqual(figures(self.db,'2025-11-01','2025-11-30')['animation_attendance'],8)
        self.assertEqual(figures(self.db,'2025-11-01','2025-11-30','user')['animation_attendance'],0)
        self.assertEqual(aggregate(self.db,'attendance','2025-11-01','2025-11-30')['total'],8)
        self.assertEqual(statistics(self.db,dict(from_date='2025-11-01',to_date='2025-11-30'))['values']['animation_attendance'],[5,9])
        self.assertEqual(service_statistics(self.db,2025,now=self.instant)['animation_participants'],8)
        self.assertEqual(self.db.execute('SELECT count(*) FROM animation_bookings').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM sessions').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM visitors').fetchone()[0],0)
        self.state.f.login_admin()
        url=f'/admin/animations/{self.key}/inscriptions'
        page=self.client.get(url).text
        self.assertIn('Présents non inscrits',page)
        self.assertIn('100 %',page)
        self.assertNotIn('Places disponibles',page)
        self.assertTrue(self.client.get(url+'.pdf').data.startswith(b'%PDF'))
        response=self.client.get('/admin/exports/animations.csv?year=2025')
        row=next(csv.DictReader(io.StringIO(response.text.lstrip('\ufeff')),delimiter=';'))
        self.assertEqual((row['Présents au total'],row['Présents non inscrits']),('8','8'))

    def test_mixed_and_cancelled_booking_without_occupying_a_place(self):
        self.build(10,3,[('confirmed',1)]*5+[('absent',None),('cancelled',1)])
        f=self.facts()
        self.assertEqual((f['actual'],f['unoccupied'],f['occupation'],f['reservation_rate'],f['absent']),(8,2,80,60,1))
        self.assertEqual(figures(self.db,'2025-11-01','2025-11-30','user')['animation_attendance'],5)
        self.assertEqual(popularity(self.db,'2025-11-01','2025-11-30')['summary']['attendance'],83.3)

    def test_unknown_is_not_absent(self):
        self.build(10,2,[('present',None)]*3+[('confirmed',0),('confirmed',None),('confirmed',None)])
        f=self.facts()
        self.assertEqual((f['actual'],f['absent'],f['expected'],f['occupation']),(5,1,2,50))
        self.assertTrue(f['provisional'])

    def test_over_capacity_and_recount(self):
        self.build(8,3,[('confirmed',1)]*6)
        f=self.facts();self.assertEqual((f['actual'],f['occupation'],f['unoccupied'],f['excess']),(9,112.5,0,1))
        for value in (8,6,0):
            set_walkins(self.db,self.key,value,'admin')
            self.assertEqual((self.facts()['anonymous'],self.facts()['actual']),(value,6+value))

    def test_clock_slots_and_no_capacity(self):
        self.build(8,8,[])
        with self.db:
            self.db.execute("UPDATE animation_reservation_config SET booking_mode='slots' WHERE service_id=?",(self.key,))
        self.assertIsNone(self.facts()['occupation'])
        from animation_slots import save_slots
        with self.db:
            self.db.execute('UPDATE animation_reservation_config SET slot_capacity=4,slot_duration_minutes=60 WHERE service_id=?',(self.key,))
            service=self.db.execute('SELECT * FROM fablab_services WHERE id=?',(self.key,)).fetchone()
            config=self.db.execute('SELECT * FROM animation_reservation_config WHERE service_id=?',(self.key,)).fetchone()
            save_slots(self.db,service,config,'Europe/Paris')
        self.assertEqual((self.facts()['capacity'],self.facts()['anonymous'],self.facts()['occupation']),(8,8,100))
        for hour,stage in [(8,'future'),(10,'ongoing'),(11,'ended')]:
            f=self.facts(self.instant.replace(hour=hour));self.assertEqual(f['stage'],stage)
            if stage!='ended':self.assertIsNone(f['occupation'])

    def test_production_filter_and_small_mcp_counts(self):
        self.build(8,3,[])
        response=statistics(self.db,dict(from_date='2025-11-01',to_date='2025-11-30'))
        self.assertIsNone(response['values']['animation_attendance'])
        self.assertIsNone(response['values']['animations_all_categories']['participation_total'])
        with self.db:self.db.execute("UPDATE animation_reservation_config SET environment='test'")
        self.assertEqual(figures(self.db,'2025-11-01','2025-11-30')['animation_attendance'],0)
        self.assertEqual(aggregate(self.db,'attendance','2025-11-01','2025-11-30')['total'],0)

    def test_legacy_total_does_not_import_attendance_from_test_bookings(self):
        with self.db:
            self.db.execute('UPDATE fablab_services SET actual_participants=7 WHERE id=?',(self.key,))
        self.assertEqual(self.facts()['historical_present'],7)
        with self.db:
            self.db.execute("""INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,status,is_present,
                link_status,created_at,updated_at,source) VALUES('test-only',?,'test','Personne','Fictive','confirmed',1,'unclaimed',
                '2025-11-01T10:00:00+00:00','2025-11-01T10:00:00+00:00','local')""",(self.key,))
        self.assertEqual(self.facts()['actual'],0)
