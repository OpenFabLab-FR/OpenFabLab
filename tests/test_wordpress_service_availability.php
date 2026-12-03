<?php
// Executes the production gate with a local WordPress/request fixture.
define('ABSPATH',__DIR__);
final class WP_Error {
    public function __construct(public string $code,public string $message,public array $data) {}
}
final class Fake_Request {
    public function __construct(private string $route) {}
    public function get_route() { return $this->route; }
}
final class Fake_Response {
    public array $headers=[];
    public function __construct(private array $data) {}
    public function get_data() {return $this->data;}
    public function header($key,$value) {$this->headers[$key]=$value;}
}
final class OpenFabLab_Public {
    public static function assets() {}
}
final class Fake_Options {
    public string $options='prefix_options';
    public string $last_error='';
    public string $value='';
    public function prepare($sql,...$params) {return $sql;}
    public function get_var($sql) {return $this->value;}
}
function get_option($key,$default=[]) {return $key==='openfablab_res_availability' ? ($GLOBALS['fixture'] ?? $default) : $default;}
function maybe_unserialize($value) {return $value ? unserialize($value) : null;}
function esc_html($text) {return htmlspecialchars($text,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');}
function nocache_headers() {$GLOBALS['cache_off']=true;}
require __DIR__.'/../wordpress/openfablab-reservations/includes/class-openfablab-maintenance.php';

function check($value,$message) {
    if (!$value) { throw new RuntimeException($message); }
    $GLOBALS['passed']=($GLOBALS['passed'] ?? 0)+1;
}
$wpdb=new Fake_Options();
$gate=OpenFabLab_Maintenance::class;
$public=['session','animations','calendar','machines','verify','contact','reserve','guest','status','link','account'];
$tech=['sync/capabilities','outbound/catalogue','outbound/poll','outbound/results'];
check(!$gate::active(),'Inactive by default');
$sentinel=new stdClass;
foreach ($public as $name) {
    check($gate::public_request($sentinel,null,new Fake_Request('/openfablab/v1/public/'.$name))===$sentinel,
          'Default must not block '.$name);
}
$fixture=['active'=>'1','message'=>'Maintenance <fictive>'];
foreach ($public as $name) {
    $request=new Fake_Request('/openfablab/v1/public/'.$name);
    $error=$gate::public_request(null,null,$request);
    check($error instanceof WP_Error && $error->code==='openfablab_maintenance' && $error->data['status']===503,
          'Public route blocked '.$name);
    $headers=$gate::rest_headers(new Fake_Response(['code'=>$error->code]),null,$request)->headers;
    check($headers['Cache-Control']==='private, no-store, max-age=0','Maintenance response must not be cached');
}
foreach ($tech as $name) {
    check($gate::public_request($sentinel,null,new Fake_Request('/openfablab/v1/'.$name))===$sentinel,
          'Signed recovery path unchanged '.$name);
}
check($gate::public_request($sentinel,null,new Fake_Request('/wp/v2/pages'))===$sentinel,'Other WordPress routes unchanged');
check($gate::public_request(null,null,new Fake_Request('/OPENFABLAB/v1/PUBLIC/Animations')) instanceof WP_Error,
      'Case-insensitive WordPress routes have the same maintenance state');
$class=new ReflectionClass($gate);
$shown=$class->getProperty('shown');
foreach (['reservations','account','calendar','machines','resources'] as $name) {
    $shown->setValue(null,false);
    $html=$gate::shortcode(false,'openfablab_'.$name);
    check(str_contains($html,'Maintenance temporaire') && str_contains($html,'Maintenance &lt;fictive&gt;'),
          'Every shortcode and alias must display escaped message');
}
check($gate::shortcode(false,'openfablab_account')==='','Only one notice for several shortcodes');
check($gate::shortcode(false,'other_shortcode')===false,'Do not intercept unrelated shortcodes');
$wpdb->value=serialize($fixture);
$fixture=['active'=>'0','message'=>''];
check($gate::active(true),'Locked enqueue checks current database state rather than cached option');
check($gate::public_request($sentinel,null,new Fake_Request('/openfablab/v1/public/reserve'))===$sentinel,
      'Returning to service does not require touching the page');
echo $GLOBALS['passed']." contrôles WordPress maintenance OK\n";
