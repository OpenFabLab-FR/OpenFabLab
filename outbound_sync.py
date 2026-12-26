"""Authenticated outbound-only relay. Idle polls never rebuild the catalogue."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import logging
import sqlite3
import time
import urllib.error
import urllib.request
import family_model as family
import outbound_actions as actions
from reservations_sync import WordPressClient, PRIVATE_API, signed_headers, load_sync_secret


class OutboundClient(WordPressClient):
    def __init__(self,site_url,secret,transport=None):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs): return None
        super().__init__(site_url,secret,transport or urllib.request.build_opener(NoRedirect()).open)

    def post(self, route, payload):
        rest_route='/openfablab/v1'+route
        body=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
        headers=signed_headers(self.secret,'POST',rest_route,body)
        request=urllib.request.Request(self.site_url+PRIVATE_API+route,data=body,headers=headers,method='POST')
        try:
            response=self.transport(request,timeout=10)
        except urllib.error.HTTPError as error:
            response=error
        with response:
            raw=response.read(1_000_001)
            status=response.status
            stamp=response.headers.get('X-OpenFabLab-Response-Timestamp','')
            nonce=response.headers.get('X-OpenFabLab-Response-Nonce','')
            signature=response.headers.get('X-OpenFabLab-Response-Signature','')
        if len(raw)>1_000_000 or not stamp.isdigit() or abs(time.time()-int(stamp))>300 or nonce!=headers['X-OpenFabLab-Nonce']:
            raise ValueError('Réponse WordPress non authentifiée. Vérifiez les versions et la connexion.')
        canonical=f'response/v1\n{stamp}\n{nonce}\n{rest_route}\n{status}\n{hashlib.sha256(raw).hexdigest()}'
        expected=hmac.new(self.secret,canonical.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected,signature):
            raise ValueError('Réponse WordPress non authentifiée. Vérifiez les versions et la connexion.')
        result=json.loads(raw)
        if not isinstance(result,dict) or not 200<=status<300:
            raise ValueError('Échange WordPress refusé. Vérifiez la connexion dans les réglages.')
        return result


def negotiate(client, environment):
    value=client.post('/sync/capabilities',{'environment':environment})
    if value.get('protocol_version')!=4 or value.get('relay_revision')!=3 or value.get('outbound_actions_v1') is not True:
        raise ValueError('OpenFabLab et son plugin doivent être compatibles avec le protocole 4, révision 3. Aucune demande n’a été confirmée.')
    if any(key in value and type(value[key]) is not bool for key in ('animation_cancellation_v1','waitlist_limits_v1','publication_visibility_v1','public_calendar_v1','public_machines_v1','participant_calendar_v1','public_resources_details_v1','public_display_options_v1','public_calendar_history_v1','resource_availability_v1','resource_unavailable_v1','resource_profile_v1')):
        raise ValueError('La capacité de liste d’attente annoncée par WordPress est incompatible. Aucun nouveau catalogue n’a été envoyé.')
    if value.get('publication_visibility_v1') is True and value.get('waitlist_limits_v1') is not True:
        raise ValueError('Les capacités de publication annoncées par WordPress sont incohérentes. Aucun catalogue n’a été envoyé.')
    return value


def catalogue(db, database_path, site_url, client=None, environments=actions.ENVIRONMENTS, force=True):
    from runtime_policy import external_allowed
    if not external_allowed(database_path): return {'configured':False,'isolated':True,'imported':0}
    secret=load_sync_secret(database_path)
    if not secret or not site_url: return {'configured':False,'imported':0}
    validated=OutboundClient(site_url,secret)
    client=client or validated
    errors=[]
    for env in environments:
        if env not in actions.ENVIRONMENTS: raise ValueError('Environnement invalide.')
        stamp=datetime.now(timezone.utc).isoformat(timespec='seconds')
        if not force:
            from reservations_sync import sync_interval_seconds
            prior=db.execute('SELECT catalogue_at FROM wordpress_relay_state WHERE environment=?',(env,)).fetchone()
            if prior and prior[0] and (datetime.now(timezone.utc)-datetime.fromisoformat(prior[0])).total_seconds()<sync_interval_seconds(family.setting(db,'reservation_sync_interval_minutes','1')):
                # Don't wait out the refresh interval (or forget a cancellation
                # committed while the previous catalogue was in transit).
                if not db.execute("""SELECT 1 FROM animation_cancellations x
                        JOIN animation_reservation_config c USING(service_id)
                        WHERE c.environment=? AND x.was_public=1
                        AND julianday(x.cancelled_at)>=julianday(?) LIMIT 1""",(env,prior[0])).fetchone():
                    continue
        try:
            capabilities=negotiate(client,env)
            notices=capabilities.get('animation_cancellation_v1') is True
            from runtime_policy import storage_guard
            with storage_guard(database_path):
                public=actions.public_catalogue(db,env,include_information=capabilities.get('animation_information_v1') is True,include_limits=capabilities.get('waitlist_limits_v1') is True,include_publication=capabilities.get('publication_visibility_v1') is True,include_cancelled=notices)
                extended=None
                if capabilities.get('public_calendar_v1') is True or capabilities.get('public_machines_v1') is True:
                    from public_snapshot import build
                    extended=build(db,env,capabilities.get('public_calendar_v1') is True,capabilities.get('public_machines_v1') is True,details=capabilities.get('public_resources_details_v1') is True,display_options=capabilities.get('public_display_options_v1') is True,history=capabilities.get('public_calendar_history_v1') is True,availability=capabilities.get('resource_availability_v1') is True,unavailable=capabilities.get('resource_unavailable_v1') is True,profiles=capabilities.get('resource_profile_v1') is True,include_cancelled=notices)
            payload={'environment':env,'animations':public,'protocol_version':4,'relay_revision':3}
            if extended is not None:payload['public_data']=extended
            result=client.post('/outbound/catalogue',payload)
            if result.get('ok') is not True: raise ValueError('Catalogue refusé.')
            with actions.transaction(db):
                db.execute('INSERT INTO app_settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',('reservation_participant_calendar_'+env,'1' if capabilities.get('participant_calendar_v1') is True else '0'))
            with actions.transaction(db):
                db.execute('INSERT INTO wordpress_relay_state(environment,catalogue_at,catalogue_count,last_error) VALUES(?,?,?,NULL) ON CONFLICT(environment) DO UPDATE SET catalogue_at=excluded.catalogue_at,catalogue_count=excluded.catalogue_count,last_error=NULL',(env,stamp,len(public)))
                for key,value in [('reservation_protocol_'+env,'4'),('reservation_plugin_'+env,result.get('plugin_version','2.8.2')),('reservation_outbound_ready_'+env,'1')]:
                    db.execute('INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
                from reservation_notifications import sync_episode
                sync_episode(db,env,'catalogue',False)
                db.execute("INSERT INTO reservation_sync_state(environment,cursor,last_attempt_at,last_success_at,last_error) VALUES(?,'',?,?,NULL) ON CONFLICT(environment) DO UPDATE SET last_attempt_at=excluded.last_attempt_at,last_success_at=excluded.last_success_at,last_error=NULL",(env,stamp,stamp))
        except (OSError,ValueError,sqlite3.Error) as error:
            db.rollback()
            message='Connexion sortante non vérifiée. Vérifiez les versions, HTTPS et le secret partagé.'
            with actions.transaction(db):
                from reservation_notifications import sync_episode
                sync_episode(db,env,'catalogue',True,critical=isinstance(error,ValueError))
                db.execute('INSERT INTO wordpress_relay_state(environment,last_error) VALUES(?,?) ON CONFLICT(environment) DO UPDATE SET last_error=excluded.last_error',(env,message))
                db.execute("INSERT INTO app_settings(key,value) VALUES(?,'0') ON CONFLICT(key) DO UPDATE SET value='0'",('reservation_outbound_ready_'+env,))
                db.execute("INSERT INTO reservation_sync_state(environment,cursor,last_attempt_at,last_error_at,last_error) VALUES(?,'',?,?,?) ON CONFLICT(environment) DO UPDATE SET last_attempt_at=excluded.last_attempt_at,last_error_at=excluded.last_error_at,last_error=excluded.last_error",(env,stamp,stamp,message))
            errors.append({'environment':env,'error':message})
    return {'configured':True,'imported':0,'errors':errors,'notifications':[],'rejected':[]}


def poll(db, database_path, site_url, client=None, environments=actions.ENVIRONMENTS, *, interactive=False):
    from runtime_policy import external_allowed
    if not external_allowed(database_path): return {'isolated':True,'processed':0}
    secret=load_sync_secret(database_path)
    if not secret or not site_url: return {'configured':False,'processed':0}
    client=client or OutboundClient(site_url,secret)
    processed=0;errors=[];probes=[]
    for env in environments:
        if env not in actions.ENVIRONMENTS: raise ValueError('Environnement invalide.')
        try:
            count,supported=_poll_environment(db,database_path,client,env,secret,interactive=interactive)
            processed+=count
            if supported:probes.append(env)
            if interactive and count==0:continue
            with actions.transaction(db):
                from reservation_notifications import sync_episode
                sync_episode(db,env,'poll',False)
        except (OSError,ValueError,sqlite3.Error) as error:
            db.rollback()
            message='Demandes non relevées ou résultats non acquittés. La connexion sera réessayée, sans nouvelle attribution de places.'
            with actions.transaction(db):
                from reservation_notifications import sync_episode
                sync_episode(db,env,'poll',True,critical=isinstance(error,ValueError))
                db.execute('INSERT INTO wordpress_relay_state(environment,last_error) VALUES(?,?) ON CONFLICT(environment) DO UPDATE SET last_error=excluded.last_error',(env,message))
            errors.append({'environment':env,'error':message})
    return {'configured':True,'processed':processed,'errors':errors,'interactive':probes}


def _poll_environment(db,database_path,client,env,secret,*,interactive=False):
    # An idle cycle needs only technical state, never accounts or a catalogue.
    payload={'environment':env,'protocol_version':4,'relay_revision':3}
    import os
    if (family.setting(db,'online_accounts_enabled')=='1' and family.setting(db,'module_users','1')=='1' and family.setting(db,'online_relay_environment','production')==env
            and os.environ.get('OPENFABLAB_ONLINE_ENVIRONMENT','production')==env):
        payload['account_portal_v1']=True
        payload['account_bootstrap_v1']=True
        payload['account_signup']=family.setting(db,'online_signup_enabled')=='1'
    if interactive:
        if 'account_portal_v1' not in payload:return 0,False
        payload['interactive_only']=True
    value=client.post('/outbound/poll',payload)
    if value.get('protocol_version')!=4 or value.get('relay_revision')!=3 or value.get('outbound_actions_v1') is not True:
        raise ValueError('Plugin incompatible : aucune action traitée.')
    supported=('account_portal_v1' in payload and value.get('interactive_probe_v1') is True)
    if interactive and supported and value.get('idle') is True:return 0,True
    envelopes=value.get('actions',[])
    if not isinstance(envelopes,list) or len(envelopes)>20: raise ValueError('File WordPress invalide.')
    queue=value.get('queue',{})
    if not isinstance(queue,dict):raise ValueError('État WordPress invalide.')
    counts=[queue.get(key,0) for key in ('pending','processing','failed','retrying')]
    if any(type(count) is not int or not 0<=count<=100000 for count in counts):raise ValueError('État WordPress invalide.')
    with actions.transaction(db):
        db.execute('INSERT INTO wordpress_relay_state(environment,polled_at,pending,processing,failed,retrying,last_error) VALUES(?,?,?,?,?,?,NULL) ON CONFLICT(environment) DO UPDATE SET polled_at=excluded.polled_at,pending=excluded.pending,processing=excluded.processing,failed=excluded.failed,retrying=excluded.retrying,last_error=NULL',(env,datetime.now(timezone.utc).isoformat(),*counts))
    results=[]
    for envelope in envelopes:
        from runtime_policy import storage_guard
        with storage_guard(database_path):
            result=actions.process_action(db,envelope,env,secret)
        results.append({'id':envelope['id'],'hash':envelope['hash'],'lease':envelope.get('lease'),'result':result})
    if results:
        ack=client.post('/outbound/results',{'environment':env,'protocol_version':4,'relay_revision':3,'results':results})
        if ack.get('acknowledged')!=[r['id'] for r in results]:raise ValueError('Résultats non acquittés, ils seront retransmis.')
        with actions.transaction(db):
            for r in results:
                db.execute('UPDATE wordpress_action_receipts SET acknowledged_at=? WHERE environment=? AND action_id=?',(int(time.time()),env,r['id']))
            db.execute('UPDATE wordpress_relay_state SET results_at=?,last_error=NULL WHERE environment=?',(datetime.now(timezone.utc).isoformat(),env))
    if env=='production' and not interactive and value.get('service_health_v1') is True:
        # A full cycle, including acknowledgement when actions existed, is
        # required. The WordPress plugin separately checks the public catalogue.
        interval=actions.action_interval(family.setting(db,'reservation_action_interval_seconds','10'))
        response=client.post('/outbound/health',{'environment':env,'protocol_version':4,
            'relay_revision':3,'poll_interval':interval})
        if response.get('ok') is not True:raise ValueError('Signal de disponibilité non acquitté.')
    return len(results),supported


def start_worker(application, get_database, load_modules):
    import threading
    from runtime_policy import storage_guard, external_allowed
    def work():
        next_catalogue=next_prune=next_full=next_probe=0
        probe_envs=()
        while True:
            wait=1
            interval=10
            try:
                with application.app_context():
                    db=get_database()
                    interval=actions.action_interval(family.setting(db,'reservation_action_interval_seconds','10'))
                    site=family.setting(db,'reservation_wordpress_url','')
                    if external_allowed(application.config['DATABASE']) and load_modules(db)['public_reservations'] and site:
                        t=time.monotonic()
                        if t>=next_full:
                            next_full=t+interval
                            result=poll(db,application.config['DATABASE'],site) or {}
                            probe_envs=tuple(result.get('interactive',()))
                            next_probe=time.monotonic()+3
                            from online_mail import deliver_one
                            with storage_guard(application.config['DATABASE']):
                                deliver_one(db,application.config['DATABASE'])
                        elif probe_envs and interval==10 and t>=next_probe:
                            result=poll(db,application.config['DATABASE'],site,environments=probe_envs,interactive=True)
                            next_probe=time.monotonic()+(1.5 if result.get('processed') else 3)
                            if result.get('errors'):probe_envs=()
                        if time.monotonic()>=next_catalogue:
                            catalogue(db,application.config['DATABASE'],site,force=False)
                            from reservations_sync import sync_interval_seconds
                            next_catalogue=time.monotonic()+sync_interval_seconds(family.setting(db,'reservation_sync_interval_minutes','1'))
                        t=time.monotonic()
                        wait=max(.05,min(interval,next_full-t,next_probe-t if probe_envs and interval==10 else interval))
                    else:
                        wait=interval
                    if time.monotonic()>=next_prune:
                        with storage_guard(application.config['DATABASE']):
                            actions.prune_private_receipts(db)
                            from online_accounts import prune
                            with actions.transaction(db):prune(db,int(time.time()))
                        next_prune=time.monotonic()+300
            except Exception as error:
                logging.getLogger(__name__).warning('WordPress relay: %s',type(error).__name__)
                wait=interval
            time.sleep(wait)
    threading.Thread(target=work,name='openfablab-outbound-actions',daemon=True).start()
