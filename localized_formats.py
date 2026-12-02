"""Presentation only: no locale-dependent storage, calculations or identifiers."""
from datetime import date,datetime
from calendar import monthrange
from decimal import Decimal
from i18n import language

MONTHS={
 'en':'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(),
 'es':'ene feb mar abr may jun jul ago sep oct nov dic'.split(),
}

def day(value,code=None):
    code=code or language()
    try:parsed=value if isinstance(value,date) else date.fromisoformat(value)
    except (ValueError,TypeError):return value
    if code=='fr':return parsed.strftime('%d/%m/%Y')
    if code in MONTHS:return str(parsed.day)+' '+MONTHS[code][parsed.month-1]+' '+str(parsed.year)
    return f'{parsed.day}.{parsed.month}.{parsed.year}'

def timestamp(value,code=None):
    code=code or language()
    join={'fr':' à ','en':' at ','de':' um ','es':' a las ','fi':' klo '}.get(code,' ')
    return day(value.date(),code)+join+value.strftime('%H:%M')

def calendar_moment(value, zone):
    """Local schedule values are wall time; aware booking instants are converted once."""
    if not value:return None
    try:parsed=datetime.fromisoformat(value)
    except (ValueError,TypeError):return None
    return parsed.replace(tzinfo=zone) if parsed.tzinfo is None else parsed.astimezone(zone)

def event_display(value, zone):
    """A calendar date is not an instant; do not turn it into a UTC midnight."""
    if not value:return ''
    if len(value)==10:return day(value)
    parsed=calendar_moment(value,zone)
    return timestamp(parsed) if parsed else value

def decimal(value,places=2,code=None):
    code=code or language()
    result=format(Decimal(value),'.'+str(places)+'f')
    return result if code=='en' else result.replace('.',',')

def statistical_number(value,code=None):
    code=code or language()
    text=format(value,',.2f').rstrip('0').rstrip('.')
    if code=='en':return text
    sep='.' if code in ('de','es') else '\u202f'
    return text.replace(',','|').replace('.',',').replace('|',sep)

LONG_MONTHS={
    'fr':'Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre'.split(),
    'en':'January February March April May June July August September October November December'.split(),
    'de':'Januar Februar März April Mai Juni Juli August September Oktober November Dezember'.split(),
    'es':'Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre'.split(),
    'fi':'Tammikuu Helmikuu Maaliskuu Huhtikuu Toukokuu Kesäkuu Heinäkuu Elokuu Syyskuu Lokakuu Marraskuu Joulukuu'.split(),
}

def period_name(period,code=None):
    code=code or language()
    start,end=map(date.fromisoformat,period)
    if start.year==end.year and start.day==1 and end.day==monthrange(end.year,end.month)[1]:
        if start.month==end.month:
            return f'{LONG_MONTHS[code][start.month-1]} {start.year}'
        if start.month==1 and end.month==12:
            return str(start.year)
        if start.month in (1,4,7,10) and end.month-start.month==2:
            number=(start.month+2)//3
            prefix={'fr':f'T{number}','en':f'Q{number}','de':f'{number}. Quartal','es':f'T{number}','fi':f'{number}. neljännes'}[code]
            return f'{prefix} {start.year}'
    return day(start,code)+' – '+day(end,code)

def minutes_label(value):
    minutes=max(0,int(value or 0))
    hours,tail=divmod(minutes,60)
    return ' '.join(filter(None,(statistical_number(hours)+'\u00a0h' if hours else '',
        statistical_number(tail)+'\u00a0min' if tail or not hours else '')))
