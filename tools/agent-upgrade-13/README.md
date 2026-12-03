# Agent OTA 1.3 — mise à niveau depuis la stable 2.27

Depuis une installation 2.27 / SQLite 31 avec agent 1.2 déjà connecté,
télécharger et vérifier `OpenFabLab-Agent-OTA-1.3.zip` d’après les empreintes
de la release, puis extraire l’archive dans un dossier privé appartenant à
`root`. Dans ce dossier, en tant que `root` :

```bash
/bin/bash run.sh stable-227 UPGRADE-AGENT-1.3-FROM-2.27
```

Attendre `AGENT_13_CONNECTED_227`. Ce parcours vérifie l’application en
service, les sauvegardes et Docker avant de remplacer le seul agent, sans
migration de données. Le protocole local reste 1. Avant d’installer la 2.29,
un retour à l’ancien agent reste possible par :

```bash
/bin/bash run.sh stable-227-rollback RESTORE-AGENT-1.2
```

Ne forcez pas la procédure si le dossier d’installation, les montages ou
le reçu de la 2.27 ne correspondent pas. La qualification de ce chemin de
bascule de conteneurs utilise un moteur Docker simulé.

Ce kit ne contient ni politique d’installation, ni jeton, ni données. Il
reconstruit uniquement le conteneur de l’agent à partir de son image déjà
présente. Il exige l’identité vérifiée de l’agent 1.2, le mécanisme de verrouillage
existant, la configuration exacte du nouveau conteneur et une vérification du
canal depuis l’application restée en service. Il ne faut jamais donner le
socket Docker au conteneur web.

Pour une candidate privée V2.28 avec l’incident attesté, la tâche DSM dédiée vérifie l’application et le dossier d’incident,
prépare l’image hors ligne, exige une sauvegarde restaurable, remplace
l’agent, teste son canal authentifié et adopte la V2.28. Elle ne lance
pas l’installation de l’application.
Pour que le moteur ne confonde pas deux fichiers de même taille, l’image
supprime les fichiers hérités à remplacer dans une couche puis ajoute les
octets vérifiés du kit dans la suivante. L’agent 1.2 reste inchangé. Le
script vérifie les empreintes des fichiers dans l’image et le chargement
effectif des modules 1.3 avant la bascule.
Le retour de l’agent ne restaure aucune donnée applicative. L’action indépendante
d’adoption requiert le service V2.28 en fonctionnement, la base au schéma 32 et
la vérification de l’échec préservé d’origine. Elle ne s’exécute pas depuis
l’interface web et ne remplace pas un diagnostic d’autres incidents.
