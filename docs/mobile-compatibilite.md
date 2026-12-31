# App OpenFabLab · contrat facultatif

OpenFabLab n’a besoin d’aucune app. Le projet mobile, sa station et ses paquets
signés restent séparés. Aucune découverte réseau ou exposition automatique.
La 2.42 n’installe ni ne distribue l’app.

## Ce qui fait foi

L’app 1.2 et la station existante utilisent le format signé 1. L’entrée
`hosts` lie le schéma SQLite 36 à l’empreinte canonique SHA-256 de 35 fichiers
Python du moteur. Le numéro présenté par le serveur est informatif. Le moteur
privé de la station reste celui qui a été approuvé. La station contrôle
l’installation courante séparément, tient compte de la maintenance et du
verrou d’opération et vérifie à nouveau la compatibilité sous verrou avant
une action. Un module modifié, même à numéro identique, n’est pas approuvé
d’office. Ne pas supprimer ces vérifications ni éditer le profil signé.

Contrôle **hors ligne**, sur une extraction de confiance et une copie de
qualification cohérente hors service, sans WAL actif :

```sh
python3 tools/check_mobile_contract.py . /chemin/de/test/openfablab.db
```

Le contrôle lit uniquement les empreintes, le numéro du schéma et les colonnes
requises pour accès, fréquentation, activités et gestion. Il ne consulte pas
les lignes. Il ne suppose pas que tous les modules sont activés. Il complète
le contrôle signé de la station, sans le remplacer : la 1.2 ne contrôle pas
automatiquement chaque colonne. En cas d’écart, suspendre les accès mobiles
et qualifier le contrat avant déploiement. Un prochain changement du moteur
exige revue et tests ; si nécessaire, préparer dans le projet indépendant une
app signée compatible avec les deux contrats, à installer avant le serveur.

## Installation déjà équipée

1. Vérifier la station et l’app 1.2 avec la 2.40 ou la 2.41 ; conserver les volumes privés
   séparés (état, clés Web Push, sessions, appareils, préférences, historique,
   dernière version signée), l’origine HTTPS, le certificat et le chemin.
2. Mettre à jour uniquement le serveur selon [le guide](upgrade.md). La station
   peut suspendre les opérations durant la maintenance. Ne pas réinitialiser
   l’icône d’accueil iOS, les autorisations ou les abonnements.
3. Après la santé confirmée, actualiser la même app et contrôler l’état, la
   version serveur, le compteur, une activité et les préférences. Ne pas forcer
   d’écriture en cas de suspension. Aucune offre mobile requise pour la 2.42.

## Pour une autre structure

La station n’est pas un simple site statique. Utiliser uniquement une station
autorisée du projet indépendant. Préparer sur un hôte privé un dossier de
moteur vérifié et des stockages distincts (configuration, état persistant,
sockets temporaires). Renseigner ses propres chemins absolus pour la base, la
source active, le moteur privé et le verrou OTA, son origine HTTPS exacte,
sa sonde interne et la clé publique approuvée. Le proxy doit fixer l’autorité
et le protocole ; réserver le socket au frontal autorisé. Conserver le chemin
actuel /stat/mobile/ et le préfixe /stat : leur portabilité n’est pas acquise.
Configurer le nom et le logo de la structure dans le logiciel, l’illustration
dans l’app ; vérifier le contact de notification, les clés, la politique
d’accès, le certificat et le service Web Push propres à ce site. Ne pas copier
les secrets, sessions, origines ou abonnements d’un autre atelier. Garder le
canal de publication privé fermé tant qu’il n’est pas provisionné. Une
diffusion générique de la station nécessitera encore une recette indépendante.

## Pictogrammes

Source unique : module mobile04/web/icons.js de l’app 1.2, embarqué à
l’identique dans static/workshop-icons.js. La fonction activityIcon utilise
titre, indices disponibles et repli calendar ou box. Aucun texte n’est transmis
à un service externe. Les écrans sans description peuvent choisir un repli
différent ; aucune métadonnée interne n’est ajoutée aux réponses publiques.
Comparer le fichier octet pour octet lors de chaque évolution. Pas de champ
supplémentaire, de nouveau droit ou d’API de personnalisation.
