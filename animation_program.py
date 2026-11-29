"""Edition, read-only preview and participant-free programme exports."""
import json
import re
from datetime import date, datetime
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from animation_information import optional_url
from evolution_routes import csrf_token, require_csrf, require_team
from family_model import local_day, setting
from localized_formats import day, decimal
from openfablab_mcp import form_from_state, snapshot, service_row, Refused
from outbound_actions import transaction

FIELDS = {
    'title':'Titre','service_date':'Date','start_time':'Début','end_time':'Fin','description':'Description',
    'amount_cents':'Tarif','expected_participants':'Capacité','minimum_age':'Âge minimum',
    'registration':'Inscriptions','booking_url':'Lien de réservation','information_url':'Lien d’information',
}


def program_date(raw):
    if not raw or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',raw):
        raise ValueError('Indiquez une date valide.')
    return date.fromisoformat(raw)


def duplicate_form(db, source_id, fields):
    state=snapshot(db,source_id)
    source_date=program_date(state['animation']['service_date'])
    new_date=program_date(fields['service_date'])
    if source_date==new_date:
        raise ValueError('Choisissez une date différente de l’animation d’origine.')
    form=form_from_state(state)
    form.update(service_date=new_date.isoformat(),
                start_time=fields.get('start_time',form['start_time']),
                end_time=fields.get('end_time',form['end_time']),online_enabled='0')
    if form.get('signup_open_at'):
        from animation_publication import opening_value
        zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
        opened=datetime.fromisoformat(form['signup_open_at'])
        opened=(opened.astimezone(zone) if opened.tzinfo else opened).replace(tzinfo=None)
        try:
            adjusted=opened+(new_date-source_date)
            form['signup_open_at']=opening_value(adjusted.isoformat(timespec='minutes'),str(zone))
        except (OverflowError,ValueError) as error:
            raise ValueError('La nouvelle heure d’ouverture doit être choisie manuellement : elle est invalide.') from error
    return state,form


def duplicate(db, source_id, fields, save):
    state,form=duplicate_form(db,source_id,fields)
    result=save(db,form)
    if state['animation']['amount_cents'] is not None:
        db.execute('UPDATE fablab_services SET amount_cents=? WHERE id=?',(state['animation']['amount_cents'],result))
    return result


def projection(db, row):
    """Shared public payload/clock, without modifying publication or emitting events."""
    from animation_publication import clock
    from reservations_sync import animation_payload
    item = {key:row[key] for key in FIELDS if key not in ('registration','booking_url')}
    item['information_url']=optional_url(item['information_url'])
    relayed=(animation_payload(db,row['id']) or {}).get('animation')
    enabled=bool(relayed and relayed['published'])
    item['registration']=('Réservation en ligne' if enabled else 'Se renseigner auprès du FabLab')
    item['booking_url']=''
    if enabled and relayed['environment']=='production':
        page=optional_url(setting(db,'online_account_url',''))
        if page and setting(db,'online_accounts_enabled','0')=='1' and not urlsplit(page).query and not urlsplit(page).fragment:
            item['booking_url']=page+'?'+urlencode({'ofl_animation':row['id']})
    item['online']=relayed
    try:
        item['publication']=clock(db,{**dict(row),'service_id':row['id'],
                                      'enabled':enabled,**(relayed or {})})
    except (TypeError,ValueError):
        # Historical records may have been created before times were required.
        item['publication']={}
    return item


def csv_safe(value):
    value='' if value is None else str(value)
    probe=value.lstrip(' \t\r\n\ufeff\u200b\u00a0')
    if value and (value[0] in '\t\r\n' or probe[:1] in ('=','+','-','@','＝','＋','－','＠')):
        return "'"+value
    return value


def formatted(key,value):
    if value is None:return ''
    if key=='amount_cents':return decimal(value/100,2)+' €'
    if key=='service_date':return day(value)
    return str(value)


