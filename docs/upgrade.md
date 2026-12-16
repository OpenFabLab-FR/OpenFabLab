# Mettre à jour vers OpenFabLab 2.39

**Nouveau FabLab ?** Utilisez directement le [guide d’installation](installation.md). Une 2.39 RC1 fonctionnelle est déjà la version stable : aucun remplacement, aucune rotation de jeton. L’archive qualifiée est inchangée.

| Installation | Décision |
| --- | --- |
| 2.38 RC1, SQLite 35, agent 1.3 déjà connecté | Parcours validé vers 2.39, schéma 35 inchangé. |
| 2.37 ou antérieure, même sous SQLite 35 | Passage direct non qualifié. Ne pas lancer sur le serveur en service ; évaluer séparément sur copie isolée. |
| Tout autre schéma, dont la 2.30 sous SQLite 33 | Le manifeste refuse la mise à jour directe. |

Le manifeste exige `source_schemas: [35]` et cible 35, sans liste de versions applicatives sources. L’agent exige une version strictement plus récente et applique aussi ses contrôles de configuration, d’intégrité et de compatibilité. « Nouvelle version » n’est pas une autorisation de migrer. Ne modifiez jamais le manifeste. Le niveau d’archive 2 est distinct du protocole local 1.

## De 2.38 à 2.39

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
