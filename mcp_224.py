"""Scoped business adapters for the existing MCP journal and approval flow."""
from datetime import timedelta

import animation_organization as organization
import openfablab_mcp as mcp

PRIVATE=('animations.notes.edit','animations.speakers.edit')
MAINTENANCE=('maintenance.intervention.edit','maintenance.plan.edit','maintenance.reminder.create')
PROFILES=('resources.profile.edit',)


def state(db,action,target,fields,*,operation_id=None):
    if action in PROFILES:
        from resource_profile_mcp import state as profile
        return profile(db,target)
    if action in PRIVATE:
        row=mcp.service_row(db,target)
        return {'animation':{'title':row['title']},'organization':organization.state(db,target)}
    mcp.resource_state(db,target)
    is_plan=action=='maintenance.plan.edit'
    table,key=(('machine_maintenance_slots','slot_uuid') if is_plan else ('machine_reminders','reminder_uuid')
               if action=='maintenance.reminder.create' else ('machine_interventions','intervention_uuid'))
    identifier=operation_id or fields.get('identifier')
    row=db.execute(f'SELECT * FROM {table} WHERE {key}=? AND resource_uuid=?',(identifier,target)).fetchone() if identifier else None
    if identifier and (row is None or (is_plan and row['cancelled_at'])):
        raise mcp.Refused('MAINTENANCE_INVALID','Cette opération de maintenance n’est plus disponible.')
    return {'record':dict(row) if row else None}


def apply(db,action,target,before,fields,*,key=None):
    try:
        if action in PROFILES:
            from resource_profile_mcp import apply as profile
            return profile(db,target,before,fields),None
        if action in PRIVATE:
            old=before['organization']
            if action=='animations.notes.edit':
                note=organization.notes(fields['notes']);people=old['speakers']
            else:
                note=old['notes']
                # Keep current account links. MCP cannot look up, list or obtain
                # the names of these accounts, or replace those links.
                linked=[item for item in old['speakers'] if item[0] is not None]
                people=linked+organization.speakers(db,'',fields['external_speakers'])
                if len(people)>20:raise ValueError('Vous pouvez associer jusqu’à 20 intervenants.')
            after=organization.save(db,target,note,people,old['revision'])
            if after==old:raise mcp.Refused('NO_CHANGE','Aucun changement à enregistrer.')
            return {'animation':before['animation'],'organization':after},None
        old=before['record'] or {}
        identifier=fields.get('identifier') or key
        if action=='maintenance.reminder.create':
            from machine_maintenance import reminder
            if db.execute("""SELECT 1 FROM machine_reminders
                WHERE resource_uuid=? AND due_on=? AND subject=? AND state='pending'""",
                (target,fields['due_on'],fields['subject'].strip())).fetchone():
                raise mcp.Refused('DUPLICATE','Un rappel identique existe déjà.')
            identifier=reminder(db,target,fields,'admin','mcp')
        elif action=='maintenance.plan.edit':
            from maintenance_planning import save
            row=old|fields
            if old:row.update(identifier=identifier,revision=str(old['revision']))
            else:row.pop('identifier',None)
            identifier=save(db,target,row,'admin')
        else:
            from machine_maintenance import intervention
            row=old|fields
            if old:row['revision']=old['revision']
            # An event never releases or changes a machine's availability.
            identifier=intervention(db,target,row,'admin','mcp',identifier if old else None)
        return state(db,action,target,fields,operation_id=identifier),identifier
    except (ValueError,LookupError) as exc:
        if isinstance(exc,mcp.Refused):raise
        raise mcp.Refused('BUSINESS_VALIDATION',str(exc)) from None


