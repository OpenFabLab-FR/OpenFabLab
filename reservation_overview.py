"""The locked booking engine remains the sole authority for changes."""
from datetime import date, datetime, timedelta, timezone
from collections import Counter
from statistics import median

from waitlist_limits import availability

STATES = {'cancelled':'Annulée','not_open':'Inscriptions à venir','available':'Places disponibles','full':'Complet',
          'waiting':'Complet · liste d’attente ouverte','waiting_full':'Liste d’attente complète',
          'closed':'Inscriptions fermées','unpublished':'Non publiée'}
ORDER=('available','waiting','waiting_full','full','not_open','closed','unpublished')
CHANNELS={'family_wordpress':'WordPress avec compte','family_guest_wordpress':'WordPress sans compte',
          'family_kiosk':'Borne','family_administration':'Administration',
          'walkin_existing':'Sur place','walkin_visitor':'Sur place'}
SUMMARY_DAYS=30


def bounds(start,end,max_days=366):
    if not start or not end or len(start)!=10 or len(end)!=10:
        raise ValueError('Choisissez une période valide.')
    start,end=date.fromisoformat(start),date.fromisoformat(end)
    if start>end:
        raise ValueError('Choisissez une période valide.')
    if max_days is not None and (end-start).days>=max_days:
        raise ValueError('Choisissez une période de 366 jours maximum.')
    return start.isoformat(),end.isoformat()


