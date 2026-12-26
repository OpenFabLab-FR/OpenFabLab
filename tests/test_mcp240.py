"""Private fixtures, real /mcp JSON-RPC endpoint and Gestion approval forms."""
from datetime import datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

from app import write_setting
from tests import test_animation_cancellation as data, test_openfablab_mcp as rpc
import animation_lifecycle as events
import mcp_240 as ops
import openfablab_mcp as mcp
import resource_loans


class Team(unittest.TestCase):
    def setUp(self):
        lab = self.lab = data.OccurrenceTests()
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        self.db, self.sid = lab.db, lab.sid
        self.http = rpc.ConnectorTests()
        self.http.client = lab.client
        self.http.fixture = lab.f.f
        self.http.headers = {'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'}
        for key in ('setup_completed','mcp_enabled','module_activities','module_resources','module_rentals',
                    'module_booking_slots','module_billing','module_maintenance','online_accounts_enabled',
                    'module_accompaniments','support_mcp_aggregate','module_authorizations'):
            write_setting(self.db,key,'1')
        write_setting(self.db,'mcp_url','http://localhost/mcp')
        self.rights = set(ops.PERMISSIONS) | {k for group in ops.REQUIRES.values() for k in group}
        self.token = self.grant(self.rights)
        self.actor = mcp.authenticate(self.db,self.token)['id']

    def grant(self, rights, approval=False):
        token = mcp.new_client(self.db,'Assistant fictif',sorted(rights),False)
        if not approval:
            key = mcp.authenticate(self.db,token)['id']
            for name in ops.APPROVALS:
                write_setting(self.db,f'mcp_approval_{key}_{name}','0')
        self.db.commit()
        return token

    def call(self, tool, token=None, **args):
        return self.http.call(token or self.token,tool,**args)

    def args(self, tool, key, fields):
        args = dict(request_key=key,fields=fields)
        if tool.startswith('animation_'):
            args['animation_id'] = self.sid
        return args

    def prepare(self, tool, key, fields, token=None):
        args = self.args(tool,key,fields)
        preview = self.call(tool,token,**args)
        self.assertEqual(preview.get('status'),'preview',preview)
        return args | dict(confirm=True,revision=preview['revision'])

    def apply(self, tool, key, fields, token=None):
        args = self.prepare(tool,key,fields,token)
        result = self.call(tool,token,**args)
        self.assertEqual(result.get('status'),'applied',result)
        self.assertEqual(self.call(tool,token,**args),result)
        return result

    def test_existing_rights_catalogue_and_old_form(self):
        from mcp_routes import TOOLS, READ_TOOLS
        import reservation_notifications as notifications
        old = set(mcp.PERMISSIONS)-ops.PERMISSIONS.keys()
        previous = self.grant(old,True)
        actor = dict(mcp.authenticate(self.db,previous))
        init = self.http.request(previous,'initialize',dict(protocolVersion='2025-11-25'))
        self.assertIn('serverInfo',init.json['result'])
        def tools(token):
            return {t['name']:t for t in self.http.request(token,'tools/list').json['result']['tools']}
        before = tools(previous)
        after = tools(self.grant(set(mcp.PERMISSIONS)))
        new = {n for n,(scope,_,_) in TOOLS.items() if scope in ops.PERMISSIONS}
        self.assertEqual((len(old),len(before),len(after),len(new)),(63,66,73,7))
        self.assertEqual(after.keys()-before.keys(),new)
        self.assertEqual({name for name in new if after[name]['annotations']['readOnlyHint']},ops.READS)
        self.assertEqual(set(TOOLS)-READ_TOOLS,set(notifications.MCP_FUNCTION_LABELS))
        for tool in new:
            self.assertEqual(self.call(tool,previous)['code'],'PERMISSION')
        self.assertEqual(json.loads(mcp.authenticate(self.db,previous)['permissions']),sorted(old))
        page = self.lab.client.get('/admin/reglages/mcp')
        self.assertEqual(page.status_code,200)
        for right in ops.PERMISSIONS:
            self.assertIn('value="'+right+'"',page.text)
        self.lab.client.post('/admin/reglages/mcp',data=dict(evolution_csrf=self.lab.token,action='permissions',
            client_id=actor['id'],permissions=sorted(old),approval_238_present='1'))
        self.assertTrue(all(mcp.approval_settings(self.db,actor)[key] for key in ops.APPROVALS))

    def test_cancel_draft_and_linked_reschedule(self):
        self.lab.fixture()
        before = self.lab.records()
        params = dict(animation_id=self.sid)
        self.assertEqual(self.call('animation_cancellation_draft',**params)['code'],'NOT_CANCELLED')
        fields = dict(reason='Motif confidentiel')
        args = self.prepare('animation_cancel','fermer',fields)
        self.assertIsNone(events.cancellation(self.db,self.sid))
        self.assertEqual(self.call('animation_cancel',**(args|{'fields':{}}))['code'],'SOURCE_CHANGED')
        result = self.call('animation_cancel',**args)
        self.assertEqual((result['confirmed'],result['waiting'],result['sent']),(3,1,False))
        self.assertEqual(self.call('animation_cancel',**args),result)
        self.assertEqual(events.cancellation(self.db,self.sid)['actor'],'mcp:'+self.actor)
        self.assertEqual(self.call('animation_cancel',**(args|{'fields':{}}))['code'],'REQUEST_KEY_REUSED')
        self.assertEqual(self.call('animation_details',**params)['available'],0)
        draft = self.call('animation_cancellation_draft',mode='later',**params)
        self.assertEqual((draft['unique_contacts'],draft['missing_addresses'],draft['sent']),(2,0,False))
        self.assertEqual(draft['covered'],dict(confirmed=3,waitlisted=1,offer_pending=0))
        self.assertIn('inscription',draft['body'])
        for text in ('@','confidentiel','Fictif0'):
            self.assertNotIn(text,str(draft))
        self.assertFalse(self.db.execute("SELECT 1 FROM family_booking_emails WHERE state='pending'").fetchone())
        self.assertEqual(self.lab.records(),before)
        self.assertIsNone(self.apply('animation_reschedule','sans-date',dict(mode='undated'))['new_animation_id'])
        date = dict(mode='dated',service_date='2099-02-14',start_time='14:00',end_time='16:00')
        prepared = self.prepare('animation_reschedule','report',date)
        self.assertIsNone(events.history(self.db,self.sid)['reports'][0][0])
        change = self.call('animation_reschedule',**prepared)
        self.assertEqual(change,self.call('animation_reschedule',**prepared))
        new = change['new_animation_id']
        self.assertEqual(events.history(self.db,new)['original']['id'],self.sid)
        details = self.call('animation_details',animation_id=new)
        self.assertEqual((details['confirmed'],details['waiting'],details['published']),(0,0,False))
        self.assertEqual(self.call('animation_reschedule',**self.args('animation_reschedule','again',date))['code'],'DUPLICATE')
        dated = self.call('animation_cancellation_draft',mode='date',report_id=new,**params)
        self.assertIn('14:00',dated['body'])
        self.assertEqual(self.call('animation_cancellation_draft',mode='date',report_id=self.sid,**params)['code'],'SELECTION')
        self.assertEqual(self.lab.records(),before)
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(),[])

    def test_cancellation_conflicts_rights_and_rejected_approval(self):
        self.lab.fixture()
        client = self.grant(self.rights,True)
        args = self.prepare('animation_cancel','close',{},client)
        self.assertEqual(self.call('animation_cancel',**args)['code'],'SOURCE_CHANGED')
        self.assertEqual(self.call('animation_cancel',client,**self.args('animation_cancel','close',{}),confirm=True)['code'],'INTENT')
        limited = self.grant({ops.CANCEL,'animations.read'})
        self.assertEqual(self.call('animation_cancel',limited,**args)['code'],'PERMISSION')
        pending = self.call('animation_cancel',client,**args)
        self.assertEqual(pending['status'],'pending')
        self.assertIsNone(events.cancellation(self.db,self.sid))
        with self.db:
            self.db.execute("UPDATE animation_bookings SET status='cancelled' WHERE status='waitlisted'")
        self.http.admin_action(pending['operation_id'],'approve')
        self.assertIsNone(events.cancellation(self.db,self.sid))
        self.http.admin_action(pending['operation_id'],'reject')
        self.assertEqual(self.call('animation_cancel',client,**args)['status'],'rejected')
        new = self.prepare('animation_cancel','retry',{},client)
        op = self.call('animation_cancel',client,**new)
        self.http.admin_action(op['operation_id'],'approve')
        self.assertEqual(self.call('animation_cancel',client,**new)['status'],'applied')
        self.http.admin_action(op['operation_id'],'undo')
        self.assertIsNotNone(events.cancellation(self.db,self.sid))

    def invoice(self, sent=True, rental=None):
        with self.db:
            key = self.db.execute("""INSERT INTO billing_records(quote_number,quote_date,client_contact,
                client_structure,address_line,postal_code,city,title,description,activity_date,
                rate_category,rate_unit,created_at,updated_at,amount_cents,billing_type,rental_machine_key)
                VALUES ('D-TEST','2025-11-10','CONTACT PRIVÉ','Fictive','Test','00000','Test',
                'Prestation de test','Test','2025-11-29','normal','hourly','2025-11-10','2025-11-10',1538,?,?)""",
                ('rental' if rental else 'reservation',rental)).lastrowid
            if sent:
                self.db.execute("""UPDATE billing_records SET quote_signed_at='2025-11-14T10:00:00+00:00',
                    invoice_number='F-TEST',invoice_date='2025-11-30',invoice_sent_at='2025-12-01T10:00:00+00:00'
                    WHERE id=?""",(key,))
        return key

    def payment(self):
        return dict(record_id=self.invoice(),invoice_number='F-TEST',amount_cents=1538,
                    paid_at='2026-01-01T00:30:00+01:00')

    def test_exact_payment_no_duplicate_and_no_implicit_undo(self):
        tool = 'billing_payment_record'
        fields = self.payment()
        for bad in (dict(amount_cents=1537),dict(amount_cents=1539),dict(amount_cents=15.38),
                    dict(amount_cents=True),dict(invoice_number='F-OTHER'),dict(record_id=999),
                    dict(paid_at='2026-01-01'),dict(paid_at='2099-12-10T00:00:00Z'),
                    dict(paid_at='2025-11-30T00:00:00Z')):
            self.assertIn('code',self.call(tool,**self.args(tool,'test',fields|bad)))
        prepared = self.prepare(tool,'paye',fields)
        self.assertIsNone(self.db.execute("SELECT paid_at FROM billing_records").fetchone()[0])
        result = self.call(tool,**prepared)
        self.assertEqual(result['status'],'applied',result)
        self.assertEqual(result['paid_at'],'2025-12-31T23:30:00+00:00')
        self.assertNotIn('CONTACT PRIVÉ',str(result))
        self.assertEqual(self.call(tool,**prepared),result)
        self.assertIn('code',self.call(tool,**self.args(tool,'doublon',fields)))
        self.http.admin_action(result['operation_id'],'undo')
        report = self.call('billing_records',axis='payment',from_date='2026-01-01',to_date='2026-01-01')
        self.assertEqual(report['events_cents']['cash'],1538)
        self.assertEqual(self.db.execute('SELECT count(*) FROM mcp_operations').fetchone()[0],1)

    def test_payment_approval_stale_disabled_module_and_revocation(self):
        tool = 'billing_payment_record'
        fields = self.payment()
        token = self.grant(self.rights,True)
        args = self.prepare(tool,'payment',fields,token)
        op = self.call(tool,token,**args)
        self.assertEqual(op['status'],'pending')
        def check_blocked():
            self.assertEqual(self.http.admin_action(op['operation_id'],'approve').status_code,200)
            self.assertIsNone(self.db.execute("SELECT paid_at FROM billing_records").fetchone()[0])
        with self.db:
            write_setting(self.db,'module_billing','0')
        check_blocked()
        self.assertEqual(self.call(tool,token,**args)['code'],'PERMISSION')
        with self.db:
            write_setting(self.db,'module_billing','1')
            self.db.execute("UPDATE billing_records SET client_contact='Correction'")
        check_blocked()
        with self.db:
            self.db.execute("UPDATE billing_records SET client_contact='CONTACT PRIVÉ'")
            self.db.execute("UPDATE mcp_clients SET revoked_at=1 WHERE id=?",(mcp.authenticate(self.db,token)['id'],))
        check_blocked()
        self.assertEqual(self.http.request(token,'tools/list').status_code,401)

    def test_quote_transitions_and_invoice_protection(self):
        tool = 'billing_quote_status'
        fields = dict(record_id=self.invoice(False),quote_number='D-TEST')
        def read():
            return dict(self.db.execute('SELECT * FROM billing_records').fetchone())
        for bad in ('sent','refused','issued'):
            self.assertEqual(self.call(tool,**self.args(tool,'bad',fields|dict(action=bad)))['code'],'INVALID_ARGUMENT')
        self.apply(tool,'sign',fields|dict(action='signed'))
        signature = read()['quote_signed_at']
        self.assertTrue(signature)
        self.apply(tool,'stop',fields|dict(action='cancelled'))
        self.assertTrue(read()['quote_cancelled_at'])
        self.assertIn('code',self.call(tool,**self.args(tool,'bad',fields|dict(action='unsigned'))))
        self.apply(tool,'again',fields|dict(action='reopen'))
        self.assertEqual(read()['quote_signed_at'],signature)
        self.apply(tool,'withdraw',fields|dict(action='unsigned'))
        self.assertIsNone(read()['quote_signed_at'])
        self.assertIsNone(read()['invoice_number'])
        with self.db:
            self.db.execute("UPDATE billing_records SET invoice_number='EXISTING'")
        self.assertEqual(self.call(tool,**self.args(tool,'bad',fields|dict(action='signed')))['code'],'INVOICED')
        self.assertEqual(self.call('billing_payment_record',**self.args('payment','bad',
            dict(record_id=fields['record_id'],invoice_number='EXISTING',amount_cents=1538,paid_at='2026-01-03T11:00:00Z')))['code'],'STATE')

    def loan(self, contract=False):
        import machine_maintenance
        import resource_booking
        machine_maintenance.directory(self.db)
        device, legacy = self.db.execute("""SELECT resource_uuid,legacy_machine_key FROM resources
            WHERE legacy_machine_key IS NOT NULL AND archived_at IS NULL LIMIT 1""").fetchone()
        if contract:
            key = str(self.invoice(True,legacy))
        else:
            start = datetime.now(timezone.utc)+timedelta(days=7)
            key = resource_booking.book(self.db,device,self.lab.f.a,start.isoformat(),
                                        (start+timedelta(hours=1)).isoformat(),'admin')
            self.db.execute("UPDATE resource_bookings SET status='confirmed' WHERE booking_uuid=?",(key,))
        self.db.commit()
        return dict(kind='contract' if contract else 'booking',key=key,resource_uuid=device)

    def test_return_exact_booking_and_read_receipt(self):
        fields = self.loan()
        tool = 'loan_return'
        self.assertEqual(self.call(tool,**self.args(tool,'early',fields))['code'],'NO_HANDOVER')
        resource_loans.transition(self.db,fields['kind'],fields['key'],'handover','admin')
        self.assertEqual(self.call('loan_receipt',**fields)['code'],'NOT_RETURNED')
        self.assertEqual(self.call(tool,**self.args(tool,'wrong',fields|dict(resource_uuid='other')))['code'],'SELECTION')
        args = self.prepare(tool,'returned',fields)
        self.assertEqual(len(resource_loans.outstanding(self.db,fields['resource_uuid'])),1)
        result = self.call(tool,**args)
        self.assertEqual(result['status'],'applied',result)
        self.assertEqual(self.call(tool,**args),result)
        receipt = self.call('loan_receipt',**fields)
        self.assertTrue(receipt['returned_at'])
        self.assertEqual(receipt['returned_at'],result['returned_at'])
        self.assertNotIn('user_id',receipt)
        self.assertEqual(self.call(tool,**self.args(tool,'another',fields))['code'],'ALREADY_RETURNED')
        self.assertEqual(self.db.execute("SELECT count(*) FROM evolution_audit WHERE action='return'").fetchone()[0],1)

    def test_return_contract_needs_billing_even_on_replay(self):
        fields = self.loan(True)
        resource_loans.transition(self.db,fields['kind'],fields['key'],'handover','admin')
        token = self.grant(self.rights,True)
        tool = 'loan_return'
        args = self.prepare(tool,'contract',fields,token)
        op = self.call(tool,token,**args)
        self.assertEqual(op['status'],'pending')
        key = mcp.authenticate(self.db,token)['id']
        def rights(granted):
            with self.db:
                self.db.execute("UPDATE mcp_clients SET permissions=? WHERE id=?",(mcp.dump(sorted(granted)),key))
        rights(self.rights-{'billing.read'})
        self.http.admin_action(op['operation_id'],'approve')
        self.assertTrue(resource_loans.outstanding(self.db,fields['resource_uuid']))
        rights(self.rights)
        self.http.admin_action(op['operation_id'],'approve')
        self.assertEqual(self.call(tool,token,**args)['status'],'applied')
        rights(self.rights-{'billing.read'})
        self.assertEqual(self.call(tool,token,**args)['code'],'PERMISSION')
        self.assertEqual(self.call('loan_receipt',token,**fields)['code'],'PERMISSION')

    def test_shared_phone_cancellation_public_projection_and_contact_counts(self):
        from outbound_actions import public_catalogue
        db, lab = self.db, self.lab
        with db:
            db.execute("UPDATE users SET phone='0600000000' WHERE id IN (?,?,?,?)",
                       (lab.f.a, lab.f.c, lab.f.d, lab.f.other))
        lab.fixture()
        original = lab.records()
        args = self.prepare('animation_cancel', 'shared-phone', {'reason':'Motif interne fictif'})
        receipt = self.call('animation_cancel', **args)
        self.assertEqual((receipt['confirmed'], receipt['waiting'], receipt['sent']), (3, 1, False))
        public, = public_catalogue(db, 'production', True, True, True, include_cancelled=True)
        self.assertEqual((public['availability_state'], public['available']), ('cancelled', 0))
        self.assertFalse(public_catalogue(db, 'production', True, True, True, include_cancelled=False))
        self.assertNotIn('Motif interne fictif', str(public))
        self.assertNotIn('@', str(public))
        for address, expected in (('autre@example.invalid', (2,1,0)),
                                  (' FOYER@example.invalid ', (1,1,0)),
                                  ('', (1,0,1))):
            with self.subTest(expected=expected), db:
                db.execute("UPDATE family_booking_groups SET contact_email=CASE WHEN status='waitlisted' THEN ? ELSE 'foyer@example.invalid' END",
                           (address,))
                db.commit()
                draft = self.call('animation_cancellation_draft', animation_id=self.sid)
                self.assertEqual((draft['unique_contacts'], draft['covered']['waitlisted'],
                                  draft['missing_addresses']), expected)
                self.assertEqual(draft['covered']['confirmed'], 3)
                self.assertFalse(draft['sent'])
                self.assertFalse(any(x in str(draft) for x in ('@','0600000000','Motif interne fictif','Fictif0')))
        self.assertEqual(self.call('animation_cancel', **args), receipt)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM animation_cancellations').fetchone()[0], 1)
        self.assertEqual(db.execute('SELECT COUNT(DISTINCT user_id) FROM animation_bookings').fetchone()[0], 4)
        self.assertFalse(db.execute("SELECT 1 FROM family_booking_emails WHERE state='pending'").fetchone())
        for name in ('animation_bookings', 'family_booking_history', 'animation_attendance_origin'):
            self.assertEqual(original[name], lab.records()[name])

    def test_notice_aggregate_and_admission_denied(self):
        self.lab.fixture()
        self.apply('animation_cancel','firm',{})
        with self.db:
            self.db.execute("UPDATE family_booking_groups SET contact_email='Foyer@example.invalid'")
            self.db.execute("UPDATE family_booking_groups SET contact_email=' foyer@example.invalid ' WHERE status='waitlisted'")
        draft = self.call('animation_cancellation_draft',animation_id=self.sid)
        self.assertEqual(draft['unique_contacts'],1)
        self.assertNotIn('@',str(draft))
        with self.db:
            self.db.execute("UPDATE family_booking_groups SET contact_email='invalide' WHERE status='waitlisted'")
        draft = self.call('animation_cancellation_draft',animation_id=self.sid)
        self.assertEqual((draft['missing_addresses'],draft['unique_contacts']),(1,1))
        client = self.grant(set(mcp.PERMISSIONS))
        before = self.lab.records()
        for tool, fields in [('animation_booking',dict(action='register',user_ids=[self.lab.f.b])),
                             ('animation_booking',dict(action='wait',user_ids=[self.lab.f.b])),
                             ('animation_booking',dict(action='confirm',user_ids=[self.lab.f.other])),
                             ('animation_exception',dict(user_ids=[self.lab.f.b],authorize_overflow=True)),
                             ('animation_capacity',dict(action='add',quantity=3))]:
            result = self.call(tool,client,**self.args(tool,'refused',fields))
            self.assertIn('code',result)
        self.assertEqual(before,self.lab.records())
        public = self.lab.f.f.app.test_client()
        self.assertEqual(public.post('/animations/'+str(self.sid)+'/reserver').status_code,410)

    def test_approval_default_without_legacy_toggle_and_redacted_notification(self):
        import reservation_notifications as notifications
        token = self.grant(self.rights,True)
        fields = self.payment()
        for k in ('module_discord','discord_notifications_enabled','discord_reservation_mcp_change','discord_reservation_mcp_approval'):
            write_setting(self.db,k,'1')
        self.db.commit()
        def notices():
            return self.db.execute("SELECT * FROM reservation_discord_events WHERE event_type LIKE 'mcp_%' ORDER BY rowid").fetchall()
        with patch('app.read_discord_webhook',return_value='fiction'):
            args = self.prepare('billing_payment_record','test',fields,token)
            self.assertFalse(notices())
            pending = self.call('billing_payment_record',token,**args)
            self.assertEqual(pending['status'],'pending')
            self.assertEqual(self.http.admin_action(pending['operation_id'],'approve').status_code,200)
            result = self.call('billing_payment_record',token,**args)
            self.assertEqual(result['status'],'applied')
            rows = notices()
            self.assertEqual([r['event_type'] for r in rows],['mcp_approval','mcp_change'])
            for row in rows:
                message = notifications.message(self.db,row)
                self.assertIn('billing_payment_record',message)
                for val in ('1538','F-TEST','CONTACT PRIVÉ',fields['paid_at']):
                    self.assertNotIn(val,message)
        self.assertEqual(self.db.execute("SELECT count(*) FROM mcp_events WHERE operation_id=? AND result='applied'",
                                        (pending['operation_id'],)).fetchone()[0],1)

    def test_proposed_report_rechecks_source_and_published_status(self):
        self.lab.fixture()
        tool = 'animation_reschedule'
        fields = dict(mode='dated',service_date='2099-02-14',start_time='14:00',end_time='16:00')
        self.assertEqual(self.call(tool,**self.args(tool,'test',fields))['code'],'NOT_CANCELLED')
        self.lab.cancel()
        self.assertIn('code',self.call(tool,**self.args(tool,'test',fields|{'end_time':'13:00'})))
        self.assertIn('code',self.call(tool,**self.args(tool,'test',fields|{'mode':'undated'})))
        token = self.grant(self.rights,True)
        args = self.prepare(tool,'p',fields,token)
        op = self.call(tool,token,**args)
        self.assertEqual(op['status'],'pending')
        self.assertFalse(events.history(self.db,self.sid)['reports'])
        self.apply(tool,'u',dict(mode='undated'))
        self.http.admin_action(op['operation_id'],'approve')
        self.assertEqual(self.call(tool,token,**args)['status'],'pending')
        self.assertFalse(self.db.execute('SELECT 1 FROM animation_reschedules WHERE service_id IS NOT NULL').fetchone())

    def test_duplicate_payment_pending_and_direct(self):
        tool = 'billing_payment_record'
        fields = self.payment()
        token = self.grant(self.rights,True)
        first = self.prepare(tool,'one',fields,token)
        pending = self.call(tool,token,**first)
        second = fields|dict(paid_at='2026-01-03T11:00:00Z')
        self.apply(tool,'two',second)
        self.http.admin_action(pending['operation_id'],'approve')
        self.assertEqual(self.call(tool,token,**first)['status'],'pending')
        self.assertEqual(self.db.execute('SELECT paid_at FROM billing_records').fetchone()[0],'2026-01-03T11:00:00+00:00')
        self.assertEqual(self.db.execute("SELECT count(*) FROM mcp_operations WHERE status='applied'").fetchone()[0],1)

    def test_return_and_payment_approval_do_not_promote_queued_family(self):
        self.lab.fixture()
        token = self.grant(self.rights,True)
        cancel = self.prepare('animation_cancel','stop',{},token)
        close = self.call('animation_cancel',token,**cancel)
        payment = self.prepare('billing_payment_record','cash',self.payment(),token)
        pay = self.call('billing_payment_record',token,**payment)
        self.http.admin_action(pay['operation_id'],'approve')
        status = self.db.execute('SELECT status FROM animation_bookings WHERE external_uuid=?',
                                 (self.lab.wait['booking_uuids'][0],)).fetchone()[0]
        self.assertEqual(status,'waitlisted')
        self.http.admin_action(close['operation_id'],'approve')
        self.assertEqual(self.call('animation_cancel',token,**cancel)['status'],'applied')
        self.assertEqual(events.cancellation(self.db,self.sid)['waiting'],1)
        self.assertFalse(self.db.execute("SELECT 1 FROM family_booking_emails WHERE state='pending'").fetchone())
