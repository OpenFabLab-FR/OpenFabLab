# Installer OpenFabLab

## Nouvelle installation : 2.37 stable

Télécharger `OpenFabLab-2.37.zip` et `SHA256SUMS` dans les [versions officielles](https://github.com/OpenFabLab-FR/OpenFabLab/releases). L’installation neuve a été vérifiée en Python/WSGI. Le parcours Docker sur volume vide reste à qualifier, indépendamment de la mise à jour 2.36 → 2.37 validée sur Synology. Le kit facultatif de première activation n’est pas distribué.

Utiliser le ZIP applicatif vérifié fourni séparément, pas une archive GitHub de sources ni le ZIP du plugin. Partir d’un répertoire neuf et de données vides. En présence de données existantes, suivre [la mise à jour](upgrade.md). WordPress et l’agent local sont facultatifs.

1. Vérifier le SHA-256, extraire dans un dossier neuf et réserver un stockage
   persistant pour les données et les sauvegardes.
2. Démarrer l’application selon la plateforme ci-dessous. Une nouvelle base
   SQLite 35 est créée. Garder l’accès initial privé.
3. Créer le PIN administrateur par la commande d’initialisation locale ; suivre
   l’assistant pour choisir les modules, l’identité et les langues.
4. L’agent séparé est facultatif. L’application fonctionne sans lui et peut
   être installée directement en 2.37. Ne pas transposer un kit d’activation
   historique à la 2.37 ; voir [le guide de l’agent](update-agent.md).
5. Installer [Reservations 2.36](wordpress.md) séparément, uniquement si
   vous souhaitez publier un calendrier, des ressources, des réservations
   ou un espace usager WordPress.

Guides : [Linux](installation-linux.md), [Raspberry Pi](installation-raspberry-pi.md),
[Windows](installation-windows.md), [Synology](installation-synology.md).
Pour des données existantes, suivre [la mise à jour](upgrade.md), pas une installation neuve.
Pour les commandes, aller directement aux [procédures communes](#démarrage-actuel).

Sous Linux, vérifier l’archive depuis le dossier de téléchargement avec
`sha256sum OpenFabLab-2.37.zip` ; sous macOS, `shasum -a 256 OpenFabLab-2.37.zip` ;
sous PowerShell, `Get-FileHash -Algorithm SHA256 OpenFabLab-2.37.zip`.
Comparer tous les caractères de l’empreinte à `SHA256SUMS`. Ne pas installer
si elle diffère. Ne pas extraire l’archive par-dessus une installation existante.

## Démarrage actuel

### Python local

Extraire le ZIP applicatif dans un dossier neuf, sans dossier privé voisin nécessaire. Créer `.venv`, installer `requirements.txt`, puis lancer `.venv/bin/python app.py`. L'adresse locale est `http://localhost:5001`. Ce serveur de développement n'est pas destiné à une exposition publique.

Sans configuration explicite, la base canonique est `openfablab.db` dans le projet et les fichiers privés suivent son emplacement. Pour une installation durable, définir `OPENFABLAB_DATABASE` vers un chemin persistant, par exemple un dossier `data/openfablab.db`, et `OPENFABLAB_SECRET_KEY_FILE` dans ce même dossier. Ne jamais pointer une instance de test vers les données d'une installation réelle.

### Docker Compose

```sh
docker compose config --quiet
docker compose build application
docker compose up -d application
```

Le compose fourni publie `5080:8000`, préfixe `/stat`, `restart: unless-stopped` et healthcheck `/stat/sante`. Il monte **`./data:/data`** et **`${OPENFABLAB_BACKUP_HOST_ROOT:-./backups}:/nas-backups`**. Le sous-dossier de sauvegarde initial est `OpenFabLab`, modifiable dans les réglages. Une racine différente peut être définie dans un `.env` privé à partir de `.env.example`, sans y mettre de secret.

Le nom local `openfablab:v2.31` est un alias de construction conservé pour la compatibilité des configurations contrôlées par l’agent. Il ne prouve pas la version : construire à partir du ZIP vérifié dans un projet isolé, sans réutiliser une image ni écraser l’alias d’une autre instance. Vérifier **V2.37** dans l’interface et **SQLite 35** dans Système. Ne pas renommer l’image dans un projet enregistré auprès de l’agent.

Vérifier que l'utilisateur du processus peut créer et conserver les fichiers dans les montages. Ne pas contourner un refus d'accès par des permissions globales ouvertes. Aucun chemin de NAS, nom de domaine ou reverse proxy particulier n'est imposé par cette distribution.

### Initialisation

Ouvrir `/stat/` avec le Compose fourni, ou `/` avec Python sans préfixe. L'installation est vide : aucun usager, machine, tarif ou PIN prédéfini. La configuration initiale Admin est réservée à l'accès local autorisé. Pour Docker, depuis un accès administrateur au serveur :

```sh
docker compose exec application python -m openfablab reset-admin-pin --database /data/openfablab.db
```

Avec Python sans Docker, utiliser `.venv/bin/python -m openfablab reset-admin-pin --database openfablab.db` depuis le projet après initialisation, en indiquant le véritable chemin de votre base si différent.

Ouvrir le chemin privé émis sur **votre** instance dans les dix minutes, définir un nouveau PIN, puis configurer le Modérateur si nécessaire. Ne publier ni ce lien ni les PIN. Compléter [la configuration](configuration.md), les informations aux usagers et la protection réseau avant ouverture.

Continuer avec [la prise en main](prise-en-main-2.16.md). Le démarrage sur
stockage vide a été testé en Python/WSGI isolé, sans agent. Aucun nouveau
build Docker réel ni déploiement neuf sur chaque plateforme n’est revendiqué.


---

## Référence historique : installation 2.13.0

Télécharger l’[application et les empreintes](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.13.0),
vérifier le ZIP puis l’extraire dans un dossier neuf. SQLite **22** est créée
à l’initialisation, sans usagers ni abonnements préchargés. Le module Abonnements
et crédits est **désactivé par défaut** ; l’application fonctionne sans ce module
et sans WordPress. Sons activés à **50 %** pour les préférences absentes,
désactivables dans Réglages → Borne. Les confirmations visuelles sont conservées.

Le plugin facultatif **Reservations 2.13.0** utilise le protocole **4/révision 3**.
Il apporte les nouvelles règles de publication du catalogue ; il s'installe séparément,
sans désinstallation ni changement de secret. Voir [WordPress](wordpress.md),
[les nouveautés 2.13.0](ergonomie-2.13.0.md), [la consolidation conservée](consolidation-2.12.0.md)
et [la configuration](configuration.md).
Les prérequis et les méthodes Python/Compose ci-dessous restent applicables.
Guides : [Linux](installation-linux.md), [Raspberry Pi](installation-raspberry-pi.md),
[Windows](installation-windows.md), [Synology](installation-synology.md).
Une installation existante doit suivre [la mise à jour](upgrade.md) avec sauvegarde.
Depuis 2.11.0, aucune migration : SQLite 22 reste 22. La documentation embarquée
est harmonisée avec la stable, sans changement des fichiers exécutables validés.

## Référence historique : installation 2.9.0

### OpenFabLab 2.9.0 stable

L’application utilise **SQLite 20**, avec le plugin facultatif **Reservations
2.9.0 / protocole 4, révision 3**. Elle fonctionne entièrement sans WordPress.
Télécharger l’[application et SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.9.0),
vérifier l’empreinte, puis extraire dans un dossier neuf. Le
[ZIP du plugin 2.9.0](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.9.0/openfablab-reservations-2.9.0.zip)
ne s’installe que si cette interface publique est souhaitée. Le plugin 2.8.5
reste compatible avec ses affichages antérieurs ; 2.9.0 apporte les nouveaux
compteurs et états d’attente. Voir [le guide 2.9.0](evolution-2.9.0.md).

Une installation existante doit suivre [la mise à jour](upgrade.md), avec
sauvegarde complète et conservation du runtime avant toute intervention.
Les nouvelles installations proposent l’identifiant public visible ; les
installations mises à jour conservent leur mode et leurs paramètres.

Une seule application : [Linux](installation-linux.md), [Raspberry Pi 64 bits](installation-raspberry-pi.md),
[Windows avec Linux](installation-windows.md), [Synology générique](installation-synology.md).
Lire aussi [les limites réellement vérifiées](platform-compatibility.md) et
[les opérations communes](installation-common.md). Aucun essai matériel non
réalisé n’est présenté comme validé. Les ZIP approuvés restent inchangés ; leurs
guides peuvent conserver des mentions de préparation. La documentation du tag
`v2.9.0` reste la référence pour cette ancienne version ; les instructions courantes sont en tête de ce guide.

Prérequis : Python 3.10+ (3.12 dans Docker), navigateur moderne, disque persistant. Le plugin demande WordPress avec PHP 8.1+, OpenSSL AES-GCM, InnoDB, JavaScript et HTTPS ; seul OpenFabLab doit pouvoir joindre WordPress en HTTPS sortant. La borne et l'application fonctionnent sans plugin. Voir [le guide WordPress](wordpress.md) et [les vérifications isolées](candidate-2.8-guide.md).
