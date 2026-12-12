"""V2.31 operational adapters, reusing native business rules and the MCP journal."""
from flask import current_app

import accompaniments as support
import openfablab_mcp as mcp
from accompaniments_reporting import dashboard, directory
from participant_search import normalized

THEME='themes.edit'
RELEASE='maintenance.release'
STRUCTURE='accompaniments.structures.edit'
EXCHANGE='accompaniments.exchanges.edit'
PROJECT='accompaniments.projects.edit'
DIRECTORY='accompaniments.directory.link'
ACCOUNTS='accounts.requests.decide'
ACTIONS=(THEME,RELEASE,STRUCTURE,EXCHANGE,PROJECT,ACCOUNTS)
THEME_KEYS={'home_theme':'classic','kiosk_theme_motion':'1','kiosk_theme_ambiance':'',
            'winter_intensity':'full','winter_motion':'1'}
TABLES={STRUCTURE:'structures',EXCHANGE:'exchanges',PROJECT:'projects'}
STRUCTURE_FIELDS=('id','name','type_key','city','postal','siret','revision')
PROJECT_FIELDS=('id','structure_id','title','started_on','closed_on','state','need','result','revision')
EXCHANGE_FIELDS=('id','structure_id','project_id','exchanged_on','channel_key','direction',
                 'subject','summary','answer','minutes','result','revision')


def refuse(code,message):
    raise mcp.Refused(code,message)


def only(row,keys):
    return {key:row[key] for key in keys}


def required_rights(action,fields):
    extra=([PROJECT] if action==EXCHANGE and 'new_project' in fields else
           [EXCHANGE] if action==PROJECT and 'first_exchange' in fields else [])
    if action in (EXCHANGE,PROJECT) and 'new_structure' in fields:extra.append(STRUCTURE)
    if action in (STRUCTURE,EXCHANGE,PROJECT) and 'billing_client_id' in fields:
        extra.extend((DIRECTORY,'accompaniments.structures.read'))
        if action!=STRUCTURE:extra.append(STRUCTURE)
    if action==ACCOUNTS:extra.append('accounts.requests.read')
    return (action,*extra)


def restrictions(client,action,fields):
    if not all(mcp.permits(client,right) for right in required_rights(action,fields)):
        refuse('PERMISSION','Ce client n’a pas les droits nécessaires pour toutes les fiches concernées.')


def read(db, client, tool, args):
    limit=args.get('limit',25)
    offset=args.get('offset',0)
    if tool=='support_structures':
        rows=directory(db,args.get('query',''),args.get('type',''))
        if siret:=args.get('siret'):
            rows=[row for row in rows if row['siret']==siret]
        if identifier:=args.get('structure_id'):
            rows=[row for row in rows if row['id']==identifier]
        result={'structures':[only(row,STRUCTURE_FIELDS) for row in rows[offset:offset+limit]],'count':len(rows)}
        if args.get('include_billing'):
            if not mcp.permits(client,DIRECTORY):refuse('PERMISSION','La recherche dans Facturation exige une permission dédiée.')
            if not billing_enabled(db):refuse('MODULE_DISABLED','La facturation est désactivée.')
            needle=args.get('query','').strip()
            if len(needle)<2:refuse('FILTER','Indiquez au moins deux caractères.')
            result['structures']=[only(row,STRUCTURE_FIELDS)|{'billing_client_id':row['billing_client_id']}
                                  for row in rows[offset:offset+limit]]
            candidates=[] if args.get('structure_id') or args.get('siret') else support.available_billing_clients(db,needle)
            result['billing_candidates']=[
                dict(billing_client_id=row['id'],name=row['structure_name'],city=row['city'],postal=row['postal_code'],
                     type_key=support.client_type(row['category_key'],row['category']))
                for row in candidates if not args.get('type') or support.client_type(row['category_key'],row['category'])==args['type']
            ][offset:offset+limit]
        return result
    if tool=='support_options':
        options=[only(row,('key','kind','name','active')) for rows in support.taxonomy(db).values() for row in rows]
        unrecorded=db.execute("SELECT key,kind,name,active FROM support_taxonomy WHERE key='_unrecorded'").fetchone()
        if unrecorded:options.append(dict(unrecorded))
        return {'options':options,
                'directions':support.DIRECTIONS,'project_states':support.PROJECT_STATES}
    try:
        start,end=mcp.date_key(args['from_date']),mcp.date_key(args['to_date'])
        if not 0<=(end-start).days<=366:raise ValueError('Choisissez une période maximale de 367 jours.')
        filters={k:args[k] for k in ('type','channel','category','state','territory','commune') if k in args}
        if 'structure_id' in args:filters['structure']=args['structure_id']
        report=dashboard(db,start.isoformat(),end.isoformat(),filters)
    except ValueError as exc:
        if isinstance(exc,mcp.Refused):raise
        refuse('FILTER',str(exc))
    result={'period':[report['start'],report['end']]}
    if tool=='support_internal_report':
        return result|{'counts':report['counts'],'definition':report['definition'],
                       'categories':dict(report['categories']),'channels':dict(report['channels'])}
    if tool=='support_projects':
        rows=report['projects']
        result['projects']=[only(row,PROJECT_FIELDS)|{'categories':row['categories']}
                            for row in rows[offset:offset+limit]]
    else:
        rows=[row for row in report['exchanges'] if not args.get('received_only') or row['direction']=='received']
        detail= mcp.permits(client,'accompaniments.structures.read')
        project= mcp.permits(client,'accompaniments.projects.read')
        result['exchanges']=[only(row,EXCHANGE_FIELDS)|{'categories':row['categories']}
            |({'structure_name':row['structure_name']} if detail else {})
            |({'project_state':row['project_state'],'project_title':row['project_title']} if project else {})
            for row in rows[offset:offset+limit]]
    return result|{'count':len(rows),'next_offset':offset+limit if offset+limit<len(rows) else None}


