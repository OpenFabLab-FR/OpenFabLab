"""Progressive, non-JavaScript kiosk flow and signed optional WordPress gateway."""
import hashlib
import hmac
import json
import re
import secrets
import time
from flask import Blueprint, abort, g, jsonify, redirect, render_template, request, session, url_for
from evolution_routes import require_csrf
import family_reservations as engine
import family_model as family
import family_waitlist as waiting


def identity(db, token, owner, environment='production'):
    """Returned only after verification; no contacts or identifiers in choices."""
    import booking_quota
    people=engine.choices(db,owner)
    quota=booking_quota.overview(db,people,environment)
    by_person={row['person']:{'active':row['active'],'remaining':row['remaining']}
               for row in quota['participants']} if quota else {}
    return {'token':token, 'contact_required':waiting.contact(db,owner) is None,'guardian_waitlist':True,
            'phone_required':family.setting(db,'reservation_phone_required','0')=='1',
            **({'booking_quota':{'maximum':quota['maximum'],'includes_waitlist':quota['includes_waitlist']}} if quota else {}),
            'participants':[{'key':hmac.new(token.encode(),str(u['id']).encode(),hashlib.sha256).hexdigest(),
                'name':u['first_name']+' '+u['last_name'],'label':u['label'],
                **({'quota':by_person[u['id']]} if u['id'] in by_person else {})} for u in people]}


def kiosk(application,a,service_id):
    from tablet_reservations import local_catalogue
    db=a.get_database()
    if a.read_setting(db,'tablet_reservations_enabled','0')!='1' or not a.load_modules(db)['public_reservations']:
        abort(404)
    for key in ('access_role','admin_authenticated','pin_csrf_token'):
        session.pop(key,None)
    item=next((i for i in local_catalogue(db,a.read_setting) if i['service_id']==service_id),None)
    if not item:
        abort(404)
    errors=[];stage='identify';people=[];selected=[]
    grant=session.get('family_booking',{})
    if request.method=='GET':
        grant={};session.pop('family_booking',None)
    else:
        require_csrf()
        try:
            action=request.form.get('step')
            if action=='identify':
                token,owner=engine.identify(db,service_id,request.form.get('public_id'),request.form.get('contact',''),
                    hmac.new(str(application.secret_key).encode(),(request.remote_addr or '').encode(),hashlib.sha256).hexdigest())
                grant={'token':token,'id':owner,'service_id':service_id,'until':time.time()+900,'nonce':secrets.token_urlsafe(32)}
                session['family_booking']=grant
                stage='contact' if waiting.contact(db,owner) is None else 'select'
            else:
                owner=engine.grant(db,grant.get('token',''),service_id,'production')
                stage='select'
                if action=='contact':
                    stage='contact'
                    waiting.complete_contact(db,owner,request.form.get('email','').strip(),request.form.get('phone'))
                    stage='select'
                elif waiting.contact(db,owner) is None:
                    stage='contact'
                    raise ValueError('Complétez les coordonnées nécessaires avant de choisir les participants.')
                if action=='contact':
                    action='contact_completed'
                slot=request.form.get('slot_uuid') if action=='select' else grant.get('slot_uuid')
                selected=request.form.getlist('person_ids') if action=='select' else grant.get('person_ids',[])
                separate=request.form.get('guardian_waitlist')=='1' if action=='select' else grant.get('guardian_waitlist',False)
                if action!='contact_completed':
                    effective=engine.effective_service(db,service_id,slot)
                    tutor=None
                    if separate:
                        if len(selected)!=1:raise ValueError('Sélectionnez uniquement l’enfant à inscrire en attente.')
                        if int(selected[0]) not in {u['id'] for u in engine.choices(db,owner)}:raise ValueError('Participant non autorisé.')
                        tutor=engine._confirmed_guardian(db,int(selected[0]),effective,slot,'production')['user_id']
                    people=engine.participants(db,owner,selected,effective,guardian=tutor)
                if action=='select':
                    grant.update(person_ids=[u['id'] for u in people],slot_uuid=slot,guardian_waitlist=separate)
                    session['family_booking']=grant;stage='confirm'
                elif action=='confirm':
                    if not hmac.compare_digest(request.form.get('nonce',''),grant['nonce']) or request.form.get('consent')!='1':
                        raise ValueError('Confirmez le récapitulatif et le consentement.')
                    receipt=engine.reserve(db,owner,selected,service_id,slot,grant['nonce'],guardian_waitlist=separate)
                    session['family_receipt']=dict(receipt,until=time.time()+900,title=item['title'])
                    session.pop('family_booking',None)
                    return redirect(url_for('family_gateway.receipt'))
                elif action!='contact_completed':
                    raise ValueError('Étape inconnue.')
        except ValueError as error:
            db.rollback();errors.append(str(error))
    choices=engine.choices(db,grant['id']) if grant.get('until',0)>time.time() else []
    response=application.make_response(render_template('family_booking.html',animation=item,stage=stage,errors=errors,
        choices=choices,people=people,selected=selected,grant=grant,
        phone_required=family.setting(db,'reservation_phone_required','0')=='1'))
    response.headers['Cache-Control']='private, no-store';response.headers['Referrer-Policy']='no-referrer'
    return response


