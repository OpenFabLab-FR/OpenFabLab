"""Accounts 2.33: verified shared contacts, private diagnostics and MCP attestation."""
import json
import time
import unittest

import online_accounts as accounts
from outbound_actions import transaction
from tests import test_online_accounts as portal_fixture
from tests import test_openfablab_mcp as mcp_fixture

QUEUE='/admin/usagers/demandes'


class SharedPhone(unittest.TestCase):
    def setUp(self):
        self.lab=portal_fixture.Portal()
        self.lab.setUp()
        self.addCleanup(self.lab.doCleanups)
        self.lab.now=int(time.time())
        self.db=self.lab.db
        self.db.execute("UPDATE app_settings SET value='conditional' WHERE key='online_approval'")
        self.db.commit()

    def confirm(self, **fields):
        self.lab.call('signup',**(dict(first_name='Ariane',last_name='Exemple',email='a@example.invalid',
            birth_date='1983-05-04',phone='0612121212',consent=True)|fields))
        return self.lab.call('confirm',ticket=self.lab.ticket())

    def test_confirmed_shared_phone_old_request_created_from_gestion(self):
        self.assertIn('prêt',self.confirm()['message'])
        self.lab.email()  # captured activated message, no SMTP
        public=self.confirm(first_name='Martin',email='b@example.invalid',birth_date='1986-08-06')
        self.assertIn('attente',public['message'])
        self.assertNotIn('téléphone',public['message'].lower())
        row=self.db.execute('SELECT * FROM online_requests').fetchone()
        self.assertEqual(json.loads(row['data'])['_review_codes'],['shared_phone'])
        data=json.loads(row['data'])
        data.pop('_review_codes')  # exact legacy metadata shape, keeps verified review state
        self.db.execute('UPDATE online_requests SET data=? WHERE id=?',(json.dumps(data),row['id']))
        self.db.commit()
        client=self.lab.f.client
        self.lab.f.f.login_admin()
        page=client.get(QUEUE)
        self.assertIn('Numéro de téléphone déjà utilisé.',page.text)
        self.assertIn('Vérification d’après les données actuelles.',page.text)
        self.assertIn('Prénom : Différent',page.text)
        self.assertIn('Date de naissance : Différente',page.text)
        self.assertIn('Adresse e-mail : Différente',page.text)
        self.assertIn('no-store',page.headers['Cache-Control'])
        with client.session_transaction() as session:csrf=session['evolution_csrf']
        response=client.post(QUEUE,data=dict(id=row['id'],decision='accept',checked='1',evolution_csrf=csrf),
                             follow_redirects=True)
        self.assertIn('Demande acceptée.',response.text)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM online_identities WHERE email IN ('a@example.invalid','b@example.invalid')").fetchone()[0],2)
        self.assertEqual(self.db.execute("SELECT COUNT(DISTINCT phone) FROM users WHERE email IN ('a@example.invalid','b@example.invalid')").fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT json_extract(details_json,'$.decision') FROM evolution_audit WHERE action='activated' ORDER BY id DESC").fetchone()[0],'created_distinct')

    def test_automatic_mode_queues_shared_phone_without_redirecting_to_recovery(self):
        self.db.execute("UPDATE app_settings SET value='automatic' WHERE key='online_approval'")
        self.db.commit()
        self.assertIn('prêt',self.confirm()['message'])
        self.lab.email()
        public=self.confirm(first_name='Martin',email='b@example.invalid',birth_date='1986-08-06')
        self.assertIn('attente',public['message'])
        req=self.db.execute("SELECT * FROM online_requests WHERE email='b@example.invalid'").fetchone()
        self.assertEqual(req['state'],'review')
        self.assertEqual(json.loads(req['data'])['_review_codes'],['shared_phone'])
        with transaction(self.db):accounts.review(self.db,req['id'],'accept',checked=True,now=self.lab.now)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM online_identities").fetchone()[0],2)

    def test_homonyms_distinct_dates_but_true_duplicate_and_mail_conflict_remain_blocked(self):
        self.confirm()
        self.lab.email()
        self.confirm(email='c@example.invalid',birth_date='1987-07-14')
        self.lab.email()
        req=self.db.execute("SELECT * FROM online_requests WHERE email='c@example.invalid'").fetchone()
        with transaction(self.db):accounts.review(self.db,req['id'],'accept',checked=True,now=self.lab.now)
        self.lab.email()
        self.confirm(email='duplicate@example.invalid')
        self.lab.email()
        dup=self.db.execute("SELECT * FROM online_requests WHERE email='duplicate@example.invalid'").fetchone()
        with self.assertRaisesRegex(ValueError,'Identité similaire'),transaction(self.db):
            accounts.review(self.db,dup['id'],'accept',checked=True,now=self.lab.now)
        self.confirm(email='a@example.invalid',first_name='Autre',birth_date='1989-01-03')
        self.lab.email()
        clash=self.db.execute("SELECT * FROM online_requests WHERE email='a@example.invalid'").fetchone()
        with self.assertRaisesRegex(ValueError,'Adresse e-mail déjà utilisée'),transaction(self.db):
            accounts.review(self.db,clash['id'],'accept',checked=True,now=self.lab.now)
        self.assertEqual(accounts.review_candidates(self.db,clash),[])
        with self.assertRaises(ValueError),transaction(self.db):
            accounts.review(self.db,clash['id'],'accept',self.lab.f.b,True,self.lab.now)
        with transaction(self.db):accounts.review(self.db,clash['id'],'refuse',now=self.lab.now)
        self.assertFalse(self.db.execute("SELECT 1 FROM online_requests WHERE id=?",(clash['id'],)).fetchone())
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM online_identities").fetchone()[0],2)


class AccountsMCP(unittest.TestCase):
    def setUp(self):
        self.f=mcp_fixture.ConnectorTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.now=int(time.time())
        self.limited=self.f.configure(('tasks.read',))
        self.token=self.f.configure(('accounts.requests.read','accounts.requests.decide'))
        self.ident=self.token.split('_')[1]
        with self.f.app.app_context(), self.f.db() as db:
            db.execute("INSERT OR REPLACE INTO app_settings VALUES('online_accounts_enabled','1')")
            self.rid=accounts.request_row(db,'signup',dict(first_name='Nora',last_name='Exemple',
                birth_date='1985-06-07',email='nora@example.invalid',phone='0613131313'),
                'nora@example.invalid','a'*64,self.now,verified=True)

    def call(self,tool,**args):
        return self.f.call(self.token,tool,**args)

    def attest(self, **fields):
        self.f.fixture.login_admin()
        self.assertEqual(self.f.client.get(QUEUE).status_code,200)
        with self.f.client.session_transaction() as session:csrf=session['evolution_csrf']
        response=self.f.client.post(QUEUE,data=dict(evolution_csrf=csrf,decision='attest',
                                                   checked='1',id=self.rid)|fields,follow_redirects=True)
        self.assertIn('Vérification enregistrée.',response.text)

    def test_no_privileged_information_or_self_attestation_and_idempotent_direct_processing(self):
        self.assertEqual(self.f.call(self.limited,'account_requests')['code'],'PERMISSION')
        args=dict(request_key='creation-fictive',fields={'request_id':self.rid,'decision':'create'})
        self.assertEqual(self.f.call(self.limited,'account_request_decide',**args)['code'],'PERMISSION')
        request=self.call('account_requests',request_id=self.rid)['requests'][0]
        self.assertEqual(request['status'],'review')
        self.assertNotIn('nora@example.invalid',json.dumps(request))
        self.assertEqual(self.call('account_request_decide',**args)['code'],'REVIEW_REQUIRED')
        self.assertEqual(self.call('account_request_decide',**(args|{'fields':args['fields']|{'checked':True}}))['code'],
                         'INVALID_ARGUMENT')
        self.attest()
        with self.f.app.app_context(), self.f.db() as db:
            self.assertFalse(db.execute('SELECT 1 FROM online_identities').fetchone())
            db.execute('INSERT INTO app_settings VALUES (?,?)',(f'mcp_approval_{self.ident}_accounts','0'))
        first=self.call('account_request_decide',**args)
        self.assertEqual(first['status'],'applied',first)
        self.assertEqual(self.call('account_request_decide',**args),first)
        status=self.call('account_requests',request_id=self.rid)['requests'][0]
        self.assertEqual((status['status'],status['decision']),('processed','created_distinct'))
        with self.f.app.app_context(), self.f.db() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM online_identities').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT actor_role FROM evolution_audit WHERE action='activated'").fetchone()[0],
                             'mcp:'+self.ident)

    def test_default_approval_and_attestation_becomes_stale(self):
        self.attest()
        args=dict(request_key='soumission',fields={'request_id':self.rid,'decision':'create'})
        self.assertEqual(self.call('account_request_decide',**args)['status'],'pending')
        with self.f.app.app_context(), self.f.db() as db:
            row=accounts.pending_request(db,self.rid,self.now)
            values=json.loads(row['data'])|{'first_name':'Donnée modifiée'}
            db.execute('UPDATE online_requests SET data=? WHERE id=?',(json.dumps(values),self.rid))
        self.assertIsNone(self.call('account_requests',request_id=self.rid)['requests'][0]['attested_decision'])
        self.assertEqual(self.call('account_request_decide',**(args|{'request_key':'nouvelle'}))['code'],'REVIEW_REQUIRED')
        with self.f.app.app_context(), self.f.db() as db:
            self.assertFalse(db.execute('SELECT 1 FROM online_identities').fetchone())

    def test_existing_link_attested_and_refusal_use_the_same_engine(self):
        first=self.rid
        with self.f.app.app_context(), self.f.db() as db:
            from app import validate_user_form
            data,errors=validate_user_form(dict(public_id='8191',first_name='Alix',last_name='Exemple',
                birth_date='1984-05-04',email='alix@example.invalid',active='1',category='user',
                city='Ville Exemple',phone='0614141414'),db)
            self.assertEqual(errors,[])
            target=accounts.new_user(db,data)
            self.rid=accounts.request_row(db,'claim',{'_candidate':target},'alix@example.invalid',
                                         'a'*64,self.now,verified=True)
            db.execute('INSERT INTO app_settings VALUES (?,?)',(f'mcp_approval_{self.ident}_accounts','0'))
        self.attest(user_id=str(target))
        denied=self.call('account_request_decide',request_key='refuser',fields={'request_id':first,'decision':'refuse'})
        self.assertEqual(denied['status'],'applied',denied)
        self.assertEqual(self.call('account_requests',request_id=first)['requests'][0]['outcome'],'denied')
        linked=self.call('account_request_decide',request_key='rattacher',fields={'request_id':self.rid,'decision':'link'})
        self.assertEqual(linked['status'],'applied',linked)
        with self.f.app.app_context(), self.f.db() as db:
            self.assertEqual(db.execute('SELECT user_id FROM online_identities').fetchone()[0],target)
