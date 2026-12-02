# OpenFabLab 2.27 — Version stable

Cette version rassemble les travaux réalisés depuis la dernière stable publique, OpenFabLab 2.23. Le plugin WordPress Reservations facultatif est lui aussi en **2.27**. L’agent de mise à jour reste en **1.2** ; l’application utilise le schéma SQLite **31**.

## Accueil et comptes usagers

- Choisissez les informations à demander aux usagers : certains champs, comme la nationalité ou la commune, peuvent être obligatoires, facultatifs ou masqués. Les formulaires modernisés distinguent les données réellement requises et donnent accès à la notice et à la charte de la structure. Les données historiques ne sont pas effacées.
- Si vous activez cette option, une personne peut ouvrir son accès en ligne après confirmation de l’adresse e-mail déjà enregistrée pour une fiche éligible. **L’option est désactivée par défaut.** Un rapprochement incertain reste à examiner par l’équipe, depuis le Répertoire ou les Demandes de comptes. Les demandes antérieures ne sont pas traitées rétroactivement.

## Réservations et animations

- Depuis WordPress, les cartes distinguent une réservation, une inscription en liste d’attente et l’accès aux détails d’une animation. Le récapitulatif demande une confirmation explicite ; seule la réponse d’OpenFabLab indique si la place est confirmée. Être en liste d’attente ne réserve pas de place.
- L’organisation des animations regroupe notes internes, recherche des intervenants et suivi compact des réservations. Les présences sur inscription et les participants non inscrits alimentent le bilan d’occupation sans créer de fausses réservations ni de passages.

## Bilans, territoire et MCP

- Les vues **Synthèse**, **Fidélisation** et **Animations** comparent deux périodes : passages, usagers uniques, nouveaux comptes, premières fréquentations, temps de présence, réservations et occupation réelle selon la vue.
- La carte territoriale utilise les contours administratifs et représente des données agrégées par commune ou intercommunalité, sans géolocaliser d’adresse. Recherchez les territoires par nom et corrigez un rattachement statistique sans modifier la commune déclarée. Les exports de diffusion protègent les petits effectifs.
- Le connecteur MCP, facultatif et désactivé par défaut, peut donner accès aux statistiques agrégées, au calendrier, aux notes internes, aux intervenants et à la maintenance selon les droits accordés. Les nouveaux droits ne sont pas accordés aux clients existants par défaut. Les approbations, l’historique, les opérations groupées et l’annulation des opérations admissibles restent disponibles. Les messages déjà envoyés ne sont pas annulables ; un assistant externe peut traiter les données hors de votre réseau.

## Installation et mise à jour

Téléchargez `OpenFabLab-2.27.zip` et comparez son empreinte à `SHA256SUMS`. Avec l’agent 1.2, une mise à jour depuis la **2.23** migre SQLite **30 → 31** ; depuis la **2.18**, **29 → 31** ; depuis les versions privées 2.24 à 2.26, SQLite reste en **31**. Le schéma 28 doit suivre le parcours historique vers la 2.18 avant de continuer. Gardez une sauvegarde indépendante ainsi que les sauvegardes PRE et POST. Ne restaurez pas la PRE sans protéger les nouvelles écritures.

Si vous utilisez WordPress, mettez d’abord à jour l’application, puis remplacez l’extension par `openfablab-reservations-2.27.zip` **sans la désinstaller**. Les pages, shortcodes, réglages et clé du relais sont conservés.

[Installer](installation.md) · [Mettre à jour et restaurer](upgrade.md) · [Configurer WordPress](wordpress.md) · [Configurer le MCP](mcp.md)
