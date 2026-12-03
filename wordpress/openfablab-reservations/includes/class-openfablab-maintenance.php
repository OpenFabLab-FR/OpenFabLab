<?php
if (!defined('ABSPATH')) { exit; }
require_once __DIR__.'/class-openfablab-i18n.php';

/** Availability is managed on WordPress, even while the NAS is offline. */
final class OpenFabLab_Maintenance {
    private const OPTION = 'openfablab_res_availability';
    private const DEFAULT_MESSAGE = 'Les services en ligne du FabLab sont temporairement indisponibles pour maintenance. Merci de réessayer ultérieurement.';
    private const SHORTCODES = ['openfablab_reservations','openfablab_account','openfablab_calendar','openfablab_machines','openfablab_resources'];
    private static bool $shown = false;

    private static function values(): array {
        $options=get_option(self::OPTION,[]);
        return is_array($options)?$options:[];
    }

    public static function active(bool $under_lock=false): bool {
        if (!$under_lock) { return (self::values()['active'] ?? '')==='1'; }
        // A public request may have warmed the options cache before another
        // connection committed a toggle. Read the database under the same lock.
        global $wpdb;
        $raw=$wpdb->get_var($wpdb->prepare("SELECT option_value FROM {$wpdb->options} WHERE option_name=%s",self::OPTION));
        if ($wpdb->last_error) { throw new RuntimeException('setting unavailable'); }
        $values=maybe_unserialize($raw);
        return is_array($values) && ($values['active'] ?? '')==='1';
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
            $new=['active'=>($_POST['maintenance_active'] ?? '')==='1'?'1':'0','message'=>$message];
            $saved=self::values()===$new || update_option(self::OPTION,$new,false);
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
        echo '<p><label><input type="checkbox" name="maintenance_active" value="1" '.checked(self::active(),true,false).'> '
            .esc_html($t('Activer le mode maintenance')).'</label></p><label for="ofl-maintenance-message">'.esc_html($t('Message affiché')).'</label>';
        echo '<p><textarea class="large-text" id="ofl-maintenance-message" name="maintenance_message" rows="3" maxlength="1000" placeholder="'
            .esc_attr($t(self::DEFAULT_MESSAGE)).'">'.esc_textarea(self::values()['message'] ?? '').'</textarea></p>';
        echo '<button class="button button-primary">'.esc_html($t('Enregistrer')).'</button></form></section>';
    }
}
