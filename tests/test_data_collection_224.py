"""Policies and privacy with fictional data and the existing isolated server fixtures."""

import json
import re
import unittest
from datetime import datetime, timezone
from flask.testing import FlaskClient

from tests import test_online_accounts as fixtures
import data_collection as collection
from app import load_statistics, validate_user_form, write_setting


class DataCollectionTests(unittest.TestCase):
    def setUp(self):
        self.portal = fixtures.Portal()
        self.portal.setUp()
        self.addCleanup(self.portal.doCleanups)
        self.db = self.portal.db
        self.fixture = self.portal.f
        self.form = dict(public_id='9789', first_name='Camille', last_name='Exemple',
                         birth_year='1980', city='Ville fictive', category='user', active='1',
                         email='camille@example.invalid', phone='0612345678')

    def setting(self, key, value):
        write_setting(self.db, key, value)
        self.db.commit()

    def validate(self, changes=None, **kwargs):
        return validate_user_form(self.form | (changes or {}), self.db, **kwargs)

    def test_upgrade_defaults_require_no_nationality_and_keep_contact_policy(self):
        from family_model import SCHEMA
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0],SCHEMA)
        self.assertEqual(collection.field_modes(self.db)['nationality'],'optional')
        record, errors = self.validate()
        self.assertFalse(errors)
        self.assertFalse(record['nationality'])
        self.assertFalse(record['nationality_normalized'])
        self.assertIn('Coordonnées obligatoires', ' '.join(self.validate({'email':'','phone':''})[1]))

    def test_birth_year_needed_with_explicit_adult_mode_in_kiosk(self):
        self.setting('collection_adult_contact','email')
        for birth in ('', 'invalide'):
            _, errors = self.validate({'birth_year':birth},public_enrollment=True)
            self.assertIn('naissance', ' '.join(errors))

    def test_real_kiosk_creation_accepts_blank_nationality(self):
        self.setting('self_enrollment_enabled','1')
        route='/inscription'
        body=self.fixture.client.get(route).get_data(as_text=True)
        token=re.search(r'name="evolution_csrf" value="([^"]+)"',body)[1]
        values=self.form|{'nationality':'','evolution_csrf':token}
        response=self.fixture.client.post(route,data=values)
        self.assertEqual(response.status_code,302)
        row=self.db.execute("SELECT nationality FROM users WHERE email='camille@example.invalid'").fetchone()
        self.assertIsNotNone(row)
        self.assertFalse(row['nationality'])

    def test_historical_missing_contact_remains_usable_but_new_omission_refused(self):
        key=self.fixture.a
        self.setting('collection_adult_contact','both')
        values={'email':'person0@example.invalid','phone':'','city':'Ville fictive','public_id':'2001'}
        self.assertIn('téléphone',' '.join(self.validate(values,current_user_id=key)[1]))
        self.db.execute("UPDATE users SET phone='' WHERE id=?",(key,))
        self.db.commit()
        self.assertFalse(self.validate(values,current_user_id=key)[1])

    def test_five_contact_modes_and_invalid_email(self):
        for mode, expected in {'none':(True,True,True), 'either':(False,True,True),
                               'email':(False,True,False), 'phone':(False,False,True),
                               'both':(False,False,False)}.items():
            self.setting('collection_adult_contact',mode)
            for (mail,phone), allowed in zip((
                ('',''),('camille@example.invalid',''),('','0612345678')),expected):
                with self.subTest(mode=mode,mail=bool(mail),phone=bool(phone)):
                    self.assertEqual(not self.validate({'email':mail,'phone':phone})[1],allowed)
        self.setting('collection_adult_contact','either')
        self.assertIn("e-mail n'est pas valide", ' '.join(self.validate({'email':'obviously-invalid','phone':''})[1]))

    def test_hidden_is_ignored_and_edit_preserves_exact_historical_fields(self):
        key=self.fixture.a
        self.db.execute("UPDATE users SET nationality='HISTORIQUE',nationality_normalized='historique',postal_code='98765' WHERE id=?",(key,))
        for field in ('nationality','postal_code'):
            self.setting('collection_'+field,'hidden')
        record,errors=self.validate({'nationality':'too long'*200,'postal_code':'sabotage'*200})
        self.assertFalse(errors)
        self.assertEqual((record['nationality'],record['postal_code']),('',''))
        record,errors=self.validate({'nationality':'changed','postal_code':'00000'},current_user_id=key)
        self.assertFalse(errors)
        self.assertEqual((record['nationality'],record['nationality_normalized'],record['postal_code']),
                         ('HISTORIQUE','historique','98765'))
        self.portal.bind(key)
        self.assertNotIn('postal_code',self.portal.call('overview')['me'])

    def test_old_wordpress_payload_cannot_store_hidden_field_or_skip_required_one(self):
        self.setting('collection_nationality','hidden')
        self.setting('collection_gender','required')
        values=dict(first_name='Camille',last_name='Fictive',birth_date='1980-01-02',
                    email='camille@example.invalid',phone='0612345678',nationality='Ne pas conserver',
                    collection_contact_override='1',consent=True)
        with self.assertRaisesRegex(ValueError,'Genre'):
            self.portal.call('signup',**values)
        self.portal.call('signup',**(values|{'gender':'non_binary'}))
        raw=self.db.execute("SELECT data FROM online_requests WHERE kind='signup'").fetchone()[0]
        self.assertNotIn('nationality', json.loads(raw))
        self.assertEqual(self.portal.call('options')['collection']['fields']['nationality'],'hidden')

    def test_only_verified_guardian_can_supply_missing_minor_contact(self):
        self.setting('family_contact_dependent','both')
        birth=str(self.fixture.today.year-9)+'-01-01'
        fields={'birth_date':birth,'email':'','phone':'','responsible_ids':[self.fixture.a]}
        self.assertFalse(self.validate(fields,public_enrollment=True,online_guardian=self.fixture.a)[1])
        self.assertIn('non autorisé',' '.join(self.validate(fields,public_enrollment=True,
                                                           online_guardian=self.fixture.other)[1]))

    def test_override_allowed_only_on_authenticated_admin_post_and_logged(self):
        values=self.form|{'collection_contact_override':'1','email':'','phone':''}
        self.setting('collection_contact_override','1')
        self.fixture.f.login_admin(pin='8642')
        route='/admin/usagers/nouveau'
        self.assertEqual(self.fixture.client.post(route,data=values).status_code,400)
        self.fixture.client.post('/admin/deconnexion')
        self.fixture.f.login_admin()
        self.assertIn(FlaskClient.post(self.fixture.client,route,data=values).status_code,(400,403))
        body=self.fixture.client.get(route).get_data(as_text=True)
        csrf=re.search(r'name="evolution_csrf" value="([^"]+)"',body)[1]
        response=self.fixture.client.post(route,data=values|{'evolution_csrf':csrf})
        self.assertEqual(response.status_code,302)
        row=self.db.execute("SELECT details_json FROM security_events WHERE event_type='collection_contact_exception'").fetchone()
        self.assertEqual(json.loads(row[0]),{'role':'admin'})

    def test_privacy_text_is_escaped_and_invalid_legacy_urls_removed(self):
        self.setting('collection_notice_purposes','<script>test-tag</script>')
        self.setting('collection_notice_charter_url','javascript:alert(1)')
        self.assertEqual(self.portal.call('options')['notice']['charter_url'],'')
        page=self.fixture.client.get('/gestion-des-donnees').get_data(as_text=True)
        self.assertIn('&lt;script&gt;test-tag&lt;/script&gt;',page)
        self.assertNotIn('<script>test-tag</script>',page)

    def test_settings_only_admin_can_save_and_must_send_csrf(self):
        route='/admin/reglages/informations-collectees'
        values=dict(gender='hidden',nationality='optional',postal_code='required',city='inherit',
                    adult_contact='either',notice_charter_url='https://example.invalid/charte')
        self.fixture.f.login_admin(pin='8642')
        self.assertIn(self.fixture.client.get(route).status_code,(302,403))
        self.fixture.client.post('/admin/deconnexion')
        self.fixture.f.login_admin()
        self.assertIn(self.fixture.client.post(route,data=values).status_code,(400,403))
        page=self.fixture.client.get(route)
        self.assertEqual(page.status_code,200)
        token=re.search(r'name="evolution_csrf" value="([^"]+)"',page.get_data(as_text=True))[1]
        self.assertEqual(self.fixture.client.post(route,data=values|{'evolution_csrf':token}).status_code,302)
        self.assertEqual(collection.field_modes(self.db,public=True)['gender'],'hidden')
        self.assertEqual(collection.field_modes(self.db)['postal_code'],'required')
        self.assertEqual(collection.public_notice(self.db)['charter_url'],values['notice_charter_url'])

    def test_demographic_counts_count_unique_people_and_preserve_missing(self):
        stamp=datetime.now(timezone.utc).isoformat()
        self.db.execute("UPDATE users SET nationality='Suisse',nationality_normalized='suisse' WHERE id=?",(self.fixture.a,))
        for index,key in enumerate((self.fixture.a,self.fixture.a,self.fixture.b)):
            self.db.execute("INSERT INTO sessions(user_id,check_in,check_out,entry_method,statistical_user_key) VALUES(?,?,?,'manual',?)",
                            (key,stamp,stamp,str(key)))
        self.db.commit()
        figures=load_statistics(self.db,'total')
        self.assertEqual(figures['demographic_completeness']['Nationalité'],
                         {'known':1,'unknown':1,'total':2,'percent':50.0})
        self.assertTrue(any(row['label']=='Non renseignée' and row['count']==1 for row in figures['nationality_rows']))
