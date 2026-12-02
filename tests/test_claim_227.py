import json
import sqlite3
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import online_accounts as service
from outbound_actions import transaction
from online_admin import pending_access, access_status
from tests import test_online_accounts as fixture


class ClaimTests(unittest.TestCase):
    def setUp(self):
        portal=fixture.Portal()
        portal.setUp()
        self.addCleanup(portal.doCleanups)
        self.portal=portal
        self.db=portal.db
        self.f=portal.f
        self.user=self.f.other
        self.address='person6@example.invalid'

    def setting(self,key,value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO app_settings(key,value) VALUES(?,?)',(key,value))

    def start(self,address=None):
        self.assertEqual(self.portal.call('login',email=address or self.address),service.PUBLIC_REPLY)
        return self.portal.ticket()

    def reason(self):
        return json.loads(self.db.execute("SELECT data FROM online_requests WHERE state='review'").fetchone()[0])['_review_reason']

    def test_volunteer_auto_binds_without_altering_history_or_extra_discord(self):
        self.setting('online_claim_auto','1')
        self.setting('online_discord_signup_review','1')
        with self.db:self.db.execute("UPDATE users SET category='volunteer' WHERE id=?",(self.user,))
        self.f.book([self.user],owner=self.user)
        before={table:[tuple(row) for row in self.db.execute('SELECT * FROM '+table)] for table in
                ('users','sessions','animation_bookings','user_family_links')}
        t=self.start()
        self.assertIsNone(self.db.execute('SELECT 1 FROM online_identities').fetchone())
        answer=self.portal.call('confirm',ticket=t,include_profile=True)
        self.assertTrue(answer['signed_in'])
        self.assertEqual(answer['profile']['me']['public_id'],'2007')
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM online_requests').fetchone()[0],0)
        audit=self.db.execute("SELECT entity_key,actor_role,details_json FROM evolution_audit WHERE entity_type='online_access'").fetchone()
        self.assertEqual((audit[0],audit[1],json.loads(audit[2])['kind']),(str(self.user),'automatic','claim'))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM reservation_discord_events WHERE event_type IN ('online_claim_activated_auto','online_signup_review','online_activated')").fetchone()[0],0)
        for table,rows in before.items():
            self.assertEqual([tuple(row) for row in self.db.execute('SELECT * FROM '+table)],rows)
        self.f.f.login_admin()
        self.assertIn('Automatique',self.f.client.get(f'/admin/usagers/{self.user}/modifier').text)
        with self.assertRaises(ValueError):self.portal.call('confirm',ticket=t)

    def test_pending_manual_remains_pending_when_enabling_and_has_direct_link(self):
        self.setting('online_discord_signup_review','1')
        self.portal.now=int(time.time())
        result=self.portal.call('confirm',ticket=self.start())
        self.assertNotIn('signed_in',result)
        self.assertEqual(self.reason(),'disabled')
        pending=pending_access(self.db,self.portal.now)[self.user]
        self.setting('online_claim_auto','1')
        self.assertEqual(access_status(self.db,self.db.execute('SELECT * FROM users WHERE id=?',(self.user,)).fetchone(),self.portal.now)['state'],'Activation en attente')
        self.f.f.login_admin()
        directory=self.f.client.get('/admin/usagers')
        self.assertIn('Examiner la demande',directory.text)
        page=self.f.client.get('/admin/usagers/demandes?demande='+pending['id'])
        self.assertIn('est désactivée',page.text)
        self.assertIn('Adresse e-mail confirmée',page.text)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM reservation_discord_events WHERE event_type='online_signup_review'").fetchone()[0],1)
        self.portal.email()  # The first verified request's notice, not another ticket.
        t=self.start()
        self.assertNotIn('signed_in',self.portal.call('confirm',ticket=t))
        self.assertFalse(self.db.execute('SELECT 1 FROM online_identities').fetchone())
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM online_requests WHERE state='review'").fetchone()[0],1)

    def test_shared_recent_inactive_staff_minor_and_family_require_review(self):
        self.setting('online_claim_auto','1')
        t=self.start()
        with self.db:self.db.execute('UPDATE users SET email=? WHERE id=?',(self.address,self.f.a))
        self.portal.call('confirm',ticket=t)
        self.assertEqual(self.reason(),'shared')
        self.assertFalse(pending_access(self.db,self.portal.now))
        with self.db:
            self.db.execute("UPDATE users SET email='person0@example.invalid' WHERE id=?",(self.f.a,))
        for case in ('recent','inactive','sensitive','age','family','identity','revoked'):
            with self.subTest(case=case):
                with self.db:
                    self.db.execute('DELETE FROM online_requests')
                    self.db.execute('DELETE FROM online_mail')
                    self.db.execute('DELETE FROM online_limits')
                t=self.start()
                with self.db:
                    if case=='recent':
                        self.db.execute("UPDATE users SET updated_at='2033-05-17T00:00:00+00:00' WHERE id=?",(self.user,))
                    if case=='inactive':self.db.execute('UPDATE users SET active=0 WHERE id=?',(self.user,))
                    if case=='sensitive':self.db.execute("UPDATE users SET category='staff' WHERE id=?",(self.user,))
                    if case=='age':self.db.execute("UPDATE users SET birth_date='2020-01-01' WHERE id=?",(self.user,))
                    if case=='family':
                        import family_model
                        family_model.link(self.db,self.f.c,self.user)
                    if case=='identity':self.db.execute('INSERT INTO online_identities VALUES(?,?,?)',(self.user,self.address,self.portal.now))
                    if case=='revoked':service.access_audit(self.db,self.user,'claim','revoked','admin',self.portal.now,'fake-review')
                self.assertNotIn('signed_in',self.portal.call('confirm',ticket=t))
                self.assertEqual(self.reason(),case)
                self.assertFalse(self.db.execute('SELECT 1 FROM online_sessions').fetchone())
                with self.db:
                    self.db.execute("UPDATE users SET active=1,category='user',birth_date=printf('%s-01-01',birth_year),updated_at=NULL WHERE id=?",(self.user,))
                    self.db.execute('DELETE FROM user_family_links WHERE responsible_id=?',(self.user,))
                    self.db.execute('DELETE FROM online_identities')

    def test_demand_does_not_follow_address_reassigned_between_issue_and_confirmation(self):
        self.setting('online_claim_auto','1')
        t=self.start()
        with self.db:
            self.db.execute("UPDATE users SET email='changed@example.invalid' WHERE id=?",(self.user,))
            self.db.execute('UPDATE users SET email=? WHERE id=?',(self.address,self.f.a))
            self.db.execute('DELETE FROM user_family_links WHERE responsible_id=?',(self.f.a,))
        self.assertNotIn('signed_in',self.portal.call('confirm',ticket=t))
        self.assertEqual(self.reason(),'changed')
        self.assertFalse(pending_access(self.db,self.portal.now))

    def test_two_confirmations_compete_for_one_online_identity(self):
        self.setting('online_claim_auto','1')
        self.setting('online_discord_claim_activated_auto','1')
        first=self.start()
        self.portal.browser='b'*64
        second=self.start()
        self.portal.browser='c'*64
        with self.assertRaises(ValueError):self.portal.call('confirm',ticket=first)
        db_path=self.db.execute('PRAGMA database_list').fetchone()[2]
        gate=Barrier(2)
        def finish(pair):
            token,browser=pair
            db=sqlite3.connect(db_path,timeout=10)
            db.row_factory=sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            try:
                gate.wait(5)
                try:
                    with transaction(db):return service.confirm(db,token,browser,self.portal.now)
                except ValueError as error:
                    self.assertEqual(str(error),service.EXPIRED)
                    return {}
            finally:db.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            reply=list(pool.map(finish,((first,'a'*64),(second,'b'*64))))
        self.assertEqual(sum(r.get('signed_in',False) for r in reply),1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM online_identities').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM online_requests').fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM reservation_discord_events WHERE event_type='online_claim_activated_auto'").fetchone()[0],1)
