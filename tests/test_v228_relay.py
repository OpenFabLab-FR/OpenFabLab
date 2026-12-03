"""V2.28 relay consolidation; fixture data only and no external network."""
from datetime import datetime, timezone
import sqlite3
import unittest
from unittest import mock
import family_model
import family_reservations
import installation_health
import outbound_actions
import outbound_sync
from tests import test_outbound_actions, test_animation_slots


class RelayOutcomesTests(unittest.TestCase):
    def setUp(self):
        self.fixture=test_outbound_actions.OutboundTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.db=self.fixture.db

    def test_outcome_survives_private_receipt_scrubbing_and_replay(self):
        request=self.fixture.reservation([2])
        first=outbound_actions.process_action(self.db,request,'production',self.fixture.secret)
        self.assertFalse(first['ok'])
        self.assertEqual(outbound_actions.process_action(self.db,request,'production',self.fixture.secret),first)
        self.db.execute('UPDATE wordpress_action_receipts SET private_until=0')
        self.db.commit()
        outbound_actions.prune_private_receipts(self.db)
        report=installation_health.queue_state(self.db,'production')
        self.assertEqual(report['business'],dict(capacity=0,quota=0,duplicate=0,closed=0,eligibility=1))
        self.assertEqual((report['unknown_outcome'],report['technical']),(0,0))
        self.assertNotIn('Fictif',self.db.execute('SELECT result_json FROM wordpress_action_receipts WHERE action_id=?',(request['id'],)).fetchone()[0])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM wordpress_action_outcomes').fetchone()[0],2)

    def test_classified_processing_result_is_not_a_transport_incident(self):
        with mock.patch('outbound_actions.dispatch',side_effect=outbound_actions.TechnicalResult('Erreur technique de test.')):
            result=self.fixture.process('guest',{})
        self.assertFalse(result['ok'])
        with mock.patch('outbound_actions.dispatch',side_effect=sqlite3.OperationalError('Écriture indisponible')):
            with self.assertRaises(sqlite3.OperationalError):
                self.fixture.process('guest',{})
        report=installation_health.queue_state(self.db,'production')
        self.assertEqual((report['technical'],report['business_refusals'],report['incident_active']),(1,0,False))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM wordpress_action_receipts').fetchone()[0],1)

    def test_legacy_reason_unknown_until_reporting_window_ends(self):
        now=datetime.now(timezone.utc)
        self.db.execute('INSERT INTO wordpress_action_receipts VALUES(?,?,?,?,?,?,?,NULL)',
                        ('test','fixture','fake','guest','{"ok":false}',int(now.timestamp()),0))
        self.db.commit()
        self.assertEqual(installation_health.queue_state(self.db,'test',now)['unknown_outcome'],1)
        self.db.execute('UPDATE wordpress_action_receipts SET created_at=created_at-86401')
        self.assertEqual(installation_health.queue_state(self.db,'test',now)['unknown_outcome'],0)

    def test_schema_31_migration_is_atomic_and_preserves_receipts_outbox(self):
        self.fixture.identify()
        self.db.execute('DROP TABLE wordpress_action_outcomes')
        self.db.execute('DROP INDEX wordpress_action_receipts_recent')
        self.db.execute('DROP TABLE animation_preparation')
        self.db.execute('DROP TABLE animation_preparation_templates')
        self.db.execute('DROP INDEX booking_quota_user')
        self.db.execute('DROP INDEX booking_quota_historical')
        self.db.execute("INSERT INTO reservation_outbox(environment,command_type,entity_key,payload_json,created_at) VALUES('production','upsert','retained','{}','2026-10-01')")
        self.db.execute('PRAGMA user_version=31')
        self.db.commit()
        before=list(self.db.iterdump())
        def fail(_):raise RuntimeError('interruption')
        with self.assertRaisesRegex(RuntimeError,'interruption'):
            family_model.migrate(self.db,fail)
        self.assertEqual(list(self.db.iterdump()),before)
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0],31)
        family_model.migrate(self.db)
        after=list(self.db.iterdump())
        family_model.migrate(self.db)
        self.assertEqual(list(self.db.iterdump()),after)
        from family_model import SCHEMA
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone()[0],SCHEMA)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM wordpress_action_receipts').fetchone()[0],1)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM reservation_outbox').fetchone()[0],1)


class CatalogueWithoutOutboxTests(unittest.TestCase):
    def setUp(self):
        self.f=test_animation_slots.AnimationSlotTests()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)

    def test_create_move_edit_unpublish_delete_use_current_catalogue(self):
        f=self.f
        with f.database() as db:
            db.execute("INSERT INTO reservation_outbox(environment,command_type,entity_key,payload_json,created_at) VALUES('production','delete','history','{}','2026-10-01')")
            before=[tuple(r) for r in db.execute('SELECT * FROM reservation_outbox')]
            db.commit()
        ident,token,values,response=f.create()
        self.assertEqual(response.status_code,302)
        self.assertIsNotNone(ident)

        class FakeRelay:
            def __init__(self):self.snapshot={}
            def post(self,path,payload):
                if path=='/sync/capabilities':
                    return dict(protocol_version=4,relay_revision=3,outbound_actions_v1=True)
                self.snapshot[payload['environment']]=payload['animations']
                return {'ok':True,'plugin_version':'2.27'}

        fake=FakeRelay()
        def refresh():
            with f.database() as db, mock.patch('runtime_policy.external_allowed',return_value=True), mock.patch('outbound_sync.load_sync_secret',return_value=b'fictional-relay-test'):
                actual=outbound_sync.catalogue(db,f.database_path,'https://example.invalid',fake)
                self.assertEqual(actual['errors'],[])
                self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM reservation_outbox')],before)
            return fake.snapshot

        self.assertEqual([r['service_id'] for r in refresh()['test']],[ident])
        form=f'/admin/animations/{ident}/modifier'
        response=f.client.post(form,data=dict(values, title='Animation renommée',online_environment='production'))
        self.assertEqual(response.status_code,302)
        snapshot=refresh()
        self.assertEqual(snapshot['test'],[])
        self.assertEqual([r['title'] for r in snapshot['production']],['Animation renommée'])
        response=f.client.post(form,data=dict(values,csrf_token=token,title='Animation renommée',online_environment='production',online_enabled='0'))
        self.assertEqual(response.status_code,302)
        self.assertEqual(refresh()['production'],[])
        with f.database() as db:
            family_reservations.delete_animation(db,ident)
            db.commit()
        self.assertEqual(refresh()['production'],[])