def read_structure(db,key):
    return support.row(db,'structures',key)


def billing_enabled(db):
    from app import load_modules
    return load_modules(db)['billing']


def billing_identity(db,key):
    if not billing_enabled(db):refuse('MODULE_DISABLED','La facturation est désactivée.')
    bill=db.execute("""SELECT b.id,b.updated_at,s.id AS structure_id,s.revision FROM billing_clients b
        LEFT JOIN support_structures s ON s.billing_client_id=b.id
        WHERE b.id=? AND trim(b.structure_name)<>''""",(key,)).fetchone()
    if not bill:refuse('NOT_FOUND','Cette organisation de Facturation est introuvable.')
    return dict(bill)


def structure(db,values,previous=None):
    name=values.get('name',previous['name'] if previous else '')
    if not previous or normalized(name)!=previous['normalized']:
        matches=db.execute("""SELECT id FROM support_structures WHERE normalized=? AND
            (? IS NULL OR id<>?) AND NOT(siret IS NOT NULL AND ?<>'' AND siret<>?)
            ORDER BY id LIMIT 6""",(normalized(name),previous['id'] if previous else None,
                 previous['id'] if previous else None,values.get('siret',''),values.get('siret',''))).fetchall()
        if matches:
            refuse('DUPLICATE','Vérifiez les fiches portant ce nom. Deux établissements homonymes doivent être distingués par leurs SIRET.')
    old=dict(previous or {})
    if previous and previous['billing_client_id'] and any(key in values for key in ('name','type_key','city','postal','commune_code')):
        refuse('COMMON_REFERENCE','Modifiez l’identité commune depuis la fiche de Facturation.')
    if previous and previous['lat'] is not None and any(key in values and previous[key]!=values[key]
            for key in ('city','postal','commune_code','address')):
        refuse('PRECISE_LOCATION','Modifiez l’adresse ou la commune depuis la fiche qui conserve la localisation vérifiée.')
    fields=old|values
    fields.pop('lat',None);fields.pop('lon',None)
    if previous and previous['lat'] is not None and mcp.setting(db,'support_precise_locations','0')=='1':
        fields.update(lat=previous['lat'],lon=previous['lon'],verified_site='1')
    return support.save_structure(db,fields,old.get('id'))


def project(db,sid,fields,old=None):
    if not old and db.execute("""SELECT 1 FROM support_projects WHERE structure_id=? AND started_on=?
        AND title=? COLLATE NOCASE""",(sid,fields.get('started_on'),support.field(fields,'title',180,True))).fetchone():
        refuse('DUPLICATE','Un projet portant ce titre existe déjà pour cette structure à cette date.')
    row=dict(old or {})|fields
    key=old['id'] if old else None
    categories=fields.get('categories',support.assigned(db,'project',key) if old else [])
    return support.save_project(db,row,sid,key,categories)


