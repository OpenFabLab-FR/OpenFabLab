# OpenFabLab — Roadmap

## Après la 2.37 stable

- Fiche usager, dans les cinq langues : remplacer « Décisions de réservation » par « Blocage des réservations » et « Motif administratif » par « Motif du blocage » si ce libellé est propre à cette section. Explication : « Le pointage et l’accès au compte usager restent disponibles. » Garder « Suspendre les nouvelles réservations », dates, permissions, historique, fonctionnement et schéma.
- Safari/macOS : isoler le fond noir signalé à l’export PDF des graphiques de fréquentation. Comparer à l’écran et à l’impression avec et sans le dégradé transparent de `openlab-traffic-chart` ; l’origine CSS reste à établir.
- Qualifier une installation Docker Compose sur volume vide et la première activation de l’agent 1.3 avant diffusion du kit. Qualifier séparément le retour sous Docker et le client MCP cloud.
- Évaluer séparément les changements en masse de files d’attente, sans activation silencieuse. Les relances locales ne programment aucun courriel.
- Maintenir une distinction entre diffusion et analyses internes ; aucune nouvelle diffusion nominative.

## Suivi historique des chantiers privés

### V2.33 : conditions de qualification privée

- Émission depuis l’autorité HTTPS Gestion distincte : parcours validé sur banc TLS avec une provenance dédiée. Avant activation sur DSM, vérifier que l’entrée Gestion écrase les en-têtes entrants et isole l’amont, puis effectuer la recette cloud. La synchronisation de l’adresse et de l’épinglage MCP reste un lot séparé.
- Tester le client cloud réel et les parcours OTA sur un environnement autorisé ; le banc local ne valide ni le réseau distant ni le basculement DSM.
- La localisation par commune reste disponible. Un géocodage externe des établissements ne doit pas transmettre d’adresse personnelle : à étudier séparément sans rendre la saisie dépendante d’un service externe.

## V2.31 : vérifications après la RC2 privée

- Recette MCP sur les trois réseaux réels après installation ; autonomie du client cloud à qualifier séparément, notamment son stockage sécurisé du jeton.
- Tester une adaptation Royal MCP indépendante du NAS sans donner à l’assistant les droits génériques WordPress. Prévisualisation interactive avancée : option future, pas un prérequis d’installation.
- Ne préparer un remplacement privé de candidates au même numéro qu’en cas de besoin réel. Conserver le refus par l’OTA ordinaire.
- Documenter l’installation neuve de l’agent quand elle est qualifiée ; ne pas présenter le kit de transition 1.3 comme un installateur neuf.
- Restent hors périmètre : abonnement externe aux calendriers, HelloAsso et paiement, révision du signalement QR, éditeur/galerie en ligne de thèmes, nouveau grand module ou OTA sans supervision.

## Après stabilisation de la V2.30 — historique

- Harmoniser les thèmes illustrés (notamment Summer) : intégrer l’en-tête et le pied de page dans le paysage, harmoniser les commandes et vérifier le contraste des logos et les performances sur tablette.
- Attendre les retours sur le signalement QR des problèmes de machines avant d’envisager des retouches ergonomiques.
- Étudier une action MCP dédiée au mode maintenance WordPress, avec permissions explicites.
- Faire évoluer le rapport annuel seulement à partir des retours d’usage.

## 2.24 — Développement privé

- Priorité : collecte configurable, nationalité facultative, notice propre à la structure et qualification de WordPress.
- Ensuite : notes internes et intervenants des animations, suivi des réservations, statistiques de fréquentation et rayonnement territorial, puis extensions MCP sous permissions distinctes.
- À étudier séparément : outil de suppression ciblée de certaines catégories de données historiques. Masquer un champ dans un formulaire n’est ni un effacement ni une anonymisation.

## 2.23 — Base stable

- Observer l’usage quotidien du rattachement, des décisions groupées et des retours arrière. Les éventuelles retouches ergonomiques seront examinées à partir des retours d’usage.
- Suites MCP à étudier après observation : nouveaux usages métier, permissions et règles d’approbation adaptées ; aucun développement engagé.

