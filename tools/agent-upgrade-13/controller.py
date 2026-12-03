"""Local, root-only agent replacement; the web and SQLite are never stopped."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tarfile
import time
from types import SimpleNamespace

from updater_agent.docker_executor import BUILD_ERRORS,DockerExecutor,bounded_process
from updater_agent.engine import TERMINAL
from updater_agent.installation import agent_command
from updater_agent.data_checks import connection
from updater_agent.security import Refused,checked_path,load_policy,pack

NAME='openfablab-updater-agent'
OLD=NAME+'-before-13'
NEW=NAME+'-candidate-13'
REJECTED=NAME+'-after-13'
BUILD_RECIPE='remove-then-copy-1'
BUILD_LAYERS=2
AGENT_PACKAGE='/opt/agent/updater_agent'
TRANSITION_LABEL='org.openfablab.agent-transition'
LAYER_LIMIT=125
SHA=re.compile(r'[0-9a-f]{64}')
IMAGE_ID=re.compile(r'sha256:[0-9a-f]{64}')
FILES={'__init__.py','__main__.py','data_checks.py','docker_executor.py','engine.py','releases.py','worker.py',
       'operator_recovery.py','support_defaults.py'}
CORE={
 '__init__.py':'f2bf6d337ef59fd1b975f27f27c00c96514bee54a1977e370e1e870ff38d89b3',
 '__main__.py':'4fc1b16bc63d075c9ee0204a728fe4897d4567d51e37640ddaab13be1d151aed',
 'worker.py':'de43667f79b42ad9b3b960dc6571ab99e538a9cbb8d7e85a091c6afd0073a4ec',
 'engine.py':'037ebad4516b0f2bb36f6f78aeed9832b07f22cbdd5f0489afe33a631b9f3f92',
 'docker_executor.py':'f347ca86b8578a11755a48333e1c97385c29f6f7384f4323fce1d94607b26508',
 'data_checks.py':'dbfd1d167d4aa44f326315713bef7cbc78e33d594f47d067b1dbd228c4253be5',
 'service.py':'00fa41405b569b33c0da7b1b4449c0f0d625e83324f29f097882f281aac99655',
 'security.py':'3350de0334684dd824e7ef23411273b5d7c45b58d72511b7408101979d8b4aa7',
 'releases.py':'f4882049924746e938b0a0615263ef86c0532f68044168dfd3a836e35cef899e',
}
PROBE="""import hashlib,json,sys,pathlib
files=json.load(sys.stdin)
def digest(name):
 p=pathlib.Path(sys.argv[1])/name
 if p.is_symlink() or any(parent.is_symlink() for parent in p.parents):return 'SYMLINK'
 if not p.exists():return 'MISSING'
 return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else 'NOT_REGULAR'
print(json.dumps({name:digest(name) for name in files}))"""
REMOVE_STAGE="""import pathlib,shutil,sys
root=pathlib.Path(sys.argv[1])
if root.resolve(strict=True)!=root or not root.is_dir():raise SystemExit('AGENT_13_BUILD_UNSAFE_PACKAGE')
for name in sys.argv[2:]:
 p=root/name
 if p.is_symlink() or (p.exists() and not p.is_file()):raise SystemExit('AGENT_13_BUILD_UNSAFE_PACKAGE')
 p.unlink(missing_ok=True)
cache=root/'__pycache__'
if cache.is_symlink() or (cache.exists() and not cache.is_dir()):raise SystemExit('AGENT_13_BUILD_UNSAFE_PACKAGE')
if cache.is_dir():shutil.rmtree(cache)"""
IMPORT_PROBE="""import importlib,pathlib,sys
try:
 root=pathlib.Path(sys.argv[1])
 for name in sys.argv[2:]:
  module=importlib.import_module('updater_agent' if name=='__init__.py' else 'updater_agent.'+name[:-3])
  if pathlib.Path(module.__file__)!=root/name:raise ValueError
 from updater_agent import AGENT_VERSION
 if AGENT_VERSION!='1.3':raise ValueError
 print('AGENT_13_IMPORTS_OK')
except Exception:
 print('AGENT_13_IMPORTS_MISMATCH')"""
STATUS="""from updater_client import request
r=request('status',{})
print(r.get('agent_version',''))"""
ADOPT_PROBE="""import json,re
from updater_agent.__main__ import main
from updater_agent.security import Refused
try:
 main()
