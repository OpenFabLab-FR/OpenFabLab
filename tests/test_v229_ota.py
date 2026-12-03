"""The two observed refusals use real SQLite and the production cleanup code."""
import copy
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from account_schema import TABLES
from online_accounts import prune
from updater_agent.data_checks import compare_live, snapshot
from updater_agent.engine import Engine
from updater_agent.filesystem import sha
from updater_agent.operator_recovery import adapted_reference, run
from updater_agent.security import Refused, private_json
from v229_schema import SETTINGS, ensure


class Incident(unittest.TestCase):
    def setUp(self):
        scratch=tempfile.TemporaryDirectory();self.addCleanup(scratch.cleanup)
        root=Path(scratch.name).resolve();self.root=root;self.path=root/'active.db';self.pre=root/'pre31.db'
        self.started=(int(time.time())//900-1)*900
        self.db=sqlite3.connect(self.path);self.addCleanup(self.db.close)
        db=self.db
        db.executescript('''PRAGMA user_version=31;
          CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);
          CREATE TABLE users(id INTEGER PRIMARY KEY); INSERT INTO users VALUES(1);
          CREATE TABLE sessions(id INTEGER PRIMARY KEY);
          CREATE TABLE visitors(id INTEGER PRIMARY KEY);
          CREATE TABLE resources(id INTEGER PRIMARY KEY);
          CREATE TABLE billing_records(id INTEGER PRIMARY KEY);
          CREATE TABLE billing_clients(id INTEGER PRIMARY KEY);
          CREATE TABLE animation_bookings(external_uuid TEXT PRIMARY KEY);
          INSERT INTO animation_bookings VALUES('fictitious-booking');
          INSERT INTO app_settings VALUES('explicit_existing_setting','unchanged');''')
        for table,ddl in TABLES.items():db.execute(f'CREATE TABLE {table} ({ddl})')
        from accompaniments_schema import ensure as support
        support(db)
        windows=[('expired'+str(i),self.started//900-2,1) for i in range(4)]
        db.executemany('INSERT INTO online_limits VALUES (?,?,?)',windows+[('active',self.started//900-1,1)])
        db.commit()
        with sqlite3.connect(self.pre) as backup:db.backup(backup)
        db.execute('PRAGMA user_version=32');db.commit()

    def test_exact_12_failure_then_bounded_adoption(self):
        original=snapshot(self.path)
        prune(self.db,self.started)
        self.db.execute("INSERT INTO app_settings VALUES ('module_accompaniments','0')")
        self.db.commit()
        with self.assertRaisesRegex(Refused,'HISTORICAL_IDENTITIES_MISSING_AFTER_START'):
            compare_live(self.path,original)
        job={'public_started_at':self.started,'manifest':{'new_settings':SETTINGS}}
        adopted=adapted_reference(self.path,self.pre,original,job)
        self.assertNotIn('module_accompaniments',original['settings'])
        compare_live(self.path,adopted,started=self.started)
        self.assertEqual(self.db.execute('SELECT bucket FROM online_limits').fetchall(),[('active',)])
        self.db.execute("UPDATE app_settings SET value='1' WHERE key='module_accompaniments'");self.db.commit()
        with self.assertRaisesRegex(Refused,'RECOVERY_SETTING_CHANGED_REVIEW_REQUIRED'):
            adapted_reference(self.path,self.pre,original,job)

    def test_corrected_migration_and_exact_expiry_cutoff(self):
        ensure(self.db);self.db.execute('PRAGMA user_version=33');self.db.commit()
        with patch('updater_agent.data_checks.time.time',return_value=self.started-1):
            before=snapshot(self.path,33,capture_expirations=True)
        self.assertIn('module_accompaniments',before['settings'])
        prune(self.db,self.started);self.db.commit()
        with self.assertRaisesRegex(Refused,'HISTORICAL_IDENTITIES_MISSING'):
            compare_live(self.path,before,started=self.started-1)
        compare_live(self.path,before,started=self.started)
        self.db.execute("DELETE FROM online_limits WHERE bucket='active'");self.db.commit()
        with self.assertRaisesRegex(Refused,'HISTORICAL_IDENTITIES_MISSING'):
            compare_live(self.path,before,started=self.started)

    def test_real_missing_booking_or_changed_setting_not_excused(self):
        with patch('updater_agent.data_checks.time.time',return_value=self.started):
            before=snapshot(self.path,32,capture_expirations=True)
        prune(self.db,self.started)
        self.db.execute("UPDATE app_settings SET value='unauthorised' WHERE key='explicit_existing_setting'")
        self.db.commit()
        with self.assertRaisesRegex(Refused,'HISTORICAL_SETTING_CHANGED'):
            compare_live(self.path,before,started=self.started)
        self.db.execute("UPDATE app_settings SET value='unchanged' WHERE key='explicit_existing_setting'")
        self.db.execute('DELETE FROM animation_bookings');self.db.commit()
        with self.assertRaisesRegex(Refused,'HISTORICAL_IDENTITIES_MISSING'):
            compare_live(self.path,copy.deepcopy(before),started=self.started)

    def recovery_fixture(self):
        ident='4'*32
        root=self.root/'state';root.mkdir()
        folder=root/ident;folder.mkdir()
        backups=self.root/'backups';backups.mkdir()
        project=self.root/'project';project.mkdir()
        compose=project/'compose.yml';compose.write_text('fictional: true\n')
        file=project/'approved.py';file.write_text('# fictional runtime\n')
        backup=backups/('PRE31-'+ident);(backup/'persistent-state').mkdir(parents=True)
        copied=backup/'persistent-state/openfablab.db';shutil.copyfile(self.pre,copied)
        private_json(backup/'backup-receipt.json',dict(schema=31,cold=True,restoration_test=True,
            persistent={'openfablab.db':{'sha256':sha(copied)}}))
        private_json(folder/'preserved.json',dict(schema=32,restoration_test=True))
        private_json(folder/'before-public.json',snapshot(self.path,32))
        private_json(folder/'target-configuration.json',{'sha256':'target-config'})
        private_json(folder/'compose-target.json',{'services':{'openfablab':{'image':'target'}}})
        approved=dict(version='2.27',schema=31,image='source',launch_sha256='launch',configuration_sha256='old-config')
        private_json(root/'current.json',approved)
        job=dict(id=ident,version='2.28',source_schema=31,target_schema=32,source=approved,target={'image':'target'},
            public_started_at=self.started,migration_attempted=True,public_start_attempted=True,production_stop_attempted=True,
            result='failed_preserved',phase='failed_preserved',code='HISTORICAL_IDENTITIES_MISSING_AFTER_START',recovery_required=True,
            pre_backup=backup.name,manifest={'runtime_files':{file.name:sha(file)},'new_settings':{'module_accompaniments':'0'}})
        private_json(folder/'job.json',job)
        prune(self.db,self.started)
        self.db.execute("INSERT INTO app_settings VALUES ('module_accompaniments','0')")
        self.db.execute("INSERT INTO animation_bookings VALUES ('committed-after-restart')")
        self.db.commit()
        from updater_agent.worker import backup as actual_backup
        database=self.path
        class Executor:
            def __init__(self):
                self.policy={'compose_file':str(compose)};self.project=project;self.database=database
                self.data=database.parent;self.backups=backups;self.private_ok=True;self.backup_calls=0
            def load_current(self):return json.loads((root/'current.json').read_bytes())
            def container(self,override):
                assert override==folder/'compose-target.json'
                return {'Image':'target','Id':'fictional-container'}
            def launch_hash(self,item):return 'launch'
            def configuration_hash(self):return 'target-config'
            def runtime_hashes(self,item,files,active=False):
                assert (active and item=='fictional-container' or not active and item=='target') and files=={file.name:sha(file)}
            def verify_private(self,job):
                if not self.private_ok:raise Refused('PRIVATE_DATA_CHANGED_OR_MISSING')
            def health(self,job):assert job['version']=='2.28'
            def helper(self,kind,output,*,access,runtime,image,extra):
                assert kind=='backup' and access=='rw' and image=='target'
                self.backup_calls+=1
                destination=extra[extra.index('--destination')+1]
                # The actual worker receives only data files in its data mount.
                isolated=root/'copy-for-worker';isolated.mkdir()
                with sqlite3.connect(database) as source, sqlite3.connect(isolated/'openfablab.db') as target:
                    source.backup(target)
                (isolated/'.secret_key').write_bytes(b'fictitious-secret-key-unused-by-test')
                (isolated/'.openfablab-state.lock').touch()
                actual_backup(isolated,destination,project,'2.28',32,compose=compose,override=folder/'compose-target.json')
        executor=Executor()
        return Engine({'state':str(root),'enabled':True},None,executor),ident,folder,job,executor

    def test_operator_adoption_preserves_job_and_current_committed_rows(self):
        engine,ident,folder,job,executor=self.recovery_fixture()
        initial=(folder/'job.json').read_bytes()
        with self.assertRaisesRegex(Refused,'PRESERVED_STATE_REQUIRES_RECOVERY'):engine.available()
        self.assertEqual(run(engine,ident)['code'],'RECOVERY_PLAN_VERIFIED')
        with self.assertRaisesRegex(Refused,'PRESERVED_STATE_REQUIRES_OPERATOR_ADOPTION'):
            engine.resume(ident,'RESUME-'+ident)
        with self.assertRaisesRegex(Refused,'RECOVERY_CONFIRMATION_REFUSED'):run(engine,ident,'wrong')
        self.assertEqual(executor.backup_calls,0)
        with patch('updater_agent.relay_check.check',return_value={'success':True}) as relay:
            result=run(engine,ident,'ADOPT-'+ident)
        relay.assert_called_once()
        self.assertEqual(result['code'],'PRESERVED_TARGET_ADOPTED')
        self.assertEqual((folder/'job.json').read_bytes(),initial)
        self.assertEqual(engine.status()['result'],'failed_preserved')
        self.assertEqual(engine.status()['operator_recovery'],'PRESERVED_TARGET_ADOPTED')
        restored=executor.backups/result['backup']/'restoration-test/openfablab.db'
        with sqlite3.connect(restored) as db:
            self.assertTrue(db.execute("SELECT 1 FROM animation_bookings WHERE external_uuid='committed-after-restart'").fetchone())
        engine.available()
        self.assertEqual(run(engine,ident)['code'],'PRESERVED_TARGET_ALREADY_ADOPTED')
        private_json(folder/'job.json',job|{'phase':'changed-after-adoption'})
        with self.assertRaisesRegex(Refused,'PRESERVED_STATE_REQUIRES_RECOVERY'):engine.available()

    def test_operator_adoption_refuses_private_loss_without_creating_backup(self):
        engine,ident,folder,_,executor=self.recovery_fixture()
        executor.private_ok=False
        with self.assertRaisesRegex(Refused,'PRIVATE_DATA_CHANGED_OR_MISSING'):
            run(engine,ident,'ADOPT-'+ident)
        self.assertEqual(executor.backup_calls,0)
        self.assertFalse((folder/'operator-recovery.json').exists())
