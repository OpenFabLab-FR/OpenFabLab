"""Durable Discord outbox with opt-in presentation. I/O is post-commit.

Discord has no idempotency API. An ambiguous send or crashed claim is retained
as uncertain and is never automatically retransmitted, preventing duplicates.
"""
from i18n import native as __ui_native__
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

LABELS = {
    'new_booking':__ui_native__('Nouvelle réservation enregistrée'),
    'waitlist_entry':__ui_native__('Nouvelle entrée en liste d’attente'),
    'cancellation':__ui_native__('Réservation annulée'),
    'offer_proposed':__ui_native__('Place proposée'),
    'offer_accepted':__ui_native__('Place acceptée'),
    'link_review':__ui_native__('Rattachement à vérifier'),
    'animation_full':__ui_native__('Animation complète'),
    'waitlist_full':__ui_native__('Liste d’attente complète'),
    'email_error':__ui_native__('Erreur d’envoi d’un e-mail de réservation'),
    'sync_error':__ui_native__('Synchronisation WordPress momentanément indisponible'),
}
KINDS = {'confirmed':'new_booking','waitlisted':'waitlist_entry','cancelled':'cancellation',
         'offer_pending':'offer_proposed','accepted':'offer_accepted'}
DETAILS={'title':('Titre de l’animation','1'),'date':('Date et horaires','1'),
         'first_name':('Prénom du réservant','0'),'last_name':('Nom complet du réservant','0'),
         'last_initial':('Initiale du nom (si nom complet désactivé)','0'),
         'participants':('Nombre de participants','1'),'remaining':('Places restantes','1')}
LABELS['sync_recovered']='Synchronisation WordPress rétablie'
MESSAGE_KINDS=tuple(kind for kind in LABELS if kind not in ('email_error','sync_error','sync_recovered'))


def presentation(db):
    return dict(details={key:setting(db,'discord_reservation_detail_'+key,default)=='1' for key,(_,default) in DETAILS.items()},
                messages={key:setting(db,'discord_reservation_message_'+key,LABELS[key]) for key in (*MESSAGE_KINDS,*ONLINE_LABELS,*MCP_LABELS)})


def validate_label(value,kind):
    value=str(value or '').strip() or LABELS[kind]
    literal=value
    if kind in MCP_LABELS:
        for token in ('{nombre}','{action}','{total}'):literal=literal.replace(token,'')
    if len(value)>150 or any(ord(c)<32 for c in value) or any(c in literal for c in '{}@') or re.search(r'https?://|www\.',value,re.I):
        raise ValueError('Le texte principal est limité à 150 caractères, sans variable, lien ni mention Discord.')
    return value


def plain(value,maximum=180):
    value=re.sub(r'https?://\S+|www\.\S+|[^\s@]+@[^\s@]+', '', str(value or ''), flags=re.I)
    value=re.sub(r'[\x00-\x1f\x7f@]', ' ',value)
    return ' '.join(value.split())[:maximum].replace('*','\\*').replace('_','\\_').replace('~','\\~').replace('`','\\`')