except Refused as e:
 code=e.code if re.fullmatch(r'[A-Z][A-Z_0-9]{0,100}',e.code) else 'DIAGNOSTIC_NON_DISPONIBLE'
 print(json.dumps({'adoption_refused':code}))"""
PRIVILEGE_PROBE="""import re
from updater_agent.privileges import validate_if_expected
from updater_agent.security import Refused
try:
 print('PRIVILEGES_OK' if validate_if_expected() else 'PRIVILEGE_EXPECTATION_ABSENT')
except Refused as e:
 print(e.code if re.fullmatch(r'[A-Z][A-Z_0-9]{0,100}',e.code) else 'DIAGNOSTIC_NON_DISPONIBLE')"""


def req(condition,code):
    if not condition:raise Refused(code)


def item(ex,name):
    return json.loads(ex.run(['inspect','--type','container',name]))[0]


def exists(ex,name):
    return bool(ex.run(['ps','-a','--filter','name=^/'+name+'$','--format','{{.ID}}']).strip())


def digest_set(ex,image,files):
    return json.loads(ex.run(['run','--rm','-i','--network','none','--read-only','--cap-drop','ALL',
        '--entrypoint','python',image,'-I','-B','-c',PROBE,AGENT_PACKAGE],payload=pack(sorted(files))))


def container_digests(ex,container,files):
    return json.loads(ex.run(['exec','-i',container,'python','-I','-B','-c',PROBE,AGENT_PACKAGE],
        payload=pack(sorted(files))))


def report(step, scope, **values):
    """Only call with fixed codes and approved metadata, never Docker logs."""
    print('AGENT_13_DIAGNOSTIC='+pack(dict(controle=step,etape=scope,**values)).decode(),flush=True)


def safe_digest(value,pattern=SHA):
    if value is None:return 'ABSENT'
    if isinstance(value,str) and (pattern.fullmatch(value) or value in ('MISSING','NOT_REGULAR','SYMLINK')):return value
    return 'FORMAT_INVALIDE'


def safe_code(value):
    return value if isinstance(value,str) and re.fullmatch(r'[A-Z][A-Z_0-9]{0,100}',value) else 'DIAGNOSTIC_NON_DISPONIBLE'


def image_inspect(ex,reference):
    rows=json.loads(ex.run(['image','inspect',reference]))
    req(isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict),'AGENT_IMAGE_INSPECT_INVALID')
    return rows[0]


def named_image(ex,tag):
    lines=ex.run(['image','ls','--quiet','--no-trunc','--filter','reference='+tag]).decode().split()
    if not lines:return None
    req(len(set(lines))==1 and IMAGE_ID.fullmatch(lines[0]),'AGENT_IMAGE_TAG_AMBIGUOUS')
    info=image_inspect(ex,lines[0])
    req(info.get('Id')==lines[0],'AGENT_IMAGE_INSPECT_ID_MISMATCH')
    return info


def layers_of(image):
    root=image.get('RootFS')
    layers=root.get('Layers') if isinstance(root,dict) else None
    if not isinstance(layers,list) or not layers:return None
    return layers if all(isinstance(value,str) and IMAGE_ID.fullmatch(value) for value in layers) else None


def compare_payload(ex,ident,sums,scope):
    try:
        actual=digest_set(ex,ident,sums)
    except (Refused,ValueError) as exc:
        report('empreintes',scope,resultat='REFUS',motif=safe_code(getattr(exc,'code',None)))
        raise Refused('AGENT_13_IMAGE_PROBE_FAILED') from None
    req(isinstance(actual,dict),'AGENT_13_IMAGE_PROBE_INVALID')
    for name in sorted(sums):
        if actual.get(name)!=sums[name]:
            report('fichier',scope,fichier=name,attendu=sums[name],obtenu=safe_digest(actual.get(name)))
    if set(actual)!=set(sums):
        report('liste_fichiers',scope,attendu=len(sums),obtenu=len(actual))
    req(actual==sums,'AGENT_13_FILE_DIGEST_MISMATCH')
    report('empreintes',scope,resultat='OK',fichiers=len(sums))


def verify_image(ex,image,parent,label,sums,scope):
    ident=image.get('Id')
    req(isinstance(ident,str) and IMAGE_ID.fullmatch(ident),'AGENT_13_IMAGE_ID_INVALID')
    config=image.get('Config') or {}
    labels=(config.get('Labels') or {}) if isinstance(config,dict) else {}
    actual=labels.get(TRANSITION_LABEL) if isinstance(labels,dict) else None
    report('label',scope,attendu=label,obtenu=safe_digest(actual),resultat='OK' if actual==label else 'REFUS')
    layers=layers_of(image);base=layers_of(parent)
    count=len(layers) if layers is not None else 'FORMAT_INVALIDE'
    report('couches',scope,limite_exclue=LAYER_LIMIT,attendu=len(base)+BUILD_LAYERS if base is not None else 'FORMAT_INVALIDE',obtenu=count)
    req(layers is not None and base is not None,'AGENT_13_LAYER_METADATA_INVALID')
    req(len(layers)<LAYER_LIMIT,'AGENT_13_LAYER_BUDGET_REFUSED')
    for pos,(required,observed) in enumerate(zip(base,layers),start=1):
        if required!=observed:
            report('filiation',scope,couche=pos,attendu=required,obtenu=observed)
            break
    req(len(layers)==len(base)+BUILD_LAYERS and layers[:len(base)]==base,'AGENT_13_LAYER_LINEAGE_MISMATCH')
    for key in ('Os','Architecture'):
        expected=parent.get(key);actual_value=image.get(key)
        if not isinstance(expected,str) or not re.fullmatch(r'[a-z0-9_]{1,24}',expected) or expected!=actual_value:
            safe=lambda x:x if isinstance(x,str) and re.fullmatch(r'[a-z0-9_]{1,24}',x) else 'NON_RECONNUE'
            report('plateforme',scope,champ=key,attendu=safe(expected),obtenu=safe(actual_value))
            raise Refused('AGENT_13_PLATFORM_MISMATCH')
    # Do not execute anything in an image of unknown provenance. A retired
    # tag with an invalid label or parent remains untouched for diagnosis.
    req(actual==label,'AGENT_13_LABEL_MISMATCH')
    # Neither COPY nor LABEL changes execution settings. In particular a
    # stale image must not select a different Python through its environment.
    base_config=parent.get('Config')
    req(isinstance(base_config,dict),'AGENT_12_IMAGE_CONFIG_INVALID')
    for key in ('User','Env','Entrypoint','Cmd','WorkingDir','Volumes','Healthcheck','OnBuild','Shell','StopSignal'):
        if base_config.get(key)!=config.get(key):
            report('configuration_image',scope,champ=key)
            raise Refused('AGENT_13_IMAGE_CONFIG_MISMATCH')
    compare_payload(ex,ident,sums,scope)
    return ident


def build_candidate(ex,parent,overlay,label,sums,tag):
    base=layers_of(parent)
    report('budget_parent','construction',obtenu=len(base) if base is not None else 'FORMAT_INVALIDE',
        maximum=LAYER_LIMIT-1-BUILD_LAYERS)
    req(base is not None and len(base)+BUILD_LAYERS<LAYER_LIMIT,'AGENT_13_PARENT_LAYER_BUDGET_REFUSED')
    # A unique tag is compatible with old DSM clients without --iidfile.
    # It cannot identify an image left behind by a previous build.
    new_tag=tag+'-essai-'+secrets.token_hex(6)
    req(named_image(ex,new_tag) is None,'AGENT_13_FRESH_TAG_ALREADY_PRESENT')
    deps={k:v for k,v in os.environ.items() if not k.startswith(('DOCKER_','COMPOSE_'))}
    deps['DOCKER_BUILDKIT']='0'
    try:
        result=bounded_process([ex.policy['docker'],'--host','unix:///var/run/docker.sock','build',
            '--network','none','--no-cache','--pull=false','-t',new_tag,'-'],
            deps,context(overlay,parent['Id'],label),1800)
    except (OSError,subprocess.TimeoutExpired):
        raise Refused('AGENT_13_LOCAL_BUILD_UNAVAILABLE_OR_TIMEOUT') from None
    if result.returncode:
        message=(result.stdout+result.stderr).decode('utf-8','replace')
        reasons={'AGENT_13_BUILD_UNSAFE_PACKAGE':r'(?m)^AGENT_13_BUILD_UNSAFE_PACKAGE\s*$',**BUILD_ERRORS}
        reason=next((key for key,regex in reasons.items() if re.search(regex,message,re.I)),'BUILD_FAILED')
        report('construction','construction',code=reason,sortie=result.returncode)
        raise Refused('AGENT_13_IMAGE_BUILD_REFUSED')
    image=image_inspect(ex,new_tag)
    try:ident=verify_image(ex,image,parent,label,sums,'image_neuve')
    except Refused as exc:
        report('image_conservee','image_neuve',motif=safe_code(exc.code))
        raise
    if named_image(ex,tag) is None:
        ex.run(['image','tag',ident,tag])
    return ident


def resolve_candidate(ex,parent,overlay,sums,action):
    label=hashlib.sha256(pack([parent['Id'],sums,BUILD_RECIPE])).hexdigest()
    # Older recipes overwrote the inherited path inside a single diff.
    # Preserve their images for evidence without selecting or running them.
    tag='openfablab:local-agent-1.3-r3-'+label[:16]
    existing=named_image(ex,tag)
    if existing is not None:
        try:
            ident=verify_image(ex,existing,parent,label,sums,'image_preexistante')
        except Refused as exc:
            report('image_conservee','image_preexistante',motif=safe_code(exc.code))
        else:
            report('image_reutilisee','image_preexistante',resultat='OK')
            return ident
    req(action in ('prepare','apply'),'AGENT_13_VERIFIED_IMAGE_NOT_FOUND')
    return build_candidate(ex,parent,overlay,label,sums,tag)


def preflight_candidate(ex,ident):
    host=['run','--rm','--read-only','--network','none','--cap-drop','ALL',
        '--security-opt','no-new-privileges','--mount','type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock',
        '--entrypoint',ex.policy['docker'],ident,'--host','unix:///var/run/docker.sock']
    privilege=['run','--rm','--read-only','--network','none','--cap-drop','ALL','--cap-add','DAC_OVERRIDE',
        '--security-opt','no-new-privileges','-e','OPENFABLAB_UPDATER_EXPECTED_CAPABILITY=DAC_OVERRIDE',
        '--entrypoint','python',ident,'-B','-c',PRIVILEGE_PROBE]
    imports=['run','--rm','--read-only','--network','none','--cap-drop','ALL',
        '--security-opt','no-new-privileges','--entrypoint','python',ident,'-B','-c',IMPORT_PROBE,AGENT_PACKAGE,*sorted(FILES)]
    for name,args,expected in (('imports_agent',imports,b'AGENT_13_IMPORTS_OK'),('docker_version',host+['version'],None),
            ('compose_version',host+['compose','version'],None),('privileges',privilege,b'PRIVILEGES_OK')):
        try:
            actual=ex.run(args,timeout=30)
            req(expected is None or actual.strip()==expected,safe_code(actual.decode('ascii','replace').strip()))
        except Refused as exc:
            report(name,'avant_bascule',motif=safe_code(exc.code))
            raise Refused('AGENT_13_DSM_PREFLIGHT_FAILED') from None
        report(name,'avant_bascule',resultat='OK')


def signature(container):
    host=container['HostConfig'];config=container['Config']
    h={key:host[key] for key in ('ReadonlyRootfs','RestartPolicy','Privileged','NetworkMode','SecurityOpt','LogConfig','Tmpfs')}
    cmd=list(config['Cmd']);marker=cmd.index('--helper-image');req(cmd[marker+1]==container['Image'],'AGENT_COMMAND_IMAGE_MISMATCH')
    cmd[marker+1]='<pinned helper image>'
    return dict(h,CapAdd=tuple(sorted(host['CapAdd'] or [])),CapDrop=tuple(sorted(host['CapDrop'] or [])),
        Mounts=sorted((m['Source'],m['Destination'],m['RW'],m['Type']) for m in container['Mounts']),
        Env=sorted(config['Env']),Entrypoint=config['Entrypoint'],User=config['User'],WorkingDir=config['WorkingDir'],Cmd=tuple(cmd))


def web_status(ex,web,version):
    seen='ABSENT'
    for _ in range(45):
        try:
            value=ex.run(['exec',web,'python','-B','-c',STATUS],timeout=5).strip()
            if value==version.encode():return
            seen=value.decode() if value in (b'1.2',b'1.3') else 'NON_RECONNUE'
        except Refused as exc:seen=safe_code(exc.code)
        time.sleep(2)
    report('canal_local','verification_agent',attendu=version,obtenu=seen)
    raise Refused('AGENT_CHANNEL_NOT_VERIFIED')


def guarded_jobs(engine):
    for path in engine.root.glob('*/job.json'):
        j=engine.read(path.parent.name)
        req(j['result'] in TERMINAL,'OTA_JOB_IN_PROGRESS')
        if j.get('recovery_required'):
            req(j.get('version')=='2.28' and j.get('target_schema')==32
                and j.get('result')=='failed_preserved' and j.get('code')=='HISTORICAL_IDENTITIES_MISSING_AFTER_START',
                'UNSUPPORTED_PRESERVED_JOB')


def incident(engine):
    jobs=[engine.read(p.parent.name) for p in engine.root.glob('*/job.json')]
    jobs=[j for j in jobs if j.get('recovery_required')]
    req(len(jobs)==1,'REQUIRES_ONE_PRESERVED_228_JOB')
    job=jobs[0]
    req(job.get('source_schema')==31 and not job.get('post_backup') and
        all(job.get(k) is True for k in ('migration_attempted','public_start_attempted','production_stop_attempted')),
        'PRESERVED_BASELINE_UNAVAILABLE')
    return job


def check_web(ex,job):
    folder=ex.state/job['id']
    override=folder/'compose-target.json'
    web=ex.container(override)
    req(web['Image']==job['target']['image'] and ex.launch_hash(web)==job['source']['launch_sha256'],
        'RUNNING_228_MISMATCH')
    expected=json.loads(checked_path(folder/'target-configuration.json',False).read_bytes())['sha256']
    req(ex.configuration_hash()==expected,'CONFIGURATION_CHANGED')
    with connection(ex.database) as db:
        req(db.execute('PRAGMA user_version').fetchone()==(32,), 'REQUIRES_ACTIVE_SCHEMA_32')
    ex.verify_private(job)
    ex.health(job)
    return web['Id']


def backup_before_switch(ex, job):
    """Use the verified 2.28 app and existing worker; no stop, migration or restore."""
    ident='BEFORE-AGENT13-'+job['id']+'-'+secrets.token_hex(6)
    destination=ex.backups/ident
    folder=ex.state/job['id']
    # This controller has read-only mounts. The existing worker writes its
    # receipt and backup through a distinct, narrowly mounted container.
    output=ex.state/(ident+'.json')
    result=ex.helper('backup',output,access='rw',image=job['target']['image'],runtime=folder/'runtime',extra=[
        '--runtime','/update-runtime','--destination',destination,'--project',ex.project,
        '--compose',ex.policy['compose_file'],'--override',folder/'compose-target.json','--version','2.28','--schema',32])
    req(result.get('schema')==32 and result.get('restoration_test') is True,'BEFORE_SWITCH_BACKUP_UNVERIFIED')
    req((destination/'backup-receipt.json').is_file(),'BEFORE_SWITCH_BACKUP_RECEIPT_MISSING')
    return ident


def stable_227_transition(ex,engine,action,confirm,old_image):
    """Change only the OTA agent for the public 2.27/31 source."""
    guarded_jobs(engine)
    req(not any(engine.read(path.parent.name).get('recovery_required')
        for path in engine.root.glob('*/job.json')),'PRESERVED_STATE_REQUIRES_RECOVERY')
    req(ex.policy['enabled'] and not (ex.state/'disabled').exists(),'AGENT_DISABLED')
    source=ex.inspect()
    req((source.get('version'),source.get('schema'))==('2.27',31),'REQUIRES_PUBLIC_227_SCHEMA_31')
    web=source['container'];live=item(ex,NAME)
    req(live['Image']==old_image and live['State']['Running'],'AGENT_IDENTITY_CHANGED')
    if action=='stable-227-rollback':
        req(confirm=='RESTORE-AGENT-1.2' and exists(ex,OLD) and not exists(ex,REJECTED),'ROLLBACK_NOT_CONFIRMED')
        old=item(ex,OLD)
        req(not old['State']['Running'] and digest_set(ex,old['Image'],CORE)==CORE and signature(old)==signature(live),
            'ORIGINAL_AGENT_UNVERIFIED')
        web_status(ex,web,'1.3')
        ex.run(['stop',live['Id']]);ex.run(['rename',live['Id'],REJECTED]);ex.run(['rename',old['Id'],NAME]);ex.run(['start',old['Id']])
        web_status(ex,web,'1.2');print('AGENT_12_RESTORED');return
    req(action=='stable-227' and confirm=='UPGRADE-AGENT-1.3-FROM-2.27','AGENT_ACTIVATION_NOT_CONFIRMED')
    root=Path(__file__).parent
    sums=json.loads((root/'payload.json').read_bytes())
    req(set(sums)==FILES,'INVALID_AGENT_PAYLOAD')
    overlay={name:(root/'payload'/name).read_bytes() for name in FILES}
    req(all(hashlib.sha256(overlay[name]).hexdigest()==sums[name] for name in FILES),'AGENT_PAYLOAD_ALTERED')
    if digest_set(ex,old_image,FILES)==sums:
        req(container_digests(ex,live['Id'],FILES)==sums,'ACTIVE_AGENT_CORE_CHANGED')
        web_status(ex,web,'1.3');print('AGENT_13_CONNECTED_227');return
    req(digest_set(ex,old_image,CORE)==CORE and container_digests(ex,live['Id'],CORE)==CORE,'AGENT_12_CORE_NOT_APPROVED')
    web_status(ex,web,'1.2')
    parent=image_inspect(ex,old_image)
    req(parent.get('Id')==old_image,'AGENT_12_IMAGE_INSPECT_ID_MISMATCH')
    image=resolve_candidate(ex,parent,overlay,sums,'apply')
    preflight_candidate(ex,image)
    label='BEFORE-AGENT13-227-'+secrets.token_hex(8)
    destination=ex.backups/label
    result=ex.helper('backup',ex.state/(label+'.json'),access='rw',image=source['image'],runtime=ex.project,extra=[
        '--runtime','/update-runtime','--destination',destination,'--project',ex.project,'--compose',ex.policy['compose_file'],
        *ex.backup_override(source.get('override')),'--version','2.27','--schema',31])
    req(result.get('schema')==31 and result.get('restoration_test') is True and
        (destination/'backup-receipt.json').is_file(),'BEFORE_SWITCH_BACKUP_UNVERIFIED')
    req(ex.inspect()==source,'RUNNING_WEB_CHANGED_SINCE_BACKUP')
    install(ex,live,image,web)
    print('AGENT_13_CONNECTED_227',flush=True)


def adopt(ex, job, web):
    """Enter the authenticated 1.3 agent outside the controller's operation lock."""
    active=item(ex,NAME)
    req(active['State']['Running'],'AGENT_13_NOT_RUNNING')
    web_status(ex,web,'1.3')
    try:
        raw=ex.run(['exec',active['Id'],'python','-B','-c',ADOPT_PROBE,'--policy',str(ex.state/'policy.json'),
            '--helper-image',active['Image'],'adopt-preserved','--job',job['id'],'--confirm','ADOPT-'+job['id']],timeout=2100)
    except Refused:
        raise Refused('ADOPTION_FAILED_WEB_UNTOUCHED') from None
    value=json.loads(raw)
    if isinstance(value,dict) and 'adoption_refused' in value:
        reason=safe_code(value['adoption_refused'])
        report('adoption','schema_32',motif=reason)
        raise Refused(reason)
    req(value.get('code') in ('PRESERVED_TARGET_ADOPTED','PRESERVED_TARGET_ALREADY_ADOPTED') and
        value.get('schema')==32 and value.get('version')=='2.28','ADOPTION_UNVERIFIED')
    # Query the same authenticated channel used by the interface. Check that
    # the operator receipt is recognized and the historical failure remains.
    code=STATUS.replace("print(r.get('agent_version',''))", """import json
print(json.dumps({k:r.get(k) for k in ('id','agent_version','operator_recovery','result')}))""")
    status=json.loads(ex.run(['exec',web,'python','-B','-c',code],timeout=10))
    req(status==dict(id=job['id'],agent_version='1.3',operator_recovery='PRESERVED_TARGET_ADOPTED',
        result='failed_preserved'),'ADOPTION_NOT_VISIBLE_IN_WEB_CHANNEL')
    print('V228_ADOPTED_OTA_READY',flush=True)