## 2.22 — Validation privée

- Valider en conditions réelles l’approbation groupée et la modification des limites de listes d’attente d’animations publiées. Observer l’usage quotidien avant une éventuelle publication.

## 2.21 — Stabilisation privée

- Qualifier les annulations successives, les alertes d’approbation et l’actualisation des permissions du client.
- Essais réels 2.20 → 2.21 avant publication. Préparer la mise à jour depuis la 2.18 publique, uniquement avec un agent 1.2 compatible.

## 2.20 — Candidate privée

Poursuivre les essais du connecteur à partir de la 2.19 déjà installée,
avec le mécanisme OTA habituel et sans migration SQLite. Valider sur DSM
le fichier persistant de confiance du proxy, puis un premier atelier
avec accord humain, modification et retour arrière.

## Animations — Notes internes (à étudier)

- Ajouter un champ facultatif « Notes internes » pour les intervenants,
  les préparatifs, le matériel, les consommables et les consignes.
- Restreindre la lecture et la modification aux membres de l’équipe
  disposant des permissions appropriées. Ne jamais publier ces notes sur
  WordPress ni les inclure dans le catalogue public.
- Étudier ultérieurement l’accès via MCP, avec des permissions distinctes
  adaptées. Aucun développement ni calendrier de livraison à ce stade.

## 2.19 — Intégration MCP (développement privé)

Étudier un module Model Context Protocol facultatif pour des assistants
compatibles et certaines actions administratives, par exemple la création
d’animations. Prévoir une authentification, des permissions configurables,
une journalisation et la réutilisation des services métier existants.
Le premier lot vise les animations et les ressources depuis un client local,
avec droits par client, historique et retour arrière. La connexion distante
n’est pas ouverte. Voir [le guide de connexion MCP](docs/mcp.md).

### Cohérence visuelle

Rétablir l’interface claire historique dans **Comptes en ligne** et
**Mon compte** sur WordPress, sans perdre les mises en page de la 2.18.
Ne pas ajouter de mode sombre propre à ces écrans. Une éventuelle
évolution globale, homogène et facultative ferait l’objet d’un choix
séparé. Autre piste déjà identifiée : actualiser l’écran de préparation
OTA pour faire apparaître la confirmation dès que le ZIP est prêt.

## Intégrations et paiements externes (à l’étude)

OpenFabLab envisage des connecteurs facultatifs vers des plateformes de
paiement et de gestion des adhésions, notamment HelloAsso. L’objectif est que
les FabLabs associatifs puissent garder leurs outils d’encaissement tout en
synchronisant les adhésions, les abonnements et les droits d’accès dans OpenFabLab.

Les pistes incluent le choix des campagnes et des formules, l’activation ou le
renouvellement après paiement confirmé, la distinction entre payeur et adhérent,
la prévention des doublons et le traitement des remboursements. Une
synchronisation initiale contrôlée et un historique des opérations sont également
à étudier, ainsi qu’un fonctionnement sur NAS local via des connexions HTTPS
sortantes, sans ouverture publique obligatoire. D’autres plateformes pourront
être étudiées ultérieurement.

Fonction non disponible actuellement. Les possibilités de l’API restent à
vérifier. Aucune date de livraison ni aucun partenariat n’est annoncé.

## Série 2.15

Résumé, recherche transversale, fiche ressource unifiée, suivi des prêts, QR
et tutoriels, cinq langues et mises à jour par agent. Au FougèresLab, la
transition DSM vers 2.15.1 a été suivie d’une mise à jour 2.15.1 → 2.15.2 par
import ZIP depuis l’administration, sans passer par DSM. La 2.15.2 compacte
aussi l’en-tête sur smartphone et clarifie la présentation du Résumé.

## Suite de la série 2.15 — livrée en 2.15.5

- Résumé plus compact, liste des échéances adaptative et activité récente
  plus lisible ; huit identifications visibles, jusqu’à quarante au total.