def rows_for(db, start, end):
    first,last=program_date(start),program_date(end)
    if not 0<=(last-first).days<=366:raise ValueError('Choisissez une période de 366 jours maximum.')
    rows=db.execute("""SELECT * FROM fablab_services WHERE service_type='animation' AND service_date BETWEEN ? AND ?
                    ORDER BY service_date,start_time,id LIMIT 501""",(start,end)).fetchall()
    if len(rows)>500:raise ValueError('Réduisez la période à 500 animations maximum.')
    return rows


def register(app, core):
    bp=Blueprint('animation_program',__name__)
    get_db=core['get_database']
    save=core['save_animation_form']

    @bp.before_request
    def guard():
        require_team(True)
        if not core['load_modules'](get_db())['activities']:abort(404)
        if request.method=='POST':require_csrf()

    @bp.after_request
    def private(response):
        response.headers['Cache-Control']='private, no-store'
        response.headers['X-Robots-Tag']='noindex, nofollow'
        return response

    @bp.route('/admin/animations/<int:key>/dupliquer',methods=['GET','POST'])
    def clone(key):
        db=get_db()
        try:original=service_row(db,key)
        except Refused:abort(404)
        values={k:request.form.get(k,original[k] if k!='service_date' else '') for k in ('service_date','start_time','end_time')}
        if request.method=='POST':
            try:
                with transaction(db):new=duplicate(db,key,values,save)
            except ValueError as error:flash(str(error),'error')
            else:
                flash('Animation dupliquée sans publication ni inscription.','success')
                return redirect(url_for('admin_service_form',service_id=new))
        return render_template('animation_duplicate.html',original=original,values=values,evolution_csrf=csrf_token())

    @bp.get('/admin/animations/<int:key>/apercu')
    def preview(key):
        db=get_db()
        try:row=service_row(db,key)
        except Refused:abort(404)
        item=projection(db,row)
        display={k:formatted(k,v) for k,v in item.items() if k in FIELDS}
        return render_template('animation_preview.html',item=item,display=display,row=row)

    @bp.route('/admin/animations/programme',methods=['GET','POST'])
    def export():
        db=get_db()
        values=request.values
        today=local_day(db)
        start=values.get('from_date',today.replace(day=1).isoformat())
        end=values.get('to_date',today.isoformat())
        rows=[]
        try:
            rows=rows_for(db,start,end)
            if request.method=='POST':
                fields=[k for k in FIELDS if k in request.form.getlist('fields')]
                chosen=set(request.form.getlist('animations'))
                if not fields or not chosen:raise ValueError('Sélectionnez les animations et les informations à inclure.')
                selected=[row for row in rows if str(row['id']) in chosen]
                if len(selected)!=len(chosen):raise ValueError('Certaines animations ne figurent plus dans cette période.')
                items=[projection(db,row) for row in selected]
                fmt=request.form.get('format')
                filename='programme-openfablab'
                if fmt=='csv':
                    values=[tuple(csv_safe(formatted(k,item[k])) for k in fields) for item in items]
                    return core['csv_download'](filename+'.csv',[FIELDS[k] for k in fields],values)
                if fmt=='json':
                    body=json.dumps([{k:item[k] for k in fields} for item in items],ensure_ascii=False,indent=2)+'\n'
                    content_type='application/json'
                elif fmt=='txt':
                    body='\n\n'.join('\n'.join(FIELDS[k]+' : '+formatted(k,item[k])
                                                for k in fields if item[k] not in (None,'')) for item in items)+'\n'
                    content_type='text/plain; charset=utf-8'
                else:raise ValueError('Choisissez CSV, Texte ou JSON.')
                return Response(body,content_type=content_type,headers={'Content-Disposition':f'attachment; filename="{filename}.{fmt}"'})
        except ValueError as error:flash(str(error),'error')
        return render_template('animation_program.html',rows=rows,fields=FIELDS,from_date=start,to_date=end,evolution_csrf=csrf_token())

    app.register_blueprint(bp)