def known_jobs(root):
    def read(ident):
        req(bool(re.fullmatch('[0-9a-f]{32}',ident)), 'UNEXPECTED_JOB_DIRECTORY')
        return json.loads(checked_path(root/ident/'job.json',False).read_bytes())
    return SimpleNamespace(root=checked_path(root), read=read)


def context(overlay,parent,tag_digest):
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='w') as archive:
        directory=tarfile.TarInfo('payload');directory.type=tarfile.DIRTYPE;directory.mode=0o755
        archive.addfile(directory)
        names=sorted(overlay)
        # A separate committed deletion means COPY cannot be compared to an
        # inherited same-size file with the same timestamp by legacy diff.
        # Only the disposable build image is writable; no host files mounted.
        remove=['python','-I','-B','-c',REMOVE_STAGE,AGENT_PACKAGE,*names]
        copy=['payload/'+name for name in names]+[AGENT_PACKAGE+'/']
        recipe=f'FROM {parent}\nLABEL {TRANSITION_LABEL}={tag_digest}\nRUN {json.dumps(remove)}\nCOPY {json.dumps(copy)}\n'
        entries={'Dockerfile':recipe.encode()}
        entries.update({'payload/'+name:overlay[name] for name in sorted(overlay)})
        for path,content in entries.items():
            member=tarfile.TarInfo(path);member.mode=0o644;member.size=len(content)
            archive.addfile(member,io.BytesIO(content))
    return buf.getvalue()


