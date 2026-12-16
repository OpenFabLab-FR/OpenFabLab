"""Civil dates are not UTC instants. Invoice cohorts are not cash flows."""
from datetime import datetime, date, timezone
from statistics_quality import local_zone

MILESTONES = ('quote_date','quote_signed_at','quote_cancelled_at','activity_date',
              'rental_end_date','invoice_date','invoice_sent_at','paid_at',
              'reminder_one_at','reminder_two_at')


def civil(value, zone):
    if not value:return None
    stamp=datetime.fromisoformat(value)
    return (stamp.astimezone(zone) if stamp.tzinfo else stamp).date()


def dossier_years(record, zone):
    dates={k:civil(record[k],zone) for k in MILESTONES if record[k]}
    result={str(d.year) for d in dates.values()}
    if dates.get('rental_end_date') and dates.get('activity_date'):
        result.update(str(y) for y in range(dates['activity_date'].year,dates['rental_end_date'].year+1))
    return result


def accounting(db,start,end):
    """Cents; outstanding is assessed at period end, cash by payment day."""
    zone=local_zone(db)
    totals=dict(invoices=0,billed=0,settled=0,cash=0)
    for r in db.execute("""SELECT amount_cents,invoice_date,paid_at FROM billing_records
          WHERE invoice_number IS NOT NULL AND quote_cancelled_at IS NULL"""):
        payment=civil(r['paid_at'],zone)
        paid=payment.isoformat() if payment else None
        if paid and start<=paid<=end:totals['cash']+=r['amount_cents']
        if r['invoice_date'] and start<=r['invoice_date']<=end:
            totals['invoices']+=1
            totals['billed']+=r['amount_cents']
            if paid and paid<=end:totals['settled']+=r['amount_cents']
    return totals


def duration_years(sessions,zone):
    """Closed sessions only. Split on local Jan 1; subtract in UTC, even on DST days."""
    from collections import Counter
    result=Counter()
    for item in sessions:
        if not item['duration_seconds']:continue
        left,right=item['check_in'],item['check_out']
        year=item['year']
        while right.astimezone(zone).year>year:
            boundary=datetime(year+1,1,1,tzinfo=zone).astimezone(timezone.utc)
            result[year]+=(boundary-left).total_seconds()
            year+=1
            left=boundary
        if right>left:result[year]+=(right-left).total_seconds()
    return result