def exchange(db,sid,fields,old=None):
    row={'direction':'unclassified','structure_id':sid}|dict(old or {})|fields
    if row.pop('clear_minutes',False):
        if 'minutes' in fields:refuse('CONFLICT','Saisissez une durée ou laissez-la inconnue.')
        row['minutes']=None
    if row.pop('clear_project',False):
        if 'project_id' in fields:refuse('CONFLICT','Choisissez un projet ou retirez le rattachement.')
        row['project_id']=None
    key=old['id'] if old else None
    categories=fields.get('categories',support.assigned(db,'exchange',key) if old else [])
    if not old and db.execute("""SELECT 1 FROM support_exchanges WHERE structure_id=? AND exchanged_on=?
        AND direction=? AND subject=? COLLATE NOCASE AND project_id IS ?""",
        (sid,row.get('exchanged_on'),row['direction'],support.field(row,'subject',180,True),row.get('project_id'))).fetchone():
        refuse('DUPLICATE','Un échange de même date, sens et objet est déjà enregistré pour cette fiche.')
    return support.save_exchange(db,row,key,categories)


def snapshot(db,action,target,fields):
    try:
        if action==ACCOUNTS:
            import online_accounts as accounts
            import time
            return {'review':accounts.mcp_review_state(db,fields['request_id'],fields['decision'],int(time.time()))}
        if action==THEME:
            return {'settings':{k:mcp.setting(db,k,v) for k,v in THEME_KEYS.items()},
                    'revision':db.execute('SELECT head FROM kiosk_revision WHERE singleton=1').fetchone()[0]}
        if action==RELEASE:
            data=mcp.resource_state(db,target)
            if key:=fields.get('intervention_id'):
                row=db.execute('SELECT revision,performed_on FROM machine_interventions WHERE intervention_uuid=? AND resource_uuid=?',
                               (key,target)).fetchone()
                if not row:refuse('NOT_FOUND','Cette intervention n’est pas liée à la ressource.')
                data['intervention']=dict(row)|{'id':key}
            return data
        if (bill:=fields.get('billing_client_id')) is not None:
            return {'billing_identity':billing_identity(db,bill)}
        if key:=fields.get('id'):
            old=support.row(db,TABLES[action],key)
            if old['revision']!=fields.get('revision'):
                refuse('SOURCE_CHANGED','La version de cette fiche a changé. Relisez-la avant de la modifier.')
            return {'record':{'id':key,'revision':old['revision']}}
        sid=fields.get('structure_id')
        return {'structure_revision':read_structure(db,sid)['revision'] if sid else None}
    except LookupError:
        refuse('NOT_FOUND','Cette fiche est introuvable.')
    except ValueError as error:
        if isinstance(error,mcp.Refused) or action!=ACCOUNTS:raise
        refuse('REVIEW_REQUIRED',str(error))


def change_theme(db,fields):
    from app import HOME_THEMES,load_home_theme
    from kiosk_themes import choice,declarative,has_motion
    theme=fields.get('theme',load_home_theme(db))
    current=load_home_theme(db)
    kit=declarative(current_app.config['DATABASE'],theme)
    if theme not in HOME_THEMES and not kit:
        refuse('THEME_UNKNOWN','Ce thème n’est pas installé.')
    options={'home_theme':theme}
    motion=fields.get('motion')
    if kit:
        wanted=fields.get('ambiance')
        if wanted is not None and wanted not in {a['id'] for a in kit['ambiances']}:
            refuse('AMBIANCE_UNKNOWN','Cette ambiance n’appartient pas au thème.')
        selected=choice(kit,wanted or (mcp.setting(db,'kiosk_theme_ambiance','') if theme==current else ''))
        options['kiosk_theme_ambiance']=selected['id']
        if motion is not None and not has_motion(selected):
            refuse('MOTION_UNAVAILABLE','Cette ambiance est fixe.')
    elif theme=='christmas':
        if 'ambiance' in fields:
            if fields['ambiance'] not in ('light','full'):
                refuse('AMBIANCE_UNKNOWN','Choisissez le mode léger ou complet.')
            options['winter_intensity']=fields['ambiance']
    elif fields.get('ambiance','default')!='default':
        refuse('AMBIANCE_UNKNOWN','Ce thème n’a pas cette ambiance.')
    if motion is not None:
        if theme in ('classic','dark'):refuse('MOTION_UNAVAILABLE','Ce thème est fixe.')
        options['winter_motion' if theme=='christmas' else 'kiosk_theme_motion']=str(int(motion))
    if all(mcp.setting(db,k,THEME_KEYS[k])==v for k,v in options.items()):
        refuse('NO_CHANGE','Les préférences sont déjà enregistrées.')
    db.executemany('INSERT OR REPLACE INTO app_settings(key,value) VALUES (?,?)',options.items())
    return snapshot(db,THEME,None,{}),None


