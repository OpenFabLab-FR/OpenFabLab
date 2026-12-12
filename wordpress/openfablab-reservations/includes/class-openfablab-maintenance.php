<?php
if (!defined('ABSPATH')) { exit; }
require_once __DIR__.'/class-openfablab-i18n.php';
require_once __DIR__.'/class-openfablab-availability-clock.php';

/** Availability is managed on WordPress, even while the NAS is offline. */
final class OpenFabLab_Maintenance {
    private const OPTION = 'openfablab_res_availability';
    private const TELEMETRY = 'openfablab_res_availability_telemetry';
    private const JOURNAL = 'openfablab_res_availability_journal';
    private const CAPABILITY = 'openfablab_service_maintenance';
    private const DEFAULT_MESSAGE = 'Les services en ligne du FabLab sont temporairement indisponibles pour maintenance. Merci de réessayer ultérieurement.';
    private const SHORTCODES = ['openfablab_reservations','openfablab_account','openfablab_calendar','openfablab_machines','openfablab_resources'];
    private static bool $shown = false;

    private static function raw(string $key,bool $under_lock=false) {
        if (!$under_lock) { return get_option($key,null); }
        // A public request may have warmed the options cache before another
        // connection committed a toggle. Read the database under the same lock.
        global $wpdb;
        $raw=$wpdb->get_var($wpdb->prepare("SELECT option_value FROM {$wpdb->options} WHERE option_name=%s",$key));
        if ($wpdb->last_error) { throw new RuntimeException('setting unavailable'); }
        return maybe_unserialize($raw);
    }

    private static function values(bool $locked=false): array {
        return (array)self::raw(self::OPTION,$locked);
    }

    private static function snapshot(bool $locked=false,?int $heartbeat=null): array {
        $values=self::values($locked);
        $state=(array)self::raw(self::TELEMETRY,$locked);
        $catalogue=(int)self::raw('openfablab_relay_catalogue_production',$locked);
        $now=time();
        $next=OpenFabLab_Availability_Clock::tick(OpenFabLab_Availability_Clock::settings($values),$state,$now,$catalogue,$heartbeat);
        if ($locked && $next!==$state) {
            update_option(self::TELEMETRY,$next,false);
            if (self::raw(self::TELEMETRY,true)!==$next) { throw new RuntimeException('availability not persisted'); }
        }
        return OpenFabLab_Availability_Clock::status($values,$next,$now,$catalogue);
    }

    public static function active(bool $under_lock=false): bool {
        $values=self::values($under_lock);
        if (($values['active'] ?? '')==='1') { return true; }
        if (($values['automatic'] ?? '')!=='1') { return false; }
        // The actual public write also evaluates it again inside the relay lock.
        return self::snapshot($under_lock)['active'];
    }

    public static function heartbeat(int $cadence): void {
        OpenFabLab_Database::connection_lock();
        try { self::snapshot(true,$cadence); }
        finally { OpenFabLab_Database::connection_unlock(); }
    }

    public static function evaluate(): void {
        if ((self::values()['automatic'] ?? '')!=='1') { return; }
        try {
            OpenFabLab_Database::connection_lock();
            try { self::snapshot(true); }
            finally { OpenFabLab_Database::connection_unlock(); }
        } catch (Throwable $error) { } // Public writes still fail closed if the lock is unavailable.
    }

    public static function register(): void {
        register_rest_route('openfablab/v1','/service-availability',[
            ['methods'=>'GET','callback'=>[__CLASS__,'control_read'],'permission_callback'=>[__CLASS__,'control_allowed']],
            ['methods'=>'POST','callback'=>[__CLASS__,'control_write'],'permission_callback'=>[__CLASS__,'control_allowed']],
        ]);
    }

    public static function control_allowed(): bool {
        return is_ssl() && (current_user_can(self::CAPABILITY) || current_user_can('manage_options'));
    }

    private static function control_response(): WP_REST_Response {
        $response=new WP_REST_Response(self::snapshot());
        $response->header('Cache-Control','private, no-store, max-age=0');
        return $response;
    }

    public static function control_read(): WP_REST_Response {
        return self::control_response();
    }

