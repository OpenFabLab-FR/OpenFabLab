"""Pure grouping of existing booking rows; never changes business state."""
from i18n import native as __ui_native__
from collections import OrderedDict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from family_model import age


ACCOUNT_COLUMNS = """u.id AS account_id, u.first_name AS account_first_name,
    u.last_name AS account_last_name, u.birth_year AS account_birth_year,
    u.birth_date AS account_birth_date"""


# Same persisted administrative decision for Gestion, the two exports and MCP.
CAPACITY_MARKER = """EXISTS(SELECT 1 FROM reservation_actions x
    WHERE x.booking_uuid=b.external_uuid AND x.action='confirm_capacity_override') AS exceptional"""


def demographics(booking, service_date, zone='Europe/Paris'):
    """Project the participant for display/export, not the original booking data."""
    result = dict(booking)
    day = datetime.fromisoformat(service_date).date()
    if result.get('starts_at'):
        day = datetime.fromisoformat(result['starts_at']).astimezone(ZoneInfo(zone)).date()
    if result.get('account_id') is not None:
        for key in ('first_name','last_name','birth_year'):
            result[key] = result['account_'+key]
        born = result['account_birth_date']
    else:
        born = result.get('guest_birth_date') if not result.get('user_id') else None
    if born:
        result['birth_year'] = int(born[:4])
    result['age_at_event'] = age({'birth_date':born,'birth_year':result['birth_year']},day)
    result['age_precise'] = bool(born)
    result['age_year'] = day.year
    return result


def sections(bookings, reservation_status, now=None):
    groups = {key:OrderedDict() for key in ('confirmed','offer_pending','waitlisted','closed')}
    offers = OrderedDict()
    current=now or datetime.now(timezone.utc)
    for booking in bookings:
        status=reservation_status(booking)
        key=status if status in groups else 'closed'
        request=booking.get('group_uuid') or booking['external_uuid']
        groups[key].setdefault(request,[]).append(booking)
        expiry=booking.get('offer_expires_at')
        if status=='offer_pending' and expiry and datetime.fromisoformat(expiry.replace('Z','+00:00'))>current:
            offer=offers.setdefault((request,expiry),dict(count=0,expires=expiry))
            offer['count']+=1
    labels=(__ui_native__('Participants confirmés'),__ui_native__('Places proposées, en attente de réponse'),__ui_native__('Liste d’attente'),__ui_native__('Inscriptions annulées, refusées et expirées'))
    result=[dict(key=key,label=label,closed=key=='closed',groups=list(value.values()),
                 count=sum(map(len,value.values()))) for (key,value),label in zip(groups.items(),labels)]
    return result,list(offers.values())
