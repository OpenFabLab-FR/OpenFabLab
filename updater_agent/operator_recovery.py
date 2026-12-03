"""Adopt a verified running V2.28 after the known, preserved 1.2 failure.

No rollback, migration, process restart, change to job.json or operator override
for other failures. The new receipt is distinct from the original history.
"""
import copy
import hashlib
import json
from pathlib import Path
import re
import secrets
import time

from .data_checks import compare_live, connection, expiration_evidence
from .filesystem import sha
from .security import Refused, checked_path, private_json, version

INCIDENT='HISTORICAL_IDENTITIES_MISSING_AFTER_START'
SETTING='module_accompaniments'
DEFAULT_HASH=hashlib.sha256(b'0').hexdigest()


def read(path):
    return json.loads(checked_path(path,False).read_bytes())


def require(condition,code):
    if not condition:raise Refused(code)


def applicable(job):
    return (job.get('version')=='2.28' and job.get('source_schema')==31 and job.get('target_schema')==32
            and job.get('code')==INCIDENT and job.get('result')=='failed_preserved'
            and job.get('recovery_required') is True and job.get('migration_attempted') is True
            and job.get('public_start_attempted') is True and job.get('production_stop_attempted') is True
            and not job.get('post_backup') and type(job.get('public_started_at')) is int)


def documented(executor, path, job):
    """The receipt is bound to the exact failed job, not to its ID alone."""
    receipt=path.parent/'operator-recovery.json'
    if not applicable(job) or receipt.is_symlink() or not receipt.is_file():return False
    result=read(receipt)
    if (result.get('format')!=1 or result.get('code')!='PRESERVED_TARGET_ADOPTED'
        or result.get('job')!=job['id'] or result.get('job_sha256')!=sha(path)
        or result.get('version')!='2.28' or result.get('schema')!=32
        or result.get('image')!=job.get('target',{}).get('image')
        or not re.fullmatch('RECOVERY32-'+job['id']+'-[0-9a-f]{12}',result.get('backup',''))):return False
    saved=executor.backups/result['backup']/'backup-receipt.json'
    if not saved.is_file() or sha(checked_path(saved,False))!=result.get('backup_receipt_sha256'):return False
    approved=executor.load_current()
    return (version(approved['version'])>version(result['version']) and approved['schema']>=32
            or approved['version']==result['version'] and approved['schema']==32 and approved['image']==result['image'])


def adapted_reference(database,legacy_pre,before,job):
    """Only a pre-existing, expired online_limits key may disappear.

    PRE is earlier than the 2.28 baseline. Intersect the hashed keys against
    that baseline at comparison time; don't restore or copy any row.
    """
    baseline=copy.deepcopy(before)
    require(baseline['schema']==32,'RECOVERY_REFERENCE_INVALID')
    start=job['public_started_at']
    with connection(legacy_pre) as db:
        require(db.execute('PRAGMA user_version').fetchone()==(31,),'RECOVERY_PRE_SCHEMA_MISMATCH')
        all_evidence=expiration_evidence(db,start)
    baseline['expiration_evidence']=dict(captured_at=start,tables={
        'online_limits':all_evidence['tables'].get('online_limits',{})})
    if SETTING not in baseline['settings']:
        require(job['manifest'].get('new_settings',{}).get(SETTING)=='0','RECOVERY_SETTING_NOT_APPROVED')
        with connection(database) as db:
            require(db.execute('SELECT value FROM app_settings WHERE key=?',(SETTING,)).fetchone()==('0',),
                    'RECOVERY_SETTING_CHANGED_REVIEW_REQUIRED')
        baseline['settings'][SETTING]=DEFAULT_HASH
    return baseline


