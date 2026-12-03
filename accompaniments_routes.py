"""Administrative views for accompaniments; no public asset or upload route."""
import csv
import hashlib
import io
import json
import re
from flask import Blueprint, Response, abort, flash, jsonify, redirect, render_template, request, url_for

import accompaniments as core
import accompaniments_reporting as reporting
from animation_program import csv_safe
from evolution_routes import require_csrf,require_team
from family_model import local_day,setting
from i18n import t
from outbound_actions import transaction

TITLE='Accompagnements'
BASE='/admin/activites/accompagnements'
FORM_FILTERS=('type','structure','category','channel','state','commune','territory')
DIFFUSION_METRICS=(('structures','Structures avec échange'),('businesses','Fiches de type entreprise'),
         ('solicited','Structures ayant sollicité'),('new','Premières sollicitations'),
         ('received','Sollicitations reçues'),('exchanges','Échanges enregistrés'),
         ('opened','Projets ouverts dans la période'),('helped','Projets avec échange'),
         ('done','Projets terminés dans la période'),('minutes','Minutes renseignées'),('located','Communes identifiées'))
METRICS=(('structures','Structures accompagnées'),('businesses','Dont entreprises'),
         ('received','Sollicitations reçues'),('helped','Projets accompagnés'))
DEFINITIONS={
    'structures':'Fiches distinctes ayant eu un échange sur la période, même sans projet.',
    'businesses':'Établissements accompagnés classés comme entreprises, pas sociétés mères.',
    'received':'Demandes reçues, sans compter les réponses et suivis.',
    'helped':'Projets associés à un échange sur la période, même s’ils ont commencé avant.',
}
SCOPES={'main':'Territoire principal','partner':'Territoires partenaires','other':'Autres territoires','unknown':'Commune non résolue'}