    private static function set_manual(array $values,bool $active,string $origin): void {
        $old=($values['active'] ?? '')==='1';
        $values['active']=$active?'1':'0';
        if (self::values(true)!==$values) {
            update_option(self::OPTION,$values,false);
            if (self::values(true)!==$values) { throw new RuntimeException('setting unavailable'); }
        }
        if ($old!==$active) {
            $journal=(array)self::raw(self::JOURNAL,true);
            $journal[]=['time'=>time(),'origin'=>$origin,'action'=>$active?'manual_on':'manual_off','result'=>'applied',
                'actor'=>get_current_user_id()];
            update_option(self::JOURNAL,array_slice($journal,-50),false);
        }
    }

    public static function control_write(WP_REST_Request $request) {
        if (strlen($request->get_body())>128) { return new WP_Error('openfablab_argument','Requête invalide.',['status'=>400]); }
        $body=$request->get_json_params();
        if (!is_array($body) || array_keys($body)!==['manual'] || !is_bool($body['manual'])) {
            return new WP_Error('openfablab_argument','Indiquez explicitement la valeur booléenne manual.',['status'=>400]);
        }
        try {
            OpenFabLab_Database::connection_lock();
            try { self::set_manual(self::values(true),$body['manual'],'rest'); }
            finally { OpenFabLab_Database::connection_unlock(); }
            return self::control_response();
        } catch (Throwable $error) {
            return new WP_Error('openfablab_unavailable','État de disponibilité non vérifié.',['status'=>503]);
        }
    }

    private static function public_text($label): string {
        return OpenFabLab_I18n::text($label,get_option('openfablab_public_language','fr'));
    }

    private static function message(bool $public=true): string {
        $text=self::values()['message'] ?? '';
        return is_string($text) && $text!=='' ? $text : ($public?self::public_text(self::DEFAULT_MESSAGE):OpenFabLab_I18n::text(self::DEFAULT_MESSAGE));
    }

    private static function no_cache(): void {
        if (!defined('DONOTCACHEPAGE')) { define('DONOTCACHEPAGE',true); }
        if (!headers_sent()) { nocache_headers(); }
    }

    public static function shortcode($pre,$tag) {
        if (!in_array($tag,self::SHORTCODES,true) || !self::active()) { return $pre; }
        self::no_cache();
        if (self::$shown) { return ''; }
        self::$shown=true;
        OpenFabLab_Public::assets();
        return '<section class="openfablab-public ofl-service-maintenance" role="status"><h2>'
            .esc_html(self::public_text('Maintenance temporaire')).'</h2><p>'
            .esc_html(self::message()).'</p></section>';
    }

    private static function is_public($request): bool {
        // WordPress resolves REST route patterns case-insensitively.
        return preg_match('~^/openfablab/v1/public(?:/|$)~iD',$request->get_route())===1;
    }

    public static function unavailable(): WP_Error {
        return new WP_Error('openfablab_maintenance',self::message(),['status'=>503]);
    }

    public static function public_request($result,$server,$request) {
        if (!self::is_public($request) || !self::active()) { return $result; }
        self::no_cache();
        return self::unavailable();
    }

    public static function rest_headers($response,$server,$request) {
        if (self::is_public($request) && ($response->get_data()['code'] ?? '')==='openfablab_maintenance') {
            $response->header('Cache-Control','private, no-store, max-age=0');
        }
        return $response;
    }

    public static function save(): void {
        if (!current_user_can('manage_options')) { wp_die('Action non autorisée.','',['response'=>403]); }
        check_admin_referer('openfablab_service_availability');
        $raw=$_POST['maintenance_message'] ?? '';
        $message=is_string($raw)?trim(sanitize_textarea_field(wp_unslash($raw))):'';
        if (strlen($message)>4000) { wp_die('Le message est trop long.','',['response'=>400]); }
        $locked=false;
        $saved=false;
        try {
            // Same lock as enqueue: an in-flight public deposit cannot outlast a
            // committed toggle. This uses the WordPress DB, never the NAS.
            OpenFabLab_Database::connection_lock(); $locked=true;
            $new=self::values(true);
            $auto=($_POST['automatic'] ?? '')==='1';
            $configuration=OpenFabLab_Availability_Clock::settings($_POST);
            if ($auto && ($new['automatic'] ?? '')!=='1') { $new['automatic_since']=time(); }
            $new['automatic']=$auto?'1':'0';
            $new['offline_minutes']=(int)($configuration['offline']/60);
            $new['recovery_minutes']=(int)($configuration['recovery']/60);
            $new['message']=$message;
            self::set_manual($new,($_POST['maintenance_active'] ?? '')==='1','admin');
            self::snapshot(true);
            $saved=true;
        } catch (Throwable $error) { } finally {
            if ($locked) { OpenFabLab_Database::connection_unlock(); }
        }
        wp_safe_redirect(admin_url('options-general.php?page=openfablab-reservations&ofl_availability='.($saved?'saved':'error').'#ofl-availability'));
        exit;
    }

