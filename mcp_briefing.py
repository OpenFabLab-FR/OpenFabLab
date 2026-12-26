"""Private, explicitly scoped views for the administration tools (never public exports)."""
from datetime import datetime, date, timezone, timedelta
from collections import defaultdict, Counter

TRAFFIC='statistics.internal'
BILLS='billing.read'
CONTACT='billing.clients.read'
AGENDA='calendar.private'
LOANS='loans.read'
GRANTS='authorizations.read'
DAILY='summary.internal'
PERMISSIONS={
    TRAFFIC:'Consulter les chiffres internes exacts de fréquentation',
    BILLS:'Lire les devis, factures et règlements',
    CONTACT:'Identifier les clients de facturation',
    AGENDA:'Détailler les événements privés du calendrier',
    LOANS:'Consulter les prêts et les retours',
    GRANTS:'Consulter les formations et les habilitations',
    DAILY:'Consulter le résumé du jour et les relances selon les droits accordés',
}
READS={'day_brief','followups','billing_records','support_followups','attendance_period',
       'agenda_details','loans_list','authorizations_list','maintenance_overview'}


def definitions(schema,identifier,page,choice):
    day=dict(type='string',maxLength=10)
    dates=dict(from_date=day,to_date=day)
    query=dict(type='string',maxLength=120)
    cents=dict(type='integer',minimum=0,maximum=10**12)
    return {
        'day_brief':(DAILY,'Résumé du jour, point du jour, situation actuelle du FabLab. Respecte les droits de chaque rubrique.',schema(page)),
        'followups':(DAILY,'Que dois-je relancer ? Tous exercices. Aucun envoi automatique.',schema(page)),
        'billing_records':(BILLS,'Rechercher devis, factures et encaissements. Axe de date explicite, montants en centimes. Dossier = chronologie entière.',
            schema(dict(**page,**dates,query=query,axis=choice('case|quote|invoice|payment'),min_cents=cents,max_cents=cents,
                        state=choice('pending|signed|cancelled|invoiced|sent|paid|unpaid')))),
        'support_followups':('accompaniments.exchanges.read','Prochaines actions des échanges, tous exercices ; modifier avec support_exchange_save et la révision lue.',
            schema(dict(**page,structure_id=identifier,include_done=dict(type='boolean')))),
        'attendance_period':(TRAFFIC,'Statistiques internes exactes. Pas de diffusion. Quart d’heure = occupation, visiteurs = arrivées.',
            schema(dict(**page,**dates,period=choice('today|week|month|year|last_year|custom|all'),
                        category=query,view=choice('totals|daily|quarters|weekly|territory')))),
        'agenda_details':(AGENDA,'OpenLab et calendrier privé selon les droits. 31 jours maximum.',
            schema(dict(**page,**dates),('from_date','to_date'))),
        'loans_list':(LOANS,'Prêts, locations et réservations de ressources. Retards constatés, remises et retours.',
            schema(dict(**page,**dates,overdue=dict(type='boolean')))),
        'authorizations_list':(GRANTS,'Formations et habilitations. Un passage en atelier ne vaut pas autorisation.',
            schema(dict(**page,user_id=identifier))),
        'maintenance_overview':('maintenance.read','Indisponibilités, problèmes ouverts, entretiens et rappels.',
            schema(page)),
    }


def fields(row,*keys):
    return {k:row[k] for k in keys if k in row.keys()}