def register(application,a):
    bp=Blueprint('accompaniments',__name__)

    @bp.before_request
    def gate():
        require_team(admin=True)
        mods=a['load_modules'](a['get_database']())
        if not (mods['activities'] and mods['accompaniments']):abort(404)

    @bp.after_request
    def private(response):
        response.headers.update({'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow',
                                 'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})
        return response

    def page(view, **values):
        db=a['get_database']()
        return render_template('accompaniments.html',view=view,title=TITLE,taxonomy=core.taxonomy(db),
            project_states=core.PROJECT_STATES,directions=core.DIRECTIONS,scopes=SCOPES,metrics=METRICS,
            diffusion_metrics=DIFFUSION_METRICS,definitions=DEFINITIONS,
            show_duration=setting(db,'support_show_duration','0')=='1',
            aggregate_mcp=setting(db,'support_mcp_aggregate','0')=='1',
            precise=setting(db,'support_precise_locations','0')=='1',**values)

    def periods(db):
        today=local_day(db)
        params={key:request.args.get(key,'') for key in FORM_FILTERS}
        start=request.args.get('debut',today.replace(month=1,day=1).isoformat())
        end=request.args.get('fin',today.isoformat())
        return start,end,params

    def render_report(view):
        db=a['get_database']()
        start,end,params=periods(db)
        try:
            data=reporting.dashboard(db,start,end,params,with_map=view=='map',
                                     precise=setting(db,'support_precise_locations','0')=='1')
        except ValueError as exc:
            return page(view,error=str(exc),start=start,end=end,filter_values=params),400
        if view=='print':
            return page(view,diffusion=reporting.diffusion(data),breakdown=reporting.sharing_breakdown(data),
                        start=start,end=end,filter_values=params)
        descriptions=reporting.descriptive(data) if view in ('dashboard','internal') else []
        photos={}
        include_photos=view=='internal' and request.args.get('photos')=='1'
        if include_photos:
            accepted={r['project_id'] for r in descriptions if r['project_id']}
            for photo in db.execute('SELECT project_id,id FROM support_photos ORDER BY id'):
                if photo['project_id'] in accepted:photos.setdefault(photo['project_id'],[]).append(photo['id'])
        return page(view,data=data,start=start,end=end,filter_values=params,descriptions=descriptions,
            report_photos=photos,include_photos=include_photos,
            options=reporting.directory(db),mode=request.args.get('mode','commune'))

    @bp.get(BASE)
    def index():return render_report('dashboard')

    @bp.get(BASE+'/cartographie')
    def map_view():return render_report('map')

    @bp.get(BASE+'/synthese')
    def summary():return render_report('print')

    @bp.get(BASE+'/bilan')
    def internal():return render_report('internal')

    @bp.get(BASE+'/export/<kind>.csv')
    def export(kind):
        # Exports are intentionally explicit internal actions. Never export
        # private notes, contacts, addresses, identity of staff, or points.
        if kind not in ('structures','exchanges','projects','descriptive'):abort(404)
        db=a['get_database']()
        start,end,params=periods(db)
        try:data=reporting.dashboard(db,start,end,params)
        except ValueError as exc:abort(400,str(exc))
        headers,fields={
            'structures':(('Structure','Type','Commune','Code postal'),('name','type_name','city','postal')),
            'exchanges':(('Structure','Date','Mode d’échange','Sens','Objet','Aide apportée','Durée (min)','Résultat','Projet','Catégories'),
                         ('structure_name','exchanged_on','channel_name','direction','subject','answer','minutes','result','project_title','categories')),
            'projects':(('Structure','Projet','Début','Clôture','État','Besoin','Résultat','Catégories'),
                        ('structure_name','title','started_on','closed_on','state','need','result','categories')),
            'descriptive':(('Structure','Type','Commune','Besoin ou projet','Description','Aide apportée','Résultat ou suite','État','Échanges','Dernier échange'),
                           ('structure','type','city','title','need','answers','results','state','count','last')),
        }[kind]
        def display(key,value):
            if key=='direction':return t(core.DIRECTIONS[value])
            if key=='state':return t(core.PROJECT_STATES[value]) if value else ''
            if isinstance(value,list):return ' · '.join(value)
            if value and key in ('exchanged_on','started_on','closed_on','last'):
                return application.jinja_env.filters['date_fr'](value)
            return value
        buffer=io.StringIO(newline='')
        writer=csv.writer(buffer,delimiter=';')
        writer.writerow([t(label) for label in headers])
        for item in (reporting.descriptive(data) if kind=='descriptive' else data[kind]):
            writer.writerow([csv_safe(display(key,item.get(key))) for key in fields])
        return Response('\ufeff'+buffer.getvalue(),mimetype='text/csv',
            headers={'Content-Disposition':f'attachment; filename="accompagnements-{kind}.csv"'})

    @bp.get(BASE+'/structures')
    def directory():
        db=a['get_database']()
        query=request.args.get('q','')[:120];kind=request.args.get('type','')
        return page('directory',items=reporting.directory(db,query,kind),query=query,type_filter=kind)

    def get(db,table,key):
        try:return core.row(db,table,key)
        except LookupError:abort(404)

    def exchanges(db, field, key, no_project=False):
        return db.execute(f"""SELECT e.*,t.name AS channel_name,p.title AS project_title
            FROM support_exchanges e JOIN support_taxonomy t ON t.key=e.channel_key
            LEFT JOIN support_projects p ON p.id=e.project_id WHERE e.{field}=?
            AND (?=0 OR e.project_id IS NULL) ORDER BY e.exchanged_on DESC,e.id DESC""",(key,int(no_project))).fetchall()

    @bp.get(BASE+'/structure/<int:key>')
    def structure(key):
        db=a['get_database']();item=dict(get(db,'structures',key))
        reporting.geographies(db,[item])
        without=request.args.get('sans_projet')=='1'
        history=exchanges(db,'structure_id',key,without)
        related=db.execute('''SELECT p.*,(SELECT COUNT(*) FROM support_exchanges e WHERE e.project_id=p.id) AS exchanges
            FROM support_projects p WHERE structure_id=? ORDER BY started_on DESC,id DESC''',(key,)).fetchall()
        return page('structure',item=item,history=history,projects=related,without=without)

    @bp.route(BASE+'/structure/nouvelle',methods=['GET','POST'])
    @bp.route(BASE+'/structure/<int:key>/modifier',methods=['GET','POST'])
    def edit_structure(key=None):
        db=a['get_database']()
        current=dict(get(db,'structures',key)) if key is not None else {}
        clients=[]
        if a['load_modules'](db)['billing']:
            clients=db.execute("""SELECT id,structure_name,city,postal_code FROM billing_clients
                WHERE structure_name<>'' ORDER BY structure_name COLLATE NOCASE,id""").fetchall()
        if request.method=='POST':
            require_csrf()
            values=request.form.to_dict()
            if not clients:
                # Preserve a link even when billing is disabled.
                values['billing_client_id']=current.get('billing_client_id')
            try:
                with transaction(db):saved=core.save_structure(db,values,key)
            except ValueError as exc:
                return page('edit_structure',key=key,values=values,clients=clients,error=str(exc)),400
            if request.form.get('then')=='exchange':
                return redirect(url_for('accompaniments.exchange',structure_id=saved))
            return redirect(url_for('accompaniments.structure',key=saved))
        return page('edit_structure',key=key,values=current,clients=clients)

    @bp.get(BASE+'/communes')
    def communes():
        from participant_search import normalized
        from territory_statistics import catalogue
        query=normalized(request.args.get('q','')[:80]);postal=request.args.get('postal','')[:5]
        if len(query)<2:return jsonify(items=[])
        matches=[]
        for code,name,postals,_ in catalogue(a['get_database']()):
            label=normalized(name)
            if all(word in label for word in query.split()) and (not postal or postal in postals):
                matches.append((0 if label==query else 1 if label.startswith(query) else 2,label,code,name,postals))
        return jsonify(items=[{'code':code,'name':name,'postals':postals} for _,_,code,name,postals in sorted(matches)[:12]])

    @bp.post(BASE+'/structures/saisie-rapide')
    def quick_structure():
        require_csrf();db=a['get_database']()
        values={k:request.form.get(k,'') for k in ('name','type_key','city','postal')}
        request_key=request.form.get('request_key','')
        if not re.fullmatch('[a-f0-9]{32}',request_key):abort(400)
        content=hashlib.sha256(json.dumps(values,sort_keys=True).encode()).hexdigest()
        try:
            with transaction(db):
                previous=db.execute('SELECT content_hash,structure_id FROM support_structure_requests WHERE request_key=?',(request_key,)).fetchone()
                if previous and previous['content_hash']!=content:raise ValueError('Cette demande a déjà été utilisée.')
                saved=previous['structure_id'] if previous else core.save_structure(db,values)
                if not previous:db.execute('INSERT INTO support_structure_requests VALUES(?,?,?)',(request_key,content,saved))
            item=get(db,'structures',saved)
            return jsonify(id=saved,name=item['name'],city=item['city'])
        except ValueError as exc:return jsonify(error=t(str(exc))),400

    @bp.route(BASE+'/echange/nouveau',methods=['GET','POST'])
    @bp.route(BASE+'/echange/<int:key>/modifier',methods=['GET','POST'])
    def exchange(key=None):
        db=a['get_database']()
        values=dict(get(db,'exchanges',key)) if key is not None else dict(
            structure_id=request.args.get('structure_id',type=int),exchanged_on=local_day(db).isoformat(),
            channel_key='',direction='received')
        if not key and request.args.get('projet')=='1':values['project_open']=True
        options=reporting.directory(db)
        projects=db.execute('SELECT id,structure_id,title FROM support_projects ORDER BY title COLLATE NOCASE').fetchall()
        staff=db.execute("""SELECT id,first_name,last_name FROM users WHERE
            (active=1 AND category IN ('volunteer','voluntary','fabmanager','staff','intern')) OR id=?
            ORDER BY last_name COLLATE NOCASE,first_name COLLATE NOCASE""",(values.get('staff_id'),)).fetchall()
        categories=core.assigned(db,'exchange',key) if key else []
        if request.method=='POST':
            require_csrf()
            values=values|request.form.to_dict()
            for name in ('structure_id','project_id','staff_id'):
                raw=values.get(name)
                values[name]=int(raw) if raw and str(raw).isdecimal() and len(str(raw))<11 else None
            categories=request.form.getlist('categories')
            try:
                with transaction(db):
                    if setting(db,'support_show_duration','0')!='1':
                        values['minutes']=get(db,'exchanges',key)['minutes'] if key else None
                    saved=core.save_exchange(db,values,key,categories)
                    sid=get(db,'exchanges',saved)['structure_id']
                return redirect(url_for('accompaniments.structure',key=sid,_anchor=f'echange-{saved}'))
            except (ValueError,LookupError) as exc:
                return page('exchange',values=values,options=options,key=key,projects=projects,
                            staff=staff,categories=categories,error=str(exc)),400
        return page('exchange',values=values,options=options,key=key,projects=projects,staff=staff,categories=categories)

    @bp.route(BASE+'/structure/<int:structure_id>/projet/nouveau',methods=['GET','POST'])
    @bp.route(BASE+'/structure/<int:structure_id>/projet/<int:key>',methods=['GET','POST'])
    def project_view(structure_id,key=None):
        db=a['get_database']();parent=get(db,'structures',structure_id)
        values=dict(get(db,'projects',key)) if key else dict(started_on=local_day(db).isoformat(),state='ongoing')
        if key and values['structure_id']!=structure_id:abort(404)
        attach=request.args.get('echange',type=int) if not key else None
        link=get(db,'exchanges',attach) if attach else None
        if link and (link['structure_id']!=structure_id or link['project_id'] is not None):abort(404)
        categories=core.assigned(db,'project',key) if key else []
        history=exchanges(db,'project_id',key) if key else ()
        photos=db.execute('SELECT id FROM support_photos WHERE project_id=? ORDER BY id',(key,)).fetchall() if key else ()
        if request.method=='POST':
            require_csrf();values.update(request.form.to_dict())
            categories=request.form.getlist('categories')
            try:
                with transaction(db):
                    saved=core.save_project(db,values,structure_id,key,categories)
                    if attach:core.attach(db,attach,saved,core.number(request.form.get('exchange_revision')))
                return redirect(url_for('accompaniments.project_view',structure_id=structure_id,key=saved))
            except (LookupError,ValueError) as exc:
                return page('project',parent=parent,key=key,values=values,categories=categories,
                            history=history,photos=photos,link=link,error=str(exc)),400
        return page('project',parent=parent,key=key,values=values,categories=categories,history=history,photos=photos,link=link)

    @bp.post(BASE+'/projet/<int:key>/photo')
    def add_photo(key):
        require_csrf()
        db=a['get_database']();parent=get(db,'projects',key)
        try:
            with transaction(db):core.add_photo(db,key,request.files.get('photo'))
        except ValueError as exc:
            flash(str(exc),'error')
        return redirect(url_for('accompaniments.project_view',structure_id=parent['structure_id'],key=key,_anchor='support-photos'))

    @bp.get(BASE+'/projet/<int:key>/photo/<int:photo>')
    def photo(key,photo):
        db=a['get_database']()
        item=db.execute('SELECT photo FROM support_photos WHERE project_id=? AND id=?',(key,photo)).fetchone()
        if not item:abort(404)
        return Response(item[0],mimetype='image/webp')

    @bp.post(BASE+'/projet/<int:key>/photo/<int:photo>/retirer')
    def remove_photo(key,photo):
        require_csrf()
        db=a['get_database']();parent=get(db,'projects',key)
        if request.form.get('confirmed')!='1':abort(400)
        with transaction(db):
            db.execute('DELETE FROM support_photos WHERE project_id=? AND id=?',(key,photo))
        return redirect(url_for('accompaniments.project_view',structure_id=parent['structure_id'],key=key,_anchor='support-photos'))

    @bp.route(BASE+'/categories',methods=['GET','POST'])
    def settings():
        db=a['get_database']()
        kind=request.values.get('kind','category')
        if kind not in core.TAXONOMIES:kind='category'
        archived=request.values.get('archived')=='1'
        def editor(error=None):
            options=core.taxonomy(db)[kind]
            counts={o['key']:core.taxonomy_uses(db,o['key'],kind) for o in options}
            publication=db.execute('SELECT through FROM support_mcp_releases WHERE year=?',(local_day(db).year,)).fetchone()
            return page('settings',kind=kind,archived=archived,options=options,counts=counts,error=error,
                        current_release=publication[0] if publication else None)
        if request.method=='POST':
            require_csrf()
            try:
                with transaction(db):
                    if request.form.get('release')=='1':
                        if setting(db,'support_mcp_aggregate','0')!='1' or request.form.get('confirmed')!='1':
                            raise ValueError('Autorisez et confirmez la diffusion via MCP.')
                        reporting.release_current_year(db)
                    elif request.form.get('privacy')=='1':
                        a['write_setting'](db,'support_precise_locations','1' if request.form.get('precise')=='1' else '0')
                        a['write_setting'](db,'support_mcp_aggregate','1' if request.form.get('mcp')=='1' else '0')
                    elif request.form.get('duration')=='1':
                        a['write_setting'](db,'support_show_duration','1' if request.form.get('show_duration')=='1' else '0')
                    elif request.form.get('manage'):
                        core.manage_taxonomy(db,request.form)
                    else:
                        core.save_taxonomy(db,request.form)
            except (LookupError,ValueError) as exc:
                return editor(str(exc)),400
            return redirect(url_for('accompaniments.settings',kind=kind,archived='1' if archived else None))
        return editor()

    application.register_blueprint(bp)
