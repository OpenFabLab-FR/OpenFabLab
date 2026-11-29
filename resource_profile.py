"""Optional resource presentation. The internal notes and documents stay separate."""
from io import BytesIO
from urllib.parse import quote, urlsplit, urlunsplit
import json
from ipaddress import ip_address

from PIL import Image, ImageOps, UnidentifiedImageError

TABLE='resource_profiles'
FIELDS={'manufacturer':120,'model':120,'summary':1600,'manufacturer_url':600,'instructions':1800}
LINK_KINDS={'manual':'Manuel','tutorial':'Tutoriel','video':'Vidéo','manufacturer':'Fabricant','safety':'Sécurité','other':'Autre'}


def ensure(db):
    db.execute("""CREATE TABLE IF NOT EXISTS resource_profiles (
        resource_uuid TEXT PRIMARY KEY REFERENCES resources(resource_uuid) ON DELETE CASCADE,
        published INTEGER NOT NULL DEFAULT 0 CHECK(published IN (0,1)),
        presentation TEXT NOT NULL, photo BLOB
    )""")


def text(value, limit):
    value=(value or '').strip()
    if len(value)>limit or any(ord(ch)<32 and ch not in '\r\n\t' for ch in value):
        raise ValueError('Un renseignement dépasse la longueur autorisée.')
    return value


def link(value):
    if not value:return ''
    try:
        from animation_information import validate_url
        value=validate_url(value)
        u=urlsplit(value)
        if u.scheme!='https' or u.username is not None or u.password is not None or any(c.isspace() for c in value):raise ValueError
        host=u.hostname.rstrip('.').encode('idna').decode('ascii')
        if ':' in host:host='['+host+']'
        port=':'+str(u.port) if u.port else ''
        path=quote(u.path,safe="/%:@!$&'()*+,;=-._~")
        suffix="/%?:@!$&'()*+,;=-._~"
        result=urlunsplit(('https',host+port,path,quote(u.query,safe=suffix),quote(u.fragment,safe=suffix)))
        if len(result)>600:raise ValueError
        return result
    except (ValueError,UnicodeError):
        raise ValueError('Utilisez une adresse HTTPS publique, sans identifiant ni jeton, pour les liens.') from None


def picture(upload):
    raw=upload.stream.read(5_000_001)
    if len(raw)>5_000_000:raise ValueError('La photo ne doit pas dépasser 5 Mo.')
    try:
        with Image.open(BytesIO(raw),formats=('JPEG','PNG','WEBP')) as img:
            if img.width*img.height>16_000_000 or getattr(img,'n_frames',1)!=1:
                raise ValueError('Utilisez une image fixe de 16 mégapixels maximum.')
            output=ImageOps.exif_transpose(img).convert('RGB')
            output.thumbnail((1280,960),Image.Resampling.LANCZOS)
            stream=BytesIO()
            output.save(stream,format='WEBP',quality=80)
            return stream.getvalue()
    except (OSError,Image.DecompressionBombError,UnidentifiedImageError):
        raise ValueError('Sélectionnez une image JPEG, PNG ou WebP valide.') from None


def read(db,key,public=False):
    row=db.execute('SELECT published,presentation,photo IS NOT NULL AS has_photo FROM resource_profiles WHERE resource_uuid=?',(key,)).fetchone()
    if not row or public and not row['published']:
        return {}
    return json.loads(row['presentation'])|{'has_photo':bool(row['has_photo']),'published':bool(row['published'])}


def save(db,key,form,upload):
    found=db.execute('SELECT archived_at FROM resources WHERE resource_uuid=?',(key,)).fetchone()
    if not found or found['archived_at']:raise ValueError('Restaurez la ressource avant de modifier sa présentation.')
    data={field:text(form.get(field),size) for field,size in FIELDS.items()}
    data['manufacturer_url']=link(data['manufacturer_url'])
    specs=[form.getlist(key) for key in ('spec_label','spec_value')]
    links=[form.getlist(key) for key in ('link_kind','link_label','link_url','link_note')]
    if len({len(column) for column in specs})!=1 or len({len(column) for column in links})!=1:
        raise ValueError('Certaines lignes de la fiche sont incomplètes.')
    if len(specs[0])>20 or len(links[0])>12:
        raise ValueError('Ajoutez au maximum 20 caractéristiques et 12 liens.')
    data['specs']=[]
    for label,value in zip(*specs):
        label,value=text(label,85),text(value,180)
        if not (label or value):continue
        if not label or not value:raise ValueError('Chaque caractéristique doit avoir un intitulé et une valeur.')
        data['specs'].append(dict(label=label,value=value))
    data['links']=[]
    for kind,label,url,note in zip(*links):
        label,url,note=text(label,100),text(url,600),text(note,220)
        if not (label or url or note):continue
        if kind not in LINK_KINDS or not label or not url:raise ValueError('Chaque lien doit avoir un titre, un type et une adresse.')
        data['links'].append(dict(kind=kind,label=label,url=link(url),note=note))
    reduce_photo=form.get('remove_photo')=='1'
    image=picture(upload) if upload and upload.filename else None
    db.execute("""INSERT INTO resource_profiles(resource_uuid,published,presentation,photo) VALUES(?,?,?,?)
        ON CONFLICT(resource_uuid) DO UPDATE SET published=excluded.published,presentation=excluded.presentation,
        photo=CASE WHEN excluded.photo IS NOT NULL OR ? THEN excluded.photo ELSE resource_profiles.photo END""",
        (key,int(form.get('publish_profile')=='1'),json.dumps(data,ensure_ascii=False,separators=(',',':')),image,int(reduce_photo)))


def public_url(value):
    if not value:return False
    try:
        host=(urlsplit(value).hostname or '').rstrip('.').lower()
        if '.' not in host or host.endswith(('.local','.localhost','.lan','.internal')):return False
        try:return ip_address(host).is_global
        except ValueError:return not host.replace('.','').isdigit()
    except ValueError:return False


def public_projection(db,key,base=''):
    profile=read(db,key,public=True)
    if not profile:return {}
    profile.pop('published')
    photo=profile.pop('has_photo')
    profile['manufacturer_url']=profile['manufacturer_url'] if public_url(profile['manufacturer_url']) else ''
    profile['links']=[row for row in profile['links'] if public_url(row['url'])]
    if photo and public_url(base):profile['photo_url']=base+'/r/'+quote(key,safe='')+'/photo.webp'
    return profile if any(profile.values()) else {}