def billing(db,args,allows,now):
    import app, reporting_years as years
    from mcp_238 import fold, matches, page
    start,end=interval(args)
    axis=args.get('axis','case')
    money=Counter(quoted=0,billed=0,cash=0,outstanding=0)
    items=[]
    contacts=allows(CONTACT)
    for row in db.execute('SELECT * FROM billing_records ORDER BY quote_date DESC,id DESC'):
        amount=row['amount_cents']
        if not args.get('min_cents',0)<=amount<=args.get('max_cents',10**12):continue
        if not matches(fold(args.get('query')),row['quote_number'],row['invoice_number'],row['title'],
                       row['client_structure'] if contacts else '',row['client_contact'] if contacts else ''):continue
        invoiced=bool(row['invoice_number'])
        states={'pending':not row['quote_signed_at'] and not invoiced,'signed':bool(row['quote_signed_at']),
                'cancelled':False,'invoiced':invoiced,'sent':bool(row['invoice_sent_at']),
                'paid':bool(row['paid_at']),'unpaid':invoiced and not row['paid_at']}
        if row['quote_cancelled_at']:states={k:k=='cancelled' for k in states}
        if args.get('state') and not states[args['state']]:continue
        dates={k:years.civil(row[k],now.tzinfo) for k in years.MILESTONES if row[k]}
        def within(key):
            return key in dates and start<=dates[key]<=end
        if axis=='case':
            if not any(within(k) for k in dates) and not (
                dates.get('activity_date',date.max)<=end and dates.get('rental_end_date',date.min)>=start):continue
        elif not within(dict(quote='quote_date',invoice='invoice_date',payment='paid_at')[axis]):continue
        if not states['cancelled']:
            if within('quote_date'):money['quoted']+=amount
            if invoiced and within('invoice_date'):
                money['billed']+=amount
                if dates.get('paid_at',date.max)>end or not row['paid_at']:money['outstanding']+=amount
            if invoiced and within('paid_at'):money['cash']+=amount
        item=fields(row,'id','title','quote_number','invoice_number','amount_cents',*years.MILESTONES)
        if contacts:item.update(fields(row,'client_structure','client_contact'))
        item['state']=str(app.billing_record_dict(row)['status_label'])
        items.append(item)
    return page(items,args)|dict(axis=axis,events_cents=dict(money),currency='EUR')


def interval(args):
    from openfablab_mcp import date_key
    start=date_key(args['from_date']) if 'from_date' in args else date.min
    end=date_key(args['to_date']) if 'to_date' in args else date.max
    if end<start:raise ValueError
    return start,end


def support(db,args,allows,today):
    for row in db.execute("""SELECT f.*,e.structure_id,e.subject,e.revision,e.exchanged_on
          FROM support_followups f JOIN support_exchanges e ON e.id=f.exchange_id
          ORDER BY f.done,f.due IS NULL,f.due,f.exchange_id"""):
        if row['done'] and not args.get('include_done'):continue
        if args.get('structure_id',row['structure_id'])!=row['structure_id']:continue
        item=dict(row)
        item['late']=bool(not row['done'] and row['due'] and row['due']<str(today))
        if allows('accompaniments.structures.read'):
            from accompaniments import row as get
            item['structure']=get(db,'structures',row['structure_id'])['name']
        yield item


def loans(db,args,allows,now):
    import resource_loans
    from app import load_modules
    from reporting_years import civil
    from mcp_238 import PEOPLE
    modules=load_modules(db)
    start,end=interval(args)
    for r in resource_loans.operations(db):
        if r['kind']=='contract' and not (modules['rentals'] and allows(BILLS)):continue
        if r['kind']=='booking' and not modules['resources']:continue
        if civil(r['begin'],now.tzinfo)>end or civil(r['due'],now.tzinfo)<start:continue
        late=resource_loans.overdue(db,r,now)
        if args.get('overdue',late)!=late:continue
        data=fields(r,'kind','key','name','resource_uuid','begin','due','status','handed_over_at','returned_at')
        if allows(PEOPLE) and r['person']:
            user=db.execute('SELECT first_name,last_name FROM users WHERE id=?',(r['person'],)).fetchone()
            if user:data.update(user_id=r['person'],**dict(user))
        if allows(BILLS):data.update(fields(r,'amount_cents'))
        yield data|dict(overdue=late)


def maintenance(db,today):
    import mcp_224, resource_loans
    for row in db.execute('SELECT resource_uuid,name FROM resources WHERE archived_at IS NULL ORDER BY name'):
        key=row['resource_uuid']
        problems=[dict(r) for r in db.execute("""SELECT report_id,state,received_at FROM resource_problem_reports
            WHERE state IN ('new','assigned') AND resource_uuid=?""",(key,))]
        data=mcp_224.maintenance(db,key)
        for reminder in data['reminders']:reminder['late']=reminder['due_on']<str(today)
        yield dict(row)|data|dict(problems=problems,availability=resource_loans.availability(db,key))


def opening(db,day):
    from app import load_openlab_schedule
    from openlab_openings import day_schedule
    return fields(day_schedule(db,day,dict(enumerate(load_openlab_schedule(db)))),
                  'active','start','end','title','exception','public')