def undo(db,action,target,before,after):
    try:
        if action in PROFILES:
            from resource_profile_mcp import undo as profile
            return profile(db,target,before,after)
        if action in PRIVATE:
            old=before['organization'];latest=after['organization']
            restored=organization.save(db,target,old['notes'],old['speakers'],latest['revision'])
            return {'animation':after['animation'],'organization':restored}
        old=before['record'];latest=after['record']
        planned=action=='maintenance.plan.edit'
        is_reminder=action=='maintenance.reminder.create'
        identifier=latest['slot_uuid' if planned else 'reminder_uuid' if is_reminder else 'intervention_uuid']
        if state(db,action,target,{},operation_id=identifier)!=after:
            raise ValueError('L’intervention a changé ; rien n’a été écrasé.')
        if is_reminder:
            from machine_maintenance import reminder_action
            reminder_action(db,target,dict(identifier=identifier,revision=latest['revision'],action='reminder_cancel'),
                'admin','mcp-undo')
        elif planned:
            from maintenance_planning import save
            save(db,target,(old or {})|dict(identifier=identifier,revision=str(latest['revision'])),'admin',cancel=not old)
        elif old:
            from machine_maintenance import intervention
            intervention(db,target,old|{'revision':latest['revision']},'admin','mcp-undo',identifier)
        else:
            if db.execute('SELECT 1 FROM machine_reminders WHERE intervention_uuid=? LIMIT 1',(identifier,)).fetchone():
                raise ValueError('Un rappel est lié à cette intervention ; annulation refusée.')
            from machine_maintenance import history
            # Only this newly added MCP record can be reversed. Keep audit of
            # both its creation and its annulment; do not change machine status.
            history(db,target,identifier,'intervention_undo','mcp-undo',latest,{})
            db.execute('DELETE FROM machine_interventions WHERE intervention_uuid=?',(identifier,))
        return None
    except (ValueError,LookupError) as exc:
        raise mcp.Refused('UNDO_CONFLICT',str(exc)) from None


def statistics(db,args,territory=False):
    from activity_metrics import figures, popularity, demographic_coverage
    from territory_statistics import aggregate,coarse,INDICATORS
    from family_model import local_day
    category=args.get('category','')
    if category and not db.execute('SELECT 1 FROM user_categories WHERE category_key=?',(category,)).fetchone():
        raise mcp.Refused('FILTER','Catégorie d’usagers inconnue.')
    def period(first,last):
        start=mcp.date_key(first);end=mcp.date_key(last)
        if start.day!=1 or not 27<=(end-start).days<366 or (end+timedelta(days=1)).day!=1 or end>=local_day(db):
            raise mcp.Refused('DATE_RANGE','Indiquez des mois calendaires complets, terminés, sur un an maximum.')
        return [start.isoformat(),end.isoformat()]
    def summarize(interval):
        if territory:
            indicator=args.get('indicator','people')
            result=aggregate(db,indicator,*interval,category)
            return {'units':INDICATORS[indicator],'total_range':coarse(result['total']),
                    'territories':[{k:r[k] for k in ('code','name')}|{'range':coarse(r['count'])} for r in result['territories']]}
        result=figures(db,*interval,category,args.get('regular',3))
        public={key:coarse(amount) for key,amount in result.items() if key!='visits_per_person'}
        public['demographics']={key:coarse(amount) for key,amount in demographic_coverage(db,*interval,category).items()}
        if db.execute("SELECT value FROM app_settings WHERE key='module_activities' AND value='1'").fetchone():
            # Only aggregates, never titles, dates or booking rows.
            fav=popularity(db,*interval)['summary']
            public['animations_all_categories']={key:coarse(fav[key]) for key in
                ('animations','capacity','confirmed','registered_present','anonymous','cancelled','waiting','limit_reached')}
            public['animations_all_categories'].update(present=coarse(fav['registered_present']),
                                                         participation_total=coarse(fav['present']))
        return public
    selected=period(args['from_date'],args['to_date'])
    result={'period':selected,'category':category or None,'values':summarize(selected),
            'privacy':'Tranches de cinq, valeurs de 0 à 4 masquées. Aucune fiche ou coordonnée. Les visiteurs anonymes ne sont pas des usagers uniques.'}
    result['definitions']={
        'first_visits':'Premier passage dans l’historique disponible, pas première création de compte.',
        'returning':'Déjà venu avant la période ou au moins deux passages sur la période.',
        'presence_minutes':'Minutes des sessions terminées, sans estimation des sessions ouvertes.',
        'registered':'Fiches courantes ; ce nombre n’est pas un état historique à la fin de la période.',
        'animation_attendance':'Participations constatées ; les non-inscrits ne sont inclus que sans filtre de catégorie. Aucun passage à la borne n’est ajouté.',
        'animations_all_categories':'Présences réservées dans present ; toutes les participations dans participation_total. Sans filtre de catégorie pour ce bloc.',
    } if not territory else {'total':'Inclut les communes non renseignées et les correspondances incertaines.'}
    secondary=(args.get('reference_from'),args.get('reference_to'))
    if any(secondary):
        if not all(secondary):raise mcp.Refused('DATE_RANGE','Indiquez les deux dates de référence.')
        selected_ref=period(*secondary)
        result['reference_period']=selected_ref
        result['reference_values']=summarize(selected_ref)
    return result


