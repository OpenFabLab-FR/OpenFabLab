"""The locked booking engine remains the sole authority for changes."""
from datetime import date, datetime, timedelta, timezone

from waitlist_limits import availability

STATES = {'not_open':'Inscriptions à venir','available':'Places disponibles','full':'Complet',
          'waiting':'Complet · liste d’attente ouverte','waiting_full':'Liste d’attente complète',
          'closed':'Inscriptions fermées','unpublished':'Non publiée'}
ORDER=('available','waiting','waiting_full','full','not_open','closed','unpublished')


def bounds(start,end,max_days=366):
    if not start or not end or len(start)!=10 or len(end)!=10:
        raise ValueError('Choisissez une période valide.')
    start,end=date.fromisoformat(start),date.fromisoformat(end)
    if not 0 <= (end-start).days < max_days:
        raise ValueError('Choisissez une période de 366 jours maximum.')
    return start.isoformat(),end.isoformat()


def report(db,start,end,*,selected='',now=None,environment='production'):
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
    cancelled={row[0]:row[1] for row in db.execute("""SELECT b.service_id,count(*) FROM animation_bookings b
        JOIN fablab_services s ON s.id=b.service_id WHERE b.environment=? AND b.status='cancelled'
        AND s.service_date BETWEEN ? AND ? GROUP BY b.service_id""",(environment,begin,finish))}
    rows=[]
    for row in services:
        item=dict(row)
        if not item['service_id']:
            item.update(service_id=item['id'],enabled=False,capacity=item['expected_participants'] or 0,
                        close_minutes=0,waitlist_enabled=False)
        if item['capacity'] is None:
            item['capacity']=item['expected_participants'] or 0
        slots=db.execute("""SELECT slot_uuid,capacity FROM animation_slots WHERE service_id=? AND active=1
                           ORDER BY starts_at""",(item['id'],)).fetchall() if item['booking_mode']=='slots' else ()
        if item['booking_mode']=='slots' and not slots:
            units=[]
        elif slots:
            units=[availability(db,item|{'capacity':slot['capacity']},slot['slot_uuid'],environment,current) for slot in slots]
        else:
            units=[availability(db,item,None,environment,current)]
        states={unit['state'] for unit in units}
        total=lambda key:sum(unit[key] for unit in units)
        capacity,held=total('capacity'),total('confirmed')
        waiting_limits=[u['waiting_limit'] for u in units]
        state=next((k for k in ORDER if k in states),'closed')
        opened={'available','waiting','waiting_full','full'}
        facts=presentation(db,item,participation[item['id']],capacity,now=current,zone=zone)
        rows.append({k:item[k] for k in ('id','title','service_date','start_time','end_time','actual_participants')}|
            dict(slots=len(slots),capacity=capacity,reserved=held,available=sum(u['available'] for u in units if u['state'] in opened),
                 waiting=total('waiting'),waiting_limit=None if any(v is None for v in waiting_limits) else sum(waiting_limits),
                 waiting_enabled=any(u['waiting_enabled'] for u in units),
                 progress=min(100,round(100*held/capacity)) if capacity else 0,state=state,cancelled=cancelled.get(item['id'],0),
                 participation=facts))
    if selected in STATES:
        rows=[row for row in rows if row['state']==selected]
    return dict(rows=rows,summary={name:sum(row[name] for row in rows) for name in ('capacity','reserved','available','waiting','cancelled')}|
                {'participation':sum(row['participation']['actual'] for row in rows if row['participation']['stage'] in ('ended','ongoing'))}|
                {'animations':len(rows),'full':sum(row['state'] in ('full','waiting_full','waiting') for row in rows)})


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
        error=''
        try:
            data=report(db,start,end,selected=state)
        except ValueError as exc:
            error=str(exc)
            data={'rows':[],'summary':{}}
        return render_template('reservation_overview.html',**data,states=STATES,start=start,end=end,state=state,error=error),400 if error else 200
