# OpenFabLab 2.40 · 26 décembre 2026

[Installation](installation.md) · [Migration et repli](upgrade.md) · [WordPress](wordpress.md) · [Nouveaux droits MCP](catalogue-2.40.md)

**OpenFabLab 2.40** permet de conserver la trace d’une animation annulée, de préparer un report et de garder les commandes de la borne accessibles en cas d’affluence.

## Avant la mise à jour

**Seul le passage 2.39 → 2.40 a été validé.** Le manifeste accepte SQLite 35 comme unique schéma source et cible SQLite 36. Il ne valide pas les versions applicatives antérieures. Sauvegardez séparément OpenFabLab et votre site. En maintenance, remplacez d’abord l’extension WordPress si vous l’utilisez, puis importez le ZIP applicatif. Attendez la réussite des contrôles et des échanges Normal/Test. L’agent 1.3 déjà opérationnel reste en place.

Pour un retour, préservez l’état courant et testez la 2.39 sur une copie de PRE 35. N’ouvrez jamais une base 36 en 2.39. Ne restaurez pas une ancienne copie en écrasant des écritures plus récentes.

## Annuler sans effacer, reprogrammer sans réinscrire

L’équipe annule une séance entière après confirmation. La date, l’auteur, le motif interne éventuel, les inscriptions, l’attente et les pointages sont conservés. Une séance déjà publiée indique « Annulée » jusqu’à la fin de sa fenêtre publique. Elle n’accepte plus d’inscription, de promotion ou d’acceptation d’une place. Les bilans distinguent les annulations des animations réalisées et gardent les chiffres historiques.

« Dupliquer » permet de prévoir un report sans date ou de préparer une séance liée, non publiée, sans transfert automatique. Un message modifiable aide l’équipe à prévenir les personnes concernées, en regroupant les destinations et en indiquant les adresses manquantes. La préparation n’envoie rien.

## Accueil et Gestion

Quand la liste déborde sur la borne verrouillée en paysage, seules les présences défilent. Les compteurs et les arrivées restent accessibles. La vue portrait à vide est plus compacte. La saisie manuelle est plus facile à trouver si la caméra manque.

Les filtres d’Activités et la navigation de date s’adaptent aux écrans étroits. Les onglets mobiles montrent la rubrique active. Les périodes du Résumé sont explicites, sans changement de calcul : animations sur 14 jours, réservations sur 30 jours.

## Assistant facultatif

Sept outils supplémentaires portent le catalogue à 73 outils et 70 permissions : annuler une séance, préparer son report ou un brouillon, enregistrer un retour, relire son reçu, enregistrer un règlement intégral confirmé ou suivre un devis. Les sept droits sont désactivés pour les clients existants. Les cinq écritures demandent un aperçu et une confirmation ; l’approbation humaine est activée par défaut. Le connecteur ne signe pas les devis, n’émet pas de facture et ne réalise aucune transaction bancaire.

## Portée de la validation

La mise à jour sur une installation Synology existante et les échanges du relais ont été confirmés. Sur banc isolé : migration interrompue puis reprise, sauvegardes et retour sur copie, installation neuve Python/WSGI, relais WordPress, Chromium et WebKit. Il ne s’agit pas d’une validation de tous les matériels, des accès MCP distants ou d’un démarrage Docker sur volume vide. Pas de kit de première activation OTA distribué.

Les ZIP sont ceux de la RC1 validée, sans modification. Les mentions RC1 à l’intérieur retracent cette origine. Si elle est déjà installée, aucune réinstallation n’est nécessaire. Les guides du tag v2.40 font référence.

[Application 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/OpenFabLab-2.40.zip) · [Reservations 2.40](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/openfablab-reservations-2.40.zip) · [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.40/SHA256SUMS)