def ensure_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS reservation_discord_events (
        event_key TEXT PRIMARY KEY,
        event_type TEXT NOT NULL,
        service_id INTEGER REFERENCES fablab_services(id) ON DELETE SET NULL,
        environment TEXT NOT NULL,
        created_at TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT 'pending',
        claimed_at TEXT, finished_at TEXT, last_error TEXT)''')
    db.execute('CREATE INDEX IF NOT EXISTS reservation_discord_pending ON reservation_discord_events(state,created_at)')


def setting(db,key,default=''):
    row=db.execute('SELECT value FROM app_settings WHERE key=?',(key,)).fetchone()
    return row[0] if row else default


def slot_snapshot(db,slot):
    """Non-personal occurrence identity, retained for deferred presentation only."""
    if not slot:return {}
    row=db.execute('SELECT starts_at,ends_at FROM animation_slots WHERE slot_uuid=?',(slot,)).fetchone()
    if not row:return {}
    from zoneinfo import ZoneInfo
    zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
    start,end=(datetime.fromisoformat(value).astimezone(zone) for value in row)
    return dict(slot_uuid=slot,date=start.date().isoformat(),hours=start.strftime('%H:%M')+'–'+end.strftime('%H:%M'))


def queue(db,key,kind,service_id=None,environment='production',now=None,presentation=None):
    """No commits, no personal payload: share the caller's business transaction."""
    if kind not in LABELS or environment not in ('production','test'):
        raise ValueError('Événement de réservation invalide.')
    enabled=(environment=='production' and setting(db,'module_discord','1')=='1'
             and setting(db,'discord_notifications_enabled','0')=='1'
             and discord_event_enabled(db,kind))
    db.execute('''INSERT OR IGNORE INTO reservation_discord_events
        (event_key,event_type,service_id,environment,created_at,state) VALUES(?,?,?,?,?,?)''',
        (hashlib.sha256(str(key).encode()).hexdigest(),kind,service_id,environment,
         (now or datetime.now(timezone.utc)).isoformat(),'pending' if enabled else 'skipped'))
    if presentation is not None:
        counters={'capacity','occupied','confirmed','waiting','waiting_limit'}
        scope={'slot_uuid','date','hours'}
        keys=set(presentation)
        if keys not in (counters,scope,counters|scope) or any(type(presentation[key]) is not int or not 0<=presentation[key]<=100000 for key in keys&counters):
            raise ValueError('Instantané technique de disponibilité invalide.')
        if keys&scope:
            from uuid import UUID
            try:
                UUID(presentation['slot_uuid']);datetime.strptime(presentation['date'],'%Y-%m-%d')
                if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d–(?:[01]\d|2[0-3]):[0-5]\d',presentation['hours']):raise ValueError
            except (ValueError,TypeError,AttributeError):raise ValueError('Créneau de notification invalide.') from None
        db.execute("UPDATE reservation_discord_events SET presentation_json=? WHERE event_key=? AND presentation_json='{}'",
            (json.dumps(presentation,separators=(',',':')),hashlib.sha256(str(key).encode()).hexdigest()))


def booking_event(db,group,kind,revision,notice=None):
    row=db.execute('SELECT service_id,environment,slot_uuid FROM family_booking_groups WHERE group_uuid=?',(group,)).fetchone()
    if not row:
        return
    flag='cancellation' if kind=='modified' and (notice or {}).get('cancelled_participants') else KINDS.get(kind)
    scope=slot_snapshot(db,row['slot_uuid']) or None
    if flag:
        queue(db,'booking/'+group+'/'+kind+'/'+str(revision),flag,row['service_id'],row['environment'],presentation=scope)
    if kind in ('confirmed','offer_pending'):
        from family_reservations import effective_service
        from reservations_sync import booking_capacity_used
        try:
            service=effective_service(db,row['service_id'],row['slot_uuid'],row['environment'],False)
            full=service['capacity']>0 and booking_capacity_used(db,row['service_id'],row['slot_uuid'])>=service['capacity']
        except ValueError:
            full=False
        if full:
            queue(db,'full/'+group+'/'+kind+'/'+str(revision),'animation_full',row['service_id'],row['environment'],presentation=scope)


def sync_episode(db,environment,channel,failed,now=None,critical=False):
    from sync_incidents import observe
    observe(db,environment,channel,failed,now,critical)


def email_snapshot(db,row):
    """Resolve the unchanged hashed outbox key from existing durable mail data.

    No new table/column, personal log or copied identity. Never return the mail
    token/recipient/management URL to the renderer; expose a narrow allowlist.
    """
    if row['service_id'] is None or row['event_type'] in ('email_error','sync_error','link_review','waitlist_full'):
        return {}
    prefix='full/' if row['event_type']=='animation_full' else 'booking/'
    rows=db.execute('''SELECT e.event_key,e.payload_json,g.group_uuid,g.owner_id,g.slot_uuid,g.environment
        FROM family_booking_emails e JOIN family_booking_groups g USING(group_uuid)
        WHERE g.service_id=? ORDER BY e.created_at DESC''',(row['service_id'],))
    for record in rows:
        payload=json.loads(record['payload_json']);event=payload.get('event')
        key=prefix+record['group_uuid']+'/'+str(event)+'/'+record['event_key'].rsplit('/',1)[-1]
        if hashlib.sha256(key.encode()).hexdigest()!=row['event_key']:
            continue
        info={key:payload.get(key) for key in ('title','date','hours','count')}
        info.update(group=record['group_uuid'],owner=record['owner_id'],slot=record['slot_uuid'],environment=record['environment'],notice=payload.get('_discord',{}))
        return info
    return {}


def readable_date(value,hours):
    from usability import MONTHS
    try:
        day=datetime.fromisoformat(str(value)).date()
    except (ValueError,TypeError):
        return ''
    result=f'{day.day} {MONTHS[day.month-1]} {day.year}'
    parts=str(hours or '').split('–')
    def hour(value):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',value):return ''
        h,m=map(int,value.split(':'));return str(h)+'h'+(f'{m:02d}' if m else '')
    if len(parts)==2 and all(hour(part) for part in parts):
        result+=', de '+hour(parts[0])+' à '+hour(parts[1])
    return result


ONLINE_DISCORD_EVENTS={'signup_review':'Demande de compte à vérifier',
                       'family_review':'Rattachement familial à vérifier',
                       'created':'Nouvelle fiche usager créée',
                       'created_admin':'Nouvelle fiche créée par l’équipe',
                       'activated':'Compte activé',
                       'claim_activated_auto':'Activation automatique d’un accès existant',
                       'child_created':'Enfant créé et rattaché',
                       'family_done':'Rattachement familial validé',
                       'creation_volume':'Volume inhabituel de créations',
                       'denied':'Demande refusée'}
ONLINE_LABELS={'online_signup_review':'Une demande de compte nécessite une vérification.',
               'online_activated':'Un accès usager a été activé.',
               'online_claim_activated_auto':'Un accès usager existant a été activé automatiquement.',
               'online_family_review':'Un rattachement familial nécessite une vérification.',
               'online_created':'👤 Un compte usager a été créé depuis le site Internet.',
               'online_created_admin':'👤 Une fiche usager a été créée par l’équipe.',
               'online_child_created':'👨‍👩‍👧 Un compte enfant a été créé et rattaché à une famille.',
               'online_family_done':'🔗 Un nouveau rattachement familial a été validé.',
               'online_creation_volume':'⚠️ Plusieurs créations de comptes ont été détectées en peu de temps.',
               'online_denied':'Une demande d’accès a été refusée.'}
ONLINE_DISCORD_DEFAULTS={k:('1' if k in ('created','created_admin','child_created','family_done','creation_volume') else '0') for k in ONLINE_DISCORD_EVENTS}
LABELS.update(ONLINE_LABELS)

MCP_EVENTS = {
    'mcp_client':'Nouveau client autorisé',
    'mcp_change':'Modification via MCP',
    'mcp_group':'Créations regroupées',
    'mcp_undo':'Retour arrière',
    'mcp_rate':'Appels inhabituels',
    'mcp_approval':'Approbation nécessaire',
    'mcp_failure':'Opération MCP non appliquée',
}
MCP_LABELS = {
    'mcp_client':'🤖 Un client MCP a été ajouté.',
    'mcp_change':'🤖 Une modification a été appliquée via MCP.',
    'mcp_group':'🤖 Un groupe d’animations a été créé via MCP.',
    'mcp_undo':'↩️ Une modification réalisée via MCP a été annulée.',
    'mcp_rate':'⚠️ Le connecteur MCP a limité les appels répétés d’un client.',
    'mcp_approval':'🤖 Une opération MCP attend votre approbation dans OpenFabLab.',
    'mcp_failure':'⚠️ MCP : une opération n’a pas pu être appliquée.',
}
LABELS.update(MCP_LABELS)


def mcp_discord_ready(db, configured=None):
    if (setting(db,'mcp_enabled','0')!='1' or setting(db,'module_discord','1')!='1'
        or setting(db,'discord_notifications_enabled','0')!='1'):
        return False
    if configured is None:
        from app import read_discord_webhook
        configured=bool(read_discord_webhook())
    return configured


def mcp_discord_choices(db):
    # Explicit 0/1 always wins, including choices saved by 2.20. Unset
    # events are preselected; they are effective only after setup is complete.
    return {kind:setting(db,'discord_reservation_'+kind,'1')=='1' for kind in MCP_EVENTS}


def discord_event_enabled(db, kind, configured=None):
    selected=setting(db,'discord_reservation_'+kind,'1')=='1'
    return selected and (kind not in MCP_EVENTS or mcp_discord_ready(db,configured))


def mcp_discord_status(db):
    from app import read_discord_webhook
    configured=bool(read_discord_webhook())
    ready=mcp_discord_ready(db,configured)
    selected=sum(mcp_discord_choices(db).values()) if ready else 0
    return dict(configured=configured,ready=ready,count=selected,total=len(MCP_EVENTS))


MCP_PUBLIC_ACTIONS={
    'animations.create':('création','animation créée','animations créées'),
    'animations.duplicate':('duplication','animation dupliquée','animations dupliquées'),
    'animations.edit':('modification','animation modifiée','animations modifiées'),
    'animations.publish':('publication','animation publiée sur WordPress','animations publiées sur WordPress'),
    'animations.unpublish':('retrait','animation retirée de la publication','animations retirées de la publication'),
    'resources.edit':('disponibilité','ressource modifiée','ressources modifiées'),
}


def notice_tool(action):
    from mcp_routes import TOOLS,READ_TOOLS
    if action=='animations.duplicate':return 'animation_duplicate'
    return next((name for name,(scope,_,_) in TOOLS.items()
                 if scope==action and name not in READ_TOOLS and name!='animation_duplicate'),None)


def capture_mcp_result(db,operation,kind,data):
    name=notice_tool(operation['action'])
    if not name:return
    if len(data['ids'])==1 and setting(db,'mcp_show_client_label','0')=='1':
        row=db.execute('SELECT label FROM mcp_clients WHERE id=?',(operation['client_id'],)).fetchone()
        if row:
            label=plain(row[0],60)
            if not re.search(r'ofl_|[A-Za-z0-9_-]{24,}',row[0],re.I):
                data['client']=re.sub(r'[^\w .–—-]','',label)[:60]
    count=data.setdefault('functions',{}).setdefault(name,{'total':0,'unchanged':0})
    count['total']+=1
    if kind!='mcp_change':return
    record=db.execute("SELECT after_state FROM mcp_operations WHERE id=? AND status='applied'",(operation['id'],)).fetchone()
    if not record:return
    value=json.loads(record[0] or '{}')
    if value.get('changed')==0:count['unchanged']+=1
    if name in ('visitor_add','visitor_record_past') and type(value.get('added')) is int:
        count['added']=count.get('added',0)+value['added']
    if name=='kiosk_theme_select':
        from app import HOME_THEMES
        theme=value.get('settings',{}).get('home_theme')
        if theme in HOME_THEMES:count['theme']=theme


# Public wording only. Never interpolate operation fields, titles or private results.
MCP_FUNCTION_LABELS = {
    "animation_cancel": "Annulation de séance",
    "animation_reschedule": "Report de séance",
    "loan_return": "Retour de matériel",
    "billing_payment_record": "Encaissement",
    "billing_quote_status": "Statut de devis",
    "presence_record": "Pointage",
    "visitor_add": "Visiteurs anonymes",
    "visitor_record_past": "Passages rétroactifs",
    "visitor_correct": "Correction de passages",
    "animation_booking": "Réservations",
    "animation_exception": "Inscription avec dérogation autorisée",
    "animation_capacity": "Capacité publique",
    "animation_attendance": "Présences à une animation",
    "animation_walkins": "Participants sans inscription",
    "animation_task": "Préparatifs",
    "account_request_decide": "Décision sur une demande",
    "support_structure_save": "Structure",
    "support_exchange_save": "Échange",
    "support_project_save": "Projet",
    "kiosk_theme_select": "Thème de la borne",
    "maintenance_release": "Fin de maintenance",
    "resource_profile_propose": "Fiche ressource",
    "animation_create": "Création",
    "animation_duplicate": "Duplication",
    "animation_edit": "Modification",
    "animation_publish": "Publication",
    "animation_unpublish": "Retrait",
    "resource_set_availability": "Disponibilité",
    "animation_internal_notes_edit": "Notes internes",
    "animation_external_speakers_edit": "Intervenants extérieurs",
    "maintenance_record": "Intervention",
    "maintenance_reminder_create": "Rappel",
    "maintenance_plan": "Planification"
}


def function_summary(data):
    from mcp_routes import TOOLS,READ_TOOLS
    from app import HOME_THEMES
    parts=[]
    for name,value in sorted(data.get('functions',{}).items()):
        if name not in TOOLS or name in READ_TOOLS:continue
        n=value['total']
        label=MCP_FUNCTION_LABELS.get(name,"Opération")
        text=label if n==1 else f"{label} × {n}"
        if value.get('unchanged'):text+=f" (sans effet : {value['unchanged']})"
        elif 'added' in value:
            amount=value['added']
            text=f"{amount} visiteur anonyme ajouté" if amount==1 else f"{amount} visiteurs anonymes ajoutés"
        elif n==1 and value.get('theme') in HOME_THEMES:
            text="Thème de la borne → "+plain(HOME_THEMES[value['theme']]['label'],40)
        parts.append(f"{text} ({name})")
    client=re.sub(r'[^\w .–—-]','',data.get('client',''))[:60]
    return (client+' · ' if client else '')+' ; '.join(parts)


def mcp_notice(db,kind,operation,environment,now,*,total=1):
    """Aggregate technical receipts in the existing durable outbox, never in RAM."""
    if environment!='production' or not discord_event_enabled(db,kind):return
    group=operation['group_hash'] if operation['group_key'] and (kind!='mcp_failure' or total is None) else ''
    moment=datetime.fromtimestamp(now,timezone.utc)
    action=operation['action']
    key=hashlib.sha256(f"{kind}/{operation['client_id']}/{group}/{'batch' if group else action}".encode()).hexdigest()
    pending=(db.execute("""SELECT event_key,presentation_json FROM reservation_discord_events
        WHERE event_type=? AND environment=? AND state='pending' AND created_at>=?
          AND json_extract(presentation_json,'$.mcp_key')=? ORDER BY created_at DESC LIMIT 1""",
        (kind,environment,(moment-timedelta(minutes=2)).isoformat(),key)).fetchone() if group else None)
    data=json.loads(pending['presentation_json']) if pending else dict(mcp_key=key,first=now,ids=[],action=action,total=total)
    if operation['id'] in data['ids']:return
    if pending and len(data['ids'])>=100:
        pending=None
        data=dict(mcp_key=key,first=now,ids=[],action=action,total=total)
    data['ids'].append(operation['id'])
    capture_mcp_result(db,operation,kind,data)
    if kind=='mcp_approval' and data['action']!=action:data['action']='mixed'
    data['not_before']=min(data['first']+120,now+25) if group else now
    reference=f"mcp/{kind}/{operation['id']}"+(f"/{now//300}" if kind=='mcp_failure' else '')
    if not pending:queue(db,reference,kind,environment=environment,now=moment)
    row_key=pending['event_key'] if pending else hashlib.sha256(reference.encode()).hexdigest()
    db.execute("UPDATE reservation_discord_events SET presentation_json=? WHERE event_key=? AND state='pending'",
               (json.dumps(data,separators=(',',':')),row_key))


def mcp_message(kind,label,data):
    count=len(data.get('ids',[]))
    if not count:return plain(label,150) or MCP_LABELS[kind]
    action,one,many=MCP_PUBLIC_ACTIONS.get(data.get('action'),('opération','opération appliquée','opérations appliquées'))
    total=(data.get('total') or count) if kind=='mcp_failure' else count
    if label!=MCP_LABELS[kind] or any(token in label for token in ('{nombre}','{action}','{total}')):
        has_count='{nombre}' in label or '{total}' in label
        for token,value in (('{nombre}',count),('{action}',action),('{total}',total)):label=label.replace(token,str(value))
        if count>1 and not has_count:label+=f' · {count} opérations'
        return plain(label,180) or MCP_LABELS[kind]
    if details:=function_summary(data):
        state={'mcp_approval':'À approuver','mcp_undo':'Annulé','mcp_failure':'Non appliqué'}.get(kind,'Traité')
        return ('🤖 MCP : '+state+' · '+details)[:1800]
    if kind=='mcp_approval':return f'🟠 MCP : {count} '+('opération attend' if count==1 else 'opérations attendent')+' votre approbation.'
    if kind=='mcp_undo':return f'↩️ MCP : {count} '+('opération annulée.' if count==1 else 'opérations annulées.')
    if kind=='mcp_failure':
        if data.get('total') is None:return f'⚠️ MCP : {count} '+('opération non appliquée.' if count==1 else 'opérations non appliquées.')
        return f'⚠️ MCP : lot non appliqué (0 sur {total}). Vérifiez la demande dans l’historique.'
    return ('📅' if action in ('publication','retrait') else '🤖')+f' MCP : {count} '+(one if count==1 else many)+'.'

def message(db,row):
    kind=row['event_type'];options=presentation(db);details=options['details']
    # Custom static label only: do not read or append personal data.
    if kind in ONLINE_LABELS:return plain(options['messages'][kind],150) or ONLINE_LABELS[kind]
    if kind in MCP_LABELS:
        return mcp_message(kind,options['messages'][kind],json.loads(dict(row).get('presentation_json','{}')))
    # Technical/global notices never identify a person, regardless of settings.
    if kind in ('email_error','sync_error','sync_recovered'):
        return LABELS[kind]
    text=plain(options['messages'].get(kind,LABELS[kind]),150) or LABELS[kind]
    snapshot=json.loads(dict(row).get('presentation_json','{}'))
    scoped=bool(snapshot.get('slot_uuid'))
    if scoped and kind=='animation_full' and text==LABELS[kind]:text='Créneau complet'
    info=email_snapshot(db,row);notice=info.get('notice') or {}
    if kind=='cancellation' and notice.get('partial'):
        text+=' — annulation partielle'
    lines=[text]
    service=db.execute('SELECT s.title,s.service_date,s.start_time,s.end_time,c.booking_mode FROM fablab_services s LEFT JOIN animation_reservation_config c ON c.service_id=s.id WHERE s.id=?',(row['service_id'],)).fetchone() if row['service_id'] is not None else None
    legacy_slot=bool(kind=='waitlist_full' and service and service['booking_mode']=='slots' and not scoped)
    title=info.get('title') or (service['title'] if service else '')
    if details['title'] and plain(title):lines.append('Animation : '+plain(title))
    date=snapshot.get('date') or info.get('date') or (service['service_date'] if service else '')
    hours=snapshot.get('hours') or info.get('hours') or ((service['start_time'] or '')+'–'+(service['end_time'] or '') if service else '')
    if details['date'] and readable_date(date,hours):
        lines.append('Date : '+readable_date(date,'' if scoped or legacy_slot else hours))
        if scoped:lines.append('Créneau : '+hours)
        elif legacy_slot:lines.append('Créneau : détail indisponible pour cette ancienne notification.')
    if kind=='waitlist_full':
        snapshot=json.loads(dict(row).get('presentation_json','{}'))
        if details['participants'] and type(snapshot.get('confirmed')) is int and type(snapshot.get('capacity')) is int:
            lines.append('Participants confirmés : '+str(snapshot['confirmed'])+'/'+str(snapshot['capacity']))
            if snapshot.get('occupied',0)>snapshot['confirmed']:
                lines.append('Places proposées : '+str(snapshot['occupied']-snapshot['confirmed']))
        if details['remaining'] and type(snapshot.get('waiting')) is int and type(snapshot.get('waiting_limit')) is int:
            lines.append('Liste d’attente : '+str(snapshot['waiting'])+'/'+str(snapshot['waiting_limit']))
        lines.append('Les nouvelles inscriptions en attente sont closes'+(' pour ce créneau.' if scoped else '.'))
        return '\n'.join(lines)
    if info and kind!='animation_full' and any(details[key] for key in ('first_name','last_name','last_initial')):
        owner=db.execute('SELECT first_name,last_name FROM users WHERE id=?',(info['owner'],)).fetchone() if info['owner'] is not None else None
        if owner is None and info['owner'] is None:
            # Anonymous one-person requests only; never infer from matching names.
            from family_reservations import GUEST_SOURCE
            people=db.execute('SELECT first_name,last_name FROM animation_bookings WHERE group_uuid=? AND source=?',(info['group'],GUEST_SOURCE)).fetchall()
            if len(people)==1:owner=people[0]
        if owner:
            first=plain(owner['first_name'],60) if details['first_name'] else ''
            last=plain(owner['last_name'],80) if details['last_name'] else (plain(owner['last_name'],1)+'.' if details['last_initial'] and owner['last_name'] else '')
            name=' '.join(part for part in (first,last) if part)
            if name:lines.append('Réservant : '+name)
    if details['participants'] and kind!='animation_full':
        count=notice.get('participants',info.get('count'))
        if type(count) is int and count>0:lines.append('Participants concernés : '+str(count) if kind=='cancellation' else 'Participants : '+str(count))
        released=notice.get('released')
        if kind=='cancellation' and type(released) is int and released>=0:lines.append('Places libérées : '+str(released))
    if details['remaining'] and service:
        try:
            from family_reservations import effective_service
            from reservations_sync import booking_capacity_used
            slot=snapshot.get('slot_uuid') or info.get('slot')
            current=effective_service(db,row['service_id'],slot,info.get('environment','production'),False)
            capacity=current['capacity'];used=booking_capacity_used(db,row['service_id'],slot)
            if capacity>0:
                if kind=='animation_full':
                    maximum=notice.get('capacity');occupied=notice.get('occupied')
                    if type(maximum) is int and maximum>0 and type(occupied) is int and occupied>=maximum:
                        lines.append('Capacité atteinte : '+str(occupied)+'/'+str(maximum))
                else:
                    lines.append('Places restantes : '+str(max(0,capacity-used)))
        except ValueError:
            pass
    return '\n'.join(lines)


def deliver(db,database_path,sender=None,now=None):
    if db.in_transaction:
        return 0
    if setting(db,'module_discord','1')!='1' or setting(db,'discord_notifications_enabled','0')!='1':
        return 0
    configured=None
    if sender is None:
        from runtime_policy import external_allowed
        if not external_allowed(database_path):
            return 0
        from app import read_discord_webhook,post_discord_message
        webhook=read_discord_webhook()
        if not webhook:
            return 0
        configured=True
        sender=lambda text:post_discord_message(webhook,text,setting(db,'discord_bot_name','OpenFabLab'))
    now=now or datetime.now(timezone.utc)
    with db:
        db.execute("UPDATE reservation_discord_events SET state='uncertain',last_error='InterruptedDelivery' WHERE state='sending' AND claimed_at<?",((now-timedelta(minutes=10)).isoformat(),))
    sent=0
    for event in db.execute("""SELECT event_key FROM reservation_discord_events WHERE state='pending' AND environment='production'
        AND COALESCE(json_extract(presentation_json,'$.not_before'),0)<=? ORDER BY created_at,event_key LIMIT 30""",(int(now.timestamp()),)).fetchall():
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT * FROM reservation_discord_events WHERE event_key=?',(event[0],)).fetchone()
        if row['state']!='pending':
            db.commit();continue
        data=json.loads(row['presentation_json']) if row['event_type'] in MCP_EVENTS else {}
        if data.get('not_before',0)>int(now.timestamp()):
            db.commit();continue
        enabled=(setting(db,'module_discord','1')=='1' and setting(db,'discord_notifications_enabled','0')=='1'
                 and discord_event_enabled(db,row['event_type'],configured)
                 and (row['event_type'] not in ONLINE_LABELS or setting(db,'online_discord_'+row['event_type'][7:],ONLINE_DISCORD_DEFAULTS[row['event_type'][7:]])=='1')
                 and (row['event_type']!='sync_recovered' or setting(db,'discord_sync_recovery_enabled','0')=='1'))
        if data.get('ids') and row['event_type']=='mcp_approval':
            ids=data['ids']
            pending=db.execute(f"SELECT id FROM mcp_operations WHERE status='pending' AND id IN ({','.join('?' for _ in ids)})",ids).fetchall()
            data['ids']=[r[0] for r in pending]
            enabled=enabled and bool(pending)
            row=dict(row)|{'presentation_json':json.dumps(data)}
        db.execute('UPDATE reservation_discord_events SET state=?,claimed_at=? WHERE event_key=?',
                   ('sending' if enabled else 'skipped',now.isoformat(),event[0]))
        db.commit()
        if not enabled:
            continue
        try:
            sender(message(db,row))
        except Exception as error:
            with db:
                db.execute("UPDATE reservation_discord_events SET state='uncertain',last_error=?,finished_at=? WHERE event_key=?",(type(error).__name__,now.isoformat(),event[0]))
        else:
            with db:
                db.execute("UPDATE reservation_discord_events SET state='sent',finished_at=?,last_error=NULL WHERE event_key=?",(now.isoformat(),event[0]))
            sent+=1
    return sent
