"""Explicit, reviewable transitions. Only the standard MCP writer commits a change."""
from datetime import datetime, timezone
import hashlib
import hmac
import re

from flask import current_app

import animation_lifecycle as events
import resource_loans
from family_model import setting

CANCEL = 'animations.cancel'
REPORT = 'animations.reschedule'
NOTICE = 'animations.notice.read'
RETURN = 'loans.return'
RECEIPT = 'loans.receipts.read'
PAID = 'billing.payments.record'
QUOTE = 'billing.quotes.edit'
PERMISSIONS = {
    CANCEL: 'Annuler une séance entière sans supprimer les inscriptions',
    REPORT: 'Reporter une animation annulée sans transférer les inscrits',
    NOTICE: 'Préparer un message d’annulation sans adresses ni envoi',
    RETURN: 'Enregistrer un retour de matériel confirmé',
    RECEIPT: 'Relire un reçu de retour de matériel',
    PAID: 'Enregistrer un règlement intégral confirmé',
    QUOTE: 'Modifier le statut d’un devis sans émettre de facture',
}
ACTIONS = {CANCEL:'cancellations', REPORT:'reschedules', RETURN:'returns', PAID:'payments', QUOTE:'quotes'}
APPROVALS = {
    'cancellations': ('Annulation de séances', 'Ferme toutes les inscriptions sans supprimer leur historique.'),
    'reschedules': ('Reports', 'Sans date ou vers un nouveau brouillon non publié.'),
    'returns': ('Retours de matériel', 'Uniquement après une remise enregistrée.'),
    'payments': ('Encaissements', 'Facture envoyée et règlement intégral uniquement.'),
    'quotes': ('Statut des devis', 'Signature constatée, retrait de validation, annulation ou réouverture.'),
}
REQUIRES = {
    CANCEL: ('animations.read','animations.capacity'),
    REPORT: ('animations.read','animations.create'),
    NOTICE: ('animations.read',),
    RETURN: ('loans.read',), RECEIPT: ('loans.read',),
    PAID: ('billing.read',), QUOTE: ('billing.read',),
}
READS = {'animation_cancellation_draft','loan_receipt'}
QUOTE_LABELS = {'signed':'Marquer le devis comme signé', 'unsigned':'Retirer la validation du devis',
                'cancelled':'Annuler le devis', 'reopen':'Réouvrir le devis'}


def definitions(schema, identifier, key, token):
    def choice(values):
        return dict(type='string', pattern='^('+values+')$')

    def change(scope, description, fields, required, animation=False):
        args = dict(request_key=key, fields=schema(fields, required),
                    revision=dict(type='string', pattern='^[0-9a-f]{64}$'), confirm=dict(type='boolean'))
        if animation:
            args['animation_id'] = identifier
        return (scope, description+' Aperçu : request_key et arguments sans confirm ni revision. '
                'Vérifier la cible et les effets. Sur confirmation explicite, répéter à l’identique avec '
                'confirm=true et la revision reçue. Rejouer avec la même clé pour relire le résultat.',
                schema(args, ('request_key','fields','animation_id') if animation else ('request_key','fields')))

    hour = dict(type='string',pattern=r'^(?:[01][0-9]|2[0-3]):[0-5][0-9]$')
    loan = dict(kind=choice('booking|contract'), key=token, resource_uuid=token)
    number = dict(type='string',minLength=1,maxLength=100)
    return {
        'animation_cancel': change(CANCEL, 'Annuler une occurrence entière, jamais une inscription. Motif interne uniquement. Sans envoi.',
            dict(reason=dict(type='string',maxLength=500)), (), True),
        'animation_reschedule': change(REPORT, 'Animation déjà annulée. undated sans date ou dated avec service_date AAAA-MM-JJ, start_time et end_time HH:MM locales. Brouillon lié, vide.',
            dict(mode=choice('undated|dated'),service_date=dict(type='string',maxLength=10),
                 start_time=hour,end_time=hour), ('mode',), True),
        'animation_cancellation_draft': (NOTICE, 'Brouillon sans envoi ni coordonnées. Par défaut sans report. later : sans date ; date : préciser la nouvelle animation liée dans report_id.',
            schema(dict(animation_id=identifier,mode=choice('none|later|date'),report_id=identifier), ('animation_id',))),
        'loan_return': change(RETURN, 'Retour physiquement constaté uniquement. Reprendre kind, key et resource_uuid de loans_list. Aucune commande matérielle.',
            loan, tuple(loan)),
        'loan_receipt': (RECEIPT, 'Relire un retour enregistré par la référence exacte du prêt dans loans_list, sans emprunteur.',
            schema(loan, tuple(loan))),
        'billing_payment_record': change(PAID, 'Constater un règlement réellement reçu, intégral, en centimes EUR. Reprendre le dossier et la facture de billing_records. paid_at ISO 8601 avec heure et décalage explicites. Ne pas les inventer.',
            dict(record_id=identifier,invoice_number=number,amount_cents=dict(type='integer',minimum=1,maximum=10**12),
                 paid_at=dict(type='string',maxLength=40)), ('record_id','invoice_number','amount_cents','paid_at')),
        'billing_quote_status': change(QUOTE, 'Dossier et devis exacts de billing_records. signed : signature déjà obtenue ; unsigned : retirer la validation ; cancelled : annuler ; reopen : rétablir. Pas de signature électronique, facture ni envoi.',
            dict(record_id=identifier,quote_number=number,action=choice('signed|unsigned|cancelled|reopen')),
            ('record_id','quote_number','action')),
    }


