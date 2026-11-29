# Mettre à jour OpenFabLab vers la 2.23

| Version de départ | Parcours pris en charge |
| --- | --- |
| Nouvelle installation | [Installer sur un stockage neuf](installation.md), SQLite 30. Aucun agent ni plugin obligatoire. |
| 2.18, SQLite 29, agent 1.2 connecté | OTA directe **29 → 30**, sans version intermédiaire. |
| 2.21 validée, SQLite 30, agent 1.2 connecté | OTA directe **30 → 30**, sans migration. |
| 2.16.1, SQLite 28 | [Rejoindre la 2.18 par le parcours manuel éprouvé](upgrade-2.18.md). Ne pas modifier le manifeste pour forcer l’OTA. |
| Agent absent, incompatible ou politique non reconnue | Faire vérifier le runtime et les reçus par l’administrateur du serveur ; suivre [le guide de l’agent](update-agent.md) ou qualifier une reprise manuelle sur copie avant toute intervention. |

## Avant de confirmer

1. Relever la version, le schéma, l’espace disponible et l’état de l’agent dans **Réglages → Système et sauvegardes → Mises à jour**. L’agent minimum est **1.2**, protocole local 1 ; il doit être autorisé, connecté et sain. L’agent historique 1.1.0 ne prend pas en charge les numéros à deux composants.
2. Créer et vérifier une sauvegarde complète indépendante : base, images/runtime, montages, paramètres et fichiers privés. Garder les éléments ensemble et à l’abri. Tester la restauration sur une copie isolée, sans sorties SMTP, Discord ou WordPress.
3. Rechercher la stable **2.23** dans OpenFabLab. En secours, télécharger [le ZIP exact et SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.23), vérifier le SHA-256 puis choisir **Importer un ZIP**. Ne pas importer le ZIP WordPress dans OpenFabLab.
4. Préparer la mise à jour, vérifier les schémas annoncés et confirmer pendant une période de maintenance. L’agent effectue la sauvegarde **PRE**, la migration si nécessaire, les contrôles de démarrage et la sauvegarde **POST**.

## Après l’installation

Attendre `UPDATE_SUCCESS`. Contrôler le pied de page **V2.23**, SQLite **30**,
les sauvegardes **PRE** et **POST**, ainsi que les usagers, familles,
réservations, listes d’attente et réglages. Si MCP était activé, vérifier
le proxy, les droits et le journal sans recréer le jeton. Le plugin
facultatif [Reservations 2.20](wordpress.md) ne se remplace que si nécessaire,
après l’application et sans désinstallation.

Le trajet 2.18 → 2.23 a été exercé avec les archives exactes, un démarrage
HTTP isolé et des restaurations PRE/POST ; la bascule Docker est simulée
sur ce banc. Le trajet 2.21 → 2.23 a également été validé sur un Synology
en production. La mise à jour ne se lance jamais sans confirmation.

**Note sur le ZIP validé :** lors d’un import local, le descriptif intégré
peut encore afficher « Candidate 2.22 ». C’est un ancien libellé. Vérifier
le numéro technique **2.23** et l’empreinte officielle ; le ZIP testé n’a
pas été reconstruit. La recherche de la stable sur GitHub utilise les notes
de publication corrigées.

## Revenir en arrière

En cas de refus avant l’arrêt, noter le diagnostic : ne pas restaurer par
réflexe. Si la bascule a commencé, laisser l’agent terminer et consulter
son état. Suivre [le secours indépendant du web](update-agent.md#révoquer-ou-récupérer-indépendamment-du-web)
si nécessaire. Ne pas réimporter un ZIP plus ancien. Pour revenir à la
version de départ, restaurer la **PRE** avec son runtime exact, ses
montages et ses réglages. Ne jamais ouvrir une base au schéma 30 avec
la 2.18. Conserver une copie de l’état courant avant d’écraser quoi que
ce soit : les écritures depuis la PRE ne sont pas fusionnées.