def install(ex,old,new,web):
    for name in (NEW,OLD,REJECTED):
        if exists(ex,name):
            report('nom_conteneur','avant_bascule',conteneur=name)
            raise Refused('AGENT_BACKUP_NAME_ALREADY_PRESENT')
    args=agent_command(ex.policy,new)
    args=['create',*args[2:]]
    args[args.index('--name')+1]=NEW
    ex.run(args)
    candidate=item(ex,NEW)
    req(not any(candidate['State'].get(key) for key in ('Running','Paused','Restarting'))
        and candidate['State'].get('Status') in (None,'created','exited'),'AGENT_CANDIDATE_ALREADY_ACTIVE')
    if candidate['Image']!=new:
        report('image_conteneur','avant_bascule',attendu=new,obtenu=safe_digest(candidate['Image'],IMAGE_ID))
        raise Refused('AGENT_CANDIDATE_IMAGE_MISMATCH')
    expected=signature(old);actual=signature(candidate)
    for field in sorted(expected):
        if expected[field]!=actual[field]:
            info=dict(champ=field)
            if field in ('Privileged','ReadonlyRootfs'):
                info.update(attendu=bool(expected[field]),obtenu=bool(actual[field]))
            report('profil_conteneur','avant_bascule',**info)
    req(expected==actual,'AGENT_CONTAINER_CONFIGURATION_CHANGED')
    try:
        ex.run(['stop',old['Id']])
        ex.run(['rename',old['Id'],OLD]);ex.run(['rename',candidate['Id'],NAME]);ex.run(['start',candidate['Id']])
        web_status(ex,web,'1.3')
    except Exception:
        if exists(ex,NAME) and item(ex,NAME)['Id']==candidate['Id']:
            ex.run(['stop',candidate['Id']]);ex.run(['rename',candidate['Id'],REJECTED])
        if exists(ex,OLD):ex.run(['rename',old['Id'],NAME])
        if not item(ex,NAME)['State']['Running']:ex.run(['start',old['Id']])
        web_status(ex,web,'1.2')
        raise Refused('SWITCH_FAILED_AGENT_12_RESTORED') from None