def calendar(db,args,core):
    from types import SimpleNamespace
    from fablab_calendar import calendar_view
    a=SimpleNamespace(**core)
    start=mcp.date_key(args['from_date']);end=mcp.date_key(args['to_date'])
    if not 0<=(end-start).days<31:
        raise mcp.Refused('DATE_RANGE','Choisissez une période de 31 jours maximum.')
    current=start
    days=[]
    while current<=end:
        last_day=current
        for day in calendar_view(db,{'date':current.isoformat()},a)['days']:
            last_day=day['date']
            if not current<=last_day<=end:continue
            events=[]
            for event in day['events']:
                # Calendar collisions are actionable without names or notes.
                item={'kind':event['kind'] if event['kind'] in ('animation','openlab') else 'indisponibilite',
                      'all_day':event['all_day'],'start_minute':event.get('start_minute'),'end_minute':event.get('end_minute')}
                if item['kind']=='animation':
                    public=db.execute("SELECT enabled,environment FROM animation_reservation_config WHERE service_id=?",(event['key'],)).fetchone()
                    if public and public['enabled'] and public['environment']=='production' and mcp.setting(db,mcp.visibility_key(int(event['key'])),'0')!='1':
                        item['title']=event['title']
                events.append(item)
            conflict=sum(1 for i,event in enumerate(events) if event['kind']=='animation' and not event['all_day'] for other in events[:i]
                         if other['kind']=='animation' and not other['all_day'] and event['start_minute']<other['end_minute'] and other['start_minute']<event['end_minute'])
            if len(events)>100:raise mcp.Refused('CALENDAR_LIMIT','Trop d’événements ; réduisez la période.')
            days.append(dict(date=last_day.isoformat(),events=events,animation_overlaps=conflict))
        current=last_day+timedelta(days=1)
    return dict(timezone=mcp.setting(db,'structure_timezone','Europe/Paris'),days=days)


def maintenance(db,target):
    resource=mcp.resource_state(db,target)
    performed=[dict(row) for row in db.execute("""SELECT intervention_uuid AS identifier,performed_on,kind,revision
        FROM machine_interventions WHERE resource_uuid=? ORDER BY performed_on DESC, created_at DESC LIMIT 30""",(target,))]
    planned=[dict(row) for row in db.execute("""SELECT slot_uuid AS identifier,starts_on,ends_on,starts_time,ends_time,tentative,revision
        FROM machine_maintenance_slots WHERE resource_uuid=? AND cancelled_at IS NULL ORDER BY starts_on DESC LIMIT 30""",(target,))]
    reminders=[dict(row) for row in db.execute("""SELECT reminder_uuid AS identifier,due_on,state
        FROM machine_reminders WHERE resource_uuid=? AND state='pending' ORDER BY due_on LIMIT 30""",(target,))]
    return {'status':resource['resource']['status'],'performed':performed,'planned':planned,
            'reminders':reminders,'notes_withheld':True}
