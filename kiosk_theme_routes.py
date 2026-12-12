"""Theme management uses the existing team, CSRF and persistent storage gates."""
import hashlib
import io
from zipfile import BadZipFile, ZipFile

from flask import abort,current_app,flash,redirect,render_template,request,send_file,session,url_for
from itsdangerous import BadData, URLSafeTimedSerializer

import kiosk_themes as themes
from evolution_routes import require_csrf,require_team
from family_model import setting
from i18n import t


def picker_options(db,builtins,active,custom):
    """Same control model for the administrator and moderator."""
    autumn=themes.official()[0]
    winter=setting(db,'winter_intensity','full')
    if winter not in ('light','full'):winter='full'
    movement=setting(db,'kiosk_theme_motion','1')=='1'
    ambiance=setting(db,'kiosk_theme_ambiance','')
    result=[]

    def native_preview(key):
        return url_for('static',filename=f'themes/previews/{key}.webp')

    def kit(item,name,official=False):
        def href(asset):return url_for('kiosk_theme_asset',theme=item['id'],asset=asset)
        choices=[]
        for variant in item['ambiances']:
            label=variant['name']
            description=variant.get('description','')
            choices.append(dict(id=variant['id'],name=t(label) if official else label,
                description=t(description) if official and description else description,
                preview=href(variant.get('preview',item['preview'])),motion=themes.has_motion(variant)))
        selected=themes.choice(item,ambiance)['id']
        credit=t('Illustrations : {0}',item['author'])
        if item.get('sound_credit'):credit+=' · '+t('Sons : {0}',item['sound_credit'])
        return dict(id=item['id'],name=name,variants=choices,variant=selected,animate=movement,
                    motion_name='theme_motion_'+item['id'],variant_name='theme_ambiance_'+item['id'],
                    preview=next(v['preview'] for v in choices if v['id']==selected),credit=credit)

    for key,entry in builtins.items():
        name=t(entry['label'])
        if key=='autumn':
            result.append(kit(autumn,name,True))
        elif key=='christmas':
            choices=[dict(id=k,name=t(label),description=t(description),preview=native_preview(key+'-'+k),motion=True)
                     for k,label,description in (
                         ('light','Léger','Décoration de Noël discrète.'),
                         ('full','Complet','Paysage hivernal immersif et animations.'))]
            result.append(dict(id=key,name=name,variants=choices,variant=winter,
                animate=setting(db,'winter_motion','1')=='1',motion_name='winter_motion',
                variant_name='winter_intensity',preview=native_preview(key+'-'+winter),credit=''))
        else:
            result.append(dict(id=key,name=name,variants=[dict(id='default',name='',description='',
                preview=native_preview(key),motion=key not in ('classic','dark'))],variant='default',
                animate=movement,motion_name='theme_motion_'+key,variant_name='',preview=native_preview(key),credit=''))
    extras=[kit(item,item['name']) for item in custom]
    selected=next((theme for theme in result+extras if theme['id']==active),result[0])
    variant=next(v for v in selected['variants'] if v['id']==selected['variant'])
    return dict(official=result,custom=extras,active=selected,variant=variant)