def locked_transition(ex,engine,action,confirm,old_image):
    guarded_jobs(engine)
    live=item(ex,NAME)
    job=incident(engine);web=check_web(ex,job)
    if action=='rollback':
        req(confirm=='RESTORE-AGENT-1.2' and exists(ex,OLD) and not exists(ex,REJECTED),'ROLLBACK_NOT_CONFIRMED')
        old=item(ex,OLD)
        req(not old['State']['Running'] and digest_set(ex,old['Image'],CORE)==CORE and signature(old)==signature(live),
            'ORIGINAL_AGENT_UNVERIFIED')
        web_status(ex,web,'1.3')
        ex.run(['stop',live['Id']]);ex.run(['rename',live['Id'],REJECTED]);ex.run(['rename',old['Id'],NAME]);ex.run(['start',old['Id']])
        web_status(ex,web,'1.2');print('AGENT_12_RESTORED');return None
    req(live['Image']==old_image and live['State']['Running'],'AGENT_IDENTITY_CHANGED')
    req(ex.policy['enabled'] and not (ex.state/'disabled').exists(),'AGENT_DISABLED')
    root=Path(__file__).parent
    sums=json.loads((root/'payload.json').read_bytes())
    req(set(sums)==FILES,'INVALID_AGENT_PAYLOAD')
    overlay={name:(root/'payload'/name).read_bytes() for name in FILES}
    req(all(hashlib.sha256(overlay[name]).hexdigest()==sums[name] for name in FILES),'AGENT_PAYLOAD_ALTERED')
    req(action!='apply' or confirm=='PREPARE-228-TO-229','AGENT_ACTIVATION_NOT_CONFIRMED')
    if action in ('apply','check') and digest_set(ex,old_image,FILES-{'operator_recovery.py','support_defaults.py'})=={
        k:sums[k] for k in FILES-{'operator_recovery.py','support_defaults.py'}}:
        compare_payload(ex,old_image,sums,'agent_13_actif')
        req(container_digests(ex,live['Id'],FILES)==sums,'ACTIVE_AGENT_CORE_CHANGED')
        web_status(ex,web,'1.3')
        if action=='check':print('AGENT_13_CHECK_OK');return None
        return job,web
    req(digest_set(ex,old_image,CORE)==CORE,'AGENT_12_CORE_NOT_APPROVED')
    req(container_digests(ex,live['Id'],CORE)==CORE,'ACTIVE_AGENT_CORE_CHANGED')
    web_status(ex,web,'1.2')
    if action=='check':print('AGENT_12_CHECK_OK');return None
    parent=image_inspect(ex,old_image)
    req(parent.get('Id')==old_image,'AGENT_12_IMAGE_INSPECT_ID_MISMATCH')
    image=resolve_candidate(ex,parent,overlay,sums,action)
    preflight_candidate(ex,image)
    if action=='prepare':print('AGENT_13_PREPARED');return None
    req(action=='apply' or confirm=='SWITCH-AGENT-1.3','AGENT_ACTIVATION_NOT_CONFIRMED')
    backup_before_switch(ex,job)
    req(check_web(ex,job)==web,'RUNNING_WEB_CHANGED_SINCE_BACKUP')
    install(ex,live,image,web)
    print('AGENT_13_CONNECTED',flush=True)
    return (job,web) if action=='apply' else None


def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['check','prepare','activate','apply','rollback','stable-227','stable-227-rollback'])
    parser.add_argument('--confirm');parser.add_argument('--policy',required=True);parser.add_argument('--old-image',required=True)
    args=parser.parse_args()
    policy=load_policy(args.policy);ex=DockerExecutor(policy,args.old_image);engine=known_jobs(Path(policy['state']))
    req(os.geteuid()==0,'LOCAL_ROOT_REQUIRED')
    # Does not create an alternate lock or change permissions on the actual one.
    import fcntl
    with checked_path(engine.root/'operation.lock',False).open('rb') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Refused('OTA_OPERATION_LOCK_HELD') from None
        if args.action.startswith('stable-227'):
            return stable_227_transition(ex,engine,args.action,args.confirm,args.old_image)
        plan=locked_transition(ex,engine,args.action,args.confirm,args.old_image)
    if plan:adopt(ex,*plan)


if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('AGENT_TRANSITION_REFUSED='+ (exc.code if isinstance(exc,Refused) else type(exc).__name__))
        sys.exit(1)
