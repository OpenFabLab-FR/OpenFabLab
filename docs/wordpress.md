# WordPress avec OpenFabLab 2.39

## Application 2.39 stable · extension 2.36

Si la 2.36 est déjà installée, ne rien réinstaller. Son ZIP reste identique ; l’ancien intitulé 2.28 du README embarqué ne fait pas foi. Consulter la [notice corrigée](../wordpress/openfablab-reservations/README.md) et le [mode maintenance](#disponibilité-des-services--plugin-236). Protocole 4, révision 3.

Le plugin 2.36 distingue les adultes autorisés des enfants, sans QR tiers. Installer le [ZIP officiel 2.36](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/openfablab-reservations-2.36.zip) vérifié avec [SHA256SUMS](https://github.com/OpenFabLab-FR/OpenFabLab/releases/download/v2.39/SHA256SUMS) dans Extensions → Ajouter une extension → Téléverser, puis activer. Avant de remplacer une ancienne extension, sauvegarder d’abord la configuration et les pages, remplacer l’extension existante sans la désinstaller, vider les caches de scripts et contrôler les cinq shortcodes. Préserver les clés séparées Normal et Test. Utiliser uniquement des comptes fictifs en Test ; examiner l’état du relais, les capacités et l’ouverture avant de lever la maintenance. Pour revenir en arrière, restaurer le plugin précédent sans effacer les réglages, avec le runtime compatible.

## Préparer le raccordement

OpenFabLab fonctionne sans WordPress. Pour activer le relais, prévoir WordPress en HTTPS, PHP 8.1+, OpenSSL AES-GCM, InnoDB, REST et JavaScript. Sauvegarder les deux applications. Configurer dans OpenFabLab l’URL HTTPS du site et associer les clés avec celles de l’extension pour chaque environnement. OpenFabLab initie les échanges vers le site : aucun port entrant du serveur à ouvrir pour le relais. Il reste seul responsable des places et listes d’attente.

## Les cinq shortcodes

Dans Gutenberg, utilisez un bloc **Code court**. La page de chaque
environnement doit utiliser l’attribut correspondant :

| Shortcode pour le site public | Usage |
| --- | --- |
| `[openfablab_reservations environment="production"]` | Affiche les animations et permet de réserver selon les règles du FabLab. |
| `[openfablab_calendar environment="production"]` | Affiche le calendrier public : ouvertures et animations publiées. |
| `[openfablab_machines environment="production"]` | Affiche les ressources que vous choisissez de publier. |
| `[openfablab_account environment="production"]` | Relie une page Mon compte aux coordonnées, à la famille, aux QR Codes et aux réservations. |

Le cinquième shortcode, `[openfablab_resources environment="production"]`, est un alias de `openfablab_machines`. Le mode détaillé des ressources utilise
`[openfablab_machines environment="production" mode="detailed"]`.
Seules les informations que l’équipe a choisi de publier sont reprises.

Les variantes **Test** utilisent `environment="test"`. Utilisez une
installation distincte pour les essais avec des données fictives :
le shortcode Test ne garantit pas une base distincte. Le sélecteur
partagé peut proposer FR, EN, DE, ES et FI. Ne placez pas Mon compte ni
ses routes privées derrière un cache de page/CDN.

## Ouvrir Mon compte

Configurez HTTPS, la notice de confidentialité WordPress et le SMTP
OpenFabLab. Dans **Réglages → Usagers et permissions → Comptes en ligne**,
renseignez l’URL HTTPS de la page, activez l’espace puis, si souhaité,
autorisez les créations. Publiez la page après validation et enregistrez-la
avec le plugin actif pour associer son URL au bon environnement. Les liens
de Réservation conservent l’animation sélectionnée, sans imposer un compte.

- **Manuelle** : l’équipe examine chaque nouvelle demande après clic sur
  le lien de confirmation de l’adresse.
- **Automatique** : un adulte admissible sans doublon est activé après
  confirmation. Un cas ambigu n’accorde aucun accès et invite à contacter
  l’équipe.
- **Conditionnelle** : même traitement des cas simples ; les cas incertains
  sont transmis à l’équipe. Une fiche historique n’est pas revendiquée
  automatiquement grâce à une adresse partagée.

Le choix du mode n’impose pas une validation administrative pour retrouver
un identifiant. La connexion et les confirmations se font avec un lien
temporaire, à usage unique, dans le navigateur d’origine et avec un clic
explicite. Un identifiant ou QR Code de borne n’est pas un mot de passe.
Pour en savoir plus : [usages et familles](utilisation.md),
[réglages](configuration.md) et [sécurité](../SECURITY.md).

Après vérification de l’adresse et du destinataire, le dernier message de récupération peut joindre le QR de pointage. Le premier lien de confirmation n’en contient pas.

## Disponibilité des services — plugin 2.36

Dans **Réglages → OpenFabLab Reservations → Disponibilité des services**,
l’administrateur WordPress peut activer une maintenance et personnaliser le
message sans accès au NAS. Le mode, désactivé par défaut, ne concerne que les
services et shortcodes OpenFabLab. Les appels publics reçoivent une réponse
HTTP 503 non mise en cache ; aucun nouveau dépôt de réservation n’est accepté
après l’activation. Les demandes antérieures et les opérations signées de
synchronisation ne sont pas effacées, bloquées ou rejouées.

Après activation et désactivation, purgez au besoin les caches tiers qui
servent déjà le HTML des pages concernées, ainsi que tout cache CDN configuré
pour mettre REST en cache. Vérifiez le message en navigation privée. Un ancien
formulaire peut rester visible dans un onglet, mais son action REST est refusée.
