# Installer OpenFabLab 2.40

[Application 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/OpenFabLab-2.40.zip) · [Reservations 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/openfablab-reservations-2.40.zip) · [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/SHA256SUMS)

Les mentions RC1 dans les paquets correspondent à leur qualification initiale. Ces fichiers sont exactement les archives stables. Les guides du tag v2.40 font référence.

Utiliser le ZIP applicatif vérifié fourni séparément, pas une archive GitHub de sources ni le ZIP du plugin. Partir d’un répertoire neuf et de données vides. En présence de données existantes, suivre [la mise à jour](upgrade.md). WordPress et l’agent local sont facultatifs.

1. Vérifier le SHA-256, extraire dans un dossier neuf et réserver un stockage
   persistant pour les données et les sauvegardes.
2. Démarrer l’application selon la plateforme ci-dessous. Une nouvelle base
   SQLite 36 est créée. Garder l’accès initial privé.
3. Créer le PIN administrateur par la commande d’initialisation locale ; suivre
   l’assistant pour choisir les modules, l’identité et les langues.
4. L’agent séparé est facultatif. L’application fonctionne sans lui et peut
   être installée directement en 2.40. Ne pas transposer un kit d’activation
   historique à la 2.40 ; voir [le guide de l’agent](update-agent.md).
5. Installer [Reservations 2.40](wordpress.md) séparément, uniquement si
   vous souhaitez publier un calendrier, des ressources, des réservations
   ou un espace usager WordPress.

Guides : [Linux](installation-linux.md), [Raspberry Pi](installation-raspberry-pi.md),
[Windows](installation-windows.md), [Synology](installation-synology.md).
Pour des données existantes, suivre [la mise à jour](upgrade.md), pas une installation neuve.
Pour les commandes, aller directement aux [procédures communes](#démarrage-actuel).

Sous Linux, vérifier l’archive depuis le dossier de téléchargement avec
`sha256sum OpenFabLab-2.40.zip` ; sous macOS, `shasum -a 256 OpenFabLab-2.40.zip` ;
sous PowerShell, `Get-FileHash -Algorithm SHA256 OpenFabLab-2.40.zip`.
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

Le nom local `openfablab:v2.31` est un alias de construction conservé pour la compatibilité des configurations contrôlées par l’agent. Il ne prouve pas la version : construire à partir du ZIP vérifié dans un projet isolé, sans réutiliser une image ni écraser l’alias d’une autre instance. Vérifier **V2.40** dans l’interface et **SQLite 36** dans Système. Ne pas renommer l’image dans un projet enregistré auprès de l’agent.

Vérifier que l'utilisateur du processus peut créer et conserver les fichiers dans les montages. Ne pas contourner un refus d'accès par des permissions globales ouvertes. Aucun chemin de NAS, nom de domaine ou reverse proxy particulier n'est imposé par cette distribution.

### Initialisation

Ouvrir `/stat/` avec le Compose fourni, ou `/` avec Python sans préfixe. L'installation est vide : aucun usager, machine, tarif ou PIN prédéfini. La configuration initiale Admin est réservée à l'accès local autorisé. Pour Docker, depuis un accès administrateur au serveur :

```sh
docker compose exec application python -m openfablab reset-admin-pin --database /data/openfablab.db
```

Avec Python sans Docker, utiliser `.venv/bin/python -m openfablab reset-admin-pin --database openfablab.db` depuis le projet après initialisation, en indiquant le véritable chemin de votre base si différent.

Ouvrir le chemin privé émis sur **votre** instance dans les dix minutes, définir un nouveau PIN, puis configurer le Modérateur si nécessaire. Ne publier ni ce lien ni les PIN. Compléter [la configuration](configuration.md), les informations aux usagers et la protection réseau avant ouverture.

Continuer avec [la prise en main](prise-en-main-2.16.md). Le démarrage sur
stockage vide a été testé en Python/WSGI isolé, sans agent. La mise à jour sur Synology a inclus une construction Docker, pas un démarrage Docker sur volume vide. Cette dernière recette reste à effectuer.
