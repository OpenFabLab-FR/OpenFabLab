# Agent local de mise à jour — installation et secours

## Agent 1.3 et protocole local 1

**OpenFabLab 2.37 fonctionne sans agent.** Pour une 2.36 avec agent 1.3 opérationnel, conservez-le et suivez le [parcours OTA](upgrade.md). Le manifeste de niveau 2 est distinct du protocole local 1.

La diffusion du kit facultatif de première activation pour 2.37 est différée. Seule sa validation hors Docker a été effectuée. Il vise exclusivement une installation neuve 2.37 déjà fonctionnelle, SQLite 35, sans agent. Ne pas importer de kit dans le champ ZIP applicatif, ni réutiliser un kit antérieur ou le kit de transition 1.2 → 1.3.

## Historique : 2.29 et 2.30

Les ZIP 2.29 et 2.30 exigent un agent 1.3 pour la mise à jour intégrée. Le protocole du
socket local reste 1 ; le niveau 2 du manifeste contrôle la compréhension
de l’archive, pas le protocole du socket. L’agent 1.2 refuse l’archive avant
extraction : ne modifiez pas le manifeste pour contourner ce refus.
Pour une 2.27 avec un agent 1.2 connecté, voir le [kit 1.3](../tools/agent-upgrade-13/README.md).
Le kit 1.3 fourni est strictement le même que dans la 2.29 : il remplace
l’agent 1.2 existant sur son profil 2.27 qualifié, pas l’application. Ce
n’est pas un kit d’activation à partir de zéro sur la 2.30. Il exige un
agent connecté et refuse une installation neuve sans agent. Installez
directement le web 2.30 sans agent et utilisez le parcours manuel si vous
n’avez pas d’agent compatible ; ne transposez pas les kits historiques.
Il n’existe pas ici de procédure générique d’activation neuve 1.3 qualifiée.

## Compatibilité de la stable 2.27

L’agent **1.2**, protocole local **1**, comprend les versions à deux
composants. Le ZIP 2.27 accepte les schémas **29, 30 et 31** : la
[mise à jour](upgrade.md) migre 29 ou 30 vers 31 ; depuis 31,
aucune migration. Une instance 2.27 ne doit recevoir aucune nouvelle
proposition pour cette même release. Le schéma 28 n’est pas accepté.
L’adaptation d’un agent **1.1.0 public** peut commencer par le
[kit générique de préparation 1.2](../tools/agent-transition/README.md),
sur un hôte de test. Il valide les empreintes et construit une image,
mais ne bascule aucun conteneur et n’est ni un installateur vierge ni
un kit universel DSM. Les adaptations historiques d’un FabLab ne sont
pas interchangeables avec le kit générique et ne sont pas distribuées.
Sans recette de remplacement et de restauration adaptée à votre hôte,
conservez le parcours manuel. Ne recopiez pas les reçus d’un autre hôte.

## Choisir son mode

La mise à jour manuelle reste possible. Le web fonctionne sans agent. Pour les
mises à jour intégrées, l’administrateur du serveur installe et autorise une fois
un agent séparé. Il dispose du socket Docker : c’est un composant privilégié,
dont les fichiers et la politique doivent être protégés comme un accès root.
Ne jamais monter ce socket dans le conteneur web.

L’API Unix authentifiée n’accepte que vérifier, préparer, suivre, annuler une
préparation, importer un ZIP et installer après confirmation. Aucun terminal, URL, chemin, commande,
montage ou secret fourni par le navigateur. Les opérations de récupération et
d’installation de l’agent ne sont pas accessibles à cette API.

## Première activation sur une installation 2.16.0

Le [kit générique 2.16.0](../tools/agent-setup/README.md) sépare la
vérification, la préparation et l’activation. Il exige le SHA-256 du ZIP
approuvé, le runtime correspondant et une confirmation explicite. Il ne
modifie pas la base et ne remplace pas un agent déjà connecté.
Télécharger le kit et l’application depuis la [release 2.16.0](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.16.0)
et vérifier leurs deux empreintes. Le kit contient l’agent 1.1.0 (protocole
local 1) ; la version d’un agent existant ne change pas avec celle du web.
Réserver l’activation à un administrateur système, après sauvegarde. Le
parcours nécessite un hôte Linux/DSM avec Docker local, les véritables
binaires Docker/Compose, un service et des montages conformes au guide du kit.

## OpenFabLab 2.15.5 et l’agent

Un agent compatible déjà installé et connecté peut mettre à jour une
instance au schéma 28 vers la V2.15.5. La V2.15.5 n’ajoute pas de kit
d’activation initiale : pour une installation neuve, l’application
fonctionne sans agent. Ne pas réutiliser un kit ciblant un autre runtime.
L’agent d’origine de la 2.15.0 n’accepte pas l’import ZIP.

## Référence historique : installation initiale sur 2.15.2

