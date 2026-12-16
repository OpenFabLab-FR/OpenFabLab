# Installer OpenFabLab sur un Synology compatible

**OpenFabLab 2.39 stable** · [ZIP applicatif](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/OpenFabLab-2.39.zip) · [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/SHA256SUMS). Suivre les [étapes communes](installation.md) sur stockage neuf : SQLite 35, [WordPress 2.36](wordpress.md) et [agent](update-agent.md) facultatifs. Le kit de première activation n’est pas distribué. Pour des données existantes, consulter la [compatibilité](upgrade.md). La recette sur stockage vierge concerne Python/WSGI, pas Docker.

Guide public générique, **pas** une procédure privée d’une installation existante. Vérifier sur la documentation du modèle que DSM et Container Manager/Docker sont disponibles et que l’architecture est 64 bits. Tous les NAS Synology ne sont pas équivalents. Voir [compatibilité](platform-compatibility.md).

Dans le Centre de paquets, installer Container Manager si le modèle le propose. Créer un dossier de projet neuf, y extraire l’archive vérifiée puis ouvrir Projet → Créer et utiliser le `compose.yaml` fourni. Examiner le port 5080 et les montages relatifs `data` et `backups` ; choisir des dossiers persistants et les autorisations nécessaires au processus, sans permissions universelles.

Ne pas remplacer les volumes d’une installation existante par ceux de cet exemple. Ne pas transmettre de secret au gestionnaire de projet public. Un `.env` propre au serveur reste privé. Éviter les conteneurs concurrents sur la même SQLite. Construire l’image selon les fonctions disponibles de Container Manager ou depuis un terminal administrateur du serveur avec les commandes Compose du [guide commun](installation-common.md).

Après démarrage, contrôler la santé et ouvrir `/stat/` depuis le réseau local autorisé. Configurer PIN, identité, protection des données et intégrations. `restart: unless-stopped` est conservé ; vérifier le redémarrage de Container Manager/du projet après un reboot DSM. Une URL publique du NAS n’est pas nécessaire pour les réservations WordPress : OpenFabLab initie HTTPS vers WordPress.

Conserver base, fichiers privés, branding, PIN, secrets et configurations dans les emplacements persistants choisis. Faire une sauvegarde complète cohérente en fonctionnement ou arrêter proprement pour une copie froide complète ; ne pas copier seulement une SQLite ouverte. Tester une restauration sur un projet isolé sans communications externes.

La mise à jour 2.38 → 2.39 a été confirmée sur Synology avec l’agent 1.3 déjà opérationnel. Cela ne certifie pas toutes les versions de DSM ni tous les modèles. Pour une installation existante, ne pas appliquer les commandes de démarrage à un volume en service. Lire [mise à jour](upgrade.md), [exploitation](installation-common.md) et [sauvegarde/restauration](backup-restore.md).
