"""Capacity-only exceptions in the shared reservation transaction."""
import secrets
import unittest
from tests import test_family_waitlist as fixtures
import family_reservations as family
from reservations_sync import booking_capacity_used


class Capacity(unittest.TestCase):
    def setUp(self):
        self.q = fixtures.WaitlistTests()
        self.q.setUp()
        self.addCleanup(self.q.doCleanups)
        self.db, self.sid, self.f = self.q.db, self.q.service, self.q.f

    def book(self, who, policy='exception', key=None, role='admin', source='administration'):
        return family.reserve(self.db, who, [who], self.sid, None, key or secrets.token_hex(16),
                              source=source, staff=True, staff_role=role, capacity_policy=policy)

    def tally(self):
        return (booking_capacity_used(self.db,self.sid),
                self.db.execute('SELECT capacity FROM animation_reservation_config WHERE service_id=?',(self.sid,)).fetchone()[0],
                self.db.execute("SELECT COUNT(*) FROM reservation_actions WHERE action='confirm_capacity_override'").fetchone()[0])

    def test_six_plus_one_and_replay(self):
        self.db.execute("UPDATE animation_reservation_config SET capacity=6 WHERE service_id=?",(self.sid,))
        self.db.commit()
        self.q.full()
        self.book(self.f.a)
        self.assertEqual(self.tally(),(5,6,0))
        self.book(self.f.b,'only_free')
        with self.assertRaises(ValueError):self.book(self.f.other,'only_free')
        self.assertEqual(self.tally(),(6,6,0))
        key=secrets.token_hex(16)
        extra=self.book(self.f.other,key=key)
        self.assertEqual(self.book(self.f.other,key=key),extra)
        with self.assertRaises(ValueError):self.book(self.f.other,'only_free',key)
        self.assertEqual(self.tally(),(7,6,1))
        self.f.f.login_admin()
        page=self.q.client.get(f'/admin/animations/{self.sid}/inscriptions')
        self.assertEqual(page.status_code,200)
        self.assertIn("Inscription exceptionnelle",page.text)
        self.q.cancel(extra)
        self.assertEqual(self.tally(),(6,6,1))

    def test_promise_and_queue_preserved(self):
        full=self.q.full()
        first=self.q.book([self.f.a])
        second=self.q.book([self.f.b])
        self.q.cancel(full[0])
        self.assertEqual(self.q.status(first),'offer_pending')
        extra=self.book(self.f.other)
        self.assertEqual(self.tally(),(5,4,1))
        self.q.cancel(full[1])
        self.assertEqual(self.q.status(second),'waitlisted')
        self.assertEqual(self.q.status(first),'offer_pending')
        self.q.cancel(extra)
        self.assertEqual(self.q.status(second),'offer_pending')
        self.assertEqual(self.tally(),(4,4,1))

    def test_multiple_and_held_place_expiry(self):
        from datetime import timedelta
        from family_waitlist import process_due
        from mcp_238 import overview
        full=self.q.full()
        proposal=self.q.book([self.f.teen])
        self.q.cancel(full[0])
        self.assertEqual(self.q.status(proposal),'offer_pending')
        a=self.book(self.f.a)
        self.book(self.f.b)
        self.assertEqual(self.tally(),(6,4,2))
        self.assertEqual(overview(self.db,self.sid)['exceptional'],2)
        process_due(self.db,self.q.now+timedelta(hours=25))
        self.assertEqual(self.q.status(proposal),'expired')
        self.assertEqual(self.tally(),(5,4,2))
        self.q.cancel(a)
        self.assertEqual(overview(self.db,self.sid)['exceptional'],1)
        self.assertEqual(self.tally(),(4,4,2))

    def test_parallel_wordpress_cannot_take_extra_place(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from contextlib import closing
        self.q.full()
        start=Barrier(2)
        def run(admin):
            uid=self.f.a if admin else self.f.b
            with closing(self.f.f.database()) as db:
                db.execute("PRAGMA foreign_keys=ON")
                start.wait(timeout=10)
                return family.reserve(db,uid,[uid],self.sid,None,secrets.token_hex(16),
                    source='administration' if admin else 'wordpress',staff=admin,
                    staff_role='admin' if admin else None,
                    capacity_policy='exception' if admin else 'usual')['status']
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(run,[True,False])),['confirmed','waitlisted'])
        self.assertEqual(self.tally(),(5,4,1))
        self.assertFalse(self.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_denials(self):
        self.q.full()
        for who, opts in [(self.f.a,dict(role='moderator')), (self.f.a,dict(source='wordpress')),
                          (self.f.c,{}), (self.q.fill[0],{})]:
            with self.assertRaises(ValueError):self.book(who,**opts)
        self.assertEqual(self.tally(),(4,4,0))

    def test_exports(self):
        import csv,io
        from pypdf import PdfReader
        self.q.full()
        extra=self.book(self.f.other)
        self.f.f.login_admin()
        stem=f'/admin/animations/{self.sid}/inscriptions'
        for expected in [1,0]:
            table=list(csv.DictReader(io.StringIO(self.q.client.get(stem+'.csv').text.lstrip('\ufeff')),delimiter=';'))
            self.assertEqual(sum(r['Inscription exceptionnelle']=='Oui' for r in table),expected)
            doc=PdfReader(io.BytesIO(self.q.client.get(stem+'.pdf').data))
            self.assertEqual(''.join(p.extract_text() for p in doc.pages).count('exceptionnelle'),expected)
            if expected:self.q.cancel(extra)