Le ZIP applicatif validé conserve son installateur historique 2.15.0.
Sur une installation 2.15.2 sans agent, utiliser le kit séparé
`OpenFabLab-Agent-Setup-2.15.2.zip`, avec le ZIP applicatif officiel de la
[release 2.15.2](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.15.2).
Suivre [le guide du kit](../tools/agent-setup-2.15.2/README.md) :
vérifier, préparer, puis activer avec confirmation explicite. Le kit ne
migre pas la base et ne remplace pas l’image web. Un agent déjà connecté
n’a pas besoin d’être réinstallé. Une installation sans agent peut
continuer à fonctionner et être mise à jour manuellement.

Pour un runtime 2.15.1, utiliser uniquement son
[kit historique](../tools/agent-setup-2.15.1/README.md).

### Procédure historique sur 2.15.0 uniquement

Précondition : **application 2.15.0 installée et saine, SQLite 26**, manifeste
exact de son archive approuvée. La migration initiale 25→26 est une autre opération.
Un paquet DSM privé peut fixer les chemins de l’exploitant ; ne pas réutiliser
ses valeurs sur un autre serveur.

Sur une autre installation Docker/Compose, le responsable prépare une politique
JSON privée, appartenant à root, sans écriture groupe/autres. Champs obligatoires :
`protocol` (1), `project`, `compose_file`, `service`, `data`, `database`, `backups`,
`state`, `socket`, `token_file`, `repository_id` (1399693198), `docker`, `docker_root`,
`enabled` (booléen), `web_gid` (groupe effectif du processus web).

Les chemins sont absolus, sans lien symbolique, et approuvés localement. La base
canonique est `data/openfablab.db`. État agent, canal Unix, sauvegardes et données
doivent être indépendants. Le canal contient uniquement socket et jeton : groupe
web autorisé en lecture/connexion, sans écriture dans le répertoire. Les autres
fichiers agent restent root privés. Le responsable doit connaître le vrai service
Compose et disposer du Docker CLI et du plugin Compose compatibles du serveur.
Les agencements complexes sont refusés, pas devinés.

L’entrée opérateur réellement fournie est `python -m updater_agent`, avec options
globales `--policy CHEMIN_POLITIQUE --helper-image ID_IMAGE_SHA256`, puis :

- `setup-check --manifest CHEMIN_MANIFESTE` : lecture de production, SQLite,
  empreintes distinctes image/conteneur/stockage, Compose, espace et Normal/Test.
- `setup-prepare --manifest CHEMIN_MANIFESTE --docker-cli CHEMIN_CLI --compose-cli CHEMIN_COMPOSE` :
  construit une image agent séparée et teste ses clients, sans arrêter le web.
- `setup-install --manifest CHEMIN_MANIFESTE --confirm AUTHORIZE-LOCAL-AGENT-2.15.0` :
  exige l’image préparée et son reçu, réalise PRE, ajoute seulement deux variables
  et un canal Unix monté en lecture seule, redémarre **la même** application,
  contrôle santé/données/Normal-Test et réalise POST.

Cette installation initiale interrompt brièvement le web. Le Compose résolu peut
contenir des valeurs auparavant interpolées : il est conservé en mode root 0600,
jamais joint à un rapport public. L’original et l’image sont préservés en PRE.
Les environnements privilégiés/volumes inconnus, un agent déjà présent ou une
normalisation inattendue de Compose provoquent un refus avant arrêt.

Le conteneur agent utilise sa propre image, un socket Unix local et les seules
racines fixes de la politique. Aucun port réseau entrant n’est ouvert par l’agent.
Il doit accéder en HTTPS au dépôt officiel et, pour le contrôle signé, à WordPress.
Le build peut nécessiter l’accès au registre Python et aux dépendances épinglées.
Les aides de migration/test n’ont aucun accès réseau externe ni socket Docker.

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
release sans ces métadonnées reste manuelle. L’[import ZIP local](upgrade-2.15.5.md)
est un mode séparé : manifeste obligatoire et provenance à vérifier par
l’administrateur, sans exiger une release GitHub.

Préparation : contrôle source/configuration, build sur base propre, budget de
couches, copie privée, migration isolée, vrai HTTP Gunicorn, source encore intacte.
Installation : écritures propres avant arrêt, sauvegarde chaude, arrêt, PRE froide
et image source, migration, intégrité/FK/historique/réglages, runtime, HTTP,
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

## Références et limites

Au FougèresLab, l’exploitant confirme la mise à jour 2.15.5 → 2.16.0
par import du ZIP depuis l’administration : 20 étapes, PRE/POST, SQLite 28
et agent toujours connecté. L’activation du nouveau kit n’a pas été rejouée
sur ce NAS. Le parcours GitHub de cette release reste à vérifier après
publication ; il n’est pas équivalent à l’essai d’import ZIP.

Le contrôle réel sur votre serveur demeure indispensable. Les essais Mac avec
Docker modélisé ne certifient pas Container Manager, une architecture CPU ou
les ACL de votre Synology. Le journal classe une panne Docker sans conserver
sa sortie brute potentiellement sensible ; une erreur inconnue reste inconnue.

[Montages Docker](https://docs.docker.com/engine/storage/bind-mounts/),
[sécurité du daemon](https://docs.docker.com/engine/security/),
[services Compose](https://docs.docker.com/reference/compose-file/services/) et
[projets Container Manager](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project).
