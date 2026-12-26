"""Fictional occurrence lifecycle: no external notifications or live data."""
import json
import secrets
import sqlite3
import threading
import unittest
from datetime import datetime, timedelta, timezone

from tests import test_families
import animation_lifecycle as events
import family_model
import family_reservations as engine
import family_waitlist
from animation_attendance import manual, period_observations
from reservation_overview import report
from reservations_sync import save_sync_secret
from statistics_quality import service_statistics


class OccurrenceTests(unittest.TestCase):
    def setUp(self):
        self.f = test_families.FamilyTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db = self.f.db
        self.db.execute('PRAGMA foreign_keys=ON')
        self.client = self.f.client
        self.f.f.login_admin()
        self.sid = self.f.service
        self.path = '/admin/animations/' + str(self.sid)
        self.token = self.f.csrf(self.client.get(self.path + '/modifier'))
        self.revision = self.db.execute('SELECT updated_at FROM fablab_services WHERE id=?', (self.sid,)).fetchone()[0]

    def post(self, action, **data):
        return self.client.post(self.path + '/' + action, data={'evolution_csrf': self.token, **data})

    def cancel(self, **data):
        response = self.post('annuler', **dict(dict(confirm='1', reason='Interne fictif', revision=self.revision), **data))
        self.assertEqual(response.status_code, 302)
        self.assertIsNotNone(events.cancellation(self.db, self.sid))

    def fixture(self):
        # Three real confirmations and one queued booking. The public limit is
        # subsequently raised, without running a worker before cancellation.
        f = self.f
        with self.db:
            self.db.execute("UPDATE fablab_services SET title='Carrousel fictif',expected_participants=5 WHERE id=?", (self.sid,))
            self.db.execute('UPDATE animation_reservation_config SET capacity=3 WHERE service_id=?', (self.sid,))
        self.first = f.book([f.a, f.c, f.d])
        manual(self.db, self.sid, self.first['booking_uuids'][0], 'present', 'admin')
        self.wait = f.book([f.other], owner=f.other)
        self.assertEqual(self.wait['status'], 'waitlisted')
        with self.db:
            self.db.execute('UPDATE animation_reservation_config SET capacity=5 WHERE service_id=?', (self.sid,))

    def records(self):
        return {t: list(map(tuple, self.db.execute('SELECT * FROM ' + t))) for t in
                ('animation_bookings', 'family_booking_groups', 'family_booking_history',
                 'animation_attendance_origin', 'animation_slots', 'animation_walkins')}

    def test_freeze_queue_attendance_silence_and_retry(self):
        self.fixture()
        before = self.records()
        self.cancel()
        first = dict(events.cancellation(self.db, self.sid))
        self.assertEqual((first['confirmed'], first['capacity'], first['waiting']), (3, 5, 1))
        self.assertEqual((first['actor'], first['reason']), ('admin', 'Interne fictif'))
        self.assertIsNotNone(datetime.fromisoformat(first['cancelled_at']).tzinfo)
        self.cancel(reason='Autre')
        self.assertEqual(first, dict(events.cancellation(self.db, self.sid)))
        family_waitlist.process_due(self.db, datetime.now(timezone.utc) + timedelta(days=40))
        for url in (self.path+'/modifier', self.path+'/inscriptions', '/admin/animations',
                    '/admin/animations/suivi-des-reservations'):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            self.assertIn('Annulée', resp.get_data(as_text=True))
        self.assertEqual(self.records(), before)
        for table in ('family_booking_emails', 'reservation_discord_events'):
            self.assertFalse(self.db.execute("SELECT 1 FROM "+table+" WHERE state='pending'").fetchone())
        with self.assertRaises(ValueError):
            engine.team_action(self.db, self.sid, self.wait['booking_uuids'][0], 'confirm', 'admin', capacity_override=True)
        with self.assertRaises(ValueError):
            engine.delete_animation(self.db, self.sid)
        with self.db:
            self.db.execute("UPDATE animation_bookings SET status='cancelled' WHERE external_uuid=?", (self.first['booking_uuids'][1],))
        self.assertEqual(events.cancellation(self.db, self.sid)['confirmed'], 3)
        data = report(self.db, self.f.day, self.f.day)
        self.assertEqual(data['rows'][0]['confirmed'], 3)
        self.assertEqual(data['summary']['capacity'], 0)
        self.assertIsNone(data['summary']['fill'])

    def test_minimal_rights_confirmation_csrf_and_stale_editor(self):
        self.assertEqual(self.post('annuler', revision=self.revision).status_code, 400)
        self.assertEqual(self.post('annuler', confirm='1', evolution_csrf='bad').status_code, 400)
        self.post('annuler', confirm='1', revision='stale')
        self.post('annuler', confirm='1', revision=self.revision, reason='x'*501)
        with self.client.session_transaction() as s:
            s['access_role'] = 'moderator'
        denied = self.post('annuler', confirm='1', revision=self.revision)
        self.assertEqual(denied.status_code, 302)
        self.assertNotIn(self.path, denied.location)
        self.assertIsNone(events.cancellation(self.db, self.sid))
        with self.client.session_transaction() as s:
            s.clear()
        self.f.f.login_admin()
        self.token = self.f.csrf(self.client.get(self.path + '/modifier'))
        self.cancel(reason='')
        self.assertEqual(self.post('modifier', online_enabled='1').status_code, 400)
        self.assertEqual(self.db.execute('SELECT enabled FROM animation_reservation_config WHERE service_id=?',
                                         (self.sid,)).fetchone()[0], 0)

    def test_wp_signed_stale_form_catalogue_guest_and_staff(self):
        from tests.test_guest_reservations import GuestTests
        from outbound_actions import process_action
        f = self.f
        f.secret = secrets.token_hex(32)
        save_sync_secret(f.f.database_path, f.secret)
        identity = f.signed('identify', dict(service_id=self.sid, public_id='2001', contact='person0@example.invalid'))
        info = identity.get_json()
        self.assertTrue(f.signed('catalogue', {}).get_json()['animations'])
        self.cancel()
        self.assertEqual(f.signed('catalogue', {}).get_json()['animations'], [])
        refused = f.signed('reserve', dict(service_id=self.sid, token=info['token'], consent=True,
                           participants=[info['participants'][0]['key']], request_key=secrets.token_urlsafe(32)))
        self.assertEqual(refused.status_code, 409)
        self.assertNotIn('Interne fictif', refused.get_data(as_text=True))
        self.assertEqual(self.client.get('/animations/'+str(self.sid)+'/famille').status_code, 404)
        for policy in ('exception','wait_only','usual'):
            with self.assertRaises(ValueError):
                engine.reserve(self.db, f.a, [f.a], self.sid, None, secrets.token_hex(20), source='administration',
                               staff=True, staff_role='admin', capacity_policy=policy)
        guest = GuestTests.envelope(self, dict(first_name='Test',last_name='Exemple',email='test@example.invalid'))
        result = process_action(self.db, guest, 'production', f.secret.encode())
        self.assertFalse(result['ok'])
        self.assertEqual(result['message'], 'Animation indisponible.')
        self.assertNotIn('Interne fictif', str(result))
        self.assertFalse(self.db.execute('SELECT 1 FROM animation_bookings').fetchone())

    def test_notice_for_published_occurrence_no_reopening_or_private_data(self):
        from app import read_setting
        from tablet_reservations import local_catalogue
        from outbound_actions import public_catalogue
        self.fixture()
        self.cancel()
        public = self.f.f.app.test_client()
        detail = '/animations/' + str(self.sid)
        for path in ('/animations', detail):
            page = public.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertIn('no-store', page.headers['Cache-Control'])
            self.assertIn('Carrousel fictif', page.text)
            self.assertIn('Annulée', page.text)
            for value in ('Choisir les participants', 'Interne fictif', 'person0@', 'Fictif0', '/reserver'):
                self.assertNotIn(value, page.text)
        self.assertEqual(public.post(detail+'/reserver').status_code, 410)
        self.assertEqual(public.post(detail+'/famille').status_code, 404)
        self.assertFalse(local_catalogue(self.db,read_setting))
        def signed(env='production',now=None,notices=True):
            return public_catalogue(self.db,env,True,True,True,now,include_cancelled=notices)
        self.assertFalse(signed(notices=False))
        self.assertFalse(signed('test'))
        item, = signed()
        self.assertEqual((item['availability_state'],item['available'],item['waitlist_enabled'],item['slots']),
                         ('cancelled',0,False,[]))
        self.assertFalse(any(s in json.dumps(item) for s in ('Interne fictif','person0@','Fictif0','actor','contact_email')))
        until = datetime.fromisoformat(item['publication']['public_until'])
        self.assertTrue(signed(now=until-timedelta(seconds=1)))
        self.assertFalse(signed(now=until))

    def test_next_catalogue_cycle_refreshes_only_the_affected_environment(self):
        from unittest.mock import patch
        import outbound_sync
        class Relay:
            def __init__(self):
                self.snapshots=[]

            def post(self,path,payload):
                if path=='/sync/capabilities':
                    return dict(protocol_version=4,relay_revision=3,outbound_actions_v1=True,
                                waitlist_limits_v1=True,publication_visibility_v1=True,
                                animation_cancellation_v1=True,public_calendar_v1=True)
                self.snapshots.append(payload)
                return {'ok':True,'plugin_version':'2.40'}

        relay=Relay()
        def refresh():
            return outbound_sync.catalogue(self.db,self.f.f.database_path,'https://example.invalid',
                                            client=relay,force=False)
        with patch('runtime_policy.external_allowed',return_value=True), \
                patch('outbound_sync.load_sync_secret',return_value=b'fictional-relay-test'):
            self.assertEqual(refresh()['errors'],[])
            self.assertEqual(len(relay.snapshots),2)
            self.assertEqual(refresh()['errors'],[])
            self.assertEqual(len(relay.snapshots),2)
            self.cancel()
            self.assertEqual(refresh()['errors'],[])
        self.assertEqual(len(relay.snapshots),3)
        latest=relay.snapshots[-1]
        self.assertEqual(latest['environment'],'production')
        self.assertEqual(latest['animations'][0]['availability_state'],'cancelled')
        self.assertNotIn('Interne fictif',json.dumps(latest))

    def test_hidden_before_opening_never_exposed_after_cancellation(self):
        from app import write_setting
        from animation_publication import visibility_key
        from outbound_actions import public_catalogue
        with self.db:
            write_setting(self.db,visibility_key(self.sid),'1')
            self.db.execute("UPDATE animation_reservation_config SET signup_open_at=?",
                            ((datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),))
        self.cancel()
        self.assertFalse(events.cancellation(self.db,self.sid)['was_public'])
        later = datetime.now(timezone.utc)+timedelta(days=5)
        self.assertFalse(public_catalogue(self.db,'production',True,True,True,later,include_cancelled=True))

    def test_draft_cancelled_without_ever_publishing(self):
        with self.db:
            self.db.execute("UPDATE animation_reservation_config SET enabled=0")
        self.cancel()
        self.assertFalse(events.cancellation(self.db,self.sid)['was_public'])
        self.assertEqual(self.client.get('/animations/'+str(self.sid)).status_code,404)

    def test_mail_draft_is_read_only_admin_only_and_localized(self):
        path=self.path+'/message-annulation'
        self.assertEqual(self.client.get(path).status_code,404)
        self.fixture()
        self.cancel()
        before=self.records()
        changes=self.db.total_changes
        addresses,missing=events.notice_contacts(self.db,self.sid)
        self.assertEqual(self.db.total_changes,changes)
        self.assertFalse(missing)
        self.assertEqual(len(addresses),2)
        self.assertEqual(sum(r['confirmed'] for r in addresses),3)
        self.assertEqual(sum(r['waitlisted'] for r in addresses),1)
        for code,title in [('fr','Message d’annulation'),('en','Cancellation message'),
                           ('es','Mensaje de cancelación'),('de','Absagenachricht'),('fi','Peruutusviesti')]:
            with self.client.session_transaction() as s:
                s['admin_language']=code
            page=self.client.get(path)
            self.assertEqual(page.status_code,200)
            self.assertIn('no-store',page.headers['Cache-Control'])
            self.assertIn(title,page.text)
            body=page.text.split('id="notice-body"',1)[1].split('</textarea>',1)[0]
            self.assertIn('Carrousel fictif',body)
            self.assertIn('10:00',body)
            self.assertNotIn('@',body)
            for phrase in ('Interne fictif','Fictif0','mailto:','person2@'):
                self.assertNotIn(phrase,page.text)
        self.assertEqual(before,self.records())
        self.assertEqual(self.client.post(path).status_code,405)
        self.assertFalse(self.db.execute("SELECT 1 FROM family_booking_emails WHERE state='pending'").fetchone())
        with self.client.session_transaction() as s:
            s['access_role']='moderator'
        self.assertIn(self.client.get(path).status_code,(302,403))
        self.assertIn(self.f.f.app.test_client().get(path).status_code,(302,403))

    def test_contacts_shared_missing_withdrawn_and_test(self):
        self.fixture()
        self.cancel()
        with self.db:
            self.db.execute("UPDATE family_booking_groups SET contact_email='EXEMPLE@example.invalid'")
            self.db.execute("UPDATE family_booking_groups SET contact_email=' exemple@example.invalid ' WHERE status='waitlisted'")
        contacts,missing=events.notice_contacts(self.db,self.sid)
        self.assertEqual((len(contacts),len(missing)),(1,0))
        self.assertEqual((contacts[0]['confirmed'],contacts[0]['waitlisted']),(3,1))
        with self.db:
            self.db.execute("UPDATE family_booking_groups SET contact_email='invalide' WHERE status='waitlisted'")
            self.db.execute("UPDATE animation_bookings SET status='cancelled' WHERE status='confirmed'")
        contacts,missing=events.notice_contacts(self.db,self.sid)
        self.assertEqual((len(contacts),len(missing)),(0,1))
        self.assertIn('Sans adresse valide',self.client.get(self.path+'/message-annulation').text)
        with self.db:
            self.db.execute("UPDATE animation_bookings SET environment='test'")
        self.assertEqual(events.notice_contacts(self.db,self.sid),([],[]))

    def test_reschedule_without_date_then_choose_date(self):
        self.fixture()
        self.cancel()
        original = self.records()
        for _ in range(2):
            self.assertEqual(self.post('dupliquer', undated='1').status_code, 302)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM animation_reschedules WHERE service_id IS NULL').fetchone()[0], 1)
        self.assertIn('Date à définir', self.client.get('/admin/animations').get_data(as_text=True))
        self.assertIn('name="service_date" value=""', self.client.get(self.path+'/dupliquer').get_data(as_text=True))
        response = self.post('dupliquer', service_date='2099-02-14', start_time='11:00', end_time='13:00')
        self.assertEqual(response.status_code, 302)
        new = int(response.location.split('/')[-2])
        self.assertEqual(events.history(self.db, new)['original']['id'], self.sid)
        self.assertEqual([r['service_id'] for r in events.history(self.db, self.sid)['reports']], [new])
        config = self.db.execute('SELECT * FROM animation_reservation_config WHERE service_id=?', (new,)).fetchone()
        self.assertFalse(config['enabled'])
        self.assertFalse(config['signup_open_at'])
        self.assertEqual(self.f.f.app.test_client().get('/animations/'+str(new)).status_code,404)
        self.assertEqual(self.records(), original)
        self.assertEqual(report(self.db, '2099-02-14','2099-02-14')['rows'][0]['outcome'], 'Non proposée')
        self.assertNotIn('Interne fictif', self.client.get(response.location).get_data(as_text=True))

    def test_historical_attendance_without_reservation_configuration(self):
        from app import write_setting
        with self.db:
            self.db.execute('DELETE FROM animation_reservation_config WHERE service_id=?', (self.sid,))
            self.db.execute('UPDATE fablab_services SET actual_participants=2 WHERE id=?', (self.sid,))
            write_setting(self.db, 'module_public_reservations', '0')
        after = datetime.now(timezone.utc) + timedelta(days=30)
        self.assertEqual(service_statistics(self.db, 'total', after)['animations_held'], 1)
        self.cancel()
        self.assertEqual(events.cancellation(self.db, self.sid)['confirmed'], 0)
        self.assertEqual(self.db.execute('SELECT actual_participants FROM fablab_services WHERE id=?', (self.sid,)).fetchone()[0], 2)
        response = self.post('dupliquer', service_date='2099-02-14', start_time='11:00', end_time='13:00')
        self.assertEqual(response.status_code, 302)
        stats = service_statistics(self.db, 'total', after)
        self.assertEqual((stats['animations_held'], stats['animations_cancelled'], stats['animations_not_offered']), (0, 1, 1))

    def test_existing_offer_cannot_be_accepted_or_expire(self):
        with self.db:
            self.db.execute('UPDATE animation_reservation_config SET capacity=1')
        first = self.f.book([self.f.a])
        second = self.f.book([self.f.other], owner=self.f.other)
        engine.team_action(self.db, self.sid, first['booking_uuids'][0], 'cancel','admin')
        token = json.loads(self.db.execute("SELECT payload_json FROM family_booking_emails WHERE kind='offer_pending'").fetchone()[0])['token']
        self.cancel()
        with self.assertRaises(ValueError):
            family_waitlist.respond(self.db, token, 'accept')
        with self.assertRaises(ValueError):
            family_waitlist.respond_as_owner(self.db, second['group_uuid'], self.f.other, 'production','accept')
        family_waitlist.process_due(self.db, datetime.now(timezone.utc)+timedelta(days=50))
        self.assertEqual(events.cancellation(self.db, self.sid)['confirmed'], 0)
        contacts,missing=events.notice_contacts(self.db,self.sid)
        self.assertEqual((len(contacts),len(missing),contacts[0]['offer_pending']),(1,0,1))
        with self.db:
            self.db.execute("UPDATE family_booking_groups SET offer_expires_at='2001-01-01T00:00:00Z'")
        self.assertEqual(events.notice_contacts(self.db,self.sid),([],[]))
        self.assertEqual(self.db.execute('SELECT status FROM family_booking_groups WHERE group_uuid=?',
                                        (second['group_uuid'],)).fetchone()[0], 'offer_pending')

    def test_mixed_report_excludes_cancelled_without_losing_history(self):
        from app import save_animation_form
        from activity_metrics import popularity
        self.fixture()
        self.cancel()
        f = self.f
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            other = save_animation_form(self.db, dict(title='Atelier ouvert', service_type='animation',
                service_date=f.day, start_time='14:00', end_time='16:00', expected_participants='4',
                online_enabled='1', capacity='4', minimum_age='0'))
        booking = engine.reserve(self.db, f.a, [f.a], other, None, secrets.token_hex(20))
        manual(self.db, other, booking['booking_uuids'][0], 'present', 'admin')
        later = datetime.now(timezone.utc)+timedelta(days=30)
        counts = service_statistics(self.db,'total',later)
        self.assertEqual((counts['animations_held'], counts['animations_cancelled'], counts['animation_participants']), (1,1,1))
        self.assertEqual(counts['animations_cancelled_confirmed'], 3)
        overview = report(self.db, f.day, f.day, now=later)
        self.assertEqual(overview['summary']['fill'], 25)
        self.assertEqual(overview['days'][f.day], dict(capacity=4,confirmed=1))
        self.assertEqual(popularity(self.db, f.day, f.day, now=later)['summary']['fill'], 25)
        self.assertEqual(set(period_observations(self.db,f.day,f.day,now=later)), {other})
        csv = self.client.get('/admin/exports/animations.csv?year=total').get_data(as_text=True)
        self.assertIn('Annulée', csv)
        self.assertNotIn('Interne fictif', csv)

    def test_additive_schema_migration_and_rollback_on_synthetic_rows(self):
        self.fixture()
        before = self.records()
        self.db.execute('DROP TABLE animation_reschedules')
        self.db.execute('DROP TABLE animation_cancellations')
        self.db.execute('PRAGMA user_version=35')
        def interrupt(db):
            raise RuntimeError('interruption')
        with self.assertRaisesRegex(RuntimeError,'interruption'):
            family_model.migrate(self.db, interrupt)
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0], 35)
        self.assertFalse(self.db.execute("SELECT 1 FROM sqlite_schema WHERE name='animation_cancellations'").fetchone())
        family_model.migrate(self.db)
        family_model.migrate(self.db)
        self.assertEqual(self.records(), before)
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())

    def test_serialization_with_concurrent_booking(self):
        barrier = threading.Barrier(2)
        errors = []
        def reserve():
            with sqlite3.connect(self.f.f.database_path) as db:
                db.row_factory = sqlite3.Row
                barrier.wait(timeout=5)
                try:
                    engine.reserve(db,self.f.a,[self.f.a],self.sid,None,secrets.token_hex(20))
                except ValueError as exc:
                    if 'indisponible' not in str(exc):
                        errors.append(str(exc))
                except Exception as exc:
                    errors.append(type(exc).__name__)
        worker = threading.Thread(target=reserve)
        worker.start()
        barrier.wait(timeout=5)
        events.cancel(self.db,self.sid,'admin','',self.revision)
        worker.join(timeout=10)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(events.cancellation(self.db,self.sid)['confirmed'],
                         self.db.execute("SELECT count(*) FROM animation_bookings WHERE status='confirmed'").fetchone()[0])

    def test_multiple_slots_one_occurrence_and_offline_publication(self):
        from app import save_animation_form
        from outbound_actions import public_catalogue
        from public_snapshot import build
        from booking_quota import count, settings
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            save_animation_form(self.db, dict(title='Deux créneaux', service_type='animation',
                service_date=self.f.day, start_time='10:00', end_time='12:00', expected_participants='4',
                online_enabled='1', booking_mode='slots', slot_duration_minutes='60', slot_gap_minutes='0',
                slot_capacity='2', minimum_age='0'), self.sid)
        self.revision = self.db.execute('SELECT updated_at FROM fablab_services WHERE id=?',(self.sid,)).fetchone()[0]
        slots = [r[0] for r in self.db.execute('SELECT slot_uuid FROM animation_slots WHERE active=1')]
        self.assertEqual(len(slots), 2)
        for key in slots:
            self.f.book([self.f.a], slot=key)
        def events_visible():
            return [r for r in build(self.db,'production',calendar=True,history=True)['calendar']
                    if r.get('service_id')==self.sid]
        self.assertTrue(events_visible())
        def quota():
            return len(list(count(self.db, self.f.a, 'production', settings(self.db), datetime.now(timezone.utc))))
        self.assertEqual(quota(), 2)
        self.cancel()
        self.assertFalse(events_visible())
        notice, = [e for e in build(self.db,'production',calendar=True,history=True,details=True,
                                    include_cancelled=True)['calendar'] if e.get('service_id')==self.sid]
        self.assertEqual(notice['availability_state'],'cancelled')
        self.assertNotIn('slots',notice)
        self.assertEqual(quota(), 0)
        self.assertEqual(events.cancellation(self.db, self.sid)['confirmed'], 2)
        self.assertFalse(public_catalogue(self.db, 'production'))
        for key in slots:
            with self.assertRaises(ValueError):
                self.f.book([self.f.other],owner=self.f.other,slot=key)
        self.assertEqual(self.client.get(self.path+'/calendrier.ics').status_code,410)
        csv = self.client.get(self.path+'/inscriptions.csv').get_data(as_text=True)
        self.assertIn('Annulée', csv)
        self.assertNotIn('Interne fictif', csv)
        self.assertTrue(self.client.get(self.path+'/inscriptions.pdf').data.startswith(b'%PDF'))

    def test_queued_notifications_and_claimed_reminder_are_silent(self):
        from unittest.mock import patch
        import automatic_reminders
        import reservation_notifications as discord
        from app import write_setting
        from welcome_mail import save_config
        from zoneinfo import ZoneInfo
        path = self.f.f.database_path
        save_config(path, dict(host='smtp.example.invalid', port=587, security='starttls', username='test',
                               password='fiction', sender_name='Exemple', sender_email='lab@example.invalid', reply_to=''))
        start = datetime.fromisoformat(self.f.day + 'T10:00').replace(tzinfo=ZoneInfo('Europe/Paris'))
        now = start.astimezone(timezone.utc) - timedelta(hours=24)
        with self.db:
            for name, value in dict(discord_notifications_enabled='1', reservation_reminder_enabled='1',
                    reservation_reminder_hours='48', reservation_link_mode='local',
                    reservation_public_url='https://example.invalid',
                    v214_reminders_available_since=(now - timedelta(days=4)).isoformat()).items():
                write_setting(self.db, name, value)
        self.f.book([self.f.a])
        for table in ('family_booking_emails', 'reservation_discord_events'):
            self.assertTrue(self.db.execute("SELECT 1 FROM " + table + " WHERE state='pending'").fetchone())
        claim = automatic_reminders.claim
        def close_after_claim(*args):
            claimed = claim(*args)
            events.cancel(self.db, self.sid, 'admin', '', self.revision)
            return claimed
        sent = []
        with self.f.f.app.app_context(), patch.object(automatic_reminders, 'claim', close_after_claim):
            automatic_reminders.process(self.db, path, now, mail_sender=sent.append, discord_sender=sent.append)
            family_waitlist.deliver(self.db, path, sender=sent.append, now=now)
            discord.deliver(self.db, path, sender=sent.append, now=now)
        self.assertEqual(self.db.execute("SELECT state FROM automatic_deliveries WHERE kind='animation_reminder'").fetchone()[0], 'skipped')
        self.assertEqual(sent, [])

    def test_calendar_keeps_cancelled_occurrence_without_free_seats(self):
        self.fixture()
        self.cancel()
        page = self.client.get('/admin/calendrier?view=week&date=' + self.f.day)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Annulée · Carrousel fictif', page.text)
        self.assertIn('3/5 inscriptions confirmées', page.text)
        self.assertNotIn('place(s) libre(s)', page.text)
        self.assertNotIn('Interne fictif', page.text)

    def test_capacity_discrepancy_and_exceptional_confirmations(self):
        f = self.f
        f.book([f.a,f.c,f.d])
        f.book([f.other], owner=f.other)
        engine.reserve(self.db, f.b, [f.b], self.sid, None, secrets.token_hex(20), source='administration',
                       staff=True, staff_role='admin', capacity_policy='exception')
        with self.db:
            self.db.execute('UPDATE fablab_services SET expected_participants=3 WHERE id=?',(self.sid,))
        self.cancel()
        frozen=events.cancellation(self.db,self.sid)
        self.assertEqual((frozen['confirmed'], frozen['capacity']), (5,4))

    def test_yearly_report_and_unchanged_ordinary_event(self):
        from annual_sections import build
        from app import save_animation_form
        from animation_attendance import set_walkins
        self.fixture()
        with self.db:
            self.db.execute("UPDATE fablab_services SET service_date='2024-12-01'")
        self.cancel()
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            for enabled in ('0','1'):
                other=save_animation_form(self.db,dict(service_type='animation',title='Autre atelier',
                    service_date='2024-12-02', start_time='10:00',end_time='12:00',expected_participants='4',
                    minimum_age='0',online_enabled=enabled))
        set_walkins(self.db,other,'2','admin')
        annual=dict(build(self.db,{},2024,dict(animations=True))['sections']['animations'])
        for key in ('Annulée','Non proposée','Réalisée'):
            self.assertEqual(annual[key],1)
        self.assertEqual(annual['Occupation réelle'],'50 %')
        self.assertEqual(annual['Confirmées à l’annulation'],3)
        page=self.client.get('/admin/statistiques/bilans?vue=animations&debut=2024-12-01&fin=2024-12-03')
        self.assertEqual(page.status_code,200)
        self.assertIn('3/5', page.text)
        self.assertNotIn('Interne fictif',page.text)

    def test_cancel_is_atomic_on_failure_and_rejects_non_animation(self):
        before=self.records()
        with self.db:
            self.db.execute("""CREATE TRIGGER stop_closing BEFORE UPDATE OF enabled ON animation_reservation_config
                            BEGIN SELECT RAISE(ABORT,'fiction'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            events.cancel(self.db,self.sid,'admin','',self.revision)
        self.assertEqual(self.records(),before)
        self.assertIsNone(events.cancellation(self.db,self.sid))
        with self.db:
            self.db.execute("UPDATE fablab_services SET service_type='reservation' WHERE id=?",(self.sid,))
        with self.assertRaises(ValueError):
            events.cancel(self.db,self.sid,'admin','',self.revision)
