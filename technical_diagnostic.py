#!/usr/bin/env python3
"""Read-only, shareable support report. Runs with the standard library alone."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import http.client
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from zipfile import ZIP_DEFLATED, ZipFile

PHASES=frozenset('idle created checking_source validating_zip downloading checking_space_and_access verifying_source_unchanged ready building_image isolated_migration_and_health checking_before_install coherent_hot_backup last_source_check_before_stop stopping_source complete_cold_pre_backup migration verifying_migration installing_runtime starting_target http_health_and_identity data_and_private_state wordpress_normal_test post_relay_integrity complete_post_backup success refused failed_preserved resuming_verified_target'.split())
RESULTS=frozenset('success refused failed_preserved ready preparing installing recovering enabled disabled not_yet_verified'.split())
CODES=frozenset('OK UPDATE_SUCCESS HISTORICAL_IDENTITIES_MISSING_AFTER_START UNEXPECTED_ADDED_SETTING HISTORICAL_SETTING_CHANGED_AFTER_START SQLITE_INTEGRITY_FAILED SQLITE_FOREIGN_KEYS_FAILED HISTORICAL_DATA_CHANGED_DURING_MIGRATION TARGET_RUNTIME_HASH_MISMATCH AGENT_OPERATION_IN_PROGRESS'.split())
CONTAINERS=frozenset('created running restarting removing paused exited dead'.split())
RELAYS=('production','test')
MAIN_DB_KEYS=('pending','processing','retrying','failed','awaiting_ack','retry_ack','legacy','legacy_review','business_refusals','technical','unknown_outcome')


def version(value):
    return value if isinstance(value,str) and re.fullmatch(r'V?[0-9]{1,3}(?:\.[0-9]{1,3}){1,2}',value) else None


def enum(value,allowed):
    return value if isinstance(value,str) and value in allowed else None


def number(value):
    return value if type(value) is int and 0<=value<10**13 else None


def timestamp(value):
    if not isinstance(value,str) or len(value)>40:return None
    try:
        item=datetime.fromisoformat(value)
        if item.tzinfo is not None:return item.astimezone(timezone.utc).isoformat(timespec='minutes')
    except (ValueError,OverflowError):pass
    return None


def safe_path(path):
    return path is not None and not any(p.is_symlink() for p in (path,*path.parents))


def read_job(path):
    if not safe_path(path) or not path.is_file() or path.stat().st_size>2*1024*1024:return {}
    with path.open('rb') as stream:
        value=json.loads(stream.read(2*1024*1024+1))
    return value if isinstance(value,dict) else {}


def project_job(row):
    if not isinstance(row,dict):return {}
    events=row.get('events',[])
    result={'phase':enum(row.get('phase'),PHASES),'result':enum(row.get('result'),RESULTS),
            'code':enum(row.get('code'),CODES) or ('non_exporte' if row.get('code') else None),
            'source_version':version(row.get('source_version')),'target_version':version(row.get('version')),
            'source_schema':number(row.get('source_schema')),'target_schema':number(row.get('target_schema'))}
    for key in ('migration_attempted','production_stop_attempted','public_start_attempted','recovery_required'):
        result[key]=row.get(key) if type(row.get(key)) is bool else None
    result['indique_pre']=bool(row.get('pre_backup'));result['indique_post']=bool(row.get('post_backup'))
    result['etapes']=[{'phase':event['phase'],'code':enum(event.get('code'),CODES) or 'non_exporte'}
                      for event in (events[-64:] if isinstance(events,list) else [])
                      if isinstance(event,dict) and enum(event.get('phase'),PHASES)]
    return result


def last_job(root):
    if not safe_path(root) or not root.is_dir():return None
    best=-1;job=None
    for folder in root.iterdir():
        if not re.fullmatch('[a-f0-9]{32}',folder.name):continue
        try:
            path=folder/'job.json'
            row=read_job(path)
            if row:
                stamp=path.stat().st_mtime_ns
                if stamp>best:best=stamp;job=row
        except (OSError,ValueError,TypeError):continue
    return project_job(job) if job else None


def receipt_counts(root):
    if not safe_path(root) or not root.is_dir():return None
    totals={'PRE':0,'POST':0,'RECOVERY':0,'PRESERVED':0}
    for directory in root.iterdir():
        match=re.fullmatch(r'(PRE|POST|RECOVERY|PRESERVED)\d{2,4}-[a-f0-9-]{12,90}',directory.name)
        if not match:continue
        try:
            if read_job(directory/'backup-receipt.json').get('restoration_test') is True:totals[match[1]]+=1
        except (OSError,ValueError,TypeError):continue
    return totals


def database_observations(db,quick=False):
    seen={'schema':number(db.execute('PRAGMA user_version').fetchone()[0]),'sqlite_version':version(sqlite3.sqlite_version),
          'integrite':'non_examinee','cles_etrangeres':'non_examinees'}
    keys=('automatic_backup_last_success','automatic_backup_last_error','reservation_plugin_production','reservation_plugin_test')
    try:
        options=dict(db.execute("SELECT key,value FROM app_settings WHERE key IN (?,?,?,?)",keys))
        seen['derniere_sauvegarde']=timestamp(options.get(keys[0]))
        seen['erreur_sauvegarde_connue']=bool(options.get(keys[1]))
        seen['wordpress_extensions']={env:version(options.get(key)) for env,key in zip(RELAYS,keys[2:])}
    except sqlite3.Error:pass
    if quick:
        for key,statement in [('integrite','PRAGMA quick_check(1)'),('cles_etrangeres','PRAGMA foreign_key_check')]:
            limit=time.monotonic()+1.5
            db.set_progress_handler(lambda: int(time.monotonic()>limit),1000)
            try:seen[key]='ok' if db.execute(statement).fetchone()==(('ok',) if key=='integrite' else None) else 'echec'
            except sqlite3.Error:seen[key]='non_concluant'
            finally:db.set_progress_handler(None,0)
    return seen


def offline_database(path):
    if not safe_path(path) or not path.is_file():return {'etat':'indisponible'}
    def evidence():
        info=path.stat()
        return (info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    def sidecars():
        return any(Path(str(path)+suffix).exists() or Path(str(path)+suffix).is_symlink()
                   for suffix in ('-wal','-shm','-journal'))
    if sidecars():return {'etat':'non_lue_journal_present'}
    try:
        before=evidence()
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
            value=database_observations(db,quick=True)
        return value if evidence()==before and not sidecars() else {'etat':'non_lue_base_modifiee'}
    except (OSError,sqlite3.Error):return {'etat':'lecture_impossible'}


def runtime_status(container):
    if not container or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,80}',container):return None
    docker=shutil.which('docker') or '/var/packages/ContainerManager/target/usr/bin/docker'
    if not os.path.isfile(docker):return 'docker_indisponible'
    try:
        run=subprocess.run([docker,'--host','unix:///var/run/docker.sock','inspect','--type','container',
                            '--format','{{.State.Status}}',container],stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           stdout=subprocess.PIPE,timeout=4,check=True)
        return enum(run.stdout.decode('ascii').strip(),CONTAINERS) or 'indetermine'
    except (subprocess.SubprocessError,OSError,UnicodeError):return 'indisponible'


def local_health(port,prefix=''):
    if not port:return None
    connection=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        connection.request('GET',prefix+'/sante')
        response=connection.getresponse()
        return {'statut':response.status,'sain':response.status==200 and response.read(8)==b'OK\n'}
    except (OSError,http.client.HTTPException):return {'sain':False}
    finally:connection.close()


def locker(root):
    if not safe_path(root) or not root.is_dir():return None
    return {name:bool(safe_path(root/name) and (root/name).is_file()) for name in ('operation.lock','policy.json')}


def report(*,database=None,state=None,backups=None,container=None,agent=None,http=None,http_prefix='',db=None,
           app_version=None,agent_version=None,agent_status=None,relay=()):
    data={'format':1,'application':version(app_version),'agent':version(agent_version),
          'systeme':enum(platform.system(),{'Linux','Darwin','Windows','FreeBSD'}),
          'architecture':enum(platform.machine(),{'x86_64','arm64','aarch64','AMD64','armv7l'}),
          'runtime':runtime_status(container),'runtime_agent':runtime_status(agent),'sante_http':local_health(http,http_prefix)}
    data['sqlite']=database_observations(db) if db is not None else offline_database(database)
    try:data['espace_libre_mio']=shutil.disk_usage(database.parent).free//(1024**2) if safe_path(database) else None
    except OSError:data['espace_libre_mio']=None
    try:
        data['ota']=project_job(agent_status) if agent_status else last_job(state)
        data['preuves_sauvegardes']=receipt_counts(backups)
        data['etat_fichiers_agent']=locker(state)
    except OSError:pass
    data['relais']=[({'environnement':env,'fraicheur':enum(row.get('freshness'),{'recent','stale','unknown'}),
                      'incident':row.get('incident_active') is True}
                     | {key:number(row.get(key)) for key in MAIN_DB_KEYS})
                    for env,row in zip(RELAYS,relay)]
    return data


def archive(value):
    content=json.dumps(value,ensure_ascii=False,indent=2)+'\n'
    package=io.BytesIO()
    with ZipFile(package,'w',ZIP_DEFLATED) as writer:
        writer.writestr('diagnostic.json',content)
        writer.writestr('LIRE.txt','Diagnostic technique OpenFabLab, en lecture seule.\n'
            'Une information indisponible ne prouve ni le bon état ni une panne.\n'
            'Les données métier, journaux bruts, chemins et secrets ne sont pas collectés.\n\n'+content)
    return package.getvalue()


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('database','state','backups'):p.add_argument('--'+arg,type=Path)
    p.add_argument('--container');p.add_argument('--agent');p.add_argument('--http',type=int)
    p.add_argument('--http-prefix',default='')
    p.add_argument('--agent-version',type=version)
    p.add_argument('--output',type=Path)
    values=vars(p.parse_args(argv));output=values.pop('output')
    if values['http'] is not None and not 1<=values['http']<=65535:p.error('Port local invalide.')
    if not re.fullmatch(r'(?:/[A-Za-z0-9_-]+){0,4}',values['http_prefix']):p.error('Préfixe HTTP local invalide.')
    blob=archive(report(**values))
    if output is None:
        sys.stdout.buffer.write(blob)
    else:
        if not safe_path(output.absolute()):p.error('Destination non sûre.')
        descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(descriptor,'wb') as stream:stream.write(blob)


if __name__=='__main__':main()