def register(app, get_db, write_setting):
    def database():return current_app.config['DATABASE']
    def away():return redirect(url_for('admin_settings_display',_anchor='custom-themes'))
    def signed():return URLSafeTimedSerializer(current_app.secret_key,salt='ofl-theme-import-1')

    @app.get('/habillage/ressource/<theme>/<path:asset>')
    def kiosk_theme_asset(theme,asset):
        if theme!='autumn' and session.get('access_role') not in ('admin','moderator') and setting(get_db(),'home_theme')!=theme:
            abort(404)
        if not themes.MEDIA.fullmatch(asset):
            abort(404)
        try:
            if theme=='autumn':
                if asset not in themes.official()[1]:abort(404)
                body=(themes.OFFICIAL_PATH/asset).read_bytes()
            else:
                if not themes.installed(database(),theme):abort(404)
                with ZipFile(themes.location(database(),theme)) as archive:
                    body=archive.read(asset)
        except (BadZipFile,KeyError,OSError,ValueError):
            abort(404)
        suffix=asset.rsplit('.',1)[1]
        mime={'png':'image/png','jpg':'image/jpeg','jpeg':'image/jpeg','webp':'image/webp','wav':'audio/wav'}[suffix]
        response=send_file(io.BytesIO(body),mimetype=mime,max_age=0)
        response.headers['Cache-Control']='private, no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        return response

    @app.post('/admin/reglages/affichage/themes/importer')
    def kiosk_theme_import():
        require_team(admin=True)
        request.max_content_length=themes.MAX_FILE+128*1024
        require_csrf()
        file=request.files.get('theme_file')
        try:
            if not file:raise ValueError('Sélectionnez une archive de thème.')
            raw=file.stream.read(themes.MAX_FILE+1)
            info,payload=themes.validate(raw)
            path=themes.location(database(),info['id'])
            previous=themes.installed(database(),info['id'])
            observed=themes.fingerprint(path)
            if path.exists() and not previous:raise ValueError('Le thème en place est illisible. Importation refusée.')
            if previous and themes.version_key(info['version'])<=themes.version_key(previous['version']):
                raise ValueError('Choisissez une version de thème supérieure à la version installée.')
            proof=[info['id'],hashlib.sha256(raw).hexdigest(),observed,session.get('evolution_csrf')]
            if request.form.get('step')!='apply':
                return render_template('kiosk_theme_import.html',proposition=info,previous=previous,proof=signed().dumps(proof))
            if signed().loads(request.form.get('proof',''),max_age=600)!=proof:
                raise ValueError('Cette archive ou le thème en place a changé. Vérifiez le ZIP à nouveau.')
            themes.install(database(),info['id'],payload,observed)
            db=get_db()
            if setting(db,'home_theme')==info['id']:
                active=setting(db,'kiosk_theme_ambiance','')
                if themes.choice(info,active)['id']!=active:
                    write_setting(db,'kiosk_theme_ambiance',info['default'])
                    db.commit()
            flash('Thème installé. Les préférences de la borne sont préservées.','success')
        except (ValueError,OSError,BadData) as error:
            flash(str(error) if isinstance(error,ValueError) else 'Importation refusée. Vérifiez le ZIP à nouveau.','error')
        return away()

    @app.get('/admin/reglages/affichage/themes/<theme>/exporter')
    def kiosk_theme_export(theme):
        require_team(admin=True)
        item=themes.installed(database(),theme)
        if not item:abort(404)
        response=send_file(themes.location(database(),theme),mimetype='application/zip',
                           as_attachment=True,download_name=f"{theme}-{item['version']}.zip")
        response.headers['Cache-Control']='private, no-store'
        return response

    @app.post('/admin/reglages/affichage/themes/<theme>/supprimer')
    def kiosk_theme_delete(theme):
        require_team(admin=True);require_csrf()
        item=themes.installed(database(),theme)
        if not item:abort(404)
        if request.form.get('confirm_version')!=item['version']:abort(409)
        try:
            db=get_db()
            if setting(db,'home_theme')==theme:write_setting(db,'home_theme','classic')
            themes.location(database(),theme).unlink()
            db.commit()
        except OSError:
            get_db().rollback()
            flash('Le thème n’a pas pu être supprimé.','error')
        else:
            flash('Thème personnalisé supprimé.','success')
        return away()

    def presentation(theme,ambience):
        config=dict(ambience)
        def href(name):return url_for('kiosk_theme_asset',theme=theme['id'],asset=name)
        for key in ('background','foreground','panel_texture','gauge_tip','countdown_fill','countdown_sound'):
            if key in config:config[key]=href(config[key])
        if 'countdown_steps' in config:config['countdown_steps']=[href(step) for step in config['countdown_steps']]
        config['decorations']=[item|{'image':href(item['image']),
            'frames':[href(frame) for frame in item.get('frames',[])]} for item in ambience['decorations']]
        return config

    @app.context_processor
    def kiosk_theme_context():
        if request.endpoint not in ('index','identification'):return {}
        db=get_db()
        key=setting(db,'home_theme','classic')
        theme=themes.declarative(database(),key)
        if not theme:return {}
        ambiance=themes.choice(theme,setting(db,'kiosk_theme_ambiance',''))
        return dict(imported_kiosk_theme=presentation(theme,ambiance),
                    imported_kiosk_motion=themes.has_motion(ambiance) and setting(db,'kiosk_theme_motion','1')=='1')
