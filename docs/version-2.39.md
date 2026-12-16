# OpenFabLab 2.39 · stable

[Installer](installation.md) · [Mettre à jour](upgrade.md) · [WordPress](wordpress.md) · [MCP](mcp.md) · [Catalogue](catalogue-2.38.md)

**Compatibilité :** seule la mise à jour 2.38 → 2.39 est validée. Un passage direct depuis 2.37 ou une version antérieure n’est pas qualifié. Le manifeste ne liste pas de versions applicatives sources : il accepte uniquement SQLite 35 et cible 35, sans migration. La découverte d’une version plus récente ne valide pas la mise à jour. Une 2.30 sous SQLite 33 est incompatible avec ce paquet.

## Ce qui change depuis la 2.37

### Un assistant pour préparer la journée

« Qui participe à l’atelier ? », « Quelles factures restent à régler ? » ou « Que dois-je relancer ? » Le connecteur MCP passe de **41 à 66 outils**, avec **63 permissions configurables**. Selon les droits accordés : résumé du jour, participants et âges disponibles, recherche de fiches et historique individuel, présences et pointage, visiteurs anonymes, facturation et relances.

Inscrire quelqu’un exceptionnellement à un atelier complet ne crée pas une place publique. L’inscription ordinaire, la dérogation nominative et l’augmentation volontaire de capacité sont trois actions distinctes. Les règles familiales, les permissions et les approbations continuent de s’appliquer.

Chaque assistant local ou distant a son propre accès révocable. Le renommer ne renouvelle pas son jeton. Les notifications Discord configurées détaillent les écritures, pas les consultations. MCP reste facultatif, désactivé par défaut : aucune exposition distante automatique.

### Des bilans qui suivent les exercices

Les sélecteurs proposent les années disponibles. Un devis, sa facture et son paiement peuvent relever d’années différentes : une facture de décembre réglée en janvier reste dans le bilan de décembre, le règlement dans la trésorerie de janvier. Les dates suivent le fuseau local. Les bilans annuels de facturation s’exportent en XLSX et PDF avec prise en charge de la signature graphique. Les textes des rapports d’activité antérieurs restent modifiables.

### Une borne plus autonome

Les raccourcis **Animations** et **Mon compte** rejoignent l’en-tête. Le pied de page s’adapte mieux au portrait et la navigation s’harmonise avec les neuf thèmes, notamment Noël. La récupération de l’identifiant sur la borne et en ligne transmet aussi le QR de pointage au destinataire vérifié, quand l’envoi est configuré. Ce QR ne sert pas à se connecter au compte.

### Des écrans plus réactifs, un calendrier plus lisible

Les calculs de Statistiques et l’ouverture d’Exports ont été allégés. La page Santé affiche ses formulaires avant les diagnostics ; les lectures d’état et de version OTA ne bloquent plus cette navigation dans les scénarios reproduits. L’impression hebdomadaire privilégie l’A4 paysage et empile les événements simultanés par jour.

## Validation et limites

- Au FougèresLab, la mise à jour 2.38 → 2.39 sur Synology a réussi les 20 étapes, avec construction Docker, sauvegardes PRE/POST, conservation des fichiers et échanges WordPress Normal/Test. L’équipe confirme une navigation satisfaisante vers Santé et un calendrier sans fond noir à l’export PDF direct de Safari sur Mac. Cela ne qualifie pas tous les PDF, matériels ou usages MCP.
- Sur banc local, avec une réponse agent simulée à trois secondes, la page Santé a répondu en moins de 10 ms au lieu d’environ trois secondes. Ce n’est pas un engagement de performance sur un autre serveur.
- Sur 127 tests ciblés du ZIP, 125 réussissent. Les deux écarts sont expliqués : contrôle de `.gitignore` réservé au dépôt, et ancienne assertion HTML ne tenant pas compte du badge « Prévisionnel ». Les exclusions Docker ont été vérifiées et la location en cours est bien visible. Huit contrôles supplémentaires de protection et de concurrence ont réussi. Les 26 signalements du lot élargi ont aussi été reproduits sous 2.38.
- 622 relevés Chromium et WebKit, dont un sous-ensemble sans préfixe. L’installation neuve, la sauvegarde et la restauration ont été éprouvées en Python/WSGI isolé. **Docker sur volume entièrement vide reste à qualifier.** Pas de kit de première activation OTA dans cette release.

## Correspondance des sources et de l’archive

Le [ZIP stable](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/OpenFabLab-2.39.zip) est identique à la RC1 installée. Les mentions de candidate dans sa documentation et son manifeste décrivent la qualification d’origine, pas une autre version. Aucune réinstallation nécessaire. Le tag public v2.39 reprend le code du commit applicatif local `d98e96932c2591e26a9166d5ea4a20c7a49359e8` avec les notices stables actualisées. Les 461 fichiers du runtime sont inchangés. [Empreintes officielles](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/SHA256SUMS).

L’agent facultatif 1.3 utilise le protocole local 1 ; le niveau 2 du manifeste décrit l’archive. WordPress Reservations 2.36 est inchangé. Pour les détails de fonctionnement, voir [inscriptions, dates et rapports](version-2.38.md).

## Repères de diagnostic

En cas d’attente sur votre serveur, distinguez le rendu de la page et la fin des observations. Dans l’inspecteur réseau, les deux réponses administratives de Santé distinguent l’attente du verrou de stockage (`guard`) et la durée de la vue (`view`) en millisecondes. Ces durées sont partielles, sans secret. Noter les seuls temps, pas les cookies ni le contenu des requêtes.
