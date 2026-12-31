# Première activation de l’agent OpenFabLab

**Kit facultatif pour OpenFabLab 2.42 : diffusion différée.** Cette documentation technique ne vaut pas autorisation d’activation. Il ne migre pas la base et n’installe pas l’application.
Utilisez-le uniquement sur OpenFabLab 2.42 en état de marche, SQLite 36,
sans agent connecté. Un agent compatible déjà installé n’est pas réinstallé.
Le kit embarque l’agent **1.3** ; son protocole local reste en version 1,
distincte du niveau 2 du manifeste ZIP. Ce kit ne doit ni remplacer un agent
déjà opérationnel ni servir à récupérer une mise à jour en échec.
La validation de la cible et de l’archive est testée localement. Le contrôle
sur un Docker Compose isolé, puis la recette de la première activation, restent
nécessaires avant toute installation réelle de ce kit privé.

L’agent est facultatif et privilégié. Son socket Docker n’est jamais monté
dans le service web : seuls le socket Unix de l’agent et son jeton sont
partagés en lecture seule. Le kit n’expose pas de port. Protégez son répertoire,
ses journaux et ses sauvegardes comme des fichiers d’administration.

## Choisir un seul parcours

- **Linux avec terminal** : préparez le serveur, puis utilisez uniquement l’assistant. Entrez les chemins et l’empreinte une seule fois.
- **Synology sans terminal** : préparez le serveur, puis utilisez le parcours manuel DSM par étapes. Vérifiez le rapport de chaque tâche avant de passer à la suivante. Ne cumulez pas ces deux parcours.
- **Agent déjà connecté** : fermez ce guide. Dans Gestion, ouvrez Mises à jour. Aucun kit à exécuter.

## Préparer le serveur

1. Vérifier l’empreinte des **deux** ZIP à partir du fichier d’empreintes
   approuvé reçu séparément, avant extraction ou exécution en root.
   Extraire le ZIP du kit dans un répertoire privé sous contrôle de root.
2. Déployer et configurer l’application. Le service Compose local doit être
   `application`, dans `compose.yaml`, avec `data/openfablab.db` et un
   répertoire distinct pour les sauvegardes. Contrôler la santé et réaliser
   une sauvegarde complète dont la restauration a été essayée à l’écart.
3. Préparer un répertoire agent indépendant, sous contrôle de root, contenant
   `state` et `shared`. Aucun des trois répertoires ne doit être modifiable
   par le groupe ou par les autres. Ne modifier ni les ACL de la base ni
   les droits du dossier des données pour satisfaire un contrôle.
4. Repérer les chemins réels et canoniques (sans lien) du client Docker,
   du binaire Compose et l’ID `sha256:…` de l’image web en cours. Ne pas
   déduire cet ID du nom du conteneur ou d’une étiquette d’image.

## Un seul assistant en terminal Linux

Une fois les deux archives vérifiées et les répertoires préparés, lancer
`sudo bash ./premiere-activation.sh` dans le dossier du kit. Le dialogue
regroupe les trois étapes ci-dessous ; il ne valide jamais à votre place.
La première étape est un contrôle. La construction demande PREPARER ; seule
la dernière confirmation autorise une coupure et une modification de Compose.
Un refus arrête le parcours. Lire le rapport local indiqué à chaque étape.
Pour identifier l’image, depuis le projet, utiliser `docker compose images`
puis `docker inspect --format '{{.Image}}' openfablab` et recouper avec
l’image déployée. Le client et le module Compose montés doivent être fiables,
compatibles Linux et exécutables dans l’image du kit.
Ne relancer **ni l’assistant ni les trois étapes** si le canal existe déjà.

## Alternative sans dialogue (DSM ou contrôle étape par étape)

Depuis le dossier privé du kit, avec un compte système administrateur Linux
ou une tâche DSM ponctuelle root, remplacer **tous** les paramètres par ceux
de l’installation. Répéter la commande pour chaque mode, après examen du
rapport précédent :

```sh
bash ./activate.sh "$ZIP_APP" "$PROJET" "$SAUVEGARDES" "$AGENT" \
  "$DOCKER_CLI" "$COMPOSE_CLI" "$IMAGE_WEB" --check "$SHA_ZIP_APP" 2.42
bash ./activate.sh "$ZIP_APP" "$PROJET" "$SAUVEGARDES" "$AGENT" \
  "$DOCKER_CLI" "$COMPOSE_CLI" "$IMAGE_WEB" --prepare "$SHA_ZIP_APP" 2.42
bash ./activate.sh "$ZIP_APP" "$PROJET" "$SAUVEGARDES" "$AGENT" \
  "$DOCKER_CLI" "$COMPOSE_CLI" "$IMAGE_WEB" --install "$SHA_ZIP_APP" 2.42 \
  --confirm AUTHORIZE-LOCAL-AGENT-2.42
```

`--check` vérifie les capacités, le runtime en cours, SQLite, les montages,
Compose et les intégrations configurées sans écrire dans le projet.
`--prepare` construit et vérifie l’image agent séparée sans arrêt.
La dernière commande seule interrompt brièvement le web ; elle requiert une
préparation conforme, protège l’état PRE et vérifie l’état POST. Examiner
ensuite **Réglages → Système et sauvegardes → Mises à jour**.

En cas de refus, conserver les rapports privés. Ne pas effacer les reçus,
réécrire Compose ni relancer l’installation après un arrêt. Voir le guide
`docs/update-agent.md` de l’application pour le diagnostic hors interface.

La validation locale ne certifie pas Container Manager ni tous les modèles
Synology ou Raspberry Pi. La V2.42 doit encore passer `--check` et
`--prepare` sur le serveur concerné avant d’envisager l’activation.

Une future mise à niveau de l’agent lui-même exige une procédure locale
distincte et approuvée pour cet agent. Ce kit ne remplace pas une instance
connectée et n’expose pas de commande système dans le navigateur.
