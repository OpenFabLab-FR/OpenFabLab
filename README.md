# OpenFabLab

**[OpenFabLab 2.39 stable](https://github.com/OpenFabLab-FR/OpenFabLab/releases/tag/v2.39)** · SQLite 35 · WordPress Reservations 2.36 facultatif · agent OTA 1.3 facultatif.

[Télécharger l’application](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/OpenFabLab-2.39.zip) · [SHA-256](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/SHA256SUMS) · [Installer](docs/installation.md) · [Nouveautés depuis la 2.37](docs/version-2.39.md)

**Le logiciel qui facilite l’accueil, l’organisation et le suivi de votre FabLab.**

Né au FougèresLab, OpenFabLab a été conçu pour les équipes qui accueillent du
public, organisent des ateliers et entretiennent un parc de machines. Le
logiciel est libre (MIT), modulaire et auto-hébergeable : vous choisissez les
fonctions utiles à votre atelier et l’équipement qui héberge vos données.

[Site officiel](https://openfablab.fr) ·
[Extension WordPress 2.36](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/openfablab-reservations-2.36.zip) ·
[Documentation](docs/index.md) · [Licence MIT](LICENSE)

## Pour quels lieux ?

FabLabs associatifs ou municipaux, tiers-lieux et ateliers partagés.
Commencez avec les modules dont votre équipe a besoin, que l’accueil soit
assuré par des bénévoles, des FabManagers ou les deux.

## Au quotidien

- **Accueillir les personnes** : comptes usagers et familles, accueil de visiteurs
  sans compte et prise en charge par l’équipe.
- **Suivre les passages** : arrivées et départs sur la borne tactile, par QR Code
  ou identifiant ; fréquentation et occupation.
- **Organiser les activités** : OpenLab, horaires exceptionnels, calendrier,
  animations, aperçu, duplication, export de programmes, inscriptions et listes d’attente.
- **Gérer le programme avec un assistant compatible** : le [connecteur MCP](docs/mcp.md)
  facultatif propose 66 outils et 63 permissions. Consultez le résumé du jour ou préparez un atelier avec les seules autorisations accordées à chaque client.
- **Proposer un espace usager (facultatif)** : depuis WordPress, les
  personnes peuvent accéder à leurs coordonnées, leur famille, leur QR Code
  de borne et leurs réservations, sans compte WordPress.
- **Réserver et prêter** : créneaux, locations gratuites ou payantes ; une
  réservation ne vaut pas remise du matériel.
- **Gérer les ressources** : machines, salles, équipements, tutoriels PDF et
  fiches accessibles par QR Code avec fabricant, modèle et caractéristiques.
- **Assurer la maintenance** : états, interventions, signalements facultatifs,
  rappels et suivi des remises en service.
- **Suivre l’activité** : devis, tarifs, factures, bilans et statistiques.
  Abonnements et crédits sont facultatifs.
- **Adapter le logiciel** : modules, identité visuelle, cinq langues, rôles et
  [intégrations facultatives](docs/integrations.md).

Les cinq langues de l’interface sont FR, EN, DE, ES et FI. Les contenus que
vous rédigez ne sont pas traduits automatiquement. WordPress, Discord,
les e-mails, les annonces vocales et l’agent de mise à jour restent facultatifs.
La borne est conçue pour le tactile et l’administration s’adapte aux petits
écrans ; aucune conformité générale RGAA ou WCAG n’est revendiquée.

## Installer ou mettre à jour

1. Vérifiez les [prérequis](docs/platform-compatibility.md) de votre serveur :
   [Synology](docs/installation-synology.md), [Linux](docs/installation-linux.md),
   [Raspberry Pi 64 bits](docs/installation-raspberry-pi.md) ou
   [Windows avec environnement Linux](docs/installation-windows.md).
2. Utilisez l’archive officielle `OpenFabLab-2.39.zip`, vérifiez son SHA-256 et suivez le
   [démarrage sur un stockage neuf](docs/installation.md).
3. Créez le premier PIN sur le réseau autorisé, suivez l’assistant, puis
   [configurez la borne et ouvrez les modules utiles](docs/prise-en-main-2.16.md).

Pour une instance existante, commencez par une [sauvegarde vérifiée](docs/backup-restore.md)
et choisissez [la procédure de mise à jour](docs/upgrade.md). La diffusion du kit de première activation est différée ; [l’agent](docs/update-agent.md) est facultatif et le
service web n’accède pas au socket Docker.

**Installation existante :** seule la mise à jour 2.38 → 2.39 (agent 1.3, SQLite 35 → 35) est validée. La détection d’une version plus récente ne valide pas un passage direct depuis la 2.37 ou une version antérieure. La 2.39 déjà installée ne doit pas être réinstallée : le ZIP est identique à la RC1. Pour une installation neuve, la recette a porté sur Python/WSGI ; le démarrage Docker sur volume vide reste à qualifier.

Le [guide WordPress](docs/wordpress.md) présente le relais et ses cinq shortcodes.

## Participer

[Contribuer](CONTRIBUTING.md) · [Signaler un problème](https://github.com/OpenFabLab-FR/OpenFabLab/issues) ·
[Historique](CHANGELOG.md) · [Roadmap](ROADMAP.md) · [Sécurité](SECURITY.md).
Ne joignez ni base, ni sauvegarde, ni données personnelles à un ticket public.

L’auto-hébergement donne la main sur le stockage, les accès et les
sauvegardes. Il ne garantit pas à lui seul la conformité au RGPD :
la structure reste responsable des informations qu’elle recueille et
de leur conservation. Il n’y a pas d’intégration de paiement bancaire
en ligne ; HelloAsso reste à l’étude.

## Remerciements

Merci à Frida Thiele, volontaire au FougèresLab, pour sa contribution à la création des illustrations et des ambiances graphiques d'OpenFabLab. Voir les [crédits et conditions](THIRD_PARTY_NOTICES.md).