def report(db,start,end,*,selected='',animation=None,now=None,environment='production',charts=True):
    from animation_attendance import observations,presentation
    from statistics_quality import local_zone
    begin,finish=bounds(start,end)
    current=now or datetime.now(timezone.utc)
    services=db.execute("""SELECT s.id,s.title,s.service_date,s.start_time,s.end_time,s.actual_participants,
        s.expected_participants,c.* FROM fablab_services s LEFT JOIN animation_reservation_config c ON c.service_id=s.id
        WHERE s.service_type='animation' AND s.service_date BETWEEN ? AND ?
        AND (c.environment=? OR c.environment IS NULL)
        ORDER BY s.service_date,s.start_time,s.id LIMIT 501""",(begin,finish,environment)).fetchall()
    if len(services)>500:
        raise ValueError('Réduisez la période : 500 animations maximum.')
    participation=observations(db,services,environment=environment)
    zone=local_zone(db)
    from animation_lifecycle import outcomes
    result=outcomes(db,services,current,zone)
    facts_by_id={}
    by_service={}
    grouping='b.service_id,b.status,b.source,date(b.created_at)' if charts else 'b.service_id,b.status'
    details='b.source,date(b.created_at) AS booking_day,' if charts else ''
    for row in db.execute(f"""SELECT b.service_id,b.status,{details}count(*) AS total
        FROM animation_bookings b JOIN fablab_services s ON s.id=b.service_id
        WHERE b.environment=? AND s.service_date BETWEEN ? AND ?
        GROUP BY {grouping}""",(environment,begin,finish)):
        if charts:by_service.setdefault(row['service_id'],[]).append(row)
        facts_by_id.setdefault(row['service_id'],Counter())[row['status']]+=row['total']
    rows=[]
    for row in services:
        item=dict(row)
        if not item['service_id']:
            item.update(service_id=item['id'],enabled=False,capacity=item['expected_participants'] or 0,
                        close_minutes=0,waitlist_enabled=False)
        if item['capacity'] is None:
            item['capacity']=item['expected_participants'] or 0
        slots=db.execute("""SELECT slot_uuid,capacity,starts_at FROM animation_slots WHERE service_id=? AND active=1
                           ORDER BY starts_at""",(item['id'],)).fetchall() if item['booking_mode']=='slots' else ()
        if item['booking_mode']=='slots' and not slots:
            units=[]
        elif slots:
            units=[availability(db,item|{'capacity':slot['capacity']},slot['slot_uuid'],environment,current) for slot in slots]
        else:
            units=[availability(db,item,None,environment,current)]
        states={unit['state'] for unit in units}
        total=lambda key:sum(unit[key] for unit in units)
        capacity,occupied=total('capacity'),total('confirmed')
        waiting_limits=[u['waiting_limit'] for u in units]
        state=next((k for k in ORDER if k in states),'closed')
        opened={'available','waiting','waiting_full','full'}
        facts=presentation(db,item,participation[item['id']],capacity,now=current,zone=zone)
        counts=facts_by_id.get(item['id'],Counter())
        confirmed=sum(counts[key] for key in ('confirmed','present','absent'))
        start=datetime.fromisoformat(slots[0]['starts_at']).astimezone(zone) if slots else None
        rows.append({k:item[k] for k in ('id','title','service_date','start_time','end_time','actual_participants')}|
            dict(slots=len(slots),capacity=capacity,reserved=occupied,available=sum(u['available'] for u in units if u['state'] in opened),
                 confirmed=confirmed,held=max(0,occupied-confirmed),published=bool(item['enabled']),
                 display_start_date=start.date().isoformat() if start else item['service_date'],
                 display_start_time=start.strftime('%H:%M') if start else item['start_time'],
                 confirmed_progress=min(100,round(100*confirmed/capacity)) if capacity else 0,
                 full=bool(units and all(u['capacity'] and u['available']==0 for u in units)
                           and state not in ('not_open','unpublished')),
                 waiting=total('waiting'),waiting_limit=None if any(v is None for v in waiting_limits) else sum(waiting_limits),
                 waiting_enabled=any(u['waiting_enabled'] for u in units),
                 progress=min(100,round(100*occupied/capacity)) if capacity else 0,state=state,cancelled=counts['cancelled'],
                 participation=facts))
        outcome,frozen=result[item['id']]
        rows[-1]['outcome']=outcome
        if frozen:
            rows[-1].update(state='cancelled',confirmed=frozen['confirmed'],waiting=frozen['waiting'],
                            capacity=frozen['capacity'],full=False,available=0,held=0,published=False)
            facts.update(stage='cancelled',occupation=None,reservation_rate=None,attendance_rate=None)
    choices=[(row['id'],row['title'],row['service_date']) for row in rows]
    if selected in STATES:
        rows=[row for row in rows if row['state']==selected]
    if animation is not None:
        rows=[row for row in rows if row['id']==animation]
    counted=[r for r in rows if r['outcome'] not in ('Annulée','Non proposée')]
    summary=totals(counted)
    summary.update(occurrences_cancelled=sum(r['state']=='cancelled' for r in rows),
                   not_offered=sum(r['outcome']=='Non proposée' for r in rows),
                   held_events=sum(r['outcome']=='Réalisée' for r in rows))
    return dict(rows=rows,choices=choices,summary=summary,**(graphs(db,counted,by_service) if charts else {}))


def totals(rows):
    counts={name:sum(row[name] for row in rows) for name in
            ('capacity','reserved','confirmed','held','available','waiting','cancelled')}
    counts.update(animations=len(rows),full=sum(row['full'] for row in rows),
                  booked=sum(bool(row['confirmed']) for row in rows),
                  unbooked=sum(not row['confirmed'] for row in rows),
                  fill=round(100*counts['confirmed']/counts['capacity']) if counts['capacity'] else None)
    return counts


def upcoming_bookings(db,today,*,now):
    """Same production report as the detailed page, across 30 civil dates."""
    finish=today+timedelta(days=SUMMARY_DAYS-1)
    candidates=report(db,today.isoformat(),finish.isoformat(),now=now,charts=False)['rows']
    rows=sorted((row for row in candidates if row['published'] and row['participation']['stage']!='ended'),
                key=lambda row:(row['display_start_date'],row['display_start_time'] or '',row['id']))
    return totals(rows)|dict(rows=rows,days=SUMMARY_DAYS,start=today.isoformat(),end=finish.isoformat(),states=STATES)


