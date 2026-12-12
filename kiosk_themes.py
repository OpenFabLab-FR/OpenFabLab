"""Declarative kiosk theme bundles. No imported HTML, CSS, SVG or code."""
import hashlib
import io
import json
import os
import re
import stat
import tempfile
import wave
from functools import lru_cache
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from PIL import Image, UnidentifiedImageError

BUILTINS=frozenset(('classic','dark','halloween','christmas','easter','valentine','summer','steampunk','autumn'))
OFFICIAL_PATH=Path(__file__).resolve().parent/'static'/'themes'/'autumn'
IDENT=re.compile(r'[a-z0-9][a-z0-9-]{0,39}\Z')
VERSION=re.compile(r'(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){1,2}\Z')
MEDIA=re.compile(r'media/[a-z0-9][a-z0-9_-]{0,62}\.(?:png|jpe?g|webp|wav)\Z')
MAX_FILE=12*1024*1024
MAX_EXPANDED=32*1024*1024
MAX_IMAGE=5_000_000
MAX_PIXELS=20_000_000
MAX_THEMES=16
SCREENS=('home','identify','departure')
IMAGE_TYPES={'png':'PNG','jpeg':'JPEG','jpg':'JPEG','webp':'WEBP'}
PALETTE={
    'background':'#f3f5ef','panel':'#fffdf5','text':'#222b25','primary':'#245442',
    'primary_text':'#ffffff','secondary':'#704a30','secondary_text':'#ffffff',
    'header':'#eff3e9','footer':'#eff3e9','chrome_text':'#182b24',
    'gauge':'#348461','gauge_track':'#e0e7dc','countdown':'#245442','border':'#b8c5bb',
}


def fail(message):
    raise ValueError(message)


def shape(value,required=(),optional=()):
    if not isinstance(value,dict) or not set(required)<=value.keys() or value.keys()-set(required)-set(optional):
        fail('Paramètres de thème inconnus ou incomplets.')


def label(value,maximum=80,optional=False):
    if not isinstance(value,str) or len(value)>maximum or (not optional and not value.strip()) or any(ord(c)<32 for c in value):
        fail('Texte de thème invalide.')
    return value.strip()


def identifier(value):
    if not isinstance(value,str) or not IDENT.fullmatch(value):
        fail('Identifiant de thème ou d’ambiance invalide.')
    return value


def bounded(value,minimum,maximum):
    if type(value) is not int or not minimum<=value<=maximum:
        fail('Valeur graphique hors limites.')
    return value


def pairs(values):
    result={}
    for key,value in values:
        if key in result:fail('Clé JSON de thème dupliquée.')
        result[key]=value
    return result


