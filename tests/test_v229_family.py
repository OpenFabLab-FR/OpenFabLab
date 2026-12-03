"""One waiting child refers to an existing confirmed booking on the same slot."""
import secrets
import unittest
from tests import test_family_waitlist as fixtures
import family_reservations as bookings
import family_waitlist as waiting
from reservations_sync import booking_capacity_used
from outbound_actions import public_catalogue


class Companion(unittest.TestCase):
    def setUp(self):
        self.q=fixtures.WaitlistTests();self.q.setUp();self.addCleanup(self.q.doCleanups)
        self.db=self.q.db;self.service=self.q.service;self.f=self.q.f
        self.db.execute("UPDATE animation_reservation_config SET waitlist_limit_mode='custom',waitlist_limit_value=2 WHERE service_id=?",(self.service,))
        self.db.commit()
        self.adult=self.q.book([self.f.a]);self.fills=[self.q.book([p]) for p in self.q.fill[:3]]

    def dependent(self,child=None,key=None):
        return bookings.reserve(self.db,self.f.a,[child or self.f.c],self.service,None,key or secrets.token_urlsafe(32),guardian_waitlist=True)

    def test_confirmed_group_intact_only_child_and_idempotent(self):
        self.q.book([self.f.teen]);meta_before=self.q.meta(self.adult)
        key=secrets.token_urlsafe(32)
        child=self.dependent(key=key)
        self.assertEqual(self.dependent(key=key),child)
        self.assertEqual((child['count'],child['status'],child['guardian_waitlist']),(1,'waitlisted',True))
        self.assertEqual(self.q.meta(self.adult),meta_before)
        self.assertEqual(booking_capacity_used(self.db,self.service),4)
        self.assertEqual(self.db.execute('SELECT guardian_booking_uuid FROM family_booking_companions').fetchone()[0],self.adult['booking_uuids'][0])
        with self.assertRaisesRegex(ValueError,'liste d’attente'):
            self.dependent(self.f.d)

    def test_promotion_requires_same_guardian_and_withdraws_offer(self):
        child=self.dependent()
        self.q.cancel(self.fills[0]);self.assertEqual(self.q.status(child),'offer_pending')
        self.q.cancel(self.adult);self.assertEqual(self.q.status(child),'waitlisted')
        self.assertTrue(self.db.execute("SELECT 1 FROM family_booking_history WHERE group_uuid=? AND status='guardian_review'",(child['group_uuid'],)).fetchone())
        waiting.process_due(self.db);self.assertEqual(self.q.status(child),'waitlisted')

    def test_admin_requires_explicit_action_and_rejects_nonlinked_child(self):
        uuid=self.adult['booking_uuids'][0]
        with self.assertRaisesRegex(ValueError,'reste inchangé'):
            bookings.team_action(self.db,self.service,uuid,'add','admin',self.f.c)
        result=bookings.team_action(self.db,self.service,uuid,'add_waitlist','admin',self.f.c)
        self.assertTrue(result['guardian_waitlist']);self.assertEqual(result['status'],'waitlisted')
        with self.assertRaisesRegex(ValueError,'responsable'):
            bookings.team_action(self.db,self.service,self.fills[0]['booking_uuids'][0],'add_waitlist','admin',self.f.d)

    def test_explicit_admin_force_confirms_only_waiting_child_and_preserves_capacity(self):
        child=self.dependent();uid=child['booking_uuids'][0]
        previous=self.q.meta(self.adult)
        self.q.f.f.login_admin()
        path=f'/admin/animations/{self.service}/inscriptions'
        with self.q.client.session_transaction() as state:
            state['pin_csrf']='fixture-csrf'
        post=dict(action='confirm', csrf_token='fixture-csrf')
        page=self.q.client.get(path).get_data(as_text=True)
        # Exercise the POST even if an earlier template hides the control.
        self.assertEqual(self.q.client.post(f'{path}/{uid}/action',data={**post,'csrf_token':'bad','capacity_override':'1'}).status_code,400)
        self.assertEqual(self.q.client.post(f'{path}/{uid}/action',data=post).status_code,302)
        self.assertEqual(self.q.status(child),'waitlisted')
        self.assertEqual(self.q.client.post(f'{path}/{uid}/action',data={**post,'capacity_override':'1'}).status_code,302)
        self.assertEqual(self.q.status(child),'confirmed')
        self.assertIn('name="capacity_override"',page)
        self.assertEqual(self.q.meta(self.adult),previous)
        self.assertEqual(booking_capacity_used(self.db,self.service),5)
        self.assertEqual(self.db.execute('SELECT capacity FROM animation_reservation_config WHERE service_id=?',(self.service,)).fetchone()[0],4)
        self.assertEqual(self.db.execute("SELECT actor_role FROM reservation_actions WHERE action='confirm_capacity_override' AND booking_uuid=?",(uid,)).fetchone()[0],'admin')
        self.assertIn('Dépassement de capacité confirmé',self.q.client.get(path).get_data(as_text=True))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM family_booking_companions').fetchone()[0],1)
        self.assertEqual(self.q.book([self.f.teen])['status'],'waitlisted')
        catalogue=next(item for item in public_catalogue(self.db,'production',include_limits=True)
                       if item['service_id']==self.service)
        self.assertEqual((catalogue['available'],catalogue['waiting']),(0,1))
        self.assertFalse(self.db.execute('SELECT 1 FROM reservation_outbox WHERE entity_key=?',(uid,)).fetchone())

    def test_overflow_never_implies_family_or_quota_override(self):
        child=self.dependent();uid=child['booking_uuids'][0]
        for role in ('moderator',None):
            with self.subTest(role=role),self.assertRaises(ValueError):
                bookings.team_action(self.db,self.service,uid,'confirm',role,capacity_override=True)
        with self.assertRaisesRegex(ValueError,'quota'):
            from unittest.mock import patch
            with patch('booking_quota.check',side_effect=ValueError('quota atteint')) as check:
                bookings.team_action(self.db,self.service,uid,'confirm','admin',capacity_override=True)
            self.assertFalse(check.call_args.kwargs['override'])
        self.q.cancel(self.adult)
        with self.assertRaisesRegex(ValueError,'responsable'):
            bookings.team_action(self.db,self.service,uid,'confirm','admin',capacity_override=True)
        self.assertEqual(self.q.status(child),'waitlisted')
        self.assertFalse(self.db.execute("SELECT 1 FROM reservation_actions WHERE action='confirm_capacity_override'").fetchone())