def agenda(db,args,allows,now):
    import app, fablab_calendar, animation_slots
    from mcp_238 import PREP, PEOPLE
    from openfablab_mcp import visibility_key, setting
    from types import SimpleNamespace
    start,end=interval(args)
    if (end-start).days>=31:raise ValueError
    current=start
    while current<=end:
        days=fablab_calendar.calendar_view(db,dict(date=str(current)),SimpleNamespace(**vars(app)))['days']
        for day in days:
            d=day['date']
            if not current<=d<=end:continue
            if allows('statistics.read'):
                yield dict(day=str(d),kind='opening',**opening(db,d))
            for event in day['events']:
                details=fields(event,'kind','key','time','all_day','start_minute','end_minute')
                kind=details['kind']
                if kind=='openlab':continue
                if kind=='animation' and allows('animations.read'):
                    sid=int(details['key'])
                    details['title']=event['title']
                    if allows('animations.notes.read'):
                        import animation_organization
                        details['notes']=animation_organization.state(db,sid)['notes']
                    if allows('animations.speakers.read') and allows(PEOPLE):
                        details['speakers']=speakers(db,sid)
                    if allows('animations.capacity') and app.load_modules(db)['public_reservations']:
                        config=db.execute('SELECT enabled,environment FROM animation_reservation_config WHERE service_id=?',(sid,)).fetchone()
                        details['publication_enabled']=bool(config and config['enabled'] and config['environment']=='production')
                        details['hidden_before_opening']=setting(db,visibility_key(sid),'0')=='1'
                        slots=animation_slots.slots_summary(db,sid,str(now.tzinfo))
                        details['slots']=[fields(s,'slot_uuid','label','occupied','available','capacity','waiting') for s in slots]
                elif ((kind=='maintenance' and allows('maintenance.read'))
                      or (kind=='billing' and allows(BILLS) and allows(CONTACT))):
                    details['title']=event['title']
                else:
                    details=fields(details,'time','all_day','start_minute','end_minute')|dict(kind='unavailable')
                yield dict(day=str(d),**details)
        current=days[-1]['date']+timedelta(days=1)


def speakers(db,sid):
    from animation_organization import state
    result=[]
    for key,external in state(db,sid)['speakers']:
        user=db.execute('SELECT first_name,last_name FROM users WHERE id=?',(key,)).fetchone()
        result.append(dict(user) if user else dict(external=external))
    return result


def followups(db,allows,now):
    from reporting_years import civil
    if allows(BILLS):
        for row in db.execute("""SELECT * FROM billing_records WHERE quote_cancelled_at IS NULL
                             AND (invoice_number IS NULL OR paid_at IS NULL) ORDER BY quote_date,id"""):
            when=row['invoice_sent_at'] or row['invoice_date'] or row['quote_date']
            sent=row['invoice_sent_at']
            old=bool(sent and civil(sent,now.tzinfo)<=now.date()-timedelta(days=30))
            action=('remind' if old else 'collect' if sent else 'send_invoice' if row['invoice_number']
                    else 'issue_invoice' if row['quote_signed_at'] else 'await_signature')
            yield fields(row,'id','title','amount_cents','invoice_number','quote_number')|dict(
                kind='billing',next_action=action,date=when,elapsed_days=(now.date()-civil(when,now.tzinfo)).days if when else None
            )|(fields(row,'client_structure') if allows(CONTACT) else {})
    if allows('accompaniments.exchanges.read'):
        for item in support(db,{},allows,now.date()):yield item|dict(kind='support')
    if allows(LOANS):
        for item in loans(db,dict(overdue=True),allows,now):yield item|dict(next_action='request_return')
    if allows('accounts.requests.read'):
        for row in db.execute("""SELECT id,kind,state,expires FROM online_requests
                      WHERE state='review' AND expires>? ORDER BY expires""",(int(now.timestamp()),)):
            yield dict(row)|dict(next_action='review_request')


