<?php
if (!defined('ABSPATH')) { exit; }

/** Temporary transport only: NO capacity, identity or family business rules. */
final class OpenFabLab_Relay {
    private const TYPES = ['identify','contact','reserve','guest','view','cancel','accept','decline','account'];
    private static $signed = [];
    private static function secret() { return (string) get_option('openfablab_res_sync_secret', ''); }
    private static function env($data) {
        $value = $data['environment'] ?? '';
        if (!in_array($value, ['production','test'], true)) { throw new InvalidArgumentException('Environnement invalide.'); }
        return $value;
    }
    private static function body($request, $maximum=32768) {
        if (strlen($request->get_body()) > $maximum) { throw new InvalidArgumentException('Demande trop volumineuse.'); }
        $value = json_decode($request->get_body(), true);
        if (!is_array($value)) { throw new InvalidArgumentException('Demande invalide.'); }
        return $value;
    }
    private static function error($message = 'La demande n’a pas pu être enregistrée.', $status = 503) {
        return new WP_Error('openfablab_relay', $message, ['status'=>$status]);
    }
    private static function reply($value) {
        $response = new WP_REST_Response($value);
        $response->header('Cache-Control','private, no-store, max-age=0');
        $response->header('Referrer-Policy','no-referrer');
        $response->header('X-Robots-Tag','noindex, nofollow');
        return $response;
    }
    public static function authenticated($request, $nonce) { self::$signed[spl_object_id($request)] = $nonce; }
    public static function serve($served, $result, $request, $server) {
        if (strpos($request->get_route(),'/openfablab/v1/')===0) {
            // The public browser uses same-origin WordPress only. Core uses
            // signed server-to-server HTTPS and does not need browser CORS.
            foreach (['Access-Control-Allow-Origin','Access-Control-Allow-Credentials','Access-Control-Allow-Methods','Access-Control-Allow-Headers'] as $header) { header_remove($header); }
        }
        $id=spl_object_id($request);
        if ($served || !isset(self::$signed[$id])) { return $served; }
        $raw=wp_json_encode($result->get_data(), JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        $stamp=(string)time(); $nonce=self::$signed[$id]; unset(self::$signed[$id]);
        $canonical="response/v1\n$stamp\n$nonce\n".$request->get_route()."\n".$result->get_status()."\n".hash('sha256',$raw);
        $server->send_header('X-OpenFabLab-Response-Timestamp',$stamp);
        $server->send_header('X-OpenFabLab-Response-Nonce',$nonce);
        $server->send_header('X-OpenFabLab-Response-Signature',hash_hmac('sha256',$canonical,self::secret()));
        $server->send_header('Cache-Control','private, no-store');
        echo $raw; return true;
    }
    private static function key() {
        if (!self::secret()) { throw new RuntimeException('Connexion non configurée.'); }
        return hash_hmac('sha256','relay-storage/v1|'.wp_salt('auth'),self::secret(),true);
    }
    private static function encrypt($value) {
        $iv=random_bytes(12); $tag='';
        $data=openssl_encrypt($value,'aes-256-gcm',self::key(),OPENSSL_RAW_DATA,$iv,$tag,'openfablab-relay/v1');
        if ($data===false) { throw new RuntimeException('Stockage indisponible.'); }
        return base64_encode($iv.$tag.$data);
    }
    private static function decrypt($value) {
        $bytes=base64_decode($value,true);
        if ($bytes===false || strlen($bytes)<28) { throw new RuntimeException('Stockage indisponible.'); }
        $raw=openssl_decrypt(substr($bytes,28),'aes-256-gcm',self::key(),OPENSSL_RAW_DATA,substr($bytes,0,12),substr($bytes,12,16),'openfablab-relay/v1');
        if ($raw===false) { throw new RuntimeException('Stockage indisponible.'); }
        return $raw;
    }
    public static function install($collation) {
        $catalogues=OpenFabLab_Database::table('relay_catalogues');
        $actions=OpenFabLab_Database::table('relay_actions');
        dbDelta("CREATE TABLE $catalogues (
            environment varchar(12) NOT NULL,
            catalogue_json longtext NOT NULL,
            received_at bigint(20) NOT NULL,
            PRIMARY KEY  (environment)
        ) ENGINE=InnoDB $collation;");
        dbDelta("CREATE TABLE $actions (
            seq bigint(20) unsigned NOT NULL AUTO_INCREMENT,
            action_id char(48) NOT NULL,
            environment varchar(12) NOT NULL,
            action_type varchar(12) NOT NULL,
            session_hash char(64) NOT NULL,
            request_key char(48) NOT NULL,
            payload_hash char(64) NOT NULL,
            payload_cipher longtext DEFAULT NULL,
            state varchar(12) NOT NULL DEFAULT 'pending',
            attempts int(11) NOT NULL DEFAULT 0,
            lease_id char(48) DEFAULT NULL,
            lease_until bigint(20) DEFAULT NULL,
            result_cipher longtext DEFAULT NULL,
            result_hash char(64) DEFAULT NULL,
            result_ok tinyint(1) DEFAULT NULL,
            created_at bigint(20) NOT NULL,
            acknowledged_at bigint(20) DEFAULT NULL,
            expires_at bigint(20) NOT NULL,
            PRIMARY KEY  (seq),
            UNIQUE KEY action_id (action_id),
            UNIQUE KEY session_request (environment,session_hash,request_key),
            KEY queue_order (environment,state,seq),
            KEY expires_at (expires_at)
        ) ENGINE=InnoDB $collation;");
    }
    public static function register() {
        foreach (['catalogue','poll','results','health'] as $method) {
            register_rest_route('openfablab/v1','/outbound/'.$method,[
                'methods'=>'POST','callback'=>[__CLASS__,$method],
                'permission_callback'=>['OpenFabLab_API','private_permission']]);
        }
        register_rest_route('openfablab/v1','/public/session',[
            'methods'=>'GET','callback'=>[__CLASS__,'session'], 'permission_callback'=>'__return_true']);
        foreach (['status','link'] as $method) {
            register_rest_route('openfablab/v1','/public/'.$method,[
                'methods'=>'POST','callback'=>[__CLASS__,$method], 'permission_callback'=>[__CLASS__,'permission']]);
        }
    }
    private static function cookie() {
        $value=(string)($_COOKIE['ofl_relay_session'] ?? '');
        return preg_match('/^[a-f0-9]{64}$/D',$value) ? $value : '';
    }
    private static function session_hash() { return hash_hmac('sha256',self::cookie(),wp_salt('auth')); }
    public static function session($request) {
        try {
            if (!is_ssl() || !self::secret()) { return self::error('La connexion doit être configurée par l’équipe.'); }
            $env=self::env(['environment'=>$request->get_param('environment')]);
            $account=$request->get_param('account')==='1';
            $known=$account && !!ofl_account_cookie();
            if ($account && !$known) {
                setcookie('__Host-ofl-account',bin2hex(random_bytes(32)),['expires'=>time()+3600,'path'=>'/','secure'=>true,'httponly'=>true,'samesite'=>'Strict']);
            }
            $cookie=self::cookie();
            if (!$cookie) {
                $cookie=bin2hex(random_bytes(32));
                setcookie('ofl_relay_session',$cookie,['expires'=>time()+1200,'path'=>'/','secure'=>true,'httponly'=>true,'samesite'=>'Strict']);
            }
            $until=time()+1200;
            $response=['csrf'=>$until.'.'.hash_hmac('sha256',"csrf/v1|$cookie|$env|$until",wp_salt('auth'))];
            if ($account) {
                $portal=get_transient('ofl_portal_options_'.$env);
                $response['known_browser']=$known;
                $response['portal']=is_array($portal)?$portal:null;
            }
            return self::reply($response);
        } catch (Throwable $error) { return self::error('Session indisponible.'); }
    }
    public static function permission($request) {
        try {
            if (!is_ssl()) { return self::error('Une connexion HTTPS est nécessaire.',403); }
            $body=self::body($request); $env=self::env($body);
            $origin=$request->get_header('origin');
            $site=wp_parse_url(home_url('/'));
            $expected=$site['scheme'].'://'.$site['host'].(isset($site['port'])?':'.$site['port']:'');
            $parts=explode('.',(string)$request->get_header('x-openfablab-csrf'));
            if (!is_ssl() || !self::cookie() || $origin!==$expected || count($parts)!==2
                || !ctype_digit($parts[0]) || (int)$parts[0]<time() || (int)$parts[0]>time()+1200
                || !hash_equals(hash_hmac('sha256','csrf/v1|'.self::cookie()."|$env|".$parts[0],wp_salt('auth')),$parts[1])) {
                return self::error('Cette session a expiré. Actualisez la page.',403);
            }
            // Session/IP rate limits: never store an IP or a contact in logs.
            $rate='ofl_relay_rate_'.hash_hmac('sha256',(string)($_SERVER['REMOTE_ADDR'] ?? ''),wp_salt('auth')).'_'.(string)intdiv(time(),60);
            $count=(int)get_transient($rate);
            if ($count>=120) { return new WP_Error('openfablab_rate','Patientez avant de réessayer.',['status'=>429,'retry_after'=>61-(time()%60)]); }
            set_transient($rate,$count+1,90);
            return true;
        } catch (Throwable $error) { return self::error('Demande invalide.',400); }
    }
    public static function public_catalogue($env) {
        global $wpdb;
        try {
            self::env(['environment'=>$env]);
            $row=$wpdb->get_row($wpdb->prepare('SELECT * FROM '.OpenFabLab_Database::table('relay_catalogues').' WHERE environment=%s',$env));
            if (!$row || $row->received_at<=time()-OpenFabLab_Availability_Clock::CATALOGUE_TTL) { return self::error('Les inscriptions ne sont pas disponibles pour le moment. Réessayez dans quelques instants.'); }
            return self::reply(['environment'=>$env,'updated_at'=>(int)$row->received_at,'animations'=>self::visible_catalogue(json_decode($row->catalogue_json,true)),
                'notice'=>'Les disponibilités sont indicatives. Votre groupe est confirmé après vérification.']);
        } catch (Throwable $error) { return self::error('Catalogue indisponible.'); }
    }
    /** Apply the authenticated publication clock on every public read, including
     * cached snapshots. Never grants a seat; the core revalidates every action. */
    public static function visible_catalogue(array $items, $now=null) {
        $now=$now ?? time();$visible=[];
        foreach ($items as $item) {
            $p=$item['publication'] ?? null;
            if ($p) {
                $open=$p['signup_open_at']!=='' ? strtotime($p['signup_open_at']) : 0;
                $end=strtotime($p['ends_at']);
                if ($now>=strtotime($p['public_until']) || ($p['hide_before_opening'] && $open && $now<$open)) { continue; }
                // A cached cancellation is terminal, even across opening and closing times.
                if (($item['availability_state']??'')==='cancelled') {
                    unset($item['publication']);
                    $visible[]=$item;
                    continue;
                }
                $snapshot=function($entry,$start) use ($item,$p,$now,$open) {
                    if ($open && $now<$open) { return 'not_open'; }
                    if ($now>=strtotime($start)-$p['close_minutes']*60) { return 'closed'; }
                    if ($entry['available']>0) { return 'available'; }
                    if (!$item['waitlist_enabled']) { return 'full'; }
                    if (isset($entry['waiting_limit']) && $entry['waiting']>=$entry['waiting_limit']) { return 'waiting_full'; }
                    return 'waiting';
                };
                foreach ($item['slots'] as &$slot) { $slot['availability_state']=$snapshot($slot,$slot['starts_at']); } unset($slot);
                if ($now>=$end) { $item['availability_state']='ended';$item['available']=0; }
                elseif ($open && $now<$open) { $item['availability_state']='not_open'; }
                elseif ($item['slots']) {
                    $states=array_column($item['slots'],'availability_state');$item['availability_state']='closed';
                    foreach (['available','waiting','waiting_full','full','closed'] as $state) { if (in_array($state,$states,true)) { $item['availability_state']=$state;break; } }
                } else { $item['availability_state']=$snapshot($item,$p['starts_at']); }
                $item['signup_open_label']=$p['signup_open_label'];
                // The publication payload is technical, not a second public API.
                unset($item['publication']);
            }
            $visible[]=$item;
        }
        usort($visible,fn($a,$b)=>(($a['availability_state']??'')==='ended') <=> (($b['availability_state']??'')==='ended'));
        return $visible;
    }
    public static function enqueue($type, array $data) {
        global $wpdb;
        $locked=false;
        try {
            OpenFabLab_Database::connection_lock(); $locked=true;
            if (OpenFabLab_Maintenance::active(true)) { return OpenFabLab_Maintenance::unavailable(); }
            $env=self::env($data);
            if (!in_array($type,self::TYPES,true) || !self::cookie() || !self::secret()
                || !preg_match('/^[a-f0-9]{48}$/D',(string)($data['request_key'] ?? ''))) {
                return self::error('Demande invalide.',400);
            }
            if (in_array($type,['identify','contact','reserve','guest'],true) && is_wp_error(self::public_catalogue($env))) {
                return self::error('Les inscriptions ne sont pas disponibles pour le moment. Réessayez dans quelques instants.');
            }
            $client_key=$data['request_key']; unset($data['request_key']);
            if ($type==='identify') {
                $data['client_bucket']=hash_hmac('sha256',(string)($_SERVER['REMOTE_ADDR'] ?? ''),wp_salt('auth'));
            }
            $raw=wp_json_encode($data,JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            if (strlen($raw)>16384) { return self::error('Demande trop volumineuse.',400); }
            $hash=hash('sha256',$raw); $session=self::session_hash();
            if ($type==='account') { $session=ofl_account_binding($env); }
            $id=substr(hash_hmac('sha256',"action/v1|$env|$session|$client_key",self::secret()),0,48);
            $table=OpenFabLab_Database::table('relay_actions');
            OpenFabLab_Database::assert_transactional();
            if ((int)$wpdb->get_var($wpdb->prepare("SELECT COUNT(*) FROM $table WHERE environment=%s AND state IN ('pending','processing') AND expires_at>%d",$env,time()))>=5000) {
                return self::error('Le service est momentanément occupé. Réessayez plus tard.',429);
            }
            $ok=$wpdb->query($wpdb->prepare("INSERT IGNORE INTO $table (action_id,environment,action_type,session_hash,request_key,payload_hash,payload_cipher,created_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%d,%d)",$id,$env,$type,$session,$client_key,$hash,self::encrypt($raw),time(),time()+($type==='account'?300:86400)));
            if ($ok===false) { throw new RuntimeException(); }
            $prior=$wpdb->get_row($wpdb->prepare("SELECT action_type,payload_hash FROM $table WHERE action_id=%s AND environment=%s AND session_hash=%s",$id,$env,$session));
            if (!$prior || $prior->action_type!==$type || !hash_equals($prior->payload_hash,$hash)) { return self::error('Cette demande a déjà été utilisée pour un autre choix.',409); }
            return self::reply(['state'=>'pending','request_key'=>$client_key,'message'=>'Votre demande a bien été reçue. Vérification en cours…']);
        } catch (Throwable $error) { return self::error(); }
        finally { if ($locked) { OpenFabLab_Database::connection_unlock(); } }
    }
    public static function status($request) {
        global $wpdb;
        try {
            $data=self::body($request); $env=self::env($data); $key=$data['request_key'] ?? '';
            if (!preg_match('/^[a-f0-9]{48}$/D',(string)$key)) { return self::error('Demande inconnue.',404); }
            $session=($data['account']??false)===true ? ofl_account_binding($env) : self::session_hash();
            $row=$wpdb->get_row($wpdb->prepare('SELECT * FROM '.OpenFabLab_Database::table('relay_actions').' WHERE environment=%s AND session_hash=%s AND request_key=%s',$env,$session,$key));
            if (!$row) { return self::error('Demande inconnue.',404); }
            if ($row->expires_at<=time()) { return self::reply(['state'=>'expired','message'=>'Cette demande a expiré. Identifiez-vous à nouveau.']); }
            if ($row->state==='done' && $row->result_cipher) {
                $result=json_decode(self::decrypt($row->result_cipher),true);
                if ($row->action_type==='account' && ($result['ok']??false)===true && ($result['value']['signed_out']??false)===true) {
                    $wpdb->query($wpdb->prepare('DELETE FROM '.OpenFabLab_Database::table('relay_actions')." WHERE environment=%s AND session_hash=%s AND action_type='account' AND state='done'",$env,$session));
                    setcookie('__Host-ofl-account','',['expires'=>1,'path'=>'/','secure'=>true,'httponly'=>true,'samesite'=>'Strict']);
                }
                return self::reply(['state'=>'done','result'=>$result]);
            }
            return self::reply(['state'=>'pending','message'=>'Vérification en cours…']);
        } catch (Throwable $error) { return self::error(); }
    }
    private static function valid_availability($item) {
        $fields=['availability_state','waiting','waiting_limit'];
        $present=array_intersect(array_keys($item),$fields);
        if (!$present) { return true; } // Explicit backwards-compatible catalogue.
        if (count($present)!==3 || !is_string($item['availability_state'])
            || !in_array($item['availability_state'],['available','waiting','waiting_full','full','not_open','closed','unpublished','ended','cancelled'],true)
            || !is_int($item['waiting']) || $item['waiting']<0 || $item['waiting']>10000000
            || (!is_null($item['waiting_limit']) && (!is_int($item['waiting_limit']) || $item['waiting_limit']<0 || $item['waiting_limit']>10000000))) { return false; }
        return true; // Shape only: WordPress never decides capacity or admission.
    }
    public static function catalogue($request) {
        global $wpdb;
        try {
            $data=self::body($request,1000000);$env=self::env($data);$items=$data['animations'] ?? null;
            if (isset($data['public_data']) && !OpenFabLab_Public::valid_snapshot($data['public_data'])) { return self::error('Données publiques invalides.',400); }
            if (($data['protocol_version'] ?? 0)!==4 || ($data['relay_revision'] ?? 0)!==3 || !is_array($items) || count($items)>100) { return self::error('Catalogue invalide.',400); }
            $required=['service_id','title','description','date','hours','minimum_age','booking_mode','slots','available','waitlist_enabled','account_required','phone_required','autonomy_age'];
            $allowed=array_merge($required,['information_url','availability_state','waiting','waiting_limit','publication']);
            foreach ($items as $item) {
                if (!is_array($item) || array_diff(array_keys($item),$allowed) || array_diff($required,array_keys($item))) { return self::error('Catalogue invalide.',400); }
                if (!self::valid_availability($item)) { return self::error('Disponibilité du catalogue invalide.',400); }
                if (($item['availability_state']??'')==='cancelled' &&
                    (!isset($item['publication']) || $item['slots']!==[] || $item['available']!==0 || $item['waitlist_enabled']!==false)) {
                    return self::error('Annulation invalide.',400);
                }
                if (isset($item['publication'])) {
                    $p=$item['publication'];
                    $fields=['starts_at','ends_at','signup_open_at','signup_open_label','public_until','hide_before_opening','close_minutes'];
                    if (!is_array($p) || array_diff(array_keys($p),$fields) || array_diff($fields,array_keys($p))
                        || !is_bool($p['hide_before_opening']) || !is_int($p['close_minutes']) || $p['close_minutes']<0 || $p['close_minutes']>1440
                        || !is_string($p['signup_open_label']) || strlen($p['signup_open_label'])>100) { return self::error('Publication invalide.',400); }
                    foreach (['starts_at','ends_at','public_until','signup_open_at'] as $key) {
                        if (!is_string($p[$key]) || ($key==='signup_open_at' && $p[$key]==='')) { if ($key==='signup_open_at' && $p[$key]==='') { continue; } return self::error('Publication invalide.',400); }
                        if (!preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$/D',$p[$key]) || strtotime($p[$key])===false) { return self::error('Publication invalide.',400); }
                    }
                    if (strtotime($p['public_until'])-strtotime($p['ends_at'])!==86400) { return self::error('Publication invalide.',400); }
                }
                if (isset($item['information_url']) && $item['information_url']!=='') {
                    $url=$item['information_url'];$parts=is_string($url)?parse_url($url):false;
                    if (!$parts || strlen($url)>2048 || !filter_var($url,FILTER_VALIDATE_URL)
                        || !in_array(strtolower($parts['scheme']??''),['http','https'],true)
                        || isset($parts['user']) || isset($parts['pass'])) { return self::error('Lien public invalide.',400); }
                    $host=strtolower(rtrim($parts['host']??'','.'));
                    if ($host==='localhost' || preg_match('/\.(local|localhost|lan|internal)$/D',$host)
                        || (filter_var($host,FILTER_VALIDATE_IP) && !filter_var($host,FILTER_VALIDATE_IP,FILTER_FLAG_NO_PRIV_RANGE|FILTER_FLAG_NO_RES_RANGE))) { return self::error('Lien public invalide.',400); }
                }
                if (!is_int($item['service_id']) || $item['service_id']<=0 || !is_array($item['slots']) || count($item['slots'])>100
                    || !is_int($item['available']) || $item['available']<0 || !is_bool($item['waitlist_enabled'])
                    || !is_bool($item['account_required']) || !is_bool($item['phone_required'])
                    || !is_int($item['autonomy_age']) || $item['autonomy_age']<0 || $item['autonomy_age']>120) { return self::error('Catalogue invalide.',400); }
                foreach (['title','description','date','hours','booking_mode'] as $field) {
                    if (!is_string($item[$field]) || strlen($item[$field])>12000) { return self::error('Catalogue invalide.',400); }
                }
                foreach ($item['slots'] as $slot) {
                    if (!is_array($slot) || array_diff(array_keys($slot),['slot_uuid','label','available','availability_state','waiting','waiting_limit','starts_at','ends_at'])
                        || !self::valid_availability($slot)) { return self::error('Catalogue invalide.',400); }
                    if (isset($item['publication']) && (!isset($slot['starts_at'],$slot['ends_at']) || !is_string($slot['starts_at']) || !is_string($slot['ends_at']) || strtotime($slot['starts_at'])===false || strtotime($slot['ends_at'])===false)) { return self::error('Créneau invalide.',400); }
                }
            }
            $table=OpenFabLab_Database::table('relay_catalogues');
            $ok=$wpdb->query($wpdb->prepare("INSERT INTO $table VALUES(%s,%s,%d) ON DUPLICATE KEY UPDATE catalogue_json=VALUES(catalogue_json),received_at=VALUES(received_at)",$env,wp_json_encode($items),time()));
            if ($ok===false) { throw new RuntimeException(); }
            update_option('openfablab_relay_catalogue_'.$env,time(),false);
            if (isset($data['public_data'])) {
                $record=['data'=>$data['public_data'],'received_at'=>time()];
                $option='openfablab_public_snapshot_'.$env;
                update_option($option,$record,false);
                // update_option may return false for an unchanged value: verify
                // what was stored instead of acknowledging a failed write.
                if (get_option($option,null)!==$record) { throw new RuntimeException(); }
            }
            return ['ok'=>true,'plugin_version'=>OPENFABLAB_RES_VERSION];
        } catch (Throwable $error) { return self::error('Catalogue non enregistré.'); }
    }
    private static function prune() {
        global $wpdb; $table=OpenFabLab_Database::table('relay_actions');
        $wpdb->query($wpdb->prepare("UPDATE $table SET payload_cipher=NULL,result_cipher=NULL,state='expired' WHERE expires_at<=%d AND state!='expired'",time()));
        $wpdb->query($wpdb->prepare("DELETE FROM $table WHERE expires_at<%d",time()-7*86400));
        $wpdb->query($wpdb->prepare('DELETE FROM '.OpenFabLab_Database::table('nonces').' WHERE expires_at<%s',gmdate('Y-m-d H:i:s')));
    }
    public static function maintenance() {
        // Expunge expired transport data even when the core is offline.
        // No historical booking, promotion, email or capacity operation.
        try { OpenFabLab_Database::assert_transactional();self::prune(); }
        catch (Throwable $error) { return; }
    }
    public static function poll($request) {
        global $wpdb;
        try {
            $data=self::body($request);$env=self::env($data);
            if (($data['protocol_version'] ?? 0)!==4 || ($data['relay_revision'] ?? 0)!==3) { return self::error('Versions incompatibles.',409); }
            $table=OpenFabLab_Database::table('relay_actions');
            $accounts=($data['account_portal_v1']??false)===true;
            $base=['protocol_version'=>4,'relay_revision'=>3,'outbound_actions_v1'=>true,'interactive_probe_v1'=>true,
                'service_health_v1'=>true];
            $fast=$accounts && ($data['interactive_only']??false)===true;
            if ($fast) {
                // The signed, nonce-protected idle probe does not run housekeeping
                // or take a queue write lock. The regular poll still does both.
                $pending=$wpdb->get_var($wpdb->prepare("SELECT 1 FROM $table WHERE environment=%s AND action_type='account' AND state='pending' AND expires_at>%d LIMIT 1",$env,time()));
                if ($wpdb->last_error) { throw new RuntimeException(); }
                if (!$pending) { return $base+['idle'=>true]; }
            }
            OpenFabLab_Database::assert_transactional();
            if (!$fast) {
                self::prune();
                if ($accounts) { set_transient('ofl_portal_ready_'.$env,'1',120); }
                else { delete_transient('ofl_portal_ready_'.$env); }
                if ($accounts && ($data['account_bootstrap_v1']??false)===true) {
                    set_transient('ofl_portal_options_'.$env,['signup'=>($data['account_signup']??false)===true,'bootstrap'=>true],120);
                } else { delete_transient('ofl_portal_options_'.$env); }
            }
            if ($wpdb->query('START TRANSACTION')===false) { throw new RuntimeException(); }
            $filter=$accounts?'':" AND action_type<>'account'";
            $rows=$wpdb->get_results($wpdb->prepare("SELECT * FROM $table WHERE environment=%s AND expires_at>%d $filter AND (state='pending' OR (state='processing' AND lease_until<%d)) ORDER BY seq LIMIT 20 FOR UPDATE",$env,time(),time()));
            if ($wpdb->last_error) { throw new RuntimeException(); }
            $result=[];
            foreach ($rows as $row) {
                $lease=bin2hex(random_bytes(24));
                if ($wpdb->query($wpdb->prepare("UPDATE $table SET state='processing',attempts=attempts+1,lease_id=%s,lease_until=%d WHERE seq=%d",$lease,time()+60,$row->seq))!==1) { throw new RuntimeException(); }
                $result[]=['id'=>$row->action_id,'type'=>$row->action_type,'hash'=>$row->payload_hash,'payload_json'=>self::decrypt($row->payload_cipher),'lease'=>$lease];
            }
            if ($wpdb->query('COMMIT')===false) { throw new RuntimeException(); }
            update_option('openfablab_relay_poll_'.$env,time(),false);
            return $base+['actions'=>$result,'queue'=>self::queue_state($env)];
        } catch (Throwable $error) { $wpdb->query('ROLLBACK'); return self::error('Demandes indisponibles.'); }
    }
    public static function health($request) {
        try {
            $data=self::body($request,256);
            $cadence=$data['poll_interval'] ?? null;
            if (self::env($data)!=='production' || ($data['protocol_version'] ?? 0)!==4 || ($data['relay_revision'] ?? 0)!==3
                || !is_int($cadence) || $cadence<10 || $cadence>60) {
                return self::error('Signal de disponibilité invalide.',400);
            }
            OpenFabLab_Maintenance::heartbeat($cadence);
            return self::reply(['ok'=>true]);
        } catch (Throwable $error) { return self::error('Signal de disponibilité non enregistré.'); }
    }
    public static function results($request) {
        global $wpdb;
        try {
            // Batch results contain only short, session-limited choices/receipts.
            $raw=$request->get_body();
            if (strlen($raw)>524288) { return self::error('Résultats invalides.',400); }
            $data=json_decode($raw,true);$env=self::env($data);
            $results=$data['results'] ?? null;
            if (($data['protocol_version'] ?? 0)!==4 || ($data['relay_revision'] ?? 0)!==3 || !is_array($results) || count($results)>20) { return self::error('Résultats invalides.',400); }
            $table=OpenFabLab_Database::table('relay_actions'); $ack=[];
            OpenFabLab_Database::assert_transactional();
            if ($wpdb->query('START TRANSACTION')===false) { throw new RuntimeException(); }
            foreach ($results as $item) {
                $row=$wpdb->get_row($wpdb->prepare("SELECT * FROM $table WHERE environment=%s AND action_id=%s FOR UPDATE",$env,$item['id'] ?? ''));
                if (!$row || !hash_equals($row->payload_hash,(string)($item['hash'] ?? '')) || !is_array($item['result'] ?? null) || !is_bool($item['result']['ok'] ?? null)) { throw new RuntimeException(); }
                $json=wp_json_encode($item['result']);$digest=hash('sha256',$json);
                if ($row->state==='done') {
                    if (!hash_equals($row->result_hash,$digest)) { throw new RuntimeException(); }
                } else {
                    if ($row->state!=='processing' || !hash_equals($row->lease_id,(string)($item['lease'] ?? ''))) { throw new RuntimeException(); }
                    $ttl=$row->action_type==='account'?60:(in_array($row->action_type,['identify','contact','view'],true)?1200:86400);
                    if ($wpdb->query($wpdb->prepare("UPDATE $table SET state='done',result_cipher=%s,result_hash=%s,result_ok=%d,payload_cipher=NULL,acknowledged_at=%d,expires_at=%d WHERE seq=%d",self::encrypt($json),$digest,$item['result']['ok']?1:0,time(),time()+$ttl,$row->seq))!==1) { throw new RuntimeException(); }
                }
                $ack[]=$row->action_id;
            }
            if ($wpdb->query('COMMIT')===false) { throw new RuntimeException(); }
            update_option('openfablab_relay_results_'.$env,time(),false);
            return ['acknowledged'=>$ack];
        } catch (Throwable $error) { $wpdb->query('ROLLBACK');return self::error('Résultats non acquittés.'); }
    }
    private static function verify_link($link,$environment,$action) {
        if (!is_string($link) || strlen($link)>600 || !preg_match('/^([A-Za-z0-9_-]+)\.([a-f0-9]{64})$/D',$link,$match)
            || !hash_equals(hash_hmac('sha256',"link/v1\n".$match[1],self::secret()),$match[2])) { throw new InvalidArgumentException('Ce lien est invalide ou indisponible.'); }
        $data=json_decode(base64_decode(strtr($match[1],'-_','+/'),true),true);
        if (!is_array($data) || count($data)!==5 || ($data['v'] ?? 0)!==1 || ($data['e'] ?? '')!==$environment
            || !in_array($data['k'] ?? '',['manage','offer'],true) || !is_int($data['x'] ?? null)
            || !preg_match('/^[A-Za-z0-9_-]{40,80}$/D',(string)($data['t'] ?? ''))) { throw new InvalidArgumentException('Ce lien est invalide ou indisponible.'); }
        if ($data['x'] && $data['x']<=time()) { throw new InvalidArgumentException('Cette proposition a expiré. Aucune place n’a été confirmée.'); }
        if (in_array($action,['accept','decline'],true) && $data['k']!=='offer') { throw new InvalidArgumentException('Ce choix n’est pas disponible avec ce lien.'); }
    }
    public static function link($request) {
        try {
            $data=self::body($request); $env=self::env($data);$action=$data['action'] ?? '';
            if (!in_array($action,['view','cancel','accept','decline'],true)) { return self::error('Choix invalide.',400); }
            self::verify_link($data['link'] ?? null,$env,$action);
            if ($action!=='view' && ($data['consent'] ?? false)!==true) { return self::error('Confirmez votre choix.',400); }
            unset($data['action']); return self::enqueue($action,$data);
        } catch (Throwable $error) { return self::error('Ce lien est invalide ou a expiré. Aucune action n’a été appliquée.',400); }
    }
    private static function queue_state($env) {
        global $wpdb;
        $table=OpenFabLab_Database::table('relay_actions');
        $row=$wpdb->get_row($wpdb->prepare("SELECT COALESCE(SUM(state='pending' AND expires_at>%d),0) AS pending,COALESCE(SUM(state='processing' AND expires_at>%d),0) AS processing,COALESCE(SUM(state='done' AND result_ok=0),0) AS failed,COALESCE(SUM(state='processing' AND attempts>=3),0) AS retrying FROM $table WHERE environment=%s",time(),time(),$env));
        if ($wpdb->last_error || !$row) { throw new RuntimeException('État de la file indisponible.'); }
        return ['pending'=>(int)$row->pending,'processing'=>(int)$row->processing,'failed'=>(int)$row->failed,'retrying'=>(int)$row->retrying];
    }
    /** Read-only, environment-scoped operational metadata; no names, payloads or keys. */
    public static function state($env) {
        self::env(['environment'=>$env]);
        global $wpdb;
        $json=$wpdb->get_var($wpdb->prepare('SELECT catalogue_json FROM '.OpenFabLab_Database::table('relay_catalogues').' WHERE environment=%s',$env));
        if ($wpdb->last_error) { throw new RuntimeException('État du relais indisponible.'); }
        $items=json_decode((string)$json,true);
        return ['environment'=>$env,'catalogue_at'=>(int)get_option('openfablab_relay_catalogue_'.$env,0),
            'polled_at'=>(int)get_option('openfablab_relay_poll_'.$env,0),
            'results_at'=>(int)get_option('openfablab_relay_results_'.$env,0),
            'animations'=>is_array($items)?count($items):0,'queue'=>self::queue_state($env)];
    }
}
