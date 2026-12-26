# Passer de la 2.39 à OpenFabLab 2.40

[Application 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/OpenFabLab-2.40.zip) · [Reservations 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/openfablab-reservations-2.40.zip) · [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/SHA256SUMS)

Pour un nouveau déploiement, consulter [l’installation](installation.md). Une RC1 2.40 déjà installée ne doit pas être réinstallée. [Qualification et limites](version-2.40.md).

Périmètre : 2.39, SQLite 35, agent 1.3 déjà connecté. Le manifeste ne filtre pas par version applicative source : il exige SQLite 35 et cible 36. Ne pas en déduire la compatibilité des versions antérieures. Le niveau d’archive 2 est distinct du protocole local 1.

1. Réserver une fenêtre sans écritures. Mettre les parcours publics en maintenance, vider la file des demandes en cours et vérifier les deux environnements. Contrôler l’espace disponible et l’absence d’opération non résolue.
2. Conserver les deux anciens ZIP, la configuration, les clés, la sauvegarde complète privée vérifiée et une sauvegarde indépendante du site WordPress. Contrôler les deux nouvelles empreintes avec SHA256SUMS. Ne pas toucher au profil Gestion.
3. Si WordPress est utilisé, remplacer l’extension 2.36 par 2.40 sans désinstallation ni changement des clés, puis vérifier les échanges Normal et Test. [Relais et caches](wordpress.md).
4. Dans Gestion → Réglages → Système et sauvegardes → Mises à jour, importer uniquement OpenFabLab-2.40.zip. Contrôler source, cible et migration avant validation. Attendre UPDATE_SUCCESS. Vérifier PRE 35 et POST 36, santé, agent, données, autorisations, catalogues et clients existants avant réouverture.
5. En cas d’incident, suspendre les écritures et conserver les états, reçus et journaux. Ne pas forcer une opération, retirer un verrou ni ouvrir la 36 en 2.39. Vérifier d’abord la 2.39 sur une copie isolée de PRE 35 et de sa configuration ; préserver séparément la 36. Après toute écriture postérieure au PRE, réconcilier aussi les demandes du relais avant toute décision de restauration. Pas de restauration automatique.

## Historique de la stable 2.39 — non applicable à la 2.40

### De 2.38 à 2.39

1. Prévoir une fenêtre sans écritures. En présence du relais, suspendre les actions publiques avec la maintenance WordPress, laisser finir les demandes en vol et vérifier les deux canaux. Écarter toute opération OTA non résolue.
2. Vérifier le [ZIP applicatif](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/OpenFabLab-2.39.zip) avec [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/SHA256SUMS). Conserver le paquet source, le plugin précédent et une sauvegarde privée complète indépendante vérifiée, ainsi que la configuration et les clés hors du dossier de données. Vérifier espace disque, accès et sauvegardes. Ne pas modifier le profil Gestion pendant l’opération.
3. Dans Réglages → Système et sauvegardes → Mises à jour, importer OpenFabLab-2.39.zip. Vérifier 2.38 → 2.39 et 35 → 35 avant de confirmer. Aucune migration de schéma, aucun changement de Compose ou de kit.
4. Attendre UPDATE_SUCCESS. Vérifier santé, version et schéma, agent, reçus PRE et POST, données et liens, accès, profil et clients existants, affichage de la borne. Conserver Reservations 2.36, contrôler le relais et le parcours de réservation avant de sortir de maintenance. Ne pas faire de test d’écriture sur des comptes réels.
5. En cas d’échec, maintenir la suspension, préserver l’état courant, les reçus et journaux. Ne pas supprimer de verrou, relancer une opération incertaine ni forcer une ancienne version. Tester sur une copie isolée le runtime 2.38 avec son PRE 35 et sa configuration correspondante. Si une écriture a eu lieu après PRE, pas de restauration automatique : faire une nouvelle sauvegarde de l’état courant et réconcilier les changements, réservations et demandes du relais avant toute décision. Conserver le plugin 2.36 et les réglages associés.

[Agent et secours](update-agent.md) · [Sauvegardes et restauration](backup-restore.md) · [Notes de version](version-2.39.md).

## Archives des procédures

Les [anciennes procédures conservées au tag 2.37](https://github.com/OpenFabLab-FR/OpenFabLab/blob/v2.37/docs/upgrade.md) ne décrivent pas une trajectoire prise en charge vers 2.39. Ne pas les enchaîner.

## Parcours historique vers 2.14.4

Consulter uniquement pour restauration historique le [guide d’époque](https://github.com/OpenFabLab-FR/OpenFabLab/blob/v2.37/docs/upgrade.md#parcours-historique-vers-2144).
