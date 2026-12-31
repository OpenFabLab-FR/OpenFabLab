# De la 2.40 ou 2.41 à la 2.42

**Depuis la 2.39 (SQLite 35), aucun passage direct.** Suivre [le guide 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/blob/v2.40/docs/upgrade.md) : sauvegarde, extension Reservations 2.40 d’abord si utilisée, puis application 2.40. Contrôler le schéma 36 et la santé avant une seconde sauvegarde et le passage en 2.42. Ne pas ouvrir la base 36 avec la 2.39.

Installation neuve : [guide distinct](installation.md). Seul le parcours
2.40 ou 2.41 → 2.42 est visé ici. Le manifeste exige le schéma SQLite 36 et cible
36, sans nouvelle table ni migration. Il ne garantit pas la compatibilité
d’une autre source. Ne pas contourner un refus de version ou de schéma.

1. Conserver le ZIP de la version de départ (2.40 ou 2.41), la configuration, les clés, les données privées et
   une sauvegarde complète indépendante dont la restauration a été éprouvée.
   Prévoir l’espace libre et une fenêtre sans écritures. En présence du relais,
   passer en maintenance et traiter les demandes en attente. Écarter toute
   opération OTA non résolue. Ne pas modifier le profil Gestion pendant l’OTA.
2. **Conserver Reservations 2.40**, l’agent 1.3 connecté et l’app 1.2.
   Ne pas installer le kit de première activation. Pour une future dépendance
   WordPress différente, suivre l’ordre de sa notice ; l’agent ne modifie pas
   le site WordPress.
3. Dans Mises à jour, rechercher la version officielle puis télécharger et vérifier. À défaut, contrôler le [ZIP officiel](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.42/OpenFabLab-2.42.zip) avec [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.42/SHA256SUMS) et utiliser l’import :
   Gestion → Réglages → Système et sauvegardes → Mises à jour → Importer un ZIP.
   Sélectionner uniquement `OpenFabLab-2.42.zip`, puis **Vérifier le ZIP**.
   Dans les deux cas, vérifier l’état prêt, la version
   cible et **36 → 36**. Confirmer une seule fois. L’essai isolé de l’import
   local se déroule après consentement et avant interruption.
4. Attendre **UPDATE_SUCCESS**, puis contrôler la 2.42, la santé HTTP, les
   reçus PRE et POST, données et fichiers privés, permissions, réservations,
   échanges WordPress Normal/Test si configurés et [station mobile](mobile-compatibilite.md).
   Ne rouvrir les écritures qu’après vérification.
5. En cas d’échec, conserver l’état actuel, les journaux et les reçus privés.
   Ne pas interpréter une déconnexion comme un échec ni relancer à l’aveugle.
   [Diagnostic de reprise](update-agent.md). Pour un repli, essayer le runtime
   de départ et sa configuration **sur une copie du PRE 36**, hors réseau et sans
   intégrations actives. Comparer les écritures survenues depuis PRE avant
   toute décision de restauration. Ne jamais écraser une base vivante ni
   ouvrir une base de schéma supérieur avec un ancien moteur.
