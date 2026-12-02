"""One policy for account enrollment; it does not grant family or online access."""

from urllib.parse import urlsplit

FIELDS = {
    'postal_code': 'Code postal',
    'city': 'Commune de domicile',
    'nationality': 'Nationalité',
    'gender': 'Genre',
}
MODES = ('required', 'optional', 'hidden')
CONTACTS = ('none', 'either', 'email', 'phone', 'both')
CONTACT_LABELS = {
    'none': 'Coordonnées facultatives',
    'either': 'E-mail ou téléphone obligatoire',
    'email': 'E-mail obligatoire',
    'phone': 'Téléphone obligatoire',
    'both': 'E-mail et téléphone obligatoires',
}
NOTICE_FIELDS = {
    'purposes': 'Finalités de la collecte',
    'legal_basis': 'Base légale définie par la structure',
    'recipients': 'Catégories de destinataires',
    'retention': 'Durées de conservation applicables',
    'rights': 'Modalités d’exercice des droits',
    'charter_url': 'Lien vers la charte d’utilisation',
}


def read(db, name, allowed, default):
    from family_model import setting
    value = setting(db, 'collection_'+name, default)
    return value if value in allowed else default


def field_modes(db, *, public=False):
    # The stable asked for a city at the administrative counter only. Preserve
    # that default until a structure chooses a common mode.
    return {
        key: read(db, key, MODES, 'required' if key=='city' and not public else 'optional')
        for key in FIELDS
    }


def contact_mode(db, person):
    import family_model as family
    today = family.local_day(db)
    years = family.age(person, today)
    if years is not None and years >= 18:
        selected = read(db, 'adult_contact', CONTACTS, '')
        if selected:
            return selected
    return family.contact_policy(db, person, today)


def configured_adult_contact(db):
    return read(db, 'adult_contact', CONTACTS, '')


def contact_rules(db):
    from family_model import local_day,setting
    return {
        'adult':configured_adult_contact(db),
        'today':local_day(db).isoformat(),
        'autonomy':int(setting(db,'family_autonomy_age','15')),
        'responsible_age':int(setting(db,'family_responsible_age','18')),
        'dependent':setting(db,'family_contact_dependent','none'),
        'autonomous':setting(db,'family_contact_autonomous','none'),
        'responsible':setting(db,'family_contact_responsible','both'),
        'unknown':setting(db,'family_contact_unknown','both'),
    }


def missing_contact(db, person, responsible_ids):
    import family_model as family
    mode = contact_mode(db, person)
    missing = family.missing_contacts(mode, person)
    if not missing:
        return []
    years = family.age(person, family.local_day(db))
    if years is None or not 0 <= years < 18:
        return missing
    # Only IDs already verified by the enrollment/family service are passed.
    for key in responsible_ids:
        row = db.execute('SELECT * FROM users WHERE id=?', (key,)).fetchone()
        if not row or not family.eligible(db, row):
            continue
        candidate = dict(person)
        if family.missing_contacts('email', person):
            candidate['email'] = row['email']
        if family.missing_contacts('phone', person):
            candidate['phone'] = row['phone']
        if not family.missing_contacts(mode, candidate):
            return []
    return missing


def contact_losses(db, previous, current, responsible_ids=()):
    """Permit unchanged or improved legacy profiles, never new omissions."""
    if all((previous[key] or '') == (current[key] or '') for key in ('email','phone')):
        return []
    old = set(missing_contact(db,previous,responsible_ids))
    return [label for label in missing_contact(db,current,responsible_ids) if label not in old]


def may_override(db, role):
    return role == 'admin' and read(db, 'contact_override', ('0','1'), '0') == '1'


def intake_payload(db, fields):
    """Drop fields sent by an older client before storing an enrollment request."""
    modes=field_modes(db,public=True)
    return {k:v for k,v in fields.items() if modes.get(k) != 'hidden'}


def public_options(db):
    return {
        'fields': field_modes(db, public=True),
        'adult_contact': configured_adult_contact(db),
        'contact_rules': contact_rules(db),
    }


def https_url(value):
    if not value or any(c.isspace() or c == '\\' for c in value):
        return ''
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password else ''
    except ValueError:
        return ''