- Progression détaillée et confirmation des mises à jour par l’agent.
- Statut **Indisponible**, signalement facultatif via QR et maintenance
  planifiée dans le calendrier interne. Horaires locaux et bandes multijours
  consolidés. [Détails par version](CHANGELOG.md).

## Disponible en 2.14.4 stable — consolidation de l’évolution 2.14

FR/EN natif, suivi des ressources, interventions/rappels liés, indisponibilités,
horaires exceptionnels, calendrier et ressources WordPress, calendrier personnel,
confirmation de compte, diagnostic enrichi et finitions sont maintenant livrés.
L’archivage/restauration et la suppression protégée complètent le cycle des ressources.
Le calendrier public possède un mois d’historique admissible, distinct des réservations.
SQLite25 ; protocole4/révision3. [Guide actuel](docs/utilisation.md).

Ces fonctions ne sont plus présentées comme à développer. La modularité et
l’auto-hébergement restent prioritaires ; aucun paiement bancaire en ligne ni
traduction automatique des contenus personnalisés n’est annoncé. Les évolutions
futures restent soumises à une décision et ne sont pas des engagements de livraison.
Les rubriques de conception historiques ci-dessous restent accessibles pour
comprendre les décisions ; leurs mentions « non disponible » concernent leur version.

---

# OpenFabLab — Roadmap et conception

## Disponible en 2.13.0 stable — Activités et Réglages

Regroupement des inscriptions, publication avant ouverture et maintien de 24 h,
réglages compacts et catalogue de machines simplifié. SQLite 22 conservé.
Version validée en utilisation réelle ; aucun nouveau grand module métier.
[Détails et limites](docs/ergonomie-2.13.0.md). Les projets futurs restent conservés.

## Disponible en 2.12.0 stable — consolidation

Ergonomie ciblée, fiabilité et lisibilité des indicateurs, bilan visuel PDF,
diagnostic léger et maintenance. Aucun nouveau grand module, aucune refonte de
l’accueil ou des statistiques. [Détails](docs/consolidation-2.12.0.md).
SQLite 22 conservé. Le plugin facultatif Reservations 2.11.0 reste inchangé et
conserve sa version : ne pas reconstruire ni renuméroter un plugin compatible
qui n'a pas évolué. Les autres projets futurs ci-dessous restent conservés.

## Disponible en 2.11.0 stable

Présences automatiques des seuls inscrits confirmés, comptages anonymes distincts,
capacité unifiée, borne tactile et sons saisonniers complémentaires.
[Périmètre et limites](docs/evolution-2.11.0.md). Les projets historiques ci-dessous
restent conservés ; aucun paiement bancaire ni autre module nouveau n’est annoncé.

## Disponible en 2.10.1 stable

Correction des présentations par créneau, enrichissement sonore et compacité du
calendrier, sans refonte des moteurs. À partir de cette version, application et
plugin portent un numéro public commun. La compatibilité reste négociée par le
protocole et les capacités, indépendamment de l’égalité des numéros publics.
Voir [le guide 2.10.1](docs/corrections-2.10.1.md).

## Disponible en 2.10.0 stable

Le module facultatif Abonnements et crédits est livré et désactivé par défaut :
cotisations individuelles/familiales, droits de période, pass et crédits de
fréquentation, recharges, régularisations et historique. Notes privées du
calendrier, temporisation Discord et sons de borne configurables sont disponibles.
SQLite 21, plugin facultatif 2.9.0 inchangé. [Périmètre et règles](docs/evolution-2.10.0.md).
Il ne s’agit pas d’une plateforme de paiement ni d’un développement spécialisé
pour le coworking. Aucune intégration bancaire n’est annoncée.

## Disponible en 2.9.0 stable

