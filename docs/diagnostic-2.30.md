# Exporter un diagnostic OpenFabLab

Si l’application répond, connectez-vous comme administrateur et ouvrez
**Réglages → Système et sauvegardes → Santé, sauvegardes et données**.
Choisissez **Exporter un diagnostic**. Ce ZIP n’est pas une sauvegarde.

Sur l’hôte, copiez `technical_diagnostic.py` depuis le ZIP applicatif ou
[téléchargez-le seul](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.30/technical_diagnostic.py).
Vérifiez son SHA-256 dans les empreintes de la release puis conservez-le dans
un dossier privé. Avec Python 3 disponible localement, exécutez :

```sh
python3 -B ./technical_diagnostic.py --database /chemin/prive/openfablab.db \
  --state /chemin/prive/etat-agent --backups /chemin/prive/deploiements \
  --container openfablab --agent openfablab-updater-agent --http 5080 --http-prefix /stat \
  --output ./diagnostic-openfablab.zip
```

Remplacez les chemins et le port par ceux de votre installation. Le port,
optionnel, n’est contrôlé que sur la boucle locale, sans suivre les redirections.
L’absence de Docker ou d’un dossier ne bloque pas les autres rubriques.
L’outil ne lit pas la base hors application lorsqu’un journal SQLite est
présent : il n’essaie ni de le rejouer ni de restaurer un fichier.

Sur DSM sans Python sur l’hôte, si l’agent OTA fonctionne, utilisez Python
dans son conteneur **déjà actif**. Dans une tâche ponctuelle, définie par
l’utilisateur et exécutée par l’administrateur du serveur, utilisez la
commande ci-dessous en renseignant uniquement des chemins déjà montés dans
l’agent. La redirection est effectuée sur l’hôte, dans un dossier privé :

```sh
umask 077
set -C
ota_docker=$(command -v docker || printf '%s' /var/packages/ContainerManager/target/usr/bin/docker)
"$ota_docker" -H unix:///var/run/docker.sock exec -i openfablab-updater-agent \
  python -B - --database /chemin/monte/openfablab.db \
  --state /chemin/monte/etat-agent --backups /chemin/monte/deploiements \
  < /dossier/prive/technical_diagnostic.py > /dossier/prive/diagnostic-openfablab.zip
```

Si Docker et Python sont tous les deux indisponibles, ne démarrez pas
l’application uniquement pour faire le diagnostic. Notez le statut des
conteneurs et la disponibilité du stockage depuis DSM ; utilisez ensuite
l’outil sur un support de diagnostic autorisé. En cas d’échec, ne transmettez
pas un fichier vide. Le ZIP contient seulement une synthèse texte et JSON.
Il n’inclut ni journaux complets, ni URL, ni valeurs privées, ni chemins,
ni copie SQLite. Une absence de données n’atteste pas le bon état du serveur.
