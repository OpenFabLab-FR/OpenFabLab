"""Focused tests for client approvals, grouped decisions and published waitlists."""
import json
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import openfablab_mcp as mcp
from tests import test_openfablab_mcp as previous


RIGHTS=('animations.read','animations.create','animations.edit','animations.publish','animations.unpublish','animations.capacity')


class GroupTests(previous.ConnectorTests):
    """Uses the existing HTTP/SQLite harness; all writes are fictitious."""
    def admin_login(self):
        with self.client.session_transaction() as s:active=s.get('access_role')=='admin'
        if not active:self.fixture.login_admin()

    def public_module(self):
        with self.app.app_context():
            db=self.db();db.execute("INSERT OR REPLACE INTO app_settings VALUES ('module_public_reservations','1')");db.commit()

    def choose(self,token,*,drafts=False,published=True,visibility=True,rights=RIGHTS):
        self.admin_login()
        self.client.get('/admin/reglages/mcp')
        with self.client.session_transaction() as s:csrf=s['evolution_csrf']
        with self.app.app_context():cid=mcp.authenticate(self.db(),token)['id']
        flags={k:'1' for k,v in [('require_approval',drafts),('approve_published',published),('approve_visibility',visibility)] if v}
        result=self.client.post('/admin/reglages/mcp',data=dict(action='permissions',evolution_csrf=csrf,client_id=cid,
                               permissions=list(rights),approvals_present='1',**flags))
        self.assertEqual(result.status_code,302)

    def get_decision(self,query=''):
        self.admin_login()
        target='/admin/reglages/mcp/historique'+query
        page=self.client.get(target)
        self.assertEqual(page.status_code,200,page.text)
        with self.client.session_transaction() as s:csrf=s['evolution_csrf']
        match=re.search(r'name="decision" value="([^"]+)"',page.text)
        self.assertIsNotNone(match,page.text)
        return target,csrf,match[1],page.text

    def decide(self,decision,action='approve_group'):
        path,csrf,token,_=decision
        page=self.client.post(path,data=dict(action=action,evolution_csrf=csrf,decision=token),follow_redirects=True)
        self.assertEqual(page.status_code,200,page.text)
        return page.text

    def test_rest_of_old_group_with_five_already_approved(self):
        token=self.configure(RIGHTS,True)
        ops=[self.call(token,'animation_create',request_key=f'c{i}',group_key='old-compatible',fields=self.fields(i)) for i in range(16)]
        for op in ops[:5]:self.admin_action(op['operation_id'],'approve')
        confirmation=self.get_decision('?status=pending')
        self.assertIn('Approuver les 11 opérations',confirmation[-1]);self.assertIn('16 opérations',confirmation[-1]);self.assertIn('5 appliquées',confirmation[-1]);self.assertIn('old-compatible',confirmation[-1]);
        self.assertIn('11 opérations traitées',self.decide(confirmation))
        self.assertIn('déjà été traitée',self.decide(confirmation))
        with self.app.app_context():
            db=self.db();self.assertEqual(db.execute("SELECT count(*) FROM mcp_operations WHERE status='applied'").fetchone()[0],16)

    def test_filters_scope_rejection_and_hidden_operation(self):
        token=self.configure(RIGHTS,False);self.public_module()
        d=self.call(token,'animation_create',fields=self.fields(),request_key='start')
        self.choose(token,drafts=True)
        create=self.call(token,'animation_create',fields=self.fields(1),request_key='draft',group_key='scope',group_label='Calendrier fictif')
        publish=self.call(token,'animation_publish',animation_id=d['animation_id'],request_key='publish',group_key='scope')
        confirm=self.get_decision('?status=pending&action=animations.create')
        self.assertIn('Calendrier fictif',confirm[-1]);self.assertIn('n’incluent pas les opérations masquées',confirm[-1]);self.assertIn('Refuser l’opération',confirm[-1]);
        self.decide(confirm,'reject_group')
        with self.app.app_context():
            db=self.db();states=dict(db.execute('SELECT id,status FROM mcp_operations'))
            self.assertEqual((states[create['operation_id']],states[publish['operation_id']]),('rejected','pending'))
        self.admin_action(publish['operation_id'],'reject')

    def test_atomic_failure_names_object_and_surfaces_error_filter(self):
        token=self.configure(RIGHTS,False);self.public_module()
        drafts=[self.call(token,'animation_create',request_key=f'base{i}',fields=self.fields(i)) for i in range(2)]
        for i,d in enumerate(drafts):
            self.call(token,'animation_publish',request_key=f'publish{i}',group_key='atomic',animation_id=d['animation_id'])
        with self.app.app_context():
            db=self.db();db.execute("UPDATE fablab_services SET title='Retouche concurrente' WHERE id=?",(drafts[1]['animation_id'],));db.commit()
        failed=self.decide(self.get_decision())
        self.assertIn('Aucune opération du lot',failed)
        self.assertIn('Animation fictive 2 :',failed)
        page=self.client.get('/admin/reglages/mcp/historique?status=error')
        self.assertIn('À revoir',page.text);self.assertIn('Approuver l’opération',page.text)
        for d in drafts:self.assertFalse(self.call(token,'animation_details',animation_id=d['animation_id'])['published'])

    def test_waitlist_group_sdn_approved_and_direct_with_snapshot_and_undo(self):
        token=self.configure(RIGHTS,False);self.public_module()
        ids=[]
        for i in range(16):
            d=self.call(token,'animation_create',request_key=f'open-{i}',fields=self.fields(i)|dict(waitlist_enabled=True,
                waitlist_limit_mode='general',signup_open_at='2099-12-01T09:00:00+01:00'))
            ids.append(d['animation_id'])
            self.assertEqual(self.call(token,'animation_publish',request_key=f'p-{i}',animation_id=d['animation_id'],group_key='publish')['status'],'pending')
        pub=self.get_decision()
        self.assertIn('Publier sur WordPress les animations sélectionnées',pub[-1]);self.assertIn('16 opérations traitées',self.decide(pub))
        m=lambda ids: {a:mcp.business_state(mcp.snapshot(self.db(),a)) for a in ids}
        with self.app.app_context():before=m(ids)
        fields=dict(waitlist_enabled=True,waitlist_limit_mode='custom',waitlist_limit_value=2)
        for i,a in enumerate(ids):self.assertEqual(self.call(token,'animation_edit',request_key=f'limit{i}',animation_id=a,
                            group_key='limits',group_label='Listes d’attente — programme fictif',fields=fields)['status'],'pending')
        confirm=self.get_decision('?status=pending');self.assertIn('Listes d’attente — programme fictif',confirm[-1]);self.assertIn('Limite personnalisée',confirm[-1]);
        self.assertIn('16 opérations traitées',self.decide(confirm))
        with self.app.app_context():
            after=m(ids)
            expected={a:s|{'online':s['online']|{'waitlist_limit_value':2,'waitlist_limit_mode':'custom'}} for a,s in before.items()}
            self.assertEqual(after,expected)
            ref=self.db().execute("SELECT id FROM mcp_operations WHERE group_key='limits' LIMIT 1").fetchone()[0]
        self.admin_action(ref,'undo_group')
        with self.app.app_context():self.assertEqual(m(ids),before)
        self.choose(token,published=False)
        for i,a in enumerate(ids):self.assertEqual(self.call(token,'animation_edit',request_key=f'direct{i}',animation_id=a,
                            group_key='direct-limits',fields=fields)['status'],'applied')
        with self.app.app_context():self.assertEqual(m(ids),expected)

    def test_opt_in_visibility_and_waiters_are_never_removed(self):
        token=self.configure(RIGHTS,False);self.public_module()
        other=self.configure(RIGHTS,False)
        self.choose(token,published=False,visibility=False)
        create=self.call(token,'animation_create',request_key='start',fields=self.fields()|{'waitlist_enabled':True})
        a=create['animation_id']
        self.assertEqual(self.call(token,'animation_publish',animation_id=a,request_key='publish')['status'],'applied')
        self.assertEqual(self.call(other,'animation_unpublish',animation_id=a,request_key='protected')['status'],'pending')
        with self.app.app_context():
            db=self.db()
            db.executemany("""INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,status,
                link_status,created_at,updated_at) VALUES (?,?,'production','Fictif','Exemple','waitlisted','needs_link','2020-01-01','2020-01-01')""",
                [(f'fake-{i}',a) for i in range(3)]);db.commit()
            before=[tuple(r) for r in db.execute('SELECT * FROM animation_bookings')]
        edit=self.call(token,'animation_edit',animation_id=a,request_key='limit',fields={'waitlist_limit_mode':'custom','waitlist_limit_value':2})
        self.assertEqual(edit.get('status'),'applied',edit)
        self.assertEqual(self.call(token,'animation_edit',animation_id=a,request_key='reduce',fields={'expected_participants':1})['code'],'DEPENDENCIES')
        self.assertEqual(self.call(token,'animation_unpublish',animation_id=a,request_key='withdraw-dependent')['code'],'DEPENDENCIES')
        with self.app.app_context():
            db=self.db();self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM animation_bookings')],before)
        clean=self.call(token,'animation_create',request_key='clean',fields=self.fields(1))['animation_id']
        self.assertEqual(self.call(token,'animation_publish',animation_id=clean,request_key='publish-clean')['status'],'applied')
        self.assertEqual(self.call(token,'animation_unpublish',animation_id=clean,request_key='withdraw')['status'],'applied')
        self.assertFalse(self.call(token,'animation_details',animation_id=clean)['published'])
        self.choose(token,visibility=False,rights=('animations.read',))
        self.assertEqual(self.call(token,'animation_publish',animation_id=a,request_key='no-scope')['code'],'PERMISSION')

    def test_summary_shortcut_and_missing_target(self):
        with self.app.app_context():
            db=self.db();db.execute("INSERT OR REPLACE INTO app_settings VALUES ('setup_completed','1')");db.commit()
        self.admin_login()
        self.assertNotIn('overview-mcp-access',self.client.get('/admin').text)
        token=self.configure(RIGHTS,True)
        made=self.call(token,'animation_create',request_key='miss',fields=self.fields())
        overview=self.client.get('/admin').text
        self.assertIn('Historique MCP',overview);self.assertIn('status=pending',overview)
        self.admin_action(made['operation_id'],'approve')
        with self.app.app_context():
            db=self.db();db.execute('DELETE FROM fablab_services');db.execute("UPDATE app_settings SET value='0' WHERE key='mcp_enabled'");db.commit()
        self.assertIn('Historique MCP',self.client.get('/admin').text)
        page=self.client.get('/admin/reglages/mcp/historique')
        self.assertIn('Fiche supprimée',page.text);self.assertNotIn('value="undo"',page.text)

    def test_discord_group_applied_counts_and_custom_labels(self):
        import reservation_notifications as n
        token=self.configure(RIGHTS,False)
        with self.app.app_context():
            db=self.db();db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',[
              ('discord_notifications_enabled','1'),('module_discord','1'),('discord_reservation_message_mcp_group','Créations : {nombre}')]);db.commit()
        with patch('app.read_discord_webhook',return_value='fixture'):
            for i in range(16):
                self.call(token,'animation_create',request_key=f'notice{i}',group_key='notifications',fields=self.fields(i))
            with self.app.app_context():
                db=self.db(); sent=[]
                self.assertEqual(n.deliver(db,self.app.config['DATABASE'],sender=sent.append),0)
                self.assertEqual(n.deliver(db,self.app.config['DATABASE'],sender=sent.append,now=datetime.now(timezone.utc)+timedelta(seconds=40)),1)
                self.assertEqual(sent,['Créations : 16'])