Plafonds de liste d’attente configurables, affichages WordPress négociés par
`waitlist_limits_v1`, notification Discord de saturation, analyses privées de
fréquentation, catégories de clients et préavis facultatif avant effacement des
coordonnées. La stable inclut les cinq finitions ergonomiques et de persistance.
SQLite 20, plugin facultatif 2.9.0, protocole 4 / révision 3 ; les données et
réglages existants sont conservés. Voir [le guide 2.9.0](docs/evolution-2.9.0.md).
Le module Abonnements et crédits, absent de la 2.9.0, est disponible depuis la 2.10.0.

## Disponible en 2.8.6 stable — consolidation depuis 2.8.4

Cette version historique réunit les apports développés en 2.8.5 et les
corrections de 2.8.6 : gestion personnelle des réservations, modèles d'e-mails,
rattachement explicite aux comptes, recherche des communes/participants, exports
et guides multiplateformes ; recherches initialement vides et notifications
Discord enrichies sur choix explicite. SQLite 19, plugin facultatif 2.8.5,
protocole 4 / révision 3. Le moteur reste unique et le relais exclusivement
sortant. Voir [apports 2.8.5](docs/corrections-2.8.5.md), [corrections 2.8.6](docs/corrections-2.8.6.md)
et [mise à jour](docs/upgrade.md). Les évolutions futures ne sont pas incluses.

## Disponible en 2.8.4 stable — corrections et ergonomie

Formulaires simplifiés, autorisation temporaire du responsable familial révoquée après abandon d'une inscription, rattachement informatif mieux placé, réservations locales plus lisibles, réglages compacts, calendrier et répertoire des usagers ajustés. SQLite 18, badges pastel, plugin 2.8.2 et moteur de réservation conservés. Voir le [guide historique 2.8.4](docs/corrections-2.8.4.md). Ces corrections sont conservées dans la stable actuelle.

## Disponible en 2.8.3 stable — personnalisation et lisibilité

Badges pastel insécables et libellés longs accessibles, tableaux adaptés aux petits écrans, trois modes d'identifiant public, rattachement informatif à une structure, seuil de fréquentation configurable, dates Discord dans le fuseau local et détails de dossier autorisés dans le calendrier. Migration additive SQLite 17 → 18 ; plugin 2.8.2 et moteur de réservation inchangés. Voir le [guide 2.8.3](docs/usability-2.8.3.md).

## Disponible en 2.8.2 stable — compte facultatif, QR et badges pastel

Le parcours public sans compte devient une option de structure,
autorisée par défaut, sans création de fiche usager. Le parcours familial avec
compte reste inchangé et propose QR et saisie avec vérification de coordonnée.
Protocole 4/révision 3, SQLite 17, badges pastel calculés à partir des couleurs
configurées, couleur indépendante des visiteurs anonymes et catalogue public
harmonisé. Voir le [guide 2.8.2](docs/reservations-2.8.2.md).

## Disponible en 2.8.1 stable — intégration WordPress sortante

La version stable 2.8.1 remplace les appels WordPress → OpenFabLab du protocole 3 par un relais sortant protocole 4 : catalogue public reçu toutes les 90 secondes par défaut, demandes et résultats relevés toutes les 15 secondes (10 à 60 configurables). WordPress ne décide jamais des places. Les liens d’e-mail peuvent revenir vers une page WordPress protégée ; aucun accès entrant au NAS n’est nécessaire. Voir [le fonctionnement et les limites](docs/outbound-2.8.1.md).

Le modèle familial, les groupes indivisibles et la liste d’attente de 2.8.0 restent inchangés. Deux tables techniques sont ajoutées au schéma 16, sans conversion ni suppression de l’historique OpenFabLab. Le moteur historique WordPress et ses outils sont retirés ; ses cinq tables métier sont supprimées sous verrou uniquement si toutes sont vides, sinon elles restent intactes et inutilisées. L’application et le plugin 2.8.1 doivent être installés ensemble après sauvegarde et vérification de chaque installation ; un composant 2.8.0 ne négocie pas ce relais.

## Abonnements et crédits — périmètre livré depuis 2.10.0