def luminance(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    return sum(k*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,k in zip(rgb,(.2126,.7152,.0722)))


def palette(value):
    shape(value,optional=PALETTE)
    if any(not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',color) for color in value.values()):
        fail('Utilisez des couleurs hexadécimales opaques à six chiffres.')
    result=PALETTE|value
    for foreground,background in (('text','panel'),('text','background'),('primary_text','primary'),
                                  ('secondary_text','secondary'),('chrome_text','header'),('chrome_text','footer')):
        low,high=sorted(luminance(result[k]) for k in (foreground,background))
        if (high+.05)/(low+.05)<4.5:fail('Contraste insuffisant pour les textes du thème (4,5:1 minimum).')
    return result


def manifest(raw,*,builtin=None):
    m=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:fail('Nombre JSON invalide.'))
    shape(m,('format','id','name','version','author','license','preview','default','ambiances'),
          ('description','min_app','sound_credit'))
    if type(m['format']) is not int or m['format'] not in (1,2):fail('Format de thème incompatible.')
    identifier(m['id'])
    if m['id'] in BUILTINS and m['id']!=builtin:fail('Cet identifiant est réservé à un thème officiel.')
    for key in ('name','author','license'):label(m[key])
    if 'description' in m:label(m['description'],280,optional=True)
    if 'sound_credit' in m:label(m['sound_credit'],160)
    m.setdefault('min_app','2.31')
    from openfablab import __version__
    for key in ('version','min_app'):
        if not isinstance(m[key],str) or not VERSION.fullmatch(m[key]):fail('Version de thème invalide.')
    if version_key(m['min_app'])>version_key(__version__):fail('Ce thème nécessite une version plus récente d’OpenFabLab.')
    refs={}
    def asset(name,kind='image'):
        if not isinstance(name,str) or not MEDIA.fullmatch(name) or (kind!='image')!=name.endswith('.wav'):
            fail('Référence de ressource invalide.')
        if refs.get(name)!='step':refs[name]=kind
    asset(m['preview'])
    if not isinstance(m['ambiances'],list) or not 1<=len(m['ambiances'])<=8:fail('Un thème doit avoir de une à huit ambiances.')
    keys=set()
    media_keys=('background','foreground','panel_texture','gauge_tip','countdown_fill')
    for a in m['ambiances']:
        extra=('countdown_steps','scenes','chrome_style','paper_style','preview','description') if m['format']==2 else ()
        shape(a,('id','name'),('colors','decorations','countdown_sound',*extra,*media_keys))
        key=identifier(a['id']); label(a['name'])
        if key in keys:fail('Identifiant d’ambiance dupliqué.')
        keys.add(key)
        a['colors']=palette(a.get('colors',{}))
        for key in media_keys:
            if key in a:asset(a[key])
        if 'preview' in a:asset(a['preview'])
        if 'description' in a:label(a['description'],160,optional=True)
        if 'countdown_sound' in a:asset(a['countdown_sound'],'sound')
        if 'countdown_steps' in a:
            steps=a['countdown_steps']
            if ('countdown_sound' in a or not isinstance(steps,list) or not 2<=len(steps)<=4
                    or any(not isinstance(s,str) for s in steps) or len(set(steps))!=len(steps)):
                fail('Indiquez deux à quatre sons de pas distincts, sans son de décompte continu.')
            for step in steps:asset(step,'step')
        layers=a.setdefault('decorations',[])
        if not isinstance(layers,list) or len(layers)>8:fail('Huit décorations simultanées au maximum.')
        scenes=a.get('scenes',{})
        shape(scenes,optional=('home','identify'))
        for scene in scenes.values():
            shape(scene,('normal_ms',),('special_ms','every'))
            bounded(scene['normal_ms'],1000,60000)
            if ('special_ms' in scene)!=('every' in scene):fail('Cycle spécial incomplet.')
            if 'every' in scene:
                bounded(scene['special_ms'],1000,60000)
                bounded(scene['every'],2,20)
        if 'chrome_style' in a and a['chrome_style'] not in ('solid','integrated'):
            fail('Habillage d’en-tête inconnu.')
        if 'paper_style' in a and a['paper_style'] not in ('solid','cutout'):
            fail('Matière du panneau inconnue.')
        for layer in layers:
            new_layer=('tracks','frame_ms','loop_frames','jitter_x','anchor','min_px','max_px','ground_trim_bps') if m['format']==2 else ()
            shape(layer,('image','screen','layer','x','y','width'),
                  ('frames','duration_ms','delay_ms','move_x','move_y','rotate','opacity','end_opacity','alternate','cycle_ms',*new_layer))
            if layer['screen'] not in SCREENS or layer['layer'] not in ('back','front'):fail('Écran ou calque de décoration invalide.')
            asset(layer['image'])
            for name,lo,hi in (
                ('x',0,100),('y',0,100),('width',1,100 if 'tracks' in layer else 35),('duration_ms',1000,60000),('cycle_ms',1000,120000),
                ('delay_ms',0,120000),('move_x',-100,100),('move_y',-100,100),
                ('rotate',-360,360),('opacity',0,100),('end_opacity',0,100)):
                if name in layer:bounded(layer[name],lo,hi)
            if 'alternate' in layer and type(layer['alternate']) is not bool:fail('Sens de lecture invalide.')
            frames=layer.get('frames',[])
            if not isinstance(frames,list) or len(frames)>12:fail('Douze images par séquence au maximum.')
            for frame in frames:asset(frame)
            motion={'frames','move_x','move_y','rotate','end_opacity','cycle_ms','alternate','delay_ms'}&layer.keys()
            if 'anchor' in layer and layer['anchor'] not in ('bottom','ground','counter','visitor'):
                fail('Ancrage de décoration inconnu.')
            if 'ground_trim_bps' in layer:
                if layer.get('anchor')!='ground':fail('Une marge au sol nécessite un ancrage au pied de page.')
                bounded(layer['ground_trim_bps'],0,1500)
            for name in ('min_px','max_px'):
                if name in layer:bounded(layer[name],16,500)
            if layer.get('min_px',16)>layer.get('max_px',500):fail('Dimensions du décor incohérentes.')
            if 'tracks' in layer:
                validate_tracks(layer,scenes)
                if (motion-{'frames'}) or 'duration_ms' in layer:fail('Compatibilité des animations : utilisez un seul modèle par décor.')
            elif motion and 'duration_ms' not in layer:fail('Indiquez la durée des décorations animées.')
            elif {'frame_ms','loop_frames','jitter_x'}&layer.keys():fail('Un scénario doit être défini pour ces options.')
            if 'cycle_ms' in layer and layer['cycle_ms']<layer['duration_ms']:fail('La durée du cycle doit couvrir le mouvement.')
    if identifier(m['default']) not in keys:fail('Ambiance par défaut introuvable.')
    return m,refs


def validate_tracks(layer,scenes):
    scene=scenes.get(layer['screen'])
    if not scene or layer.get('anchor') in ('counter','visitor'):
        fail('Calendrier du décor introuvable.')
    tracks=layer['tracks']
    shape(tracks,('normal',),('special',))
    count=len(layer.get('frames',[]))+1
    for kind,points in tracks.items():
        length=scene.get(kind+'_ms')
        if not length or not isinstance(points,list) or not 2<=len(points)<=25:
            fail('Un scénario doit comprendre de deux à vingt-cinq étapes.')
        prior=-1
        for point in points:
            shape(point,('at',),('x','y','angle','opacity','scale_y','pose'))
            bounded(point['at'],0,length)
            if point['at']<=prior:fail('Les étapes doivent être ordonnées.')
            prior=point['at']
            for name,lo,hi in (('x',-130,130),('y',-100,100),('angle',-1800,1800),
                               ('opacity',0,100),('scale_y',25,150),('pose',-1,count-1)):
                if name in point:bounded(point[name],lo,hi)
        if points[0]['at']!=0 or points[-1]['at']!=length:fail('Le scénario doit couvrir le cycle entier.')
    for name,low,high in (('frame_ms',40,1000),('loop_frames',1,count),('jitter_x',0,12)):
        if name in layer:bounded(layer[name],low,high)


@lru_cache(maxsize=1)
def official():
    m,refs=manifest((OFFICIAL_PATH/'theme.json').read_text(encoding='utf-8'),builtin='autumn')
    if m['id']!='autumn' or any(not (OFFICIAL_PATH/name).is_file() for name in refs):
        fail('Ressources du thème officiel incomplètes.')
    return m,refs


def version_key(value):
    return tuple(int(chunk) for chunk in (value+'.0'*(2-value.count('.'))).split('.'))


def image_bytes(raw,expected):
    with Image.open(io.BytesIO(raw)) as pic:
        if pic.format!=expected or getattr(pic,'n_frames',1)!=1 or max(pic.size)>4096 or pic.width*pic.height>MAX_IMAGE:
            fail('Format réel, résolution ou nombre d’images non autorisé.')
        pic.load()
        # Re-encode pixels only; do not retain EXIF, ICC, comments or appended data.
        mode='RGBA' if expected!='JPEG' else 'RGB'
        intermediate=pic.convert(mode)
        clean=Image.new(mode,pic.size)
        clean.paste(intermediate)
        stream=io.BytesIO()
        if expected=='JPEG':clean.save(stream,'JPEG',quality=90)
        elif expected=='WEBP':clean.save(stream,'WEBP',quality=90)
        else:clean.save(stream,'PNG',compress_level=4)
        return stream.getvalue(),pic.width*pic.height


def sound_bytes(raw,*,step=False):
    with wave.open(io.BytesIO(raw)) as source:
        channels,width,rate,frames,codec,*_=source.getparams()
        if not (channels in (1,2) and width==2 and 8000<=rate<=48000 and 0<frames<=8*rate and codec=='NONE'):
            fail('Son attendu : WAV PCM 16 bits, huit secondes maximum.')
        if step and not 2*rate<=5*frames<=4*rate:
            fail('Un pas doit durer de 0,4 à 0,8 seconde.')
        samples=source.readframes(frames)
        if len(samples)!=frames*channels*width:fail('Son incomplet.')
    target=io.BytesIO()
    with wave.open(target,'wb') as sound:
        sound.setparams((channels,width,rate,frames,'NONE','not compressed'))
        sound.writeframes(samples)
    return target.getvalue()


def validate(raw,*,normalize=True):
    if len(raw)>MAX_FILE:fail('Le ZIP dépasse 12 Mio.')
    try:
        with ZipFile(io.BytesIO(raw)) as z:
            entries=z.infolist()
            if not 2<=len(entries)<=64:fail('Nombre de fichiers non autorisé (maximum 64).')
            budget=sum(info.file_size for info in entries)
            names=set(); listed=set()
            if budget>MAX_EXPANDED:fail('Le ZIP dépasse 32 Mio après décompression.')
            for info in entries:
                name=info.filename
                if name!=info.orig_filename or name.casefold() in listed or info.flag_bits&1 or info.compress_type not in (ZIP_STORED,ZIP_DEFLATED):
                    fail('Chemin ambigu, fichier dupliqué ou compression non autorisée.')
                listed.add(name.casefold())
                mode=stat.S_IFMT(info.external_attr>>16)
                if name=='media/' and info.is_dir() and mode in (0,stat.S_IFDIR) and not info.file_size:continue
                if (name not in ('theme.json','LICENSE.txt') and not MEDIA.fullmatch(name)) or mode not in (0,stat.S_IFREG) or info.is_dir():
                    fail('Fichier, chemin ou lien non autorisé dans le thème.')
                if not 0<info.file_size<=MAX_FILE:fail('Taille de ressource invalide.')
                names.add(name)
            if 'theme.json' not in names or z.getinfo('theme.json').file_size>64*1024:
                fail('Manifeste du thème absent ou trop volumineux.')
            m,refs=manifest(z.read('theme.json').decode('utf-8'))
            if set(refs) != names-{'theme.json','LICENSE.txt'}:fail('Ressource référencée absente ou fichier inattendu.')
            files={'theme.json':(json.dumps(m,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()}
            if 'LICENSE.txt' in names:
                if z.getinfo('LICENSE.txt').file_size>16*1024:fail('Licence trop longue.')
                files['LICENSE.txt']=z.read('LICENSE.txt').decode('utf-8').encode()
            pixels=0
            for name,kind in sorted(refs.items()):
                data=z.read(name)
                if kind in ('sound','step'):files[name]=sound_bytes(data,step=kind=='step')
                elif normalize:
                    files[name],count=image_bytes(data,IMAGE_TYPES[name.rsplit('.',1)[1]])
                    pixels+=count
                    if pixels>MAX_PIXELS:fail('Le budget total des illustrations est dépassé.')
            if not normalize:return m,None
            if sum(map(len,files.values()))>MAX_EXPANDED:fail('Les illustrations normalisées sont trop volumineuses.')
            output=io.BytesIO()
            with ZipFile(output,'w',ZIP_DEFLATED) as archive:
                for name,data in sorted(files.items()):
                    entry=ZipInfo(name,(2026,1,1,0,0,0)); entry.compress_type=ZIP_DEFLATED
                    entry.external_attr=0o100600<<16
                    archive.writestr(entry,data)
            payload=output.getvalue()
            if len(payload)>MAX_FILE:fail('Le thème normalisé dépasse 12 Mio.')
            return m,payload
    except (OSError,BadZipFile,EOFError,UnidentifiedImageError,wave.Error,UnicodeError,RecursionError,RuntimeError,Image.DecompressionBombError) as error:
        raise ValueError('Impossible de lire ou valider ce thème.') from error


def directory(database):
    root=Path(database).parent/'kiosk-themes'
    if root.is_symlink():fail('Le stockage des thèmes est indisponible.')
    return root


def location(database,key):
    identifier(key)
    if key in BUILTINS:fail('Opération réservée aux thèmes personnalisés.')
    path=directory(database)/(key+'.zip')
    if path.is_symlink() or (path.exists() and not path.is_file()):fail('Le stockage du thème est indisponible.')
    return path


@lru_cache(maxsize=32)
def _installed(path,identity):
    m,_=validate(path.read_bytes(),normalize=False)
    if m['id']!=path.stem:fail('Identifiant du thème installé incohérent.')
    return m


def installed(database,key):
    try:
        path=location(database,key)
        s=path.stat()
        if s.st_size>MAX_FILE:return None
        return _installed(path,(s.st_ino,s.st_mtime_ns,s.st_size))
    except (ValueError,OSError):return None


def catalogue(database):
    try:
        return [item for path in sorted(directory(database).glob('*.zip'))[:MAX_THEMES]
                if (item:=installed(database,path.stem))]
    except (OSError,ValueError):return []


def fingerprint(path):
    if not path.exists():return ''
    if path.stat().st_size>MAX_FILE:fail('Le thème existant ne peut pas être remplacé.')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(database,key,payload,expected):
    from runtime_policy import storage_guard
    with storage_guard(database):
        return _install(database,key,payload,expected)


def _install(database,key,payload,expected):
    path=location(database,key)
    if fingerprint(path)!=expected:fail('Le thème a changé. Analysez de nouveau le ZIP.')
    root=path.parent
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if not path.exists() and sum(1 for _ in root.glob('*.zip'))>=MAX_THEMES:fail('Seize thèmes personnalisés au maximum.')
    with tempfile.NamedTemporaryFile(dir=root,suffix='.tmp',delete=False) as handle:
        stage=Path(handle.name)
        try:
            handle.write(payload);handle.flush();os.fsync(handle.fileno())
            handle.close()
            os.replace(stage,path)
        finally:
            stage.unlink(missing_ok=True)
    return path


def choice(theme,ambiance):
    return next((a for a in theme['ambiances'] if a['id']==ambiance),
        next(a for a in theme['ambiances'] if a['id']==theme['default']))


def has_motion(ambiance):
    return any('duration_ms' in item or 'tracks' in item for item in ambiance['decorations'])


def declarative(database,key):
    if key=='autumn':
        return official()[0]
    return installed(database,key) if key not in BUILTINS else None


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Vérifier un ZIP de thème sans installer ni activer.')
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    try:
        with args.archive.open('rb') as stream:info,_=validate(stream.read(MAX_FILE+1))
    except (OSError,ValueError) as error:parser.error(str(error))
    print(json.dumps({key:info[key] for key in ('id','version','default','min_app')},ensure_ascii=False))
