"""Export an importable copy of the bundled artwork for private qualification."""
import argparse
import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kiosk_themes import OFFICIAL_PATH, official, validate


def build(version, key='automne-frida'):
    theme, refs = official()
    custom = theme | {'id':key,'version':version}
    source = io.BytesIO()
    with ZipFile(source,'w',ZIP_DEFLATED) as archive:
        archive.writestr('theme.json',json.dumps(custom,ensure_ascii=False))
        for name in sorted((*refs,'LICENSE.txt')):
            archive.writestr(name,(OFFICIAL_PATH/name).read_bytes())
    return validate(source.getvalue())[1]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--version',default='1.0')
    args=parser.parse_args()
    payload=build(args.version)
    with args.output.open('xb') as stream:
        stream.write(payload)