def release_machine(db,target,fields,actor):
    from machine_maintenance import finish_maintenance,machine,intervention,set_condition
    from resource_loans import outstanding
    status=machine(db,target)['status']
    if not fields.get('confirm_operational') or status not in ('maintenance','out_of_service','unavailable'):
        refuse('RESOURCE_STATE','Confirmez explicitement la remise en service administrative d’une ressource indisponible.')
    if outstanding(db,target):
        refuse('RESOURCE_LOAN','La remise en service ne peut pas clore un prêt ou un retour en retard.')
    recorded=fields.get('intervention_id')
    data=fields.get('intervention')
    if bool(recorded)==bool(data):
        refuse('INTERVENTION','Choisissez une intervention effectuée ou enregistrez-la dans cette opération.')
    if recorded:
        from datetime import date
        evidence=snapshot(db,RELEASE,target,fields)
        since=evidence['resource']['status_since']
        if since and date.fromisoformat(evidence['intervention']['performed_on'])<date.fromisoformat(since[:10]):
            refuse('INTERVENTION','L’intervention choisie précède l’indisponibilité actuelle.')
        key=recorded
        set_condition(db,target,{'status':'operational'},'admin',actor)
    elif status=='maintenance':
        key=finish_maintenance(db,target,data|{'confirm_operational':'1'},'admin',actor)
    else:
        key=intervention(db,target,data,'admin',actor)
        set_condition(db,target,{'status':'operational'},'admin',actor)
    return mcp.resource_state(db,target)|{'record_id':key},key


def apply(db,action,target,fields,actor):
    try:
        if action==THEME:return change_theme(db,fields)
        if action==RELEASE:return release_machine(db,target,fields,actor)
        if action==ACCOUNTS:
            import online_accounts as accounts
            import time
            rid,decision=fields['request_id'],fields['decision']
            accounts.mcp_review(db,rid,decision,int(time.time()),actor)
            return {'request_id':rid,'decision':decision},None
        values=dict(fields)
        key=values.pop('id',None)
        values.pop('revision',None)
        billing=values.pop('billing_client_id',None)
        old=support.row(db,TABLES[action],key) if key else None
        if action==STRUCTURE:
            if billing:
                if key or values:refuse('CONFLICT','Sélectionnez la fiche de Facturation sans dupliquer ses coordonnées.')
                billing_identity(db,billing)
                identifier=support.use_client(db,billing)
            else:identifier=structure(db,values,old)
            return {'record_id':identifier},identifier
        new_structure=values.pop('new_structure',None)
        sid=values.pop('structure_id',None)
        if old:
            if sid or new_structure or billing:refuse('CONFLICT','Une fiche existante ne change pas de structure.')
            sid=old['structure_id']
        elif sum(map(bool,(sid,new_structure,billing)))!=1:
            refuse('STRUCTURE','Choisissez une structure, une fiche de Facturation ou renseignez une nouvelle structure.')
        if new_structure:sid=structure(db,new_structure)
        elif billing:
            billing_identity(db,billing)
            sid=support.use_client(db,billing)
        elif not sid:refuse('STRUCTURE','Sélectionnez une structure.')
        if action==PROJECT:
            first=values.pop('first_exchange',None)
            identifier=project(db,sid,values,old)
            info={'record_id':identifier,'structure_id':sid}
            if first:
                if old:refuse('CONFLICT','Ajoutez un nouvel échange séparément pour un projet existant.')
                info['exchange_id']=exchange(db,sid,first|{'project_id':identifier})
        else:
            related=values.pop('new_project',None)
            if related:
                if 'project_id' in values or values.get('clear_project'):
                    refuse('CONFLICT','Ne choisissez pas deux modes de rattachement.')
                values['project_id']=project(db,sid,related)
            identifier=exchange(db,sid,values,old)
            info={'record_id':identifier,'structure_id':sid,'project_id':values.get('project_id',old['project_id'] if old else None)}
        return info,identifier
    except (ValueError,LookupError) as error:
        if isinstance(error,mcp.Refused):raise
        if action==ACCOUNTS:refuse('REVIEW_REQUIRED','La demande ou la vérification doit être revue dans Gestion.')
        refuse('BUSINESS_VALIDATION',str(error))


def undo_theme(db,before,after):
    if not before.get('revision') or not after.get('revision'):
        refuse('UNDO_UNAVAILABLE','Cette opération ne peut plus être annulée.')
    if snapshot(db,THEME,None,{})!=after:
        refuse('UNDO_CONFLICT','Les préférences ont changé depuis cette opération.')
    db.executemany('INSERT OR REPLACE INTO app_settings(key,value) VALUES (?,?)',before['settings'].items())
    # Pop only the verified top of the undo stack. Normal edits always generate
    # a fresh head, even when the previous preference values are restored.
    db.execute('UPDATE kiosk_revision SET head=? WHERE singleton=1',(before['revision'],))
