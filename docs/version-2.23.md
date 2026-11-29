# OpenFabLab 2.23 — nouvelle version stable

Cette publication rassemble les nouveautés depuis la **2.18**. Les versions
2.19 à 2.22 étaient des étapes privées de développement et de qualification.

## Un assistant pour préparer votre programme

Le **connecteur MCP** permet à un assistant compatible de consulter les
ressources et les animations, puis, selon ses droits, de créer, modifier,
dupliquer, publier ou retirer une animation de la publication. Vous choisissez
les droits de chaque client et les validations à demander pour les brouillons,
les animations déjà publiées et les changements de visibilité.

L’historique accessible depuis le Résumé présente les changements avant/après.
Les demandes peuvent être regroupées, approuvées ou refusées d’un coup.
Les retours arrière individuels ou groupés vérifient les modifications
ultérieures et les données liées avant d’intervenir. Ils **n’annulent pas**
les e-mails ou notifications déjà envoyés ; la synchronisation WordPress
est distincte. Les notifications Discord peuvent récapituler les opérations
rapprochées d’un groupe.

Le connecteur est **facultatif et désactivé par défaut**. Il utilise HTTPS
sur le réseau local, un jeton révocable par client et, si nécessaire, un
proxy de confiance explicitement configuré. L’auto-hébergement d’OpenFabLab
ne signifie pas que le traitement par un assistant externe reste local.
[Configurer le connecteur MCP](mcp.md).

## Programmer les animations et présenter les ressources

- Prévisualisez et dupliquez vos animations ; exportez le programme d’une
  période et retrouvez vos activités avec la recherche améliorée.
- Gérez les paramètres de réservation pris en charge via MCP, notamment la
  limite personnalisée d’une liste d’attente déjà active. La réduire ne
  retire aucune personne déjà inscrite sur cette liste.
- Enrichissez les fiches de machines et ressources avec fabricant, modèle,
  caractéristiques, liens de documentation et tutoriels. Les fiches gardent
  leur accès par QR Code. Le [plugin WordPress facultatif](wordpress.md) permet
  une présentation détaillée des informations que vous choisissez de publier.

## Rattacher une réservation au bon compte

Rattachez une réservation existante sans nouvelle inscription ni changement
des places ou de la présence. Le responsable familial déjà confirmé peut
être inscrit dans un autre groupe au même créneau. À défaut, l’administrateur
peut poursuivre après une confirmation supplémentaire, consignée dans
l’historique. L’identité et l’âge de la fiche apparaissent dans les écrans
et exports sans effacer les informations d’origine.

La version comprend aussi des améliorations de recherche, d’ergonomie,
de notifications et de stabilité. Voir l’[historique détaillé](../CHANGELOG.md).

## Installation et mise à jour

- **Application 2.23**, **SQLite 30**, **agent facultatif 1.2**, **plugin WordPress facultatif 2.20**.
- Depuis la **2.18**, la mise à jour directe migre SQLite **29 → 30** avec
  l’agent **1.2**. Depuis la **2.21** au schéma 30, aucune migration.
- [Installation neuve](installation.md) · [Mise à jour et retour arrière](upgrade-2.23.md) ·
  [Vérifier les empreintes](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.23/SHA256SUMS).
