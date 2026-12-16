# Agent local de mise à jour — installation et secours

## Agent 1.3 et protocole local 1

**OpenFabLab 2.39 fonctionne sans agent.** Pour une 2.38 avec agent 1.3 opérationnel, conservez-le et suivez le [parcours OTA](upgrade.md). Le manifeste de niveau 2 est distinct du protocole local 1.

Aucun kit de première activation 2.39 n’est distribué : qualification sur Docker différée. Ne pas utiliser un ancien kit. L’installation vierge fonctionne sans agent.

La 2.39 déjà installée n’est pas une mise à jour d’elle-même. Découverte et téléchargement ne remplacent pas la [vérification du point de départ](upgrade.md). Ne jamais donner au service web l’accès direct au socket Docker. Protéger les fichiers d’état, les autorisations du volume et le canal local de l’agent. Aucune activation automatique sur un nouvel hôte.

## Mise à jour depuis l’administration

Dans **Réglages → Système et sauvegardes → Mises à jour** : vérifier, préparer,
examiner les étapes, puis confirmer l’installation. La confirmation expire après
trente minutes et ne sert qu’une fois. Fermer la page n’autorise rien de plus.
Une préparation peut être annulée avant toute interruption. L’agent ne lance
jamais une mise à jour automatiquement à l’arrivée d’une release.

Le téléchargement exige le dépôt officiel public identifié, HTTPS, une stable,
son tag/commit, l’URL exacte de l’asset, son digest SHA-256 fourni par GitHub et
un manifeste complet. Ce n’est pas une signature indépendante du compte GitHub :
la confiance repose sur le dépôt officiel et le transport TLS. Une ancienne
release sans ces métadonnées reste manuelle. L’[import ZIP local](upgrade.md)
est un mode séparé : manifeste obligatoire et provenance à vérifier par
l’administrateur, sans exiger une release GitHub.

Préparation : contrôle source/configuration, build sur base propre, budget de
couches, copie privée, essai isolé de la cible, vrai HTTP Gunicorn, source encore intacte.
Installation : écritures propres avant arrêt, sauvegarde chaude, arrêt, PRE froide
et image source, contrôle du schéma, intégrité/FK/historique/réglages, runtime, HTTP,
Normal/Test, POST et image cible. Chaque sauvegarde est restaurée et la base
ouverte en isolation ; la présence d’un ZIP seule n’est pas une validation.

Les rapports visibles n’exposent ni commandes libres ni valeurs de secrets. Les
preuves détaillées dans `state` sont privées ; ne pas publier les sauvegardes,
configurations ou empreintes de lignes issues d’une vraie installation.

## Révoquer ou récupérer indépendamment du web

Depuis une tâche administrateur locale, l’entrée opérateur fournit :

- `disable` : refuse les nouvelles mises à jour, sans tuer brutalement une
  opération déjà engagée ni supprimer la base ou les sauvegardes.
- `enable --confirm ENABLE-LOCAL-OPENFABLAB-AGENT` : réactivation explicite.
- `diagnose --job IDENTIFIANT` : état préservé, image/fichiers/base/volumes ;
  aucune restauration ou migration.
- `resume --job IDENTIFIANT --confirm RESUME-IDENTIFIANT` : uniquement la cible
  déjà installée et vérifiée, nouvelle ouverture puis contrôles et POST.

Ne pas effacer les reçus ou le verrou d’une opération active. Un arrêt brutal
reste une décision humaine : ne pas réexécuter l’installation ni remettre une
ancienne application sur une base migrée. Si la cible est incomplète ou si un
contrôle refuse, préserver les données, les images et toutes les preuves ; faire
examiner le diagnostic. Aucun retour arrière destructeur automatique n’existe.
