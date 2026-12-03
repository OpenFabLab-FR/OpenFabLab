"""Quota cases using only fictional users and independent SQLite connections."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import secrets
import sqlite3
import threading
import unittest

import booking_quota as quota
import family_model as family
import family_reservations as engine
from outbound_actions import BusinessRefusal
from tests import test_families


class ActiveQuotaTests(unittest.TestCase):
    def setUp(self):
        self.f=test_families.FamilyTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db=self.f.db

    def service(self,capacity=4,environment='production'):
        now=family.timestamp()
        sid=self.db.execute('''INSERT INTO fablab_services(service_type,title,description,service_date,start_time,end_time,
            minimum_age,expected_participants,created_at,updated_at)
            VALUES('animation','Animation fictive','',?,'14:00','16:00',0,?,?,?)''',(self.f.day,capacity,now,now)).lastrowid
        self.db.execute('''INSERT INTO animation_reservation_config(service_id,enabled,environment,capacity,waitlist_enabled,updated_at)
            VALUES(?,1,?,?,1,?)''',(sid,environment,capacity,now))
        self.db.commit()
        return sid

    def enable(self,maximum=3,waitlist=False,admin=False):
        for key,value in quota.settings_form(dict(maximum=maximum,enabled='1',waitlist=str(int(waitlist)),
                                                  override=str(int(admin)))).items():
            self.db.execute('INSERT OR REPLACE INTO app_settings VALUES(?,?)',(key,value))
        self.db.commit()

    def book(self,service,user=None,people=None,db=None,key=None,**kwargs):
        user=user or self.f.a
        return engine.reserve(db or self.db,user,people or [user],service,None,
                              key or secrets.token_urlsafe(32),**kwargs)

    def assert_quota_refusal(self,callback):
        with self.assertRaises(BusinessRefusal) as error: callback()
        self.assertEqual(error.exception.outcome,'quota')

    def test_limit_and_cancellation(self):
        self.enable()
        first,second,third,fourth=[self.service() for _ in range(4)]
        for service in (first,second,third):
            self.assertEqual(self.book(service)['status'],'confirmed')
        self.assert_quota_refusal(lambda:self.book(fourth))
        row=self.db.execute('SELECT external_uuid FROM animation_bookings WHERE service_id=?',(first,)).fetchone()
        engine.team_action(self.db,first,row[0],'cancel','admin')
        self.assertEqual(self.book(fourth)['status'],'confirmed')

    def test_ongoing_counts_until_end(self):
        self.enable(1)
        sid=self.service()
        self.book(sid)
        from zoneinfo import ZoneInfo
        day=datetime.fromisoformat(self.f.day).date()
        now=datetime.combine(day,datetime.strptime('15:00','%H:%M').time(),ZoneInfo('Europe/Paris'))
        person=self.db.execute('SELECT id FROM users WHERE id=?',(self.f.a,)).fetchone()
        self.assertEqual(quota.overview(self.db,[person],'production',now)['participants'][0]['active'],1)
        self.assertEqual(quota.overview(self.db,[person],'production',now+timedelta(hours=1))['participants'][0]['active'],0)

    def test_family_checks_each_participant_without_partial_booking(self):
        self.enable(1)
        first,second=self.service(),self.service()
        self.book(first,self.f.b,[self.f.b,self.f.c])
        self.assert_quota_refusal(lambda:self.book(second,self.f.a,[self.f.a,self.f.c]))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM animation_bookings WHERE service_id=?',(second,)).fetchone()[0],0)
        self.assertEqual(self.book(second,self.f.a,[self.f.a,self.f.d])['count'],2)

    def test_disabled_then_grandfathered_never_cancels(self):
        self.assertFalse(quota.settings(self.db)['enabled'])
        for _ in range(9):self.book(self.service())
        self.enable()
        self.assert_quota_refusal(lambda:self.book(self.service()))
        person=self.db.execute('SELECT id FROM users WHERE id=?',(self.f.a,)).fetchone()
        self.assertEqual(quota.overview(self.db,[person],'production')['participants'],
                         [dict(person=self.f.a,active=9,remaining=0)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM animation_bookings WHERE status='confirmed'").fetchone()[0],9)

    def test_waitlist_excluded_skips_blocked_group_without_deleting_it(self):
        self.enable(1)
        first,second=self.service(),self.service(1)
        self.db.execute("UPDATE animation_reservation_config SET waitlist_limit_mode='unlimited' WHERE service_id=?", (second,))
        self.db.commit()
        self.book(first)
        self.book(second,self.f.b)
        self.assertEqual(self.book(second)['status'],'waitlisted')
        self.assertEqual(self.book(second,self.f.older)['status'],'waitlisted')
        row=self.db.execute('SELECT external_uuid FROM animation_bookings WHERE service_id=? AND user_id=?',(second,self.f.b)).fetchone()
        engine.team_action(self.db,second,row[0],'cancel','admin')
        states=dict(self.db.execute('SELECT user_id,status FROM animation_bookings WHERE service_id=?',(second,)))
        self.assertEqual((states[self.f.a],states[self.f.older]),('waitlisted','offer_pending'))

    def test_waitlist_included_promotes_without_double_count(self):
        self.enable(1,waitlist=True)
        first,second=self.service(1),self.service()
        self.book(first,self.f.b)
        self.assertEqual(self.book(first)['status'],'waitlisted')
        self.assert_quota_refusal(lambda:self.book(second))
        row=self.db.execute('SELECT external_uuid FROM animation_bookings WHERE service_id=? AND user_id=?',(first,self.f.b)).fetchone()
        engine.team_action(self.db,first,row[0],'cancel','admin')
        state=self.db.execute('SELECT status FROM animation_bookings WHERE service_id=? AND user_id=?',(first,self.f.a)).fetchone()[0]
        self.assertEqual(state,'offer_pending')

    def test_override_requires_admin_and_records_actual_exception(self):
        self.enable(1,admin=True)
        first,second=self.service(),self.service()
        self.book(first)
        self.assert_quota_refusal(lambda:self.book(second,staff=True,staff_role='moderator',quota_override=True))
        self.assert_quota_refusal(lambda:self.book(second,staff_role='admin',quota_override=True))
        self.assertEqual(self.book(second,staff=True,staff_role='admin',quota_override=True)['status'],'confirmed')
        self.assertEqual(self.db.execute("SELECT actor_role FROM reservation_actions WHERE action='quota_override'").fetchone()[0],'admin')

    def test_parallel_requests_for_last_quota_place(self):
        self.enable(1)
        barrier=threading.Barrier(2)
        def reserve(service):
            with sqlite3.connect(self.f.f.database_path,timeout=10) as db:
                db.row_factory=sqlite3.Row
                db.execute('PRAGMA foreign_keys=ON')
                barrier.wait(timeout=10)
                try:return self.book(service,db=db)['status']
                except BusinessRefusal as error:return error.outcome
        services=[self.service(),self.service()]
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(reserve,services),['quota','confirmed'])

    def test_guest_contact_is_not_used_as_quota_identity(self):
        self.enable(1)
        self.book(self.service())
        count=self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        template=dict(first_name='Visiteur',last_name='EXEMPLE',birth_date='1990-01-01',email='shared@example.invalid')
        for person in ('Personne Fictive A','Personne Fictive B'):
            value=engine.reserve_guest(self.db,dict(template,first_name=person),self.service(),None,secrets.token_urlsafe(32))
            self.assertEqual(value['status'],'confirmed')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0],count)
