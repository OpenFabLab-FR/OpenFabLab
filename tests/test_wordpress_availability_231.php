<?php
define('ABSPATH',__DIR__);
require __DIR__.'/../wordpress/openfablab-reservations/includes/class-openfablab-availability-clock.php';
$clock=OpenFabLab_Availability_Clock::class;
$off=['active'=>'0'];
$settings=['active'=>'0','automatic'=>'1','automatic_since'=>1000,'offline_minutes'=>5,'recovery_minutes'=>5];
$cfg=$clock::settings($settings);
function check_availability($ok,$label) {
    if (!$ok) { throw new RuntimeException($label); }
    $GLOBALS['checks']=($GLOBALS['checks'] ?? 0)+1;
}
$state=$clock::tick($cfg,[],1000,1000,10);
$status=fn($state,$time,$catalogue,$values=null)=>$clock::status($values??$settings,$state,$time,$catalogue);
check_availability($status($state,1000,1000)['state']==='available','Cycle complet et catalogue');
check_availability($status($state,1100,1000)['state']==='interrupted','Interruption avant seuil');
check_availability(!$status($state,1299,1000)['active'],'Interruption brève maintenue');
check_availability($status($state,1300,1000)['active'],'Interruption prolongée sans cron');
check_availability(!$status($state,1400,1000,$off)['active'],'Automatisme désactivé');
$state=$clock::tick($cfg,$state,1400,1000,10);
check_availability($status($state,1401,1000)['state']==='automatic','Ancien catalogue pas suffisant pour reprise');
$state=$clock::tick($cfg,$state,1410,1405,10);
check_availability($status($state,1411,1405)['state']==='recovering','Reprise non immédiate');
check_availability($status($state,1460,1405)['state']==='automatic','Reprise interrompue sans cron');
$state=$clock::tick($cfg,$state,1500,1405,10);
for ($stamp=1510;$stamp<=1790;$stamp+=10) { $state=$clock::tick($cfg,$state,$stamp,1405,10); }
check_availability($status($state,1799,1405)['active'],'Stabilité insuffisante');
check_availability($status($state,1800,1405)['active'],'Une lecture ne clôt pas la reprise');
$manual=array_replace($settings,['active'=>'1']);
$state=$clock::tick($cfg,$state,1800,1405,10);
check_availability($status($state,1801,1405)['state']==='available','Fin de reprise après nouveau cycle');
check_availability($status($state,1801,1405,$manual)['state']==='manual','La maintenance manuelle reste active');
check_availability($status($state,2101,1405)['active'],'Désactivation manuelle sans réouverture si interruption');
check_availability($status($state,2101,1405,['active'=>'1'])['active'],'Désactivation du mode auto laisse le mode manuel');
$state=$clock::tick($cfg,$state,2200,2190,60);
$state=$clock::tick($cfg,$state,2260,2190,60);
$reloaded=json_decode(json_encode($state),true);
check_availability($status($reloaded,2261,2190)['state']==='recovering','Reprise persistée sur redémarrage');
$state=$clock::tick($cfg,$state,2900,2899,60);
check_availability($status($state,2901,2899)['state']==='recovering','Interruption remet le délai');
echo ($GLOBALS['checks']??0)." contrôles du cycle de disponibilité OK\n";
