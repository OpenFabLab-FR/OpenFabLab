"""Period statistics shared by the administrative view, exports and MCP."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from family_model import local_day, setting
from reservation_overview import bounds, report
from animation_attendance import period_observations, ratio

METRICS={
    'total_visits':'Passages totaux','identified':'Passages identifiés','people':'Usagers uniques','anonymous':'Visites anonymes',
    'new_accounts':'Comptes créés','first_visits':'Premières fréquentations enregistrées',
    'returning':'Usagers déjà venus','regular':'Usagers réguliers',
    'presence_minutes':'Minutes de présence enregistrées','animation_attendance':'Participations aux animations',
    'visits_per_person':'Passages moyens par usager',
}


def window(db,start,end,*,max_days=366):
    start,end=bounds(start,end,max_days=max_days)
    zone=ZoneInfo(setting(db,'structure_timezone','Europe/Paris'))
    stop=date.fromisoformat(end)+timedelta(days=1)
    before=lambda day:datetime.combine(day,time(),zone).astimezone(timezone.utc).isoformat()
    return before(date.fromisoformat(start)),before(stop)


def participation(db,start,end,category=''):
    return sum(row['actual'] for row in period_observations(db,start,end,category).values())


def figures(db,start,end,category='',regular=3,*,max_days=366):
    if type(regular) is not int or not 2<=regular<=30:
        raise ValueError('Choisissez un seuil de 2 à 30 passages.')
    lower,upper=window(db,start,end,max_days=max_days)
    # Only new, explicitly sourced accounts; imported/legacy records are not dated statistically.
    params=(lower,upper,category,category)
    base=db.execute("""SELECT count(*),coalesce(sum(active=1),0),
        coalesce(sum(created_source IN ('admin','moderator','kiosk','online') AND created_at>=? AND created_at<?),0)
        FROM users WHERE ?='' OR category=?""",params).fetchone()
    # First visit is over all available history, independent of selected category.
    totals=db.execute("""WITH period AS (
        SELECT statistical_user_key AS key,count(*) AS visits,
            sum(CASE WHEN check_out IS NOT NULL THEN MAX(0,unixepoch(check_out)-unixepoch(check_in)) ELSE 0 END) AS seconds
        FROM sessions WHERE check_in>=? AND check_in<? AND (?='' OR statistical_category=?)
        GROUP BY statistical_user_key
    ), history AS (
        SELECT s.statistical_user_key AS key FROM sessions s JOIN period p ON p.key=s.statistical_user_key
        WHERE s.check_in<? GROUP BY s.statistical_user_key
    )
    SELECT coalesce(sum(p.visits),0),count(*),coalesce(sum(h.key IS NULL),0),
           coalesce(sum(h.key IS NOT NULL OR p.visits>=2),0),coalesce(sum(p.visits>=?),0),
           coalesce(sum(p.seconds),0)
    FROM period p LEFT JOIN history h USING(key)""",(*params,lower,regular)).fetchone()
    visits,people,first,returning,regular_count,seconds=totals
    guests=None if category else db.execute('SELECT count(*) FROM visitors WHERE created_at>=? AND created_at<?',(lower,upper)).fetchone()[0]
    return dict(registered=base[0],active=base[1],new_accounts=base[2],identified=visits,people=people,first_visits=first,
                returning=returning,regular=regular_count,anonymous=guests,total_visits=visits+(guests or 0),presence_minutes=round(seconds/60),
                visits_per_person=round(visits/people,2) if people else None,
                animation_attendance=participation(db,start,end,category))


def delta(before,after):
    if before is None or after is None:return {'difference':None,'percent':None}
    return {'difference':after-before,'percent':round((after-before)*100/before,1) if before else None}


def demographic_coverage(db,start,end,category='',*,max_days=366):
    lower,upper=window(db,start,end,max_days=max_days)
    rows=db.execute("""WITH eligible AS (
        SELECT statistical_user_key AS key,
            CASE WHEN users.id IS NULL THEN sessions.statistical_gender ELSE users.gender END AS genre,
            CASE WHEN users.id IS NULL THEN sessions.statistical_nationality_normalized ELSE users.nationality_normalized END AS country,
            CASE WHEN users.id IS NULL THEN sessions.statistical_city_normalized ELSE users.city_normalized END AS city
        FROM sessions LEFT JOIN users ON users.id=sessions.user_id
        WHERE check_in>=? AND check_in<? AND (?='' OR statistical_category=?) GROUP BY statistical_user_key
    )
    SELECT count(*),coalesce(sum(genre='female'),0),coalesce(sum(genre='male'),0),coalesce(sum(genre='non_binary'),0),
           coalesce(sum(nullif(country,'') IS NOT NULL),0),coalesce(sum(nullif(city,'') IS NOT NULL),0) FROM eligible""",
        (lower,upper,category,category)).fetchone()
    total,female,male,non_binary,nationality,commune=rows
    return dict(total=total,gender_female=female,gender_male=male,gender_non_binary=non_binary,
                gender_missing=total-female-male-non_binary,nationality_recorded=nationality,commune_recorded=commune)


def compare(db,period,reference,category='',regular=3):
    values=figures(db,*period,category,regular)
    previous=figures(db,*reference,category,regular)
    return dict(current=values,reference=previous,deltas={key:delta(previous[key],values[key]) for key in METRICS})


def _shift_month(day,shift):
    year,month=divmod(day.year*12+day.month-1+shift,12)
    return date(year,month+1,1)


def preset(today,kind):
    offset={'mois':1,'trimestre':3,'annee':12}.get(kind,1)
    boundary=date(today.year,((today.month-1)//3)*3+1,1) if offset==3 else date(today.year,1,1) if offset==12 else today.replace(day=1)
    prev=_shift_month(boundary,-offset)
    old=_shift_month(prev,-offset)
    return tuple(tuple(item.isoformat() for item in pair) for pair in ((prev,boundary-timedelta(days=1)),(old,prev-timedelta(days=1))))


def popularity(db,start,end,now=None):
    from booking_milestones import delays
    overview=report(db,start,end,now=now,charts=False)
    rows=[r for r in overview['rows'] if r['outcome'] not in ('Annulée','Non proposée')]
    reached={row[0] for row in db.execute("""SELECT DISTINCT w.service_id FROM waitlist_full_state w JOIN fablab_services s ON s.id=w.service_id
        WHERE s.service_date BETWEEN ? AND ? AND w.environment='production' AND w.sequence>0""",(start,end))}
    milestones={r[0]:r for r in db.execute("""SELECT m.* FROM animation_booking_milestones m JOIN fablab_services s ON s.id=m.service_id
        WHERE s.service_date BETWEEN ? AND ?""",(start,end))}
    for row in rows:
        p=row['participation']
        first,full=delays(db,row['id'],milestones[row['id']]) if row['id'] in milestones else (None,None)
        active=p['stage'] in ('ended','ongoing')
        row.update(confirmed=p['confirmed'],present=p['actual'] if active else 0,absent=p['absent'] if active else 0,
                   registered_present=p['registered_present'] if active else 0,anonymous=p['anonymous'] if active else 0,
                   historical_present=p['historical_present'] if active else 0,expected=p['expected'] if active else 0,
                   limit_reached=row['id'] in reached,fill=p['reservation_rate'],attendance=p['attendance_rate'],
                   first_booking_minutes=first,first_full_minutes=full)
    summary=overview['summary']|{key:sum(row[key] for row in rows) for key in
        ('confirmed','present','registered_present','anonymous','historical_present','expected','absent','limit_reached')}
    eligible=[row for row in rows if row['participation']['stage']=='ended' and row['capacity']]
    bookable=[row for row in rows if row['capacity']]
    summary.update(fill=ratio(sum(row['confirmed'] for row in bookable),sum(row['capacity'] for row in bookable)),
                   attendance=ratio(summary['registered_present'],summary['registered_present']+summary['absent']),
                   occupation=ratio(sum(r['present'] for r in eligible),sum(r['capacity'] for r in eligible)),
                   provisional=any(r['participation']['provisional'] or r['participation']['stage']=='ongoing'
                                   for r in rows if r['participation']['stage'] in ('ended','ongoing')))
    archived=[row for row in overview['rows'] if row['outcome'] in ('Annulée','Non proposée')]
    return {'rows':rows,'summary':summary,'archived':archived}


def category_list(db):
    return db.execute('SELECT category_key,name,active FROM user_categories ORDER BY sort_order,name').fetchall()


def register(app, api):
    from flask import redirect, render_template, request, url_for
    import csv
    import io
    from flask import Response
    from animation_program import csv_safe

    def statistical_periods(*, export=False):
        db=api['get_database']()
        categories=category_list(db)
        kind=request.args.get('preset','mois')
        a,b=preset(local_day(db),kind)
        current=(request.args.get('debut',a[0]),request.args.get('fin',a[1]))
        reference=(request.args.get('reference_debut',b[0]),request.args.get('reference_fin',b[1]))
        category=request.args.get('categorie','')
        regular=request.args.get('seuil',3,type=int)
        view=request.args.get('vue','synthese')
        if view=='benevoles' and not export:
            filters={key:request.args[key] for key in ('preset','debut','fin','reference_debut','reference_fin','categorie','seuil') if key in request.args}
            return redirect(url_for('admin_statistical_periods',vue='synthese',**filters))
        if view not in ('synthese','fidelisation','animations'):view='synthese'
        settings=dict(categories=categories,metrics=METRICS,current=current,reference=reference,category=category,regular=regular,view=view)
        try:
            if category and category not in {row[0] for row in categories}:raise ValueError('Catégorie inconnue.')
            today=local_day(db)
            if any(date.fromisoformat(end)>today for end in (current[1],reference[1])):
                raise ValueError('Les périodes doivent se terminer au plus tard aujourd’hui.')
            result=compare(db,current,reference,category,regular)
            animations=popularity(db,*current) if export or view=='animations' else None
            animation_reference=popularity(db,*reference) if view=='animations' else None
            if view=='animations':
                settings['shown']=min(len(animations['rows']),max(3,request.args.get('afficher',3,type=int)))
            from localized_formats import period_name
            settings.update(current_label=period_name(current),reference_label=period_name(reference))
        except (OverflowError,ValueError) as error:
            return render_template('activity_metrics.html',**settings,error=str(error)),400
        if export:
            buffer=io.StringIO(newline='')
            writer=csv.writer(buffer,delimiter=';')
            writer.writerow(['Indicateur',current[0]+' / '+current[1],reference[0]+' / '+reference[1],'Écart','Évolution (%)'])
            for key,label in METRICS.items():
                writer.writerow([csv_safe(label),result['current'][key],result['reference'][key],result['deltas'][key]['difference'],result['deltas'][key]['percent']])
            writer.writerow([])
            writer.writerow(['Animations — toutes catégories','Période analysée'])
            for key,label in [('animations','Animations'),('held_events','Réalisée'),('occurrences_cancelled','Annulée'),
                              ('not_offered','Non proposée'),('confirmed','Réservations confirmées'),('registered_present','Présents sur inscription'),
                              ('anonymous','Présents non inscrits'),('historical_present','Présences historiques sans détail'),
                              ('present','Présents au total'),('absent','Absences constatées'),('expected','Présences à renseigner'),
                              ('occupation','Occupation réelle (%)'),('fill','Taux de réservation (%)')]:
                writer.writerow([label,animations['summary'][key]])
            if view=='animations':
                writer.writerow([])
                writer.writerow(['Animation','Date','Capacité','Réservations','Présents','En attente','Occupation réelle (%)','État de l’animation'])
                for row in animations['rows']:
                    p=row['participation']
                    writer.writerow([csv_safe(row['title']),row['service_date'],p['capacity'],row['confirmed'],
                                     row['present'] if p['stage'] in ('ended','ongoing') else None,row['waiting'],p['occupation'],row['outcome']])
                for row in animations['archived']:
                    writer.writerow([csv_safe(row['title']),row['service_date'],row['capacity'],row['confirmed'],
                                     row['participation']['actual'],row['waiting'],None,row['outcome']])
            return Response('\ufeff'+buffer.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="bilans.csv"','Cache-Control':'private, no-store'})
        return render_template('activity_metrics.html',**settings,result=result,popularity=animations,animation_reference=animation_reference)

    @app.get('/admin/statistiques/bilans')
    def admin_statistical_periods():
        return statistical_periods()

    @app.get('/admin/statistiques/bilans.csv')
    def admin_statistical_periods_csv():
        return statistical_periods(export=True)