def guard(db, client, action, fields):
    """Also check the conditional contract entitlement on replays and approvals."""
    from app import load_modules
    from openfablab_mcp import permits, Refused
    import mcp_238
    modules = load_modules(db)
    rights = [action, *REQUIRES[action]]
    if action in (RETURN, RECEIPT):
        contract = fields['kind']=='contract'
        if contract:
            rights.append('billing.read')
        if not modules['rentals' if contract else 'resources']:
            raise Refused('PERMISSION','Ce module est désactivé.')
    if not all(permits(client,k) and mcp_238.enabled(k,modules) for k in rights):
        raise Refused('PERMISSION','Droits insuffisants.')


def revision(client, action, args, state, approval):
    # The opaque preview is bound to the exact intent, not just an updated_at field.
    from openfablab_mcp import dump
    payload = dump(['preview-240',client['id'],action,args['request_key'],args['fields'],state,approval])
    secret = current_app.secret_key
    return hmac.digest(secret.encode() if isinstance(secret,str) else secret,payload.encode(),'sha256').hex()


def fingerprint(*items):
    from openfablab_mcp import dump
    return hashlib.sha256(dump(items).encode()).hexdigest()


def preview(db, client, action, args, state, approval):
    from openfablab_mcp import Refused
    expected = revision(client,action,args,state,approval)
    if not args.get('confirm'):
        if 'revision' in args:
            raise Refused('INTENT','La confirmation explicite est requise.')
        return dict(status='preview', revision=expected, approval_required=approval,
                    effects={k:v for k,v in state.items() if k!='revision'})
    if not hmac.compare_digest(args.get('revision',''),expected):
        raise Refused('SOURCE_CHANGED','Reprenez l’aperçu avec les données actuelles et la même cible.')
    return None

