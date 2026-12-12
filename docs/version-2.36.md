# OpenFabLab 2.36 — historique de la version privée intégrée à la 2.37

Cette version n’est pas publiée. L’application fonctionne sans WordPress et sans MCP. La base neuve est au schéma 35.

- Le calendrier adapte les titres et les horaires à la place disponible. Le détail reste consultable au clavier et au toucher.
- La loupe retrouve des réglages dans huit groupes, sans indexer les valeurs privées. Cherchez par exemple « liste d’attente » pour atteindre directement les règles par défaut, le délai de réponse ou le quota.
- Les réglages WordPress courants sont visibles dès l’ouverture. Le suivi indique si l’attente est désactivée, plafonnée ou sans limite et donne accès à la préparation des animations.
- Dans la fiche d’un adulte, l’administrateur peut, après vérification de l’accord des deux personnes, compléter un lien existant par le lien inverse. Chaque sens se retire séparément. Ni fusion, ni accès au QR de l’autre adulte, ni droit par simple parenté commune. Les réservations déjà faites demeurent.
- Une prochaine action, une échéance facultative et une case de clôture complètent les échanges. Le Résumé les répartit entre les tâches ouvertes et les échéances proches. Pas d’envoi automatique. Recherche étendue aux objets, résumés, catégories et projets.
- Le diagnostic MCP distingue le profil Gestion, le contrôle du volume, le navigateur et les opérations connues. Une modification manuelle des préférences, même remise ensuite à la même valeur, fait obstacle à une annulation MCP antérieure.
- Les analyses individuelles n’affichent plus une comparaison de personnes distinctes. Les indicateurs collectifs et les protections de diffusion demeurent.

## Comment lire les statistiques

Un passage identifié est une session débutée, pas nécessairement terminée. Une personne peut effectuer plusieurs passages. Un visiteur anonyme est une arrivée, pas une durée ni une personne unique vérifiable. Les participations aux animations ne sont pas déduites des réservations.

La présence moyenne dans un intervalle est la somme des durées recouvrant cet intervalle divisée par sa durée. Les graphiques de période utilisent les sessions terminées et divisent par le nombre de jours observés du même jour de semaine (passage identifié ou anonyme). Les jours sans observation ne sont pas des jours d’ouverture présumés. La vue quotidienne borne les sessions ouvertes à l’heure observée. Le pic simultané du jour est une mesure distincte fondée sur les entrées et sorties. Les arrivées anonymes sont comptées dans des intervalles ouverts à droite, sur une autre échelle. Elles ne s’ajoutent jamais à l’occupation.

Deux records indépendants : maximum d’occupation moyenne sur un quart d’heure et maximum d’arrivées sur un quart d’heure. Départage par charge de la série puis date. Le classement peut différer des anciens records combinés ; ne pas les comparer comme des valeurs homogènes. L’arrondi d’affichage ne détermine pas les pics.

Âges au 31 décembre pour les années closes, à la date d’observation pour l’année en cours et le cumul. Anniversaire pris en compte si la date est connue, estimation par différence d’années sinon, inconnus exclus de la moyenne mais visibles dans les tranches. Les taux de renseignement divisent par tous les usagers distincts, même incomplets. Une population vide ne produit pas de pourcentage.

## Installation et mise à jour

La migration directe depuis OpenFabLab V2.30 vers V2.36 n'a pas été testée. La qualification de cette version porte sur une installation neuve et sur la mise à jour depuis la V2.35.

Voir [installation](installation.md), [mise à jour](upgrade.md), [sauvegardes](backup-restore.md), [agent](update-agent.md), [WordPress](wordpress.md) et [MCP](mcp.md). L’agent 1.3 déjà opérationnel est conservé. Le plugin facultatif 2.36 est requis pour la présentation distincte des adultes autorisés dans Mon compte.