def public_notice(db):
    from family_model import setting
    values = {key: setting(db, 'collection_notice_'+key, '') for key in NOTICE_FIELDS}
    values['controller'] = setting(db, 'structure_data_controller', '') or setting(db, 'structure_legal_entity', '')
    values['contact'] = setting(db, 'structure_dpo_email', '') or setting(db, 'structure_email', '')
    values['url'] = https_url(setting(db, 'structure_privacy_policy_url', ''))
    values['charter_url'] = https_url(values['charter_url'])
    return values


def store_settings(db, form):
    values = {}
    for key in FIELDS:
        choice = form.get(key, '')
        if choice not in ((*MODES, 'inherit') if key=='city' else MODES):
            raise ValueError('Choisissez un mode de collecte valide.')
        values[key] = choice
    contact = form.get('adult_contact', '')
    if contact not in ('', *CONTACTS):
        raise ValueError('Choisissez une règle de coordonnées valide.')
    values.update(adult_contact=contact, contact_override='1' if form.get('contact_override')=='1' else '0')
    for key in NOTICE_FIELDS:
        value = form.get('notice_'+key,'').strip()
        if len(value) > (240 if key=='charter_url' else 1000):
            raise ValueError('Le texte dépasse la longueur autorisée.')
        if key=='charter_url' and value and not https_url(value):
            raise ValueError('Indiquez une adresse HTTPS valide pour la charte.')
        values['notice_'+key] = value
    identity={}
    for field,key,maximum in [('notice_controller','structure_data_controller',180),
                              ('notice_contact','structure_dpo_email',254),('notice_url','structure_privacy_policy_url',240)]:
        if field not in form:continue
        value=form[field].strip()
        from family_model import setting
        if value==setting(db,key,''):continue
        if len(value)>maximum:raise ValueError('Le texte dépasse la longueur autorisée.')
        if field=='notice_url' and value and not https_url(value):
            raise ValueError('Indiquez une adresse HTTPS valide pour la notice.')
        if field=='notice_contact' and value:
            from app import EMAIL_PATTERN
            if not EMAIL_PATTERN.fullmatch(value):
                raise ValueError('Indiquez une adresse e-mail de contact valide.')
        identity[key]=value
    with db:
        db.executemany('INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                       [('collection_'+k,v) for k,v in values.items()]+list(identity.items()))


def register(application, api):
    from flask import Blueprint, redirect, render_template, request, url_for
    from evolution_routes import require_csrf, require_team
    from i18n import flash
    bp=Blueprint('data_collection',__name__)

    @bp.route('/admin/reglages/informations-collectees',methods=['GET','POST'])
    def settings():
        require_team(admin=True)
        db=api['get_database']()
        if request.method=='POST':
            require_csrf()
            try:
                store_settings(db,request.form)
            except ValueError as error:
                return render(db,str(error)),400
            flash('Règles de collecte enregistrées.','success')
            return redirect(url_for('data_collection.settings'))
        return render(db)

    def render(db,error=None):
        from family_model import setting
        return render_template('data_collection.html', collection_fields=FIELDS,
            collection_modes=field_modes(db)|{'city':read(db,'city',MODES,'inherit')},
            contact_labels=CONTACT_LABELS, adult_contact=read(db,'adult_contact',CONTACTS,''), rules=contact_rules(db),
            contact_override=may_override(db,'admin'), notice_fields=NOTICE_FIELDS, notice=public_notice(db),error=error,
            controller_value=setting(db,'structure_data_controller',''),
            entity=setting(db,'structure_legal_entity',''),
            dpo_value=setting(db,'structure_dpo_email',''),
            contact_fallback=setting(db,'structure_email',''),notice_url=setting(db,'structure_privacy_policy_url',''),
            retention=api['load_retention_settings'](db))

    @application.context_processor
    def for_form():
        if request.endpoint not in ('admin_add_user','admin_edit_user','evolution.enroll','data_management'):
            return {}
        db=api['get_database']()
        return dict(collection_modes=field_modes(db,public=request.endpoint=='evolution.enroll'),
                    collection_contact_labels=CONTACT_LABELS,
                    collection_adult_contact=read(db,'adult_contact',CONTACTS,''),
                    collection_contact_override=may_override(db,'admin'), data_notice=public_notice(db),
                    collection_contact_rules=contact_rules(db),
                    enrollment_retention=api['load_retention_settings'](db) if request.endpoint=='data_management' else None)

    application.register_blueprint(bp)
