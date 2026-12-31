# Agent local de mise à jour — installation et secours

## Agent 1.3 et protocole local 1

**OpenFabLab 2.42 fonctionne sans agent.** Sur une installation équipée,
conserver l’agent 1.3 (protocole 1, format du manifeste de niveau 2).
[Passer de la 2.40 ou 2.41 à la 2.42](upgrade.md). Ne jamais monter le socket Docker
dans le service web.

## Première activation facultative

Réservée à une **2.42 fonctionnelle sur SQLite 36 sans agent**. Le kit
`OpenFabLab-Activation-OTA-1.3-pour-2.42.zip` est privé, pour banc isolé ;
l’activation réelle sous Docker et DSM reste à qualifier. Vérifier séparément
les deux ZIP, conserver le dossier d’installation complet, le ZIP applicatif
d’origine et une sauvegarde restaurable. Sur Linux, suivre le [guide du kit](../tools/agent-setup/README.md)
et lancer l’assistant local dans le kit extrait. Sur DSM sans terminal,
utiliser ses modes explicites. Le contrôle vérifie avant toute interruption
l’identité du projet et de l’image, les fichiers, la base, les capacités et
les volumes. Après activation, vérifier le reçu et la connexion de l’agent
dans Gestion. Ne pas réutiliser le kit pour réparer un agent existant.

## Canal officiel

Pour une stable publiée, dans **Version officielle GitHub**, choisir **Vérifier les versions**.
Une réponse en cache, périmée ou en erreur ne propose pas de téléchargement.
Attendre au moins une minute avant de relancer une vérification manuelle. La recherche ne télécharge pas l’archive. Lire le résumé puis
choisir **Télécharger et vérifier**. Le dépôt fixe OpenFabLab-FR/OpenFabLab,
son identité, le tag, l’asset HTTPS, le SHA-256 fourni par GitHub et chaque
empreinte du manifeste sont contrôlés par l’agent. La compatibilité SQLite
n’est établie qu’après lecture du paquet. Une version incompatible est refusée.
L’import manuel reste disponible en secours avec un ZIP de confiance.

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
