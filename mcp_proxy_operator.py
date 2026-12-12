"""Local operator entry point for the MCP proxy trust file. No Docker command API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile

from mcp_routes import (PROXY_FILE, authority, endpoint_value, parse_proxy_file,
                        private_proxy_contents, proxy_file, unique_pairs)
from runtime_policy import storage_guard

BACKUP='.openfablab_mcp_proxy_previous.json'
ENV_KEYS=('OPENFABLAB_MCP_TRUSTED_PROXY','OPENFABLAB_MCP_ALLOWED_LAN','OPENFABLAB_MCP_PROXY_KEY')
SAFE_STATUS={'success','refused','cancelled'}


class OperatorRefusal(ValueError):
    pass


def require_agent_idle(request):
    try:value=request('status')
    except Exception:raise OperatorRefusal('PROXY_AGENT_INDISPONIBLE') from None
    if value.get('agent_version') not in ('1.2','1.3'):
        raise OperatorRefusal('PROXY_VERSION_AGENT_INATTENDUE')
    if value.get('recovery_required') or (value.get('phase')!='idle' and value.get('result') not in SAFE_STATUS):
        raise OperatorRefusal('PROXY_OTA_EN_COURS_OU_PREPAREE')


def encode(value):
    return (json.dumps(value,separators=(',',':'),sort_keys=True,ensure_ascii=True)+'\n').encode()


def fingerprint(value):
    return hashlib.sha256(encode(value)).hexdigest()


def flush_directory(path):
    fd=os.open(path,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)


def replace(path,value):
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='wb',dir=path.parent,prefix='.mcp-proxy-',suffix='.tmp',delete=False) as stream:
            temporary=Path(stream.name)
            os.fchmod(stream.fileno(),0o600)
            stream.write(encode(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary,path)
        flush_directory(path.parent)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)


def configured_endpoint(database):
    with sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        row=db.execute("SELECT value FROM app_settings WHERE key='mcp_url'").fetchone()
    return endpoint_value(row[0] if row else '')


def require_same_endpoint(database,new):
    live=configured_endpoint(database)
    desired=endpoint_value(new['endpoint'])
    if (live.scheme!='https' or live.path!=desired.path
        or authority(live.netloc,live.scheme)!=authority(desired.netloc,desired.scheme)):
        raise OperatorRefusal('PROXY_ADRESSE_NON_ENREGISTREE')


def update(database,action,request,incoming=None):
    require_agent_idle(request)
    if any(os.environ.get(name) for name in ENV_KEYS):
        raise OperatorRefusal('PROXY_VARIABLES_EXISTANTES_PRIORITAIRES')
    if action=='check':
        return 'PROXY_FICHIER_PRESENT' if proxy_file(database) else 'PROXY_PRET_A_CONFIGURER'
    if action=='install':
        if not incoming or len(incoming)>1024:raise OperatorRefusal('PROXY_FICHIER_INVALIDE')
        new=parse_proxy_file(incoming)
    target,backup=(database.parent/name for name in (PROXY_FILE,BACKUP))
    with storage_guard(database):
        require_agent_idle(request)
        current=proxy_file(database)
        if action=='install':
            require_same_endpoint(database,new)
            if current==new:return 'PROXY_DEJA_CONFIGURE'
            saved=private_proxy_contents(backup,3072)
            if saved is not None:validate_backup(saved)
            replace(backup,{'previous':current,'installed':fingerprint(new)})
            replace(target,new)
            return 'PROXY_CONFIGURATION_INSTALLEE'
        saved=private_proxy_contents(backup,3072)
        if not saved:raise OperatorRefusal('PROXY_AUCUN_RETOUR_ARRIERE')
        previous=validate_backup(saved)
        if fingerprint(current)!=previous['installed']:
            raise OperatorRefusal('PROXY_FICHIER_ACTUEL_DIFFERENT')
        if previous['previous'] is None:
            target.unlink()
            flush_directory(target.parent)
        else:replace(target,previous['previous'])
        return 'PROXY_CONFIGURATION_RETABLIE'


def validate_backup(raw):
    value=json.loads(raw,object_pairs_hook=unique_pairs)
    if (type(value) is not dict or set(value)!={'previous','installed'} or
        type(value['installed']) is not str or not re.fullmatch(r'[0-9a-f]{64}',value['installed'])):
        raise ValueError('Invalid rollback receipt')
    if value['previous'] is not None:parse_proxy_file(encode(value['previous']))
    return value


def main():
    from updater_client import request
    parser=argparse.ArgumentParser(description='Confiance proxy MCP sur le NAS')
    parser.add_argument('action',choices=('check','install','rollback'))
    option=parser.parse_args()
    try:
        database=Path(os.environ.get('OPENFABLAB_DATABASE',''))
        if (os.geteuid()!=0 or database!=Path('/data/openfablab.db') or database.resolve()!=database
            or not database.is_file()):raise OperatorRefusal('PROXY_STOCKAGE_DSM_NON_RECONNU')
        result=update(database,option.action,request,sys.stdin.buffer.read(1025) if option.action=='install' else None)
    except OperatorRefusal as error:
        print(str(error))
        return 1
    except Exception:
        # Never log the payload, the proxy key, the agent channel or a traceback.
        print('PROXY_VERIFICATION_OU_ECRITURE_REFUSEE')
        return 1
    print(result)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
