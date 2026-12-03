"""Build a reproducible private agent kit; it contains no local configuration."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FILES=('__init__.py','__main__.py','data_checks.py','docker_executor.py','engine.py',
       'operator_recovery.py','releases.py','support_defaults.py','worker.py')


def sha(content):return hashlib.sha256(content).hexdigest()


def build(output):
    entries={f'payload/{name}':(ROOT/'updater_agent'/name).read_bytes() for name in FILES}
    entries['payload.json']=(json.dumps({name:sha(entries['payload/'+name]) for name in FILES},sort_keys=True,indent=2)+'\n').encode()
    for name in ('controller.py','run.sh','README.md'):entries[name]=(HERE/name).read_bytes()
    entries['SHA256SUMS']=''.join(f'{sha(content)}  {name}\n' for name,content in sorted(entries.items())).encode()
    with ZipFile(output,'x',ZIP_DEFLATED) as archive:
        for name,value in sorted(entries.items()):
            member=ZipInfo(name,(2026,1,1,0,0,0));member.compress_type=ZIP_DEFLATED
            member.external_attr=(0o755 if name=='run.sh' else 0o644)<<16
            archive.writestr(member,value)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        assert all(archive.read(name)==value for name,value in entries.items())
    return sha(Path(output).read_bytes())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Paquet privé agent 1.3 pour OpenFabLab 2.29.')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    print(build(args.output)+'  '+args.output.name)
