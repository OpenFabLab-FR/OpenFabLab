"""Use the existing annual report storage. Only section switches are new."""
from datetime import date

from family_model import local_day, setting

LABELS={'frequency':'Fréquentation et publics','animations':'Animations et activités','territory':'Rayonnement territorial',
        'support':'Accompagnements','billing':'Facturation et recettes'}


def options(db, year, modules):
    available={'frequency':True,'animations':modules['activities'],'territory':True,
               'support':modules['activities'] and modules['accompaniments'],'billing':modules['billing']}
    stored=setting(db,'annual_report_sections_'+str(year),None)
    chosen=set(stored.split(',')) if stored is not None else set(LABELS)-{'billing'}
    return {key:key in chosen for key in LABELS if available[key]}


def select_sections(db, year, modules, values):
    # Keep preferences for temporarily disabled modules.
    stored=setting(db,'annual_report_sections_'+str(year),None)
    chosen=set(stored.split(',')) if stored is not None else set(LABELS)-{'billing'}
    return ','.join(key for key in LABELS if key in (values if key in options(db,year,modules) else chosen))


def build(db, statistics, year, active):
    from activity_metrics import figures
    from animation_attendance import period_observations, ratio
    from report_territory import protected_map
    first,last=date(year,1,1),min(local_day(db),date(year,12,31))
    result={'active':active,'territory':None,'sections':{}}
    if first>last:return result
    start,end=first.isoformat(),last.isoformat()
    if active.get('frequency'):
        from i18n import report_number, t
        values=figures(db,start,end)
        hours, minutes = divmod(values['presence_minutes'], 60)
        duration=t('{0} h {1} min',report_number(hours),f'{minutes:02d}') if hours else t('{0} min',report_number(minutes))
        result['sections']['frequency']=[
            ('Passages identifiés',values['identified']),('Visiteurs anonymes',values['anonymous']),
            ('Passages totaux',values['total_visits']),('Usagers uniques',values['people']),
            ('Nouveaux comptes',values['new_accounts']),('Temps de présence',duration)]
    if active.get('animations'):
        ended=[row for row in period_observations(db,start,end,with_capacity=True).values() if row['stage']=='ended']
        known=[row for row in ended if row['capacity'] and (row['actual'] or not row['provisional'])]
        occupation=ratio(sum(row['actual'] for row in known),sum(row['capacity'] for row in known))
        observed=sum(row['actual']>0 for row in ended)
        from animation_lifecycle import unoffered_ids
        drafts=unoffered_ids(db)
        period=db.execute("""SELECT s.id,x.confirmed FROM fablab_services s
            LEFT JOIN animation_reservation_config c ON c.service_id=s.id
            LEFT JOIN animation_cancellations x ON x.service_id=s.id
            WHERE s.service_type='animation' AND s.service_date BETWEEN ? AND ?
            AND (c.environment='production' OR c.environment IS NULL)""",(start,end)).fetchall()
        cancelled=[r['confirmed'] for r in period if r['confirmed'] is not None]
        result['sections']['animations']=[
            ('Animations passées selon le calendrier',len(ended)),('Réalisée',observed),
            ('Annulée',len(cancelled)),('Confirmées à l’annulation',sum(cancelled)),
            ('Non proposée',sum(r['id'] in drafts for r in period)),
            ('Réservations confirmées',sum(row['confirmed'] for row in ended)),
            ('Participations renseignées',sum(row['actual'] for row in ended))]
        if occupation is not None:result['sections']['animations'].append(('Occupation réelle',f'{occupation:g} %'))
    if active.get('territory'):
        result['territory']=protected_map(db,statistics['coverage'],year)
    if active.get('support'):
        from accompaniments_reporting import dashboard
        data=dashboard(db,start,end)['counts']
        if data['exchanges']:
            result['sections']['support']=[(label,data[key]) for key,label in (
                ('structures','Structures accompagnées'),('businesses','Entreprises accompagnées'),
                ('received','Sollicitations reçues'),('helped','Projets accompagnés'))]
        else:
            result['sections']['support']=[('Aucune donnée d’accompagnement renseignée sur cette période.',None)]
    if active.get('billing'):
        from reporting_years import accounting
        amounts=accounting(db,start,end)
        from billing import money
        if amounts['invoices']:
            total,paid=amounts['billed'],amounts['settled']
            result['sections']['billing']=[(label,money(amount)) for label,amount in (
                ('Montant des factures de la période',total),('Encaissé sur ces factures à la fin de la période',paid),
                ('Restant à encaisser sur ces factures à la fin de la période',total-paid))]
        if amounts['invoices'] or amounts['cash']:
            result['sections'].setdefault('billing',[]).append(('Encaissements de la période, toutes factures',money(amounts['cash'])))
    return result