def occurrence(db, action, sid, fields, parser):
    import openfablab_mcp as mcp
    from app import load_modules
    row = mcp.service_row(db,sid)
    frozen = events.cancellation(db,sid)
    state = dict(animation_id=sid,title=row['title'],date=row['service_date'],start=row['start_time'],
                 end=row['end_time'],timezone=setting(db,'structure_timezone','Europe/Paris'))
    snapshot = mcp.snapshot(db,sid)
    if action==CANCEL:
        if frozen:
            raise mcp.Refused('CANCELLED','Cette animation est déjà annulée.')
        # Freeze the selection, including identity changes at constant headcount.
        bookings = [tuple(r) for r in db.execute("""SELECT external_uuid,status,group_uuid,slot_uuid,user_id,updated_at,is_present
            FROM animation_bookings WHERE service_id=? ORDER BY external_uuid""",(sid,))]
        counts = events.cancellation_counts(db,sid)
        state.update(confirmed=counts[0],waiting=counts[1],offers=sum(b[1]=='offer_pending' for b in bookings),
                     effect='cancel',admissions=False,send=False,revision=fingerprint(snapshot,bookings))
        return state
    if not frozen:
        raise mcp.Refused('NOT_CANCELLED','Annulez d’abord la séance concernée.')
    reports = [tuple(r) for r in db.execute('SELECT id,service_id,created_at FROM animation_reschedules WHERE original_id=? ORDER BY id',(sid,))]
    state.update(effect=fields['mode'],published=False,transferred=0,
                 revision=fingerprint(snapshot,reports,load_modules(db)['public_reservations']))
    if fields['mode']=='undated':
        if len(fields)!=1:
            raise mcp.Refused('INVALID_ARGUMENT','Ne donnez pas de date pour un report sans date.')
        if any(r[1] is None for r in reports):
            raise mcp.Refused('DUPLICATE','Un report sans date existe déjà.')
    else:
        if not all(k in fields for k in ('service_date','start_time','end_time')):
            raise mcp.Refused('MISSING_FIELDS','Précisez la date, le début et la fin du nouveau créneau.')
        values = mcp.duplicate_candidate(db,sid,fields,parser)
        overlaps, duplicate = mcp.conflicts(db,values,sid)
        if duplicate:
            raise mcp.Refused('DUPLICATE','Cette séance existe déjà.',animation_id=duplicate)
        state.update(new_date=values['service_date'],new_start=values['start_time'],new_end=values['end_time'],
                     overlaps=overlaps)
    return state


def draft(db, args):
    from openfablab_mcp import service_row, Refused
    sid = args['animation_id']
    row = service_row(db,sid)
    if not events.cancellation(db,sid):
        raise Refused('NOT_CANCELLED','Le message concerne uniquement une séance annulée.')
    mode = args.get('mode','none')
    if (mode=='date') != ('report_id' in args):
        raise Refused('INVALID_ARGUMENT','Indiquez précisément la séance liée pour une nouvelle date.')
    report = None
    if mode=='date':
        report = db.execute("""SELECT s.service_date,s.start_time FROM animation_reschedules r
            JOIN fablab_services s ON s.id=r.service_id AND s.service_type='animation'
            WHERE r.original_id=? AND r.service_id=? AND NOT EXISTS
            (SELECT 1 FROM animation_cancellations WHERE service_id=r.service_id)""",(sid,args['report_id'])).fetchone()
        if not report or not report['start_time']:
            raise Refused('SELECTION','Choisissez un report daté, lié et non annulé.')
    contacts, missing = events.notice_contacts(db,sid)
    subject, body = events.notice_text(row,setting(db,'structure_name',''),mode,report)
    return dict(animation_id=sid,subject=subject,body=body,sent=False,unique_contacts=len(contacts),
                missing_addresses=len(missing),covered={k:sum(c[k] for c in contacts)
                for k in ('confirmed','waitlisted','offer_pending')})


def loan(db, fields, receipt=False):
    from openfablab_mcp import Refused
    found = [r for r in resource_loans.operations(db) if r['kind']==fields['kind'] and r['key']==fields['key']]
    if len(found)!=1 or found[0]['resource_uuid']!=fields['resource_uuid']:
        raise Refused('SELECTION','Vérifiez la référence du prêt et la ressource.')
    row = found[0]
    if not row['handed_over_at']:
        raise Refused('NO_HANDOVER','Aucune remise enregistrée.')
    if receipt and not row['returned_at']:
        raise Refused('NOT_RETURNED','Aucun retour enregistré.')
    if not receipt and row['returned_at']:
        raise Refused('ALREADY_RETURNED','Le retour est déjà enregistré.')
    if not receipt:
        resource_loans.check_return_time(row,datetime.now(timezone.utc))
    result = dict(fields,title=row['name'],handed_over_at=row['handed_over_at'],due=row['due'],
                  returned_at=row['returned_at'])
    if receipt:
        return result
    return dict(result,effect='return',revision=fingerprint(row))


def read(db, client, name, args):
    if name=='loan_receipt':
        guard(db,client,RECEIPT,args)
        return loan(db,args,True)
    return draft(db,args)