def published_booking_status(db,start,end):
    """Explicit operational projection, only for the dedicated MCP permission."""
    begin,finish=bounds(start,end,max_days=31)
    rows=[row for row in report(db,begin,finish,charts=False)['rows'] if row['published']]
    fields=('id','title','service_date','start_time','end_time','display_start_date','display_start_time',
            'slots','capacity','confirmed','held','available','waiting','state')
    return {'from_date':begin,'to_date':finish,'operational_counts':True,'animations':[
        {k:row[k] for k in fields}|{
            'fill_percent':round(100*row['confirmed']/row['capacity'],1) if row['capacity'] else None}
        for row in rows]}


def graphs(db,rows,by_service):
    from booking_milestones import delays
    services={row['id'] for row in rows}
    daily=Counter()
    channels=Counter()
    days={}
    milestones=[[],[]]
    readings={row['service_id']:row for row in db.execute(
        'SELECT * FROM animation_booking_milestones WHERE service_id IN ('+','.join('?' for _ in services)+')',
        tuple(services))} if services else {}
    for row in rows:
        day=days.setdefault(row['service_date'],dict(capacity=0,confirmed=0))
        day['capacity']+=row['capacity']
        day['confirmed']+=row['confirmed']
        for booking in by_service.get(row['id'],()):
            if booking['booking_day']:
                daily[booking['booking_day']]+=booking['total']
            channels[CHANNELS.get(booking['source'],'Autre ou non renseigné')]+=booking['total']
        if row['id'] in readings:
            for idx,value in enumerate(delays(db,row['id'],readings[row['id']])):
                if value is not None: milestones[idx].append(value)
    # Group longer series by ISO-respecting Monday buckets. Never invent
    # cancellations or promotions at dates not recorded by the data.
    daily_label='Par jour (UTC)'
    if len(daily)>35:
        weekly=Counter()
        for day,total in daily.items():
            value=date.fromisoformat(day)
            weekly[(value-timedelta(days=value.weekday())).isoformat()]+=total
        daily=weekly
        daily_label='Par semaine, à partir du lundi (UTC)'
    def series(values):
        scale=max(values.values(),default=1)
        return [{'key':key,'count':value,'scale':scale} for key,value in values.items()]
    channel_sum=sum(channels.values())
    return dict(daily=series(dict(sorted(daily.items()))),daily_label=daily_label,
                days=days, channels=channels.most_common(),channel_sum=channel_sum,
                milestones=[(round(median(values)),len(values)) if values else (None,0) for values in milestones])


def register(app, api):
    from flask import render_template, request
    from family_model import local_day

    @app.get('/admin/animations/suivi-des-reservations')
    def admin_reservation_overview():
        db=api['get_database']()
        today=local_day(db)
        start=request.args.get('debut',today.isoformat())
        end=request.args.get('fin',(today+timedelta(days=30)).isoformat())
        state=request.args.get('etat','')
        animation=request.args.get('animation',type=int)
        error=''
        try:
            data=report(db,start,end,selected=state,animation=animation)
            progress={sid:(done,total) for sid,done,total in db.execute("""
                SELECT p.service_id,SUM(p.complete),COUNT(*) FROM animation_preparation p
                JOIN fablab_services s ON s.id=p.service_id
                WHERE s.service_date BETWEEN ? AND ? GROUP BY p.service_id""",(start,end))}
            for item in data['rows']:
                item['preparation']=progress.get(item['id'],(0,0))
        except ValueError as exc:
            error=str(exc)
            data={'rows':[],'summary':{}}
        return render_template('reservation_overview.html',**data,states=STATES,start=start,end=end,state=state,error=error,
            animation=animation,today=today,tomorrow_limit=today+timedelta(days=30)),400 if error else 200
