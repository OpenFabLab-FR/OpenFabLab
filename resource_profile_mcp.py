"""MCP adapter restricted to already published resource profiles.

The photo, publication toggle, administrative data and booking/maintenance
configuration are never exposed or modified by this adapter.
"""
import hashlib
import json
from werkzeug.datastructures import MultiDict
import resource_profile as profile

LABELS={'manufacturer':'Fabricant','model':'Modèle','summary':'Description publique',
        'manufacturer_url':'Site du fabricant','instructions':'Informations publiques',
        'specs':'Caractéristiques','links':'Liens et tutoriels'}


def state(db,target):
    import openfablab_mcp as mcp
    available=db.execute('SELECT archived_at FROM resources WHERE resource_uuid=?',(target,)).fetchone()
    if not available or available['archived_at']:
        raise mcp.Refused('RESOURCE_NOT_FOUND','Cette ressource active est introuvable.')
    row=db.execute('SELECT published,presentation FROM resource_profiles WHERE resource_uuid=?',(target,)).fetchone()
    if not row or not row['published']:
        raise mcp.Refused('RESOURCE_PROFILE_PRIVATE','Publiez la fiche depuis l’administration avant de la modifier avec cet outil.')
    data=json.loads(row['presentation'])
    if (data['manufacturer_url'] and not profile.public_url(data['manufacturer_url'])) or any(
            not profile.public_url(link['url']) for link in data['links']):
        raise mcp.Refused('RESOURCE_PROFILE_PRIVATE','Vérifiez les liens publics depuis l’administration avant la modification MCP.')
    return {'profile':data,'revision':hashlib.sha256(row['presentation'].encode()).hexdigest()}


def apply(db,target,before,fields):
    import openfablab_mcp as mcp
    current=before['profile']|fields
    if current==before['profile']:
        raise mcp.Refused('NO_CHANGE','Aucun changement à enregistrer.')
    _write(db,target,current)
    after=state(db,target)
    if after==before:raise mcp.Refused('NO_CHANGE','Aucun changement à enregistrer.')
    return after


def _write(db,target,data):
    form=MultiDict((key,data[key]) for key in profile.FIELDS)
    form.add('publish_profile','1')
    for spec in data['specs']:
        for key in ('label','value'):form.add('spec_'+key,spec[key])
    for entry in data['links']:
        for key in ('kind','label','url','note'):form.add('link_'+key,entry.get(key,''))
    profile.save(db,target,form,None)


def undo(db,target,before,after):
    if state(db,target)!=after:
        raise ValueError('La présentation a changé. Rien n’a été remplacé.')
    _write(db,target,before['profile'])
    return state(db,target)