    public static function settings(): void {
        if (!current_user_can('manage_options')) { return; }
        $t=[OpenFabLab_I18n::class,'text'];
        $status=$_GET['ofl_availability'] ?? '';
        echo '<section id="ofl-availability" class="ofl-card"><h2>'.esc_html($t('Disponibilité des services')).'</h2>';
        if ($status==='saved' || $status==='error') {
            echo '<p role="status">'.esc_html($t($status==='saved'?'Réglages enregistrés.':'Les réglages n’ont pas pu être enregistrés.')).'</p>';
        }
        echo '<p class="ofl-help">'.esc_html($t('Ce réglage fonctionne même si OpenFabLab est hors ligne. Le reste du site et la synchronisation technique ne sont pas suspendus.')).'</p>';
        echo '<form method="post" action="'.esc_url(admin_url('admin-post.php')).'"><input type="hidden" name="action" value="openfablab_service_availability">';
        wp_nonce_field('openfablab_service_availability');
        $state=self::snapshot(); $options=self::values(); $clock=OpenFabLab_Availability_Clock::settings($options);
        $labels=['available'=>'Disponible','interrupted'=>'Communication interrompue','automatic'=>'Maintenance automatique',
            'recovering'=>'Rétablissement en cours','manual'=>'Maintenance manuelle'];
        echo '<p><strong>'.esc_html($t($labels[$state['state']])).'</strong>';
        $since=$state['recovering_since'] ?? $state['interrupted_since'];
        if ($since) { echo ' · '.esc_html(wp_date(get_option('time_format'),$since)); }
        echo '</p><p class="ofl-help">'.esc_html($t('Dernière communication valide')).' : '
            .esc_html($state['last_valid_communication']?wp_date(get_option('date_format').' '.get_option('time_format'),$state['last_valid_communication']):'—').'</p>';
        echo '<p><label><input type="checkbox" name="maintenance_active" value="1" '.checked($state['manual'],true,false).'> '
            .esc_html($t('Activer le mode maintenance')).'</label></p><label for="ofl-maintenance-message">'.esc_html($t('Message affiché')).'</label>';
        echo '<p><textarea class="large-text" id="ofl-maintenance-message" name="maintenance_message" rows="3" maxlength="1000" placeholder="'
            .esc_attr($t(self::DEFAULT_MESSAGE)).'">'.esc_textarea(self::values()['message'] ?? '').'</textarea></p>';
        echo '<div class="ofl-automatic-choice"><p><label><input type="checkbox" name="automatic" value="1" '.checked($clock['enabled'],true,false).'> '
            .esc_html($t('Gérer automatiquement la disponibilité des services')).'</label></p>';
        echo '<div class="ofl-automatic-delays">';
        echo '<p class="ofl-help">'.esc_html($t('Le mode automatique nécessite OpenFabLab 2.31 et un catalogue Normal actualisé au moins toutes les 15 minutes.')).'</p>';
        foreach ([
            ['offline_minutes','Activer la maintenance après une interruption de',OpenFabLab_Availability_Clock::OFFLINE,$clock['offline']],
            ['recovery_minutes','Rétablir les services après une connexion stable de',OpenFabLab_Availability_Clock::RECOVERY,$clock['recovery']],
        ] as [$name,$label,$choices,$selected]) {
            echo '<p><label>'.esc_html($t($label)).' <select name="'.esc_attr($name).'">';
            foreach ($choices as $option) {
                echo '<option value="'.(int)$option.'" '.selected($selected,60*$option,false).'>'.(int)$option.' min</option>';
            }
            echo '</select></label></p>';
        }
        echo '</div></div><button class="button button-primary">'.esc_html($t('Enregistrer')).'</button></form></section>';
    }
}