def run(engine,ident,confirmation=None):
    """Plan is read-only except normal locks; apply asks for local consent."""
    with engine.locked():
        job=engine.read(ident)
        require(applicable(job),'NO_SUPPORTED_PRESERVED_RECOVERY_STATE')
        folder=engine.root/ident
        ex=engine.executor
        if documented(ex,folder/'job.json',job):
            return dict(code='PRESERVED_TARGET_ALREADY_ADOPTED',version='2.28',schema=32)
        for path in engine.root.glob('*/job.json'):
            if path.parent!=folder:
                previous=engine.read(path.parent.name)
                require(previous['result'] in ('success','refused','failed_preserved') and
                        not previous.get('recovery_required'),'OTHER_JOB_REQUIRES_DECISION')
        approved=ex.load_current()
        ordered=('version','schema','image','launch_sha256','configuration_sha256')
        source=job['source']
        item=ex.container(folder/'compose-target.json')
        target=job['target']['image']
        require(item['Image']==target and ex.launch_hash(item)==source['launch_sha256'],
                'RECOVERY_TARGET_CONFIGURATION_MISMATCH')
        expected=read(folder/'target-configuration.json')['sha256']
        require(ex.configuration_hash()==expected,'RECOVERY_COMPOSE_OR_ENV_CHANGED')
        enrolled_target=(job['version'],32,target,source['launch_sha256'],expected)
        require(tuple(approved[k] for k in ordered) in (tuple(source[k] for k in ordered),enrolled_target),
                'RECOVERY_APPROVAL_IDENTITY_CHANGED')
        files=job['manifest']['runtime_files']
        ex.runtime_hashes(target,files)
        ex.runtime_hashes(item['Id'],files,active=True)
        for name,value in files.items():
            require(sha(checked_path(ex.project/name,False))==value,'RECOVERY_STORAGE_RUNTIME_MISMATCH')
        ex.verify_private(job)
        require(job.get('pre_backup')=='PRE31-'+ident,'RECOVERY_PRE_INVALID')
        pre=checked_path(ex.backups/job['pre_backup'])
        approval=read(pre/'backup-receipt.json')
        preserved=read(folder/'preserved.json')
        require(approval.get('schema')==31 and approval.get('cold') is True
                and approval.get('restoration_test') is True and preserved.get('schema')==32
                and preserved.get('restoration_test') is True,'RECOVERY_BACKUP_UNVERIFIED')
        pre_db=checked_path(pre/'persistent-state/openfablab.db',False)
        pre_record=approval.get('persistent',{}).get('openfablab.db',{})
        require(sha(pre_db)==pre_record.get('sha256'),'RECOVERY_PRE_CONTENT_CHANGED')
        baseline=adapted_reference(ex.database,pre_db,read(folder/'before-public.json'),job)
        compare_live(ex.database,baseline,started=job['public_started_at'])
        ex.health(job)
        if confirmation is None:
            return dict(code='RECOVERY_PLAN_VERIFIED',version='2.28',schema=32,history_preserved=True)
        require(confirmation=='ADOPT-'+ident,'RECOVERY_CONFIRMATION_REFUSED')
        name='RECOVERY32-'+ident+'-'+secrets.token_hex(6)
        report=engine.root/name
        report.mkdir(mode=0o700)
        # Back up the current state, including all writes since the incident,
        # before re-enrolling the application or marking this recovery.
        backup=checked_path(ex.backups/name,False)
        ex.helper('backup',report/'backup.json',access='rw',runtime=folder/'runtime',image=target,extra=[
            '--runtime','/update-runtime','--destination',backup,'--project',ex.project,
            '--compose',ex.policy['compose_file'],'--override',folder/'compose-target.json',
            '--version','2.28','--schema',32])
        proof=checked_path(backup/'backup-receipt.json',False)
        verified=read(proof)
        require(verified.get('schema')==32 and verified.get('restoration_test') is True,'RECOVERY_BACKUP_UNVERIFIED')
        from .relay_check import check
        check(ex.database,ex.data,started=job['public_started_at'],report=report/'relay.json')
        compare_live(ex.database,baseline,started=job['public_started_at'])
        ex.verify_private(job)
        require(ex.configuration_hash()==expected,'RECOVERY_COMPOSE_OR_ENV_CHANGED')
        private_json(engine.root/'current.json',dict(version='2.28',schema=32,image=target,files=files,
            launch_sha256=source['launch_sha256'],configuration_sha256=expected,override=str(folder/'compose-target.json')))
        value=dict(format=1,code='PRESERVED_TARGET_ADOPTED',job=ident,job_sha256=sha(folder/'job.json'),
            version='2.28',schema=32,image=target,backup=name,backup_receipt_sha256=sha(proof),at=int(time.time()))
        private_json(folder/'operator-recovery.json',value)
        return {k:value[k] for k in ('code','version','schema','backup')}