def register(application,a):
    bp=Blueprint('family_gateway',__name__)

    @application.after_request
    def refresh_waitlist_after_team_change(response):
        # Service edits, capacity increases and historical cancellations also
        # release places. Never send network mail inside the HTTP request.
        if (request.method=='POST' and response.status_code<400 and
                request.path.startswith('/admin/') and session.get('access_role') in ('admin','moderator')
                and request.blueprint!='accompaniments'
                and not getattr(g,'mcp_no_seats_released',False)
                and request.endpoint not in ('admin_animation_preparation','animation_program.cancel_occurrence')
                and not (request.endpoint or '').startswith('v211.')
                and not (request.endpoint=='admin_animation_booking_action' and request.form.get('action') in ('present','absent','unknown'))):
            db=a.get_database()
            if not db.in_transaction:
                try:
                    waiting.process_due(db)
                except Exception as error:
                    # The business change is already committed. A later native
                    # cycle retries maintenance; never report a false rollback.
                    application.logger.warning('Reservation maintenance: %s',type(error).__name__)
        return response

    @bp.route('/animations/demande/<token>',methods=['GET','POST'])
    def response_link(token):
        db=a.get_database()
        waiting.process_due(db)
        errors=[];stage='details'
        try:
            group=waiting.lookup(db,token)
        except ValueError:
            abort(404)
        if request.method=='POST':
            require_csrf()
            try:
                action=request.form.get('action')
                if action=='prepare_cancel' and group['status'] in ('confirmed','waitlisted','offer_pending'):
                    stage='cancel'
                elif action=='back':
                    stage='details'
                else:
                    if request.form.get('consent')!='1':
                        raise ValueError('Confirmez explicitement votre choix.')
                    waiting.respond(db,token,action)
                    return redirect(url_for('family_gateway.response_link',token=token))
            except ValueError as error:
                errors.append(str(error));group=waiting.lookup(db,token)
        group['label']=waiting.LABELS.get(group['status'],'Indisponible')
        service=dict(db.execute('SELECT title,service_date,start_time,end_time FROM fablab_services WHERE id=?',(group['service_id'],)).fetchone())
        if group['slot_uuid']:
            from datetime import datetime
            from zoneinfo import ZoneInfo
            slot=db.execute('SELECT starts_at,ends_at FROM animation_slots WHERE slot_uuid=?',(group['slot_uuid'],)).fetchone()
            if slot:
                zone=ZoneInfo(family.setting(db,'structure_timezone','Europe/Paris'))
                start=datetime.fromisoformat(slot['starts_at']).astimezone(zone)
                end=datetime.fromisoformat(slot['ends_at']).astimezone(zone)
                service.update(service_date=start.date().isoformat(),start_time=start.strftime('%H:%M'),end_time=end.strftime('%H:%M'))
        people=db.execute("SELECT first_name,last_name FROM animation_bookings WHERE group_uuid=? AND (status NOT IN('cancelled','expired','declined') OR status=?) ORDER BY rowid",(group['group_uuid'],group['status'])).fetchall()
        response=application.make_response(render_template('family_response.html',group=group,service=service,
            calendar_google=(__import__('reservation_calendar').google(__import__('reservation_calendar').event(db,group)) if group['status']=='confirmed' and family.setting(db,'reservation_calendar_enabled','1')=='1' else None),
            calendar_token=token,
            people=people,errors=errors,stage=stage,can_answer=group['status']=='offer_pending' and group['offer_token_hash']==waiting.digest(token)))
        response.headers['Cache-Control']='private, no-store'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Robots-Tag']='noindex, nofollow, noarchive'
        return response

    @bp.get('/animations/confirmation')
    def receipt():
        value=session.get('family_receipt',{})
        if value.get('until',0)<time.time():
            abort(404)
        db=a.get_database();group=db.execute('SELECT * FROM family_booking_groups WHERE group_uuid=?',(value.get('group_uuid'),)).fetchone()
        calendar_google=calendar_token=None
        if group and group['status']=='confirmed' and family.setting(db,'reservation_calendar_enabled','1')=='1':
            from reservation_calendar import event,google
            calendar_google=google(event(db,group));calendar_token=group['manage_token']
        response=application.make_response(render_template('family_receipt.html',receipt=value,calendar_google=calendar_google,calendar_token=calendar_token))
        response.headers['Cache-Control']='private, no-store'
        response.headers['Referrer-Policy']='no-referrer'
        return response

    @bp.post('/api/reservations/familles/<action>')
    def gateway(action):
        from reservations_sync import load_sync_secret
        db=a.get_database()
        if not a.load_modules(db)['public_reservations']:
            abort(404)
        secret=load_sync_secret(application.config['DATABASE'])
        stamp=request.headers.get('X-OpenFabLab-Timestamp','')
        nonce=request.headers.get('X-OpenFabLab-Nonce','')
        signature=request.headers.get('X-OpenFabLab-Signature','')
        raw=request.get_data(cache=True)
        if not request.is_secure or not secret or not stamp.isdigit() or abs(time.time()-int(stamp))>300 or not re.fullmatch(r'[A-Za-z0-9_-]{20,80}',nonce) or len(raw)>16384:
            abort(403)
        canonical='\n'.join((stamp,nonce,'POST','/api/reservations/familles/'+action,hashlib.sha256(raw).hexdigest()))
        expected=hmac.new(secret,canonical.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected,signature):
            abort(403)
        with db:
            db.execute('DELETE FROM family_api_nonces WHERE expires_at<?',(int(time.time()),))
            claimed=db.execute('INSERT OR IGNORE INTO family_api_nonces VALUES(?,?)',(hashlib.sha256(nonce.encode()).hexdigest(),int(time.time())+600))
        if claimed.rowcount!=1:
            abort(409)
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or data.get('environment') not in ('production','test'):
            abort(400)
        environment=data['environment']
        try:
            if action=='catalogue':
                from tablet_reservations import local_catalogue
                items=local_catalogue(db,a.read_setting,environment=environment)
                value={'animations':[{k:i[k] for k in ('service_id','title','description','date','hours','minimum_age','booking_mode','slots','available','waitlist_enabled')} for i in items]}
            elif action in ('identify','contact','reserve'):
                service_id=int(data.get('service_id',0))
                if action=='identify':
                    token,owner=engine.identify(db,service_id,data.get('public_id'),data.get('contact',''),data.get('client_bucket','wordpress'),environment)
                    value=identity(db,token,owner,environment)
                else:
                    token=data.get('token','')
                    owner=engine.grant(db,token,service_id,environment)
                    if action=='contact':
                        waiting.complete_contact(db,owner,str(data.get('email','')).strip(),data.get('phone'))
                        value=identity(db,token,owner,environment)
                        response=jsonify(value)
                        response.headers['Cache-Control']='private, no-store'
                        response.headers['Referrer-Policy']='no-referrer'
                        return response
                    keys={hmac.new(token.encode(),str(u['id']).encode(),hashlib.sha256).hexdigest():u['id'] for u in engine.choices(db,owner)}
                    selected=data.get('participants',[])
                    if not isinstance(selected,list) or not selected or len(selected)>20 or any(not isinstance(key,str) or key not in keys for key in selected):
                        raise ValueError('Sélection de participants invalide.')
                    if data.get('consent') is not True:
                        raise ValueError('Consentement requis.')
                    value=engine.reserve(db,owner,[keys[key] for key in selected],service_id,data.get('slot_uuid'),data.get('request_key'),environment,'wordpress',guardian_waitlist=data.get('guardian_waitlist') is True)
            else:
                abort(404)
        except (ValueError,TypeError) as error:
            db.rollback();return jsonify(message=str(error)),409
        response=jsonify(value)
        response.headers['Cache-Control']='private, no-store';response.headers['Referrer-Policy']='no-referrer'
        return response
    application.register_blueprint(bp)
