"""Verified relay identities and explicit staff attachment of fictitious guests."""
import csv,io,json,re,secrets,unittest
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo
from tests import test_family_waitlist as fixtures
import family_model as family
import outbound_actions as actions
import family_reservations as engine
import family_waitlist as waiting
from booking_account_links import attach,context
from reservations_sync import booking_capacity_used

class BookingAccountLinkTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.WaitlistTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.db=self.f.db;self.core=self.f.f;self.client=self.f.client
    def guest(self,name='Camille'):
        return engine.reserve_guest(self.db,dict(first_name=name,last_name='EXEMPLE',birth_date='1990-01-01',email=name.lower()+'@example.invalid',phone='',consent=True),self.f.service,None,secrets.token_hex(24))
    def row(self,booking):return self.db.execute('SELECT * FROM animation_bookings WHERE group_uuid=?',(booking['group_uuid'],)).fetchone()
    def test_verified_wordpress_family_uses_each_real_account(self):
        secret=b'f'*64
        grant=actions.dispatch(self.db,dict(environment='production',public_id='2001',contact='person0@example.invalid',service_id=self.f.service),'identify','production',secret,secrets.token_hex(24))
        selected=[p['key'] for p in grant['participants'] if p['name'].startswith(('Fictif0 ','Fictif2 '))]
        result=actions.dispatch(self.db,dict(environment='production',token=grant['token'],service_id=self.f.service,participants=selected,consent=True),'reserve','production',secret,secrets.token_hex(24))
        rows=self.db.execute('SELECT user_id,public_id FROM animation_bookings WHERE group_uuid=? ORDER BY user_id',(result['group_uuid'],)).fetchall()
        self.assertEqual([r['user_id'] for r in rows],sorted([self.core.a,self.core.c]))
        self.assertTrue(all(r['public_id'] for r in rows))
    def test_unverified_id_or_wrong_contact_never_links(self):
        self.assertIsNone(engine.matching_account(self.db,'2001','wrong@example.invalid'))
        with self.assertRaises(ValueError):actions.dispatch(self.db,dict(service_id=self.f.service,public_id='2001',participants=['x'],consent=True),'reserve','production',b'f'*64,secrets.token_hex(24))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM animation_bookings').fetchone()[0],0)
    def test_guest_no_account_then_attach_preserves_every_other_column(self):
        booking=self.guest();before=dict(self.row(booking));users=self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        self.assertIsNone(before['user_id'])
        self.assertTrue(attach(self.db,self.f.service,before['external_uuid'],self.core.a,'admin',True))
        after=dict(self.row(booking))
        changed={'user_id','public_id','link_status','verified_at','verified_by_role'}
        self.assertEqual({k:v for k,v in before.items() if k not in changed},{k:v for k,v in after.items() if k not in changed})
        self.assertEqual(after['user_id'],self.core.a)
        self.assertEqual(users,self.db.execute('SELECT COUNT(*) FROM users').fetchone()[0])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM reservation_actions WHERE booking_uuid=?',(before['external_uuid'],)).fetchone()[0],1)
        self.assertFalse(attach(self.db,self.f.service,before['external_uuid'],self.core.a,'admin',True))
    def test_consent_role_csrf_and_explicit_preview(self):
        booking=self.guest();row=self.row(booking);path='/admin/animations/'+str(self.f.service)+'/inscriptions/'+row['external_uuid']+'/compte'
        for role,consent in [('admin',False),('public',True)]:
            with self.assertRaises(ValueError):attach(self.db,self.f.service,row['external_uuid'],self.core.a,role,consent)
        self.assertNotEqual(self.client.get(path).status_code,200)
        self.core.f.login_admin();page=self.client.get(path);self.assertEqual(page.status_code,200)
        self.assertEqual(self.client.post(path,data=dict(person_id=self.core.a,action='attach',consent='1')).status_code,400)
        token=re.search(r'name="evolution_csrf" value="([^"]+)"',page.text)[1]
        preview=self.client.post(path,data=dict(evolution_csrf=token,person_id=self.core.a,action='preview'))
        self.assertIn('Compte choisi',preview.text);self.assertIsNone(self.row(booking)['user_id'])
        with self.client.session_transaction() as session:session['access_role']='moderator';session['admin_authenticated']=True
        response=self.client.post(path,data=dict(evolution_csrf=token,person_id=self.core.a,action='attach',consent='1'))
        self.assertEqual(response.status_code,302);self.assertEqual(self.row(booking)['user_id'],self.core.a)
    def test_wrong_family_inactive_duplicate_and_already_attached_refused(self):
        booking=self.guest();row=self.row(booking)
        with self.assertRaises(ValueError):attach(self.db,self.f.service,row['external_uuid'],self.core.c,'admin',True)
        with self.db:self.db.execute('UPDATE users SET active=0 WHERE id=?',(self.core.a,))
        with self.assertRaises(ValueError):attach(self.db,self.f.service,row['external_uuid'],self.core.a,'admin',True)
        with self.db:self.db.execute('UPDATE users SET active=1 WHERE id=?',(self.core.a,))
        self.f.book([self.core.a])
        with self.assertRaises(ValueError):attach(self.db,self.f.service,row['external_uuid'],self.core.a,'admin',True)
        attach(self.db,self.f.service,row['external_uuid'],self.core.b,'admin',True)
        with self.assertRaises(ValueError):attach(self.db,self.f.service,row['external_uuid'],self.core.teen,'admin',True)
    def test_cancellation_and_waitlist_offer_after_link_use_same_booking(self):
        fills=[self.f.book([p]) for p in (self.core.a,self.core.b,self.core.teen,self.core.older)]
        guest=self.guest();row=self.row(guest)
        self.assertEqual(row['status'],'waitlisted')
        attach(self.db,self.f.service,row['external_uuid'],self.core.other,'moderator',True)
        waiting.respond(self.db,self.f.meta(fills[0])['manage_token'],'cancel')
        self.assertEqual(self.row(guest)['status'],'offer_pending')
        waiting.respond(self.db,self.f.token(guest),'accept')
        self.assertEqual(self.row(guest)['status'],'confirmed')
        waiting.respond(self.db,self.f.meta(guest)['manage_token'],'cancel')
        self.assertEqual(self.row(guest)['status'],'cancelled')
        self.assertEqual(self.row(guest)['external_uuid'],row['external_uuid'])
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_unpublished_cancelled_booking_stays_linkable_and_exported(self):
        booking=self.guest();row=self.row(booking)
        waiting.respond(self.db,self.f.meta(booking)['manage_token'],'cancel')
        with self.db:self.db.execute('UPDATE animation_reservation_config SET enabled=0 WHERE service_id=?',(self.f.service,))
        attach(self.db,self.f.service,row['external_uuid'],self.core.a,'admin',True)
        self.assertEqual(self.row(booking)['status'],'cancelled')
        self.core.f.login_admin()
        page=self.client.get('/admin/animations/'+str(self.f.service)+'/inscriptions')
        self.assertIn('Compte rattaché par Administrateur',page.text)
        exported=self.client.get('/admin/animations/'+str(self.f.service)+'/inscriptions.csv')
        self.assertIn(b';Usager;Usager;manual;',exported.data)
        self.assertNotIn(b'Sans compte',exported.data)

    def test_two_guests_after_event_keep_presence_and_group_and_use_account_demographics(self):
        import animation_attendance as attendance
        import attendance_analysis as analytics
        parent,child=self.guest('Parent'),self.guest('Enfant')
        self.assertNotEqual(parent['group_uuid'],child['group_uuid'])
        day=family.local_day(self.db)-timedelta(days=3)
        born=day.replace(year=day.year-11,month=12,day=31)
        with self.db:
            self.db.execute('UPDATE fablab_services SET service_date=? WHERE id=?',(day.isoformat(),self.f.service))
            self.db.execute("UPDATE users SET first_name='Éloïse',birth_date=?,birth_year=? WHERE id=?",
                            (born.isoformat(),born.year,self.core.c))
        for booking in (parent,child):
            attendance.manual(self.db,self.f.service,self.row(booking)['external_uuid'],'present','admin')
        before=[dict(self.row(booking)) for booking in (parent,child)]
        config=tuple(self.db.execute('SELECT * FROM animation_reservation_config WHERE service_id=?',(self.f.service,)).fetchone())
        service=tuple(self.db.execute('SELECT * FROM fablab_services WHERE id=?',(self.f.service,)).fetchone())
        attendance_before=[tuple(row) for row in self.db.execute('SELECT * FROM animation_attendance_origin')]
        active=booking_capacity_used(self.db,self.f.service)
        tz=analytics.zone(self.db)
        start=datetime.combine(day,datetime.min.time(),tz)
        end=start+timedelta(days=1)
        stats=lambda: analytics.animations(self.db,{'mode':'structure'},start,end,datetime.now(timezone.utc),tz)['present']
        self.assertEqual(stats(),2)
        self.assertTrue(attach(self.db,self.f.service,before[0]['external_uuid'],self.core.a,'admin',True))
        child_account=self.db.execute('SELECT * FROM users WHERE id=?',(self.core.c,)).fetchone()
        self.assertEqual([r['public_id'] for r in context(self.db,self.row(child),child_account)['guardians']],['2001'])
        self.assertTrue(attach(self.db,self.f.service,before[1]['external_uuid'],self.core.c,'admin',True))
        ignore={'user_id','public_id','link_status','verified_at','verified_by_role'}
        for old, booking in zip(before,(parent,child)):
            self.assertEqual({k:v for k,v in old.items() if k not in ignore},
                             {k:v for k,v in dict(self.row(booking)).items() if k not in ignore})
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM animation_bookings').fetchone()[0],2)
        self.assertEqual(booking_capacity_used(self.db,self.f.service),active)
        self.assertEqual(tuple(self.db.execute('SELECT * FROM animation_reservation_config WHERE service_id=?',(self.f.service,)).fetchone()),config)
        self.assertEqual(tuple(self.db.execute('SELECT * FROM fablab_services WHERE id=?',(self.f.service,)).fetchone()),service)
        self.assertEqual([tuple(row) for row in self.db.execute('SELECT * FROM animation_attendance_origin')],attendance_before)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],0)
        self.assertEqual(stats(),2)
        self.core.f.login_admin()
        prefix=f'/admin/animations/{self.f.service}/inscriptions'
        age=family.age(child_account,day)
        self.assertIn(f'{age} ans à l’animation',self.client.get(prefix).text)
        rows=list(csv.reader(io.StringIO(self.client.get(prefix+'.csv').text.lstrip('\ufeff')),delimiter=';'))
        self.assertEqual(next(r[3:7] for r in rows if r[3]=='Éloïse'),['Éloïse','EXEMPLE',str(born.year),str(age)])
        from app import generate_animation_bookings_pdf
        with patch('app.generate_animation_bookings_pdf',wraps=generate_animation_bookings_pdf) as render_pdf:
            pdf=self.client.get(prefix+'.pdf')
            self.assertEqual(pdf.status_code,200)
            self.assertTrue(pdf.data.startswith(b'%PDF'))
            pdf_child=next(r for r in render_pdf.call_args.args[2] if r['user_id']==self.core.c)
            self.assertEqual((pdf_child['first_name'],pdf_child['age_at_event'],pdf_child['age_precise']),('Éloïse',age,True))

    def test_all_eligible_guardians_same_group_and_separate_are_shown(self):
        child=self.guest('Enfant')
        same=self.f.book([self.core.a])
        other=self.f.book([self.core.b])
        with self.db:
            self.db.execute('UPDATE animation_bookings SET group_uuid=? WHERE external_uuid=?',(same['group_uuid'],self.row(child)['external_uuid']))
        person=self.db.execute('SELECT * FROM users WHERE id=?',(self.core.c,)).fetchone()
        uuid=child['booking_uuids'][0]
        row=lambda:self.db.execute('SELECT * FROM animation_bookings WHERE external_uuid=?',(uuid,)).fetchone()
        self.assertEqual({r['public_id'] for r in context(self.db,row(),person)['guardians']},{'2001','2002'})
        with self.db:
            self.db.execute("UPDATE animation_bookings SET environment='test' WHERE group_uuid=?",(other['group_uuid'],))
        self.assertEqual([r['public_id'] for r in context(self.db,row(),person)['guardians']],['2001'])
        self.assertTrue(attach(self.db,self.f.service,uuid,self.core.c,'moderator',True))

    def test_different_slot_and_absent_confirmed_and_pending_guardians(self):
        child=self.guest('Enfant');parent=self.f.book([self.core.a]);uuid=self.row(child)['external_uuid']
        day=self.core.day
        with self.db:
            for slot,hour in [('slot-a','10'),('slot-b','11')]:
                self.db.execute('INSERT INTO animation_slots(slot_uuid,service_id,starts_at,ends_at,capacity) VALUES(?,?,?,?,4)',
                                (slot,self.f.service,f'{day}T{hour}:00:00+01:00',f'{day}T{hour}:30:00+01:00'))
            self.db.execute("UPDATE animation_bookings SET slot_uuid='slot-a' WHERE external_uuid=?",(uuid,))
            self.db.execute("UPDATE animation_bookings SET slot_uuid='slot-b' WHERE group_uuid=?",(parent['group_uuid'],))
        person=self.db.execute('SELECT * FROM users WHERE id=?',(self.core.c,)).fetchone()
        self.assertEqual(context(self.db,self.row(child),person)['exception'],'no_booked_guardian')
        with self.db:
            self.db.execute("UPDATE animation_bookings SET slot_uuid='slot-a',status='waitlisted' WHERE group_uuid=?",(parent['group_uuid'],))
        self.assertFalse(context(self.db,self.row(child),person)['guardians'])
        with self.db:
            self.db.execute("UPDATE animation_bookings SET status='absent' WHERE group_uuid=?",(parent['group_uuid'],))
        self.assertEqual(context(self.db,self.row(child),person)['guardians'][0]['status'],'confirmed')

    def test_override_requires_admin_and_two_checks_and_is_audited(self):
        child=self.guest('Enfant');uuid=self.row(child)['external_uuid']
        path=f'/admin/animations/{self.f.service}/inscriptions/{uuid}/compte'
        self.core.f.login_admin()
        page=self.client.get(path)
        token=re.search(r'name="evolution_csrf" value="([^"]+)"',page.text)[1]
        payload=dict(evolution_csrf=token,person_id=self.core.c,action='attach',consent='1')
        self.assertIn('Confirmez explicitement',self.client.post(path,data=payload).text)
        with self.client.session_transaction() as session:session['access_role']='moderator'
        self.assertIn('Seul un administrateur',self.client.post(path,data=dict(payload,override_guardian='1')).text)
        self.assertIsNone(self.row(child)['user_id'])
        with self.client.session_transaction() as session:session['access_role']='admin'
        self.assertEqual(self.client.post(path,data=dict(payload,override_guardian='1')).status_code,302)
        self.assertEqual([row['action'] for row in self.db.execute('SELECT action FROM reservation_actions WHERE booking_uuid=? ORDER BY id',(uuid,))],
                         ['link_account:'+str(self.core.c),'link_account_override:no_booked_guardian'])
        with self.assertRaises(ValueError):
            actions.dispatch(self.db,dict(environment='production',service_id=self.f.service,consent=True,
                override_guardian=True),'guest','production',b'f'*64,secrets.token_hex(24))
        with self.assertRaisesRegex(ValueError,'responsable'):
            self.f.book([self.core.d],source='administration')

    def test_urls_use_the_mount_prefix_in_links_and_forms(self):
        child=self.guest();uuid=self.row(child)['external_uuid']
        listing=f'/admin/animations/{self.f.service}/inscriptions';path=f'{listing}/{uuid}/compte'
        self.core.f.login_admin()
        for prefix in ('','/stat'):
            with self.subTest(prefix=prefix):
                script={'SCRIPT_NAME':prefix}
                page=self.client.get(path,environ_overrides=script)
                token=re.search(r'name="evolution_csrf" value="([^"]+)"',page.text)[1]
                preview=self.client.post(path,data=dict(evolution_csrf=token,person_id=self.core.a,action='preview'),environ_overrides=script)
                self.assertIn(f'href="{prefix}{path}">Choisir un autre compte</a>',preview.text)
                self.assertIn(f'href="{prefix}{listing}">Retour aux participants</a>',preview.text)
                self.assertIn(f'action="{prefix}{path}"',preview.text)
                self.assertIn(f'src="{prefix}/static/participant-picker.js"',preview.text)

    def test_attaching_after_event_does_not_reuse_old_kiosk_passage(self):
        from app import write_setting
        import animation_attendance as attendance
        booking=self.guest();uuid=self.row(booking)['external_uuid']
        day=self.core.day
        def at(hour):
            return datetime.fromisoformat(day+'T'+hour).replace(tzinfo=ZoneInfo('Europe/Paris')).astimezone(timezone.utc)
        with self.db:
            write_setting(self.db,'animation_auto_presence_since',at('00:00').isoformat())
            self.db.execute('INSERT INTO sessions(user_id,check_in,check_out,entry_method) VALUES(?,?,?,?)',
                            (self.core.a,at('10:05').isoformat(),at('11:00').isoformat(),'id'))
        with patch('family_model.timestamp',return_value=at('12:10').isoformat()):
            self.assertTrue(attach(self.db,self.f.service,uuid,self.core.a,'admin',True))
        self.assertEqual(attendance.process(self.db,at('12:15')),0)
        self.assertIsNone(self.row(booking)['is_present'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM animation_attendance_origin').fetchone()[0],0)

    def test_portal_shows_existing_booking_only_to_participant_and_authorized_family(self):
        import online_accounts
        booking=self.guest('Enfant');uuid=self.row(booking)['external_uuid']
        attach(self.db,self.f.service,uuid,self.core.c,'admin',True,True)
        from app import write_setting
        now=2000000000
        with self.db:
            write_setting(self.db,'online_accounts_enabled','1')
            write_setting(self.db,'reservation_wordpress_url','https://demo.example.invalid')
            write_setting(self.db,'online_account_url','https://demo.example.invalid/compte/')
            for user in (self.core.a,self.core.b,self.core.c,self.core.other):
                self.db.execute('INSERT INTO online_identities SELECT id,email,? FROM users WHERE id=?',(now,user))
                self.db.execute('INSERT INTO online_sessions VALUES(?,?,?,?)',(f'{user:064x}',user,now+1200,now))
        def reservations(user):
            return online_accounts.dispatch(self.db,dict(browser=f'{user:064x}',op='overview'),
                                            'production',b'fictional',secrets.token_hex(16),now)['reservations']
        for user in (self.core.a,self.core.b,self.core.c):
            results=reservations(user)
            self.assertEqual([r['person'] for r in results],['Fictif2 EXEMPLE'])
            self.assertIsNone(results[0]['cancel'])
        self.assertEqual(reservations(self.core.other),[])
        with self.db:
            self.db.execute('UPDATE user_family_links SET ended_at=? WHERE member_id=? AND responsible_id=?',
                            (family.timestamp(),self.core.c,self.core.a))
        self.assertEqual(reservations(self.core.a),[])
        self.assertEqual(len(reservations(self.core.b)),1)