La proposition initiale est désormais implémentée pour un usage FabLab générique.
Elle ne constitue plus un module entièrement à développer. Les retours des
structures pourront préciser de futures améliorations, sans engagement spécifique
envers un espace de coworking ni projet de paiement bancaire décidé.

- Cotisations annuelles individuelles ou familiales, abonnements individuels
  ou familiaux à durée limitée, renouvellements administratifs.
- Carnets de crédits (par exemple des demi-journées), rechargements et
  corrections auditables ; distinguer adhésion associative et consommation.
- Adhésion familiale commune sans fusionner les comptes individuels.
- Contrôle facultatif de validité/solde à l’identification : désactivé,
  avertissement ou refus de la **validation d’entrée**, jamais de l’identification
  elle-même. Les installations n’utilisant pas ce module restent inchangées.
- Réutilisation des usagers, familles, rattachements documentaires de facturation, fréquentation et
  permissions ; débits/remboursements transactionnels, audit et anti-double compte.

Pour mémoire, la 2.9.0 ne créait aucune table, interface, abonnement ni contrôle anticipé.
Ses catégories de clients sont informatives, ses identifiants techniques et
relations existantes sont conservés, et l’analyse de fréquentation reste en
lecture seule : aucun droit ni crédit n’est déduit implicitement de ces données.

## Familles, mineurs et comptes rattachés

Modèle disponible dans **OpenFabLab 2.8.0 stable**, validé le 5 octobre 2026. Il remplace la proposition initiale de profils enfants légers et d'accompagnateurs spécifiques. Les anciennes données restent lisibles ; les archives 2.7.1 ne changent pas.

### Référence historique : fonctionnement livré en 2.8.0

Cette section décrit la version précédente. Pour le plugin actuel, le relais sortant et le retrait de l'ancien moteur sont décrits ci-dessus : aucune liaison WordPress → NAS ni outil de nettoyage manuel historique n'est livré en 2.8.1.

- Chaque participant est un véritable compte OpenFabLab : identité, identifiant/QR, historique propre. Aucun compte collectif « famille » et aucune catégorie spéciale.
- Un compte peut être rattaché à plusieurs responsables. Les liens persistent à l'autonomie et au seuil de responsabilité ; leur fin manuelle reste tracée.
- Seuils et coordonnées configurables : initialement non autonome avant 15 ans, autonome dès 15 ans, responsable possible dès 18 ans. Ce sont des seuils métier, jamais une déclaration de majorité juridique.
- Réserver pour soi et/ou des membres rattachés. Un membre non autonome exige un responsable lié, éligible, sélectionné dans le même groupe/créneau.
- Une personne = une place : adulte + deux enfants = trois places. Un responsable non participant ne consomme aucune place, mais ne satisfait pas l'exigence de présence.
- Confirmation ou attente du groupe entier ; capacité, doublons, retrait/ajout contrôlés côté serveur. Présences individuelles.
- Attente automatique FIFO compatible avec la capacité, places temporairement proposées pour le groupe entier, réponse personnelle et expiration. Courriels natifs OpenFabLab, sans validation manuelle normale ni seconde file WordPress.
- E-mail valide obligatoire pour les inscriptions ; téléphone configurable séparément. Contact du responsable lié possible sans copie sur l’enfant.
- OpenFabLab devient l'autorité transactionnelle commune borne/administration/plugin 2.8. WordPress reste facultatif, simple relais HTTPS signé, sans annuaire familial répliqué. Il doit joindre OpenFabLab ; la borne fonctionne sans WordPress.
- Ancien accompagnateur : lecture historique seulement, aucune conversion, suppression ou invention de rattachement.
- Migration additive 14 → 15 avec PRE cohérente, sauvegardes/restauration, données anciennes conservées.
- Le nettoyage manuel concerne **exclusivement les anciennes tables du plugin WordPress**, après sauvegarde/confirmation. Jamais les animations, réservations passées, statistiques ou factures OpenFabLab.