def traffic(db,args,allows,now):
    import app,activity_metrics as metrics
    from mcp_238 import page,refuse
    period=args.get('period','custom' if 'from_date' in args or 'to_date' in args else 'today')
    today=now.date()
    start=end=today
    if period=='custom':
        if not {'from_date','to_date'}<=args.keys():raise ValueError
        start,end=interval(args)
    elif 'from_date' in args or 'to_date' in args:raise ValueError
    elif period=='week':start=today-timedelta(days=today.weekday())
    elif period=='month':start=today.replace(day=1)
    elif period=='year':start=date(today.year,1,1)
    elif period=='last_year':start,end=date(today.year-1,1,1),date(today.year-1,12,31)
    elif period=='all':
        first=db.execute("""SELECT min(t) FROM (SELECT min(check_in) t FROM sessions
            UNION ALL SELECT min(created_at) FROM visitors UNION ALL SELECT min(created_at) FROM users)""").fetchone()[0]
        if first:start=min(today,app.parse_timestamp(first).astimezone(now.tzinfo).date())
    cat=args.get('category','')
    if cat and not db.execute('SELECT 1 FROM user_categories WHERE category_key=?',(cat,)).fetchone():raise ValueError
    begin,finish=str(start),str(end)
    lower,upper=metrics.window(db,begin,finish,max_days=None)
    summary=metrics.figures(db,begin,finish,cat,max_days=None)
    if not app.load_modules(db)['activities']:summary.pop('animation_attendance',None)
    demographic=metrics.demographic_coverage(db,begin,finish,cat,max_days=None)
    out=dict(period=[begin,finish],totals=summary,coverage=demographic,internal=True)
    view=args.get('view','totals')
    if view=='territory':
        if not allows('statistics.territory'):refuse('PERMISSION','Droit territorial requis.')
        from territory_statistics import aggregate
        data=aggregate(db,'people',begin,finish,cat)
        return out|page([fields(r,'code','name','count') for r in data['territories']],args)
    intervals=defaultdict(list)
    counts=Counter()
    arrivals=defaultdict(list)
    ages=Counter()
    precision=Counter()
    seen=set()
    sweep=Counter()
    duration=0
    for row in db.execute("""SELECT check_in,check_out,statistical_user_key,u.birth_date,u.birth_year
            FROM sessions s LEFT JOIN users u ON u.id=s.user_id WHERE check_in>=? AND check_in<?
            AND (?='' OR statistical_category=?) ORDER BY check_in""",(lower,upper,cat,cat)):
        left=app.parse_timestamp(row['check_in'])
        day=left.astimezone(now.tzinfo).date()
        counts[day]+=1
        key=row['statistical_user_key']
        if key not in seen:
            age,level=app.demographic_age(row,min(today,end))
            if age is not None:ages[age]+=1
            precision[level]+=1
            seen.add(key)
        right=app.parse_timestamp(row['check_out']) if row['check_out'] else now.astimezone(timezone.utc)
        if right>left:
            sweep[left]+=1
            sweep[right]-=1
            if row['check_out']:duration+=(right-left).total_seconds()
            intervals[day].append((left,right))
    if not cat:
        for r in db.execute('SELECT created_at FROM visitors WHERE created_at>=? AND created_at<?',(lower,upper)):
            t=app.parse_timestamp(r[0])
            arrivals[t.astimezone(now.tzinfo).date()].append(t)
    peak=current=0
    for t in sorted(sweep):
        current+=sweep[t]
        peak=max(peak,current)
    summary.update(completed_seconds=duration,simultaneous_peak=peak,age_counts=dict(ages),age_precision=dict(precision))
    daily=[]
    grid=[]
    weekly=defaultdict(Counter)
    denominators=Counter()
    for day in sorted(counts.keys()|arrivals.keys()):
        seconds,visits=app.attendance_buckets(day,intervals[day],arrivals[day],0,1440,now.tzinfo)
        denominators[day.weekday()]+=1
        daily.append(dict(day=str(day),identified=counts[day],anonymous=None if cat else len(arrivals[day]),
                          peak_average=max(seconds)/900,peak_arrivals=None if cat else max(visits)))
        for i,(occupied,n) in enumerate(zip(seconds,visits)):
            if view=='weekly':
                bucket=weekly[day.weekday(),i]
                bucket['seconds']+=occupied
                bucket['visitors']+=n
            elif view=='quarters':
                grid.append(dict(day=str(day),minute=15*i,average=occupied/900,arrivals=None if cat else n))
    summary['peak_average']=max((d['peak_average'] for d in daily),default=0)
    summary['peak_arrivals']=None if cat else max((d['peak_arrivals'] for d in daily),default=0)
    if view=='weekly':
        for (weekday,i),bucket in sorted(weekly.items()):
            n=denominators[weekday]
            grid.append(dict(weekday=weekday,minute=15*i,days_observed=n,average=bucket['seconds']/(n*900),
                             arrivals=None if cat else bucket['visitors']/n))
    if view!='totals':out.update(page(daily if view=='daily' else grid,args))
    return out