def dossier(db, action, fields, execute=False):
    from app import load_modules
    from billing import transition, status_label
    from statistics_quality import local_zone
    from openfablab_mcp import Refused
    row = db.execute('SELECT * FROM billing_records WHERE id=?',(fields['record_id'],)).fetchone()
    number = 'invoice_number' if action==PAID else 'quote_number'
    if not row or not fields[number].strip() or row[number]!=fields[number]:
        raise Refused('SELECTION','Vérifiez le dossier et le numéro du document.')
    if not load_modules(db)['rentals' if row['billing_type']=='rental' else 'booking_slots']:
        raise Refused('PERMISSION','Ce module est désactivé.')
    now = datetime.now(timezone.utc)
    state = dict(record_id=row['id'],title=row[number],amount_cents=row['amount_cents'],currency='EUR',
                 previous=status_label(dict(row)),revision=fingerprint(dict(row)))
    stamp = None
    if action==PAID:
        if fields['amount_cents']!=row['amount_cents']:
            raise Refused('AMOUNT','Le règlement doit couvrir exactement la facture en centimes.')
        if row['quote_cancelled_at'] or not row['quote_signed_at'] or not row['invoice_sent_at'] or not row['invoice_date']:
            raise Refused('STATE','Une facture valide et envoyée est nécessaire.')
        try:
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:0[0-9]|1[0-4]):[0-5][0-9])',fields['paid_at']):
                raise ValueError
            instant = datetime.fromisoformat(fields['paid_at'].replace('Z','+00:00'))
            sent = datetime.fromisoformat(row['invoice_sent_at'].replace('Z','+00:00'))
            local = instant.astimezone(local_zone(db))
            if not sent.tzinfo or not sent<=instant<=now or local.date().isoformat()<row['invoice_date']:
                raise ValueError
            stamp = instant.astimezone(timezone.utc).isoformat()
        except (ValueError,TypeError,OverflowError):
            raise Refused('DATE','Horodatage réel avec fuseau requis, entre l’envoi et maintenant.') from None
        state.update(invoice_number=row[number],paid_at=stamp,local_payment=local.isoformat())
        change = 'paid'
    else:
        if row['invoice_number'] or row['invoice_sent_at'] or row['paid_at']:
            raise Refused('INVOICED','Ce dossier est déjà facturé.')
        change = fields['action']
        if change in ('cancelled','unsigned') and row['handed_over_at']:
            raise Refused('DEPENDENCIES','La remise du matériel est déjà enregistrée. Vérifiez le contrat.')
        state.update(quote_number=row[number])
    updated = transition(db,row,change,now.isoformat(),paid_at=stamp,apply=execute)
    state.update(effect=change,result=status_label(updated))
    if execute:
        state.pop('revision')
    return state


def checked(db, client, action, sid, fields, save, parser, execute=False):
    """Called under the MCP transaction, both initially and at decision time."""
    import openfablab_mcp as mcp
    guard(db,client,action,fields)
    try:
        if action in (PAID,QUOTE):
            return dossier(db,action,fields,execute)
        if action==RETURN:
            if not execute:
                return loan(db,fields)
            if not resource_loans.transition(db,fields['kind'],fields['key'],'return','admin'):
                raise mcp.Refused('ALREADY_RETURNED','Ce retour est déjà enregistré.')
            return loan(db,fields,True)
        if not execute:
            return occurrence(db,action,sid,fields,parser)
        if action==CANCEL:
            source = mcp.service_row(db,sid)
            if not events.cancel(db,sid,'admin',fields.get('reason',''),source['updated_at'],client_id=client['id']):
                raise mcp.Refused('CANCELLED','Cette animation est déjà annulée.')
            closed = events.cancellation(db,sid)
            return dict(animation_id=sid,cancelled=True,cancelled_at=closed['cancelled_at'],
                        confirmed=closed['confirmed'],waiting=closed['waiting'],sent=False)
        if action==REPORT:
            from animation_program import duplicate
            new_id = None
            if fields['mode']=='undated':
                events.link_report(db,sid)
            else:
                new_id = duplicate(db,sid,fields,save)
            return dict(animation_id=sid,new_animation_id=new_id,published=False,transferred=0)
        raise mcp.Refused('PERMISSION','Opération inconnue.')
    except mcp.Refused:
        raise
    except (ValueError,OverflowError) as error:
        raise mcp.Refused('RULE',str(error)) from None
