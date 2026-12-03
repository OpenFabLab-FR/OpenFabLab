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
        values=figures(db,start,end)
        result['sections']['frequency']=[
            ('Passages identifiés',values['identified']),('Visiteurs anonymes',values['anonymous']),
            ('Passages totaux',values['total_visits']),('Usagers uniques',values['people']),
            ('Nouveaux comptes',values['new_accounts']),('Durée de présence enregistrée (min)',values['presence_minutes'])]
    if active.get('animations'):
        ended=[row for row in period_observations(db,start,end,with_capacity=True).values() if row['stage']=='ended']
        known=[row for row in ended if row['capacity'] and (row['actual'] or not row['provisional'])]
        occupation=ratio(sum(row['actual'] for row in known),sum(row['capacity'] for row in known))
        observed=sum(row['actual']>0 for row in ended)
        result['sections']['animations']=[
            ('Animations passées selon le calendrier',len(ended)),('Animations avec présence constatée',observed),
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
    if active.get('billing'):
        row=db.execute("""SELECT count(*),coalesce(sum(amount_cents),0),
            coalesce(sum(CASE WHEN date(paid_at)<=? THEN amount_cents ELSE 0 END),0)
            FROM billing_records WHERE invoice_number IS NOT NULL AND quote_cancelled_at IS NULL
            AND invoice_date BETWEEN ? AND ?""",(end,start,end)).fetchone()
        if row[0]:
            from billing import money
            total,paid=row[1],row[2]
            result['sections']['billing']=[(label,money(amount)) for label,amount in (
                ('Montant des factures de la période',total),('Encaissé sur ces factures à la fin de la période',paid),
                ('Restant à encaisser sur ces factures à la fin de la période',total-paid))]
    return result
