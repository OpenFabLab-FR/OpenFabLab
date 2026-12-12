<?php
if (!defined('ABSPATH')) { exit; }

/** Pure state transitions; callbacks serialize writes on the relay connection lock. */
final class OpenFabLab_Availability_Clock {
    public const OFFLINE = [5,10,15,30,60];
    public const RECOVERY = [5,10,15];
    public const CATALOGUE_TTL = 900;

    public static function settings(array $values): array {
        $offline=(int)($values['offline_minutes'] ?? 15);
        $recovery=(int)($values['recovery_minutes'] ?? 5);
        return [
            'enabled'=>($values['automatic'] ?? '')==='1',
            'since'=>max(0,(int)($values['automatic_since'] ?? 0)),
            'offline'=>60*(in_array($offline,self::OFFLINE,true)?$offline:15),
            'recovery'=>60*(in_array($recovery,self::RECOVERY,true)?$recovery:5),
        ];
    }

    public static function tick(array $config,array $state,int $now,int $catalogue,?int $heartbeat=null): array {
        $seen=min($now,max(0,(int)($state['seen'] ?? 0)));
        $cadence=max(10,min(60,(int)($state['cadence'] ?? 60)));
        $outage=max(0,(int)($state['outage'] ?? 0));
        $stable=max(0,(int)($state['stable'] ?? 0));
        $samples=max(0,(int)($state['samples'] ?? 0));
        $lost=max($config['since'],$seen)+$config['offline'];
        $stale=max($config['since']+$config['offline'],$catalogue+self::CATALOGUE_TTL);
        if ($config['enabled'] && !$outage && $now>=min($lost,$stale)) {
            $outage=min($lost,$stale); $stable=0; $samples=0;
        }
        $fresh=$catalogue>0 && $catalogue<= $now && $now-$catalogue<self::CATALOGUE_TTL;
        $continuity=($seen>0 && $now-$seen<=3*$cadence+15);
        if (!$config['enabled']) { $outage=0; $stable=0; $samples=0; }
        if (!$continuity || !$fresh || $catalogue<$outage) { $stable=0; $samples=0; }
        if ($heartbeat!==null) {
            if ($outage && $fresh && $catalogue >= $outage && $now>$seen) {
                if (!$stable) { $stable=$now; $samples=0; }
                $samples=min(9999,$samples+1);
                // Only a new completed cycle can end a recovery, not a page load.
                if ($samples>=2 && $now-$stable >= $config['recovery']) {
                    $outage=0; $stable=0; $samples=0;
                }
            }
            $seen=$now; $cadence=max(10,min(60,$heartbeat));
        }
        return compact('seen','cadence','outage','stable','samples');
    }

    public static function status(array $values,array $state,int $now,int $catalogue): array {
        $cfg=self::settings($values);
        $clean=self::tick($cfg,$state,$now,$catalogue);
        $manual=($values['active'] ?? '')==='1';
        $phase='available';
        if ($clean['outage']) { $phase=$clean['stable']?'recovering':'automatic'; }
        elseif ($cfg['enabled'] && (!$clean['seen'] || $now-$clean['seen']>3*$clean['cadence']+15
                 || !$catalogue || $now-$catalogue >= self::CATALOGUE_TTL)) { $phase='interrupted'; }
        $reason=$manual?'manual':($phase==='recovering'?'stabilizing':($phase!=='available'?
            (!$clean['seen'] || $now-$clean['seen']>3*$clean['cadence']+15?'relay_interrupted':'catalogue_stale'):null));
        return ['state'=>$manual?'manual':$phase,'automatic_state'=>$phase,'reason'=>$reason,
            'manual'=>$manual,'automatic_enabled'=>$cfg['enabled'],'active'=>$manual || (bool)$clean['outage'],
            'last_valid_communication'=>$clean['seen'] ?: null,
            'catalogue_at'=>$catalogue ?: null,'interrupted_since'=>$clean['outage'] ?: null,
            'recovering_since'=>$clean['stable'] ?: null];
    }
}
