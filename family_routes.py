"""Additive 2.8 UI hooks, protected relationships and settings; no public directory."""
import re
import hashlib
import hmac
import json
import secrets
import time
from types import SimpleNamespace
from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from i18n import flash
from evolution_routes import actor, require_csrf, require_team
import family_model as families


def register(application, api):
    a = SimpleNamespace(**api)
    bp = Blueprint('family',__name__)

    @application.template_filter('family_state')
    def family_state(user):
        return families.LABELS[families.state(a.get_database(),user)]

    @application.template_filter('family_age')
    def family_age(user):
        try:
            return families.age(user,families.local_day(a.get_database()))
        except (TypeError,ValueError):
            return None

    @application.context_processor
    def context():
        db = a.get_database()
        config = {k:families.setting(db,k,v) for k,v in families.DEFAULTS.items()}
        from fablab_calendar import COLORS
        colors = {k:families.setting(db,'calendar_color_'+k,v) for k,v in COLORS.items()}
        result = {'family_settings':config,'contact_policies':families.POLICIES,
                  'home_title':config['home_title'], 'calendar_colors':colors,
                  'calendar_color_defaults':COLORS}
        if request.endpoint in ('admin_edit_user','admin_add_user','evolution.enroll'):
            current = (request.view_args or {}).get('user_id')
            person = db.execute('SELECT * FROM users WHERE id=?',(current,)).fetchone() if current else None
            result['family_responsibles'] = families.responsibles(db,current) if current else []
            result['family_members'] = families.members(db,current) if current else []
            # Une ligne par personne ; garder les deux UUID directionnels pour le retrait.
            links = {}
            for direction, people in (('incoming', result['family_responsibles']),
                                      ('outgoing', result['family_members'])):
                for other in people:
                    entry = links.setdefault(other['id'], dict(person=other, incoming=None, outgoing=None))
                    entry[direction] = other['link_uuid']
            for entry in links.values():
                other = entry['person']
                entry['adult'] = (family_age(person) or 0) >= 18 and (family_age(other) or 0) >= 18
                entry['mutual'] = bool(entry['incoming'] and entry['outgoing'])
                entry['can_pair'] = (entry['adult'] and not entry['mutual']
                                     and families.eligible(db, person) and families.eligible(db, other))
            result['family_links'] = list(links.values())
            result['family_status'] = families.LABELS[families.state(db,person)] if person else ''
            from family_waitlist import contacts
            result['family_managed_contacts']=[d for d in contacts(db,current) if d['user_id']!=current] if person and person['active'] else []
            result['family_warnings'] = []
            if person:
                if families.state(db,person)=='dependent' and not result['family_responsibles']:
                    result['family_warnings'].append('Responsable à renseigner')
                if families.missing_contacts(families.contact_policy(db,person),person):
                    result['family_warnings'].append('Coordonnées à compléter')
            selected = request.form.getlist('responsible_ids')
            if request.endpoint=='evolution.enroll':
                from enrollment_privacy import guardian_id
                guardian = guardian_id(db)
                selected = [str(guardian)] if guardian is not None else []
            result['selected_responsibles'] = [dict(u) for u in db.execute('SELECT * FROM users WHERE id IN ('+(','.join('?' for _ in selected) or 'NULL')+')',selected)
                                               if u['id'] != current]
        return result

    @application.before_request
    def family_form_steps():
        if request.endpoint not in ('admin_add_user','admin_edit_user','evolution.enroll') or request.method!='POST':
            return
        action = request.form.get('family_step')
        if action not in ('search','verify'):
            return
        require_csrf()
        db = a.get_database()
        public = request.endpoint=='evolution.enroll'
        current=(request.view_args or {}).get('user_id')
        results=[]; errors=[]
        if public:
            if action!='verify':
                abort(403)
            # No name search at all on the kiosk; bounded ID/contact challenge.
            from enrollment_privacy import require_active, remember_guardian
            require_active(db)
            session.pop('family_enrollment_guardian',None)
            from family_reservations import limit_identification, matching_account
            try:
                bucket=hmac.new(str(application.secret_key).encode(),(request.remote_addr or '').encode(),hashlib.sha256).hexdigest()
                limit_identification(db,'enrollment:'+bucket)
            except ValueError:
                abort(429)
            identifier=request.form.get('guardian_public_id','')
            contact=request.form.get('guardian_contact','').strip()
            user=matching_account(db,identifier,contact)
            if not user or not families.eligible(db,user):
                errors.append('Identifiant ou coordonnée non concordants, ou responsable non éligible. Adressez-vous à l’équipe.')
            else:
                remember_guardian(db,user['id'])
        else:
            require_team()
            term=request.form.get('responsible_search','').strip()
            if len(term)<2 or len(term)>80:
                errors.append('Saisissez au moins deux caractères du nom, prénom ou identifiant.')
            else:
                from participant_search import directory_matches
                results=[dict(u) for u in directory_matches(db,term,limit=100)
                         if u['id'] != current and families.eligible(db,u)][:30]
        values=request.form.to_dict()
        values['birth_year']=values.get('birth_year') or None
        values['active']=int(values.get('active','1'))
        if public:
            from usability import enrollment_mode
            mode=enrollment_mode(db)
            code=(request.form.get('public_id','') if mode=='customizable' else session.get('enrollment_proposal',''))
            values.update(public_id=code,category=a.default_category(db))
        if current:
            values['id']=current
        return render_template('user_form.html',user=values,form_mode='edit' if current else 'create',
                               kiosk=public,errors=errors,duplicate_users=[],country_names=a.COUNTRY_NAMES,
                               responsible_search_results=results)

    @application.before_request
    def birthdays():
        if actor() not in ('admin','moderator') or request.method!='GET':
            return
        db = a.get_database()
        from runtime_policy import external_allowed
        notify=None
        if external_allowed(application.config['DATABASE']) and a.load_modules(db)['discord']:
            config=a.load_discord_settings(db)
            webhook=a.read_discord_webhook()
            if config['enabled'] and webhook:
                notify=lambda message:a.send_discord_plain(webhook,message,config['bot_name'])
        families.observe_ages(db,notify=notify)

    @bp.route('/animations/<int:service_id>/famille',methods=['GET','POST'])
    def booking(service_id):
        from family_reservation_routes import kiosk
        return kiosk(application,a,service_id)

    @bp.post('/admin/usagers/<int:user_id>/famille/<key>/reciproque')
    def authorize_both(user_id,key):
        require_team(True)
        require_csrf()
        if request.form.get('confirmed')!='1':abort(400)
        db=a.get_database()
        try:
            with db:
                if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
                families.reciprocal(db,user_id,key)
        except ValueError as error:
            abort(409,str(error))
        return redirect(url_for('admin_edit_user',user_id=user_id,_anchor='family-links'))

    @bp.post('/admin/usagers/<int:user_id>/famille/<key>/terminer')
    def unlink(user_id,key):
        require_team(True);require_csrf();db=a.get_database()
        if request.form.get('confirmed')!='1':abort(400,'Confirmez la suppression du lien familial.')
        with db:
            try:
                families.end_link(db,key,user_id)
            except ValueError as error:
                abort(409,str(error))
        flash('Lien familial supprimé. Les comptes et leur historique sont conservés.','success')
        return redirect(url_for('admin_edit_user',user_id=user_id))

    @bp.post('/admin/calendrier/visibilite')
    def visibility():
        require_team(True);require_csrf();db=a.get_database()
        from fablab_calendar import set_visibility
        try:
            with db:
                set_visibility(db,request.form.get('kind'),request.form.get('key'),request.form.get('day'),request.form.get('hidden')=='1')
        except ValueError as error:
            abort(400,str(error))
        return redirect(url_for('evolution.calendar',view=request.form.get('view','week'),date=request.form.get('date'),hidden='1' if request.form.get('show_hidden')=='1' else None))

    @bp.post('/admin/reglages/affichage/couleurs')
    def colors():
        require_team(True);require_csrf();db=a.get_database()
        from fablab_calendar import COLORS
        values={k:request.form.get(k,v) for k,v in COLORS.items()}
        if request.form.get('reset')=='1':
            values=COLORS.copy()
        if not all(re.fullmatch(r'#[0-9a-fA-F]{6}',v) for v in values.values()):
            abort(400,'Couleur invalide.')
        with db:
            for key,value in values.items():
                a.write_setting(db,'calendar_color_'+key,value)
        return redirect(url_for('admin_settings_display')+'#calendar-colors')

    @bp.post('/admin/reglages/borne/titre')
    def title():
        require_team(True);require_csrf();db=a.get_database()
        title=request.form.get('home_title','').strip()
        if not title or len(title)>40 or any(ord(c)<32 for c in title):
            abort(400,'Titre requis, 40 caractères maximum.')
        with db:
            a.write_setting(db,'home_title',title)
        return redirect(url_for('admin_settings_kiosk')+'#home-title')

    application.register_blueprint(bp)
    from family_reservation_routes import register as register_gateway
    register_gateway(application,a)