def brief(db,client,args,allows,now):
    import app, admin_summary, mcp_238 as ops
    modules=app.load_modules(db)
    allowed={'billing':allows(BILLS),'resources':allows('resources.read') and allows(LOANS),
        'users':allows('accounts.requests.read'),'activities':allows('animations.read'),
        'public_reservations':allows('animations.capacity') and allows(ops.ROSTER),
        'accompaniments':allows('accompaniments.exchanges.read'),'rentals':allows(LOANS),
        'frequency':allows(TRAFFIC)}
    current=admin_summary.build(db,{k:bool(v and allowed.get(k)) for k,v in modules.items()},
        'admin',current=now,schedule=app.load_openlab_schedule(db) if allowed['frequency'] else None)
    data=dict(access=allowed)
    def safe(r):
        if r['kind'] in ('resource','report','loan') and not (allows('maintenance.read') and allowed['resources']):return False
        return True
    data['tasks']=ops.page([fields(r,'title','count','kind','detail','late') for r in current['actions'] if safe(r)],args)
    data['upcoming']=[fields(r,'title','date','kind','detail','tentative') for r in current['upcoming'] if safe(r)]
    if allowed['frequency']:
        data['opening']=opening(db,now.date())
        data['traffic']=traffic(db,{},allows,now)['totals']
    if allows(ops.HERE) and allows(ops.PEOPLE):data['present']=ops.present(db,args)
    if allowed['activities']:
        rows=[]
        for r in db.execute("""SELECT id,title,start_time,end_time FROM fablab_services
            WHERE service_type='animation' AND id NOT IN (SELECT service_id FROM animation_cancellations) AND service_date=? ORDER BY start_time""",(str(now.date()),)):
            row=dict(r)
            if allows(ops.PREP):
                row['preparation']=ops.read(db,client,'animation_preparation',dict(animation_id=r['id']))
            if allows('animations.capacity') and modules['public_reservations']:
                from outbound_actions import BusinessRefusal
                try:row['availability']=ops.overview(db,r['id'])
                except (BusinessRefusal,ValueError):row['availability']=None
            rows.append(row)
        data['activities']=ops.page(rows,args)
    return data


def read(db,client,name,args,allows):
    import openfablab_mcp as mcp
    from statistics_quality import local_zone
    from mcp_238 import page
    now=datetime.now(local_zone(db))
    try:
        if name=='day_brief':data=brief(db,client,args,allows,now)
        elif name=='attendance_period':data=traffic(db,args,allows,now)
        elif name=='billing_records':data=billing(db,args,allows,now)
        elif name=='support_followups':data=page(list(support(db,args,allows,now.date())),args)
        elif name=='followups':data=page(list(followups(db,allows,now)),args)
        elif name=='loans_list':data=page(list(loans(db,args,allows,now)),args)
        elif name=='maintenance_overview':data=page(list(maintenance(db,now.date())),args)
        elif name=='agenda_details':data=page(list(agenda(db,args,allows,now)),args)
        elif name=='authorizations_list':
            import resource_booking
            rows=resource_booking.grants_for_user(db,args.get('user_id'))
            data=page([fields(r,'user_id','authorization_uuid','name','performed_on','expires_on','state') for r in rows],args)
            if allows('resources.read'):
                data['requirements']=page([dict(r) for r in db.execute("""SELECT resource_uuid,name,required_authorization
                    FROM resources WHERE archived_at IS NULL ORDER BY name""")],args)
        else:raise ValueError
        return dict(data,timezone=str(now.tzinfo),observed_at=now.isoformat(timespec='seconds'))
    except mcp.Refused:raise
    except (ValueError,OverflowError):
        raise mcp.Refused('FILTER','Vérifiez la période et les filtres demandés.') from None