L'interface reste progressive : animation, identification, personnes, créneau, récapitulatif, confirmation/attente. Pas d'annuaire public, pas de date de naissance dans le catalogue ou les choix WordPress, droits serveur et autorisations courtes. L'administration montre les personnes et l'appartenance à une même demande, avec liens vers les responsables selon les droits existants.

Voir [la conception](docs/families-2.8.md) et [le guide d'essai](docs/candidate-2.8-guide.md).

### Points de vigilance et évolutions à étudier

1. Vérifier sur chaque installation la délivrabilité du SMTP natif et les liens HTTPS personnels. Les propositions/réponses/expirations sont livrées ; les tests automatisés simulent les transports. Les anciens rappels d'avant-animation restent historiques, sans relance supplémentaire ajoutée.
2. Vérifier les contraintes HTTPS/hébergement/cache de chaque WordPress. Le contact signé de 2.8.0 ne prouvait pas le fonctionnement du parcours public : celui-ci exigeait une liaison entrante vers OpenFabLab. La 2.8.1 corrige cette dépendance par un relais sortant ; le parcours complet reste à vérifier sur chaque installation cible.
3. Préciser les durées de conservation et procédures d'export/effacement des liens, dates et historiques privés. Terminer un lien n'efface pas les données métier.
4. Évaluer un moyen d'identification renforcée (code à usage unique, QR privé, etc.) : la concordance ID/contact ne prouve pas une autorité parentale. Aucune gestion publique arbitraire des rattachements.
5. Décider plus tard d'une extension aux autres personnes liées, sans fusionner leurs comptes.

### Évolutions ultérieures, non disponibles en 2.8.3

Réutiliser les seuils/responsabilités pour les machines et autres ressources, avec habilitations et contraintes propres à chaque ressource. Ne pas déduire une autorisation machine du seul lien familial. Une notion générale de compte Famille reste éventuelle, jamais une fusion d'historiques.

### Critères d'acceptation

Tester adulte seul, adulte/enfant, plusieurs enfants/responsables, autonomie à date précise ou année historique, seuils personnalisés, responsable manquant/non lié/inactif, capacités/attente indivisibles, concurrence, doublons et reprise après réponse perdue. Tester borne sans WordPress, relais WordPress, administration/modération, anciens accompagnateurs, migration et restauration de copie privée, clavier/tactile et petits écrans Chromium/WebKit. Aucun envoi ni donnée fictive en production.

## Après la candidate 2.27

Après la candidate 2.28, restent à étudier : contributions bénévoles saisies explicitement (une présence n’est pas une mission), extensions contrôlées de la modification MCP des ressources, actualisation de la liste des outils si un transport de notifications est qualifié, et gestion des échanges ou projets Accompagnements par MCP avec des droits dédiés.

### OTA — adoption après modification légitime de réglages (à étudier)

Prévoir un plan en lecture seule qui isole les écarts de réglages apparus après
un incident, puis leur validation explicite par l’administrateur. Pour une
liste restreinte de réglages métier, dont l’activation d’Accompagnements,
vérifier le type, l’origine disponible et l’absence de changement depuis le
plan confirmé. Sauvegarder l’état actuel et enregistrer ces attestations
séparément sans réécrire l’historique OTA ni remettre les réglages temporairement
à leur ancienne valeur. Ne pas tolérer automatiquement les écarts de données,
de schéma, de secrets, de montage ou de configuration Docker. Tester le refus
des changements inconnus ou concurrents et l’adoption avec le module maintenu
actif. Non implémenté dans la V2.29.

Calendriers externes (à étudier, **pas dans la 2.27**) : un fichier .ics existe déjà pour une réservation confirmée (confirmation, e-mail et Mon compte selon les réglages) ; un lien de génération Google Agenda existe dans le parcours public, et le calendrier WordPress est distinct. Étudier l’export iCalendar de programmes complets et, si pertinent, un abonnement. Vérifier la compatibilité Apple, Outlook/Office 365 et Google Agenda, les fuseaux, les identifiants stables, les modifications et annulations, les périmètres publics/privés et les données incluses. Aucun service externe connecté ni nouvel export dans cette candidate.
