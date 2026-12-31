# Historique des versions

## 2.42 — stable

[Notes](docs/version-2.42.md) : agenda chronologique, repères harmonisés, activités et fiches ressources sur téléphone, recherche officielle et suivi des mises à jour. SQLite 36 inchangée.

## 2.41 — RC1 privée

[Notes](docs/version-2.41.md) : repères automatiques compatibles avec l’app, première activation facultative et vérification guidée des mises à jour. SQLite 36 sans migration, Reservations 2.40 et agent 1.3 conservés.

## 2.40 — stable · 26 décembre 2026

[Notes de version](docs/version-2.40.md). Les deux archives sont celles de la RC1 validée. Aucun remplacement n’est nécessaire si elle est déjà installée.

- Annulation tracée d’une séance sans effacement, avis public, report lié non publié et message sans envoi.
- Borne tactile adaptée au débordement, améliorations administratives et accès manuel si la caméra manque. Horizons du Résumé inchangés (14 et 30 jours).
- [Sept outils MCP supplémentaires](docs/catalogue-2.40.md) : séances, retours de prêt et facturation. Droits non attribués par défaut.
- SQLite 35 → 36 : deux tables additives. Extension Reservations 2.40, agent 1.3 inchangé.

## 2.39 — stable · 16 décembre 2026

Première diffusion publique depuis la 2.37 : elle inclut les apports de la 2.38 privée ci-dessous. Le ZIP validé sous le nom RC1 est inchangé. OTA 2.38 → 2.39 confirmée sur Synology ; aucune migration depuis 2.37 ou antérieure n’est qualifiée.

- Attente des lectures OTA séparée des accès au stockage ; observations de Santé différées et actualisables.
- Contrastes de navigation sur les thèmes, accès usager de Noël, grille des graphiques et impression du calendrier hebdomadaire.
- QR de pointage joint au message final de récupération en ligne, sans changement du contrôle d’identité.
- [Notes et limites](docs/version-2.39.md) · SQLite 35 sans migration, Reservations 2.36 et agent 1.3 conservés.

## 2.38 — RC1 privée, non publiée

- Gestion et MCP : inscriptions ordinaires et en attente, dérogation nominative distincte d’une modification de capacité, suivi des présences et des préparatifs.
- MCP : 66 fonctions au catalogue dont 25 ajouts. Permissions indépendantes, reçus d’opérations, vue du jour, historique et indicateurs internes sur autorisation.
- Borne : accès aux animations et au compte, récupération du badge par courriel lorsque configurée, ajustement du pied en portrait.
- Statistiques : calcul des graphiques allégé, adaptation à l’impression. Exports, rapports et facturation : choix de l’exercice et distinction entre facturation et règlement.
- SQLite 35 inchangé ; agent 1.3, protocole local 1 et extension Reservations 2.36 conservés. [Guide](docs/version-2.38.md).

## 2.37 — stable publique

- Graphiques de présence par quart d’heure, valeurs d’arrivées séparées, horaires habituels ou complets, échelles et records. Précision des âges repliée.
- Familles : un membre, deux autorisations indépendantes. Chronologie et césures du calendrier ajustées. Cinq langues.
- Guides actualisés, crédits artistiques, kit facultatif de première activation 1.3 différé. SQLite 35 inchangé ; Reservations 2.36 conservé.
- [Bilan cumulé depuis la 2.30](docs/version-2.37.md). Seul schéma source OTA : 35. 2.30 → 2.37 non testé et non accepté.

Les entrées 2.31 à 2.36 retracent les étapes privées comprises dans cette publication, sans diffusion intermédiaire.

## 2.36 — RC1 privée

- Recherche des réglages, calendrier, statistiques et analyse individuelle ; séries de présence et d’arrivées indépendantes.
- Autorisations de réservation réciproques explicites entre adultes, WordPress Reservations 2.36.
- Relances internes, préparation des animations, révision des préférences et diagnostic MCP. SQLite 35, migration additive depuis 34. Première activation locale : prise en charge du manifeste 2.36.
- [Notes détaillées](docs/version-2.36.md). La migration directe depuis OpenFabLab V2.30 vers V2.36 n'a pas été testée. La qualification de cette version porte sur une installation neuve et sur la mise à jour depuis la V2.35.

## 2.35 — RC1 privée

- Profil Gestion : lecture et sauvegarde des mêmes octets, depuis un descripteur contrôlé. Un dossier SQLite Linux appartenant à un opérateur distinct de root reste refusé sans autorisation locale explicite et liée au volume.
- Sauvegardes : le profil valide reste dans les ZIP privés complets, mais son autorisation de volume reste locale. Ni profil ni autorisation dans une copie neutralisée. SQLite seul, agent OTA, WordPress et transport MCP inchangés.
- Formulaire familial administratif : la fiche en cours d’édition n’est plus proposée ni réaffichée comme son propre responsable. Aucun changement de modèle ni de permissions.

## 2.34 — RC1 privée

- Gestion MCP : l’opérateur peut provisionner le profil administratif dans le stockage privé à côté de SQLite, sans modifier l’environnement Docker. Le profil historique par variables reste accepté ; la présence des deux formes ou un fichier non sûr bloque l’émission et le renouvellement, sans changer l’accès MCP.
- Sauvegardes privées : le profil valide est conservé dans les sauvegardes complètes. Les copies neutralisées l’excluent, y compris lors de la restauration d’une sauvegarde complète dans une instance de test.
- Mise à jour directe depuis la 2.33 : SQLite 34, agent OTA 1.3, protocole local 1 et WordPress Reservations 2.31 inchangés. Aucun nouvel outil MCP.

## 2.33 — Développement privé

- Comptes en ligne : un téléphone partagé est un indice, pas un identifiant unique. Après vérification, Gestion peut créer une fiche adulte distincte ; une adresse déjà utilisée ou une identité encore ambiguë continue de bloquer la création. Motifs détaillés et comparaison réservés à l’administration, y compris pour les demandes historiques encore valides.
- MCP : consultation expurgée et traitement distinct des demandes de comptes, avec permissions explicites, approbation par défaut et preuve administrative pour les décisions de création et de rattachement.
- MCP : un opérateur peut provisionner une entrée HTTPS Gestion dédiée à la création et au renouvellement. Son autorité peut différer de celle du connecteur, dont l’épinglage et le transport restent inchangés. Validation TLS locale ; recette DSM et cloud à faire.
- Accompagnements : résolution dynamique des coordonnées communes, conservation des conflits historiques et des adresses distinctes, saisie rapide et fiche de suivi réorganisées. Port-Louis et les autres communes déjà renseignées ne sont plus signalés introuvables quand le catalogue les reconnaît.
- MCP : résumé libre des échanges et réutilisation volontaire des fiches de Facturation sous permission dédiée.
- Automne : texture de papier maintenue sur les grandes listes de présence, volume des quatre extraits réduit de 4 dB et pied de page Accès usager ramené en bas de l’écran.
- SQLite 34, agent OTA 1.3 et WordPress Reservations 2.31 inchangés. Aucun paquet final dans ce chantier.

## 2.32 — Préqualification privée

- Apparence : neuf thèmes illustrés par les vrais écrans de la borne, sélecteur d’ambiances, prévisualisation distincte et enregistrement explicite. Les anciens thèmes personnalisés restent compatibles.
- Automne : position et animation de l’écureuil, feuille, jauge, présence et identification retouchées ; son des pas adouci. Variante importable Automne-Frida 1.1.
- Sauvegardes automatiques : affichage de la destination accessible, distinction du chemin déclaré sur l’hôte et contrôle de l’écriture sans créer d’archive.
- Résumé : rangées alignées, activité récente ajustée à l’espace, indicateurs et derniers échanges des Accompagnements.
- Accompagnements : recherche administrative unifiée, fiche liée à la Facturation sur décision explicite, saisie courte et résumé distinct des champs historiques.
- MCP : clarification du diagnostic du navigateur et options d’Accompagnements ; aucune modification de confiance, d’émission des jetons ou des permissions.
- Schéma SQLite 34 par migration additive. Agent 1.3 et plugin WordPress 2.31 inchangés.

## 2.31 — Candidate privée RC2

- Résumé : aperçu de remplissage sur 30 jours civils, chiffres confirmés distincts des propositions et liste repliable.
- Thèmes : huit intégrés préservés, ambiances configurables et gestion administrative de ZIP déclaratifs privés.
- WordPress : maintenance automatique facultative, signal du relais métier et commande manuelle REST avec autorisation WordPress séparée.
- MCP : remplissage opérationnel, état technique et lecture des thèmes avec des permissions distinctes, sans nouveaux droits automatiques.
- Accès MCP distant facultatif derrière un proxy HTTPS de confiance, avec adresse et filtrage personnalisables ; local uniquement par défaut.
- Accompagnements par MCP : répertoire, échanges, sollicitations, projets, bilans internes et opérations liées, par permissions distinctes. La synthèse annuelle agrégée garde ses protections.
- Nouveau thème Automne de Frida, en deux ambiances. Le format de thèmes 2 conserve la compatibilité avec le format 1 et ajoute des scénarios bornés et des sons naturels par seconde.
- Sélection de l’apparence de la borne et remise en service administrative d’une ressource via MCP, sous droits et approbations explicites.
- SQLite 33, agent 1.3 et protocole local 1 inchangés. WordPress Reservations 2.31 : archive RC1 inchangée.

## 2.30 — stable publique

- Résumé compact, calendrier hebdomadaire, Accompagnements et Bilans réorganisés.
- Rayonnement par comptes inscrits ou fréquentation ; exports protégés à partir de trois.
- Rapport annuel dans Fréquentation, carte dans les exports existants, liste des bénévoles enrichie.
- Thèmes de Noël affinés, mode maintenance WordPress et diagnostic technique partageable.
- Les copies privées de test neutralisent les actions de compte WordPress et leurs résultats associés sans bloquer la validation SQLite ni toucher aux sauvegardes complètes.
- Territoire distingue le répertoire complet, y compris les comptes historiques, des nouvelles inscriptions ; téléchargements annuels directs, noms de fichiers triables et derniers ajustements visuels.
- SQLite 33 inchangé ; agent OTA 1.3 et protocole local 1 ; plugin Reservations 2.30.

## 2.29

- Confirmation exceptionnelle d’un groupe familial en liste d’attente : capacité dépassée seulement sur demande explicite d’un administrateur, avec historique. Les contrôles familiaux et de quota continuent de s’appliquer.
- Un enfant non autonome peut rejoindre seul la liste d’attente si son responsable est déjà confirmé au bon créneau. Ce dernier ne consomme jamais une deuxième place.
- Accompagnements simplifiés, raccourcis depuis le Résumé, suivi des réservations et présentation de la borne améliorés.
- Application et WordPress Reservations 2.29, SQLite 33, agent OTA 1.3 séparé. Voir [les notes de version](docs/version-2.29.md).

## 2.27 — Stable publique

Cette version intègre les travaux des étapes privées 2.24 à 2.26. Voir [les notes de version et le parcours de mise à jour](docs/version-2.27.md).

- Activation des accès existants après confirmation, sur option et uniquement pour les fiches éligibles ; demandes anciennes, fiches, historiques et droits conservés.
- Demandes de comptes plus lisibles, accès direct depuis le Répertoire, état dans la fiche et notifications Discord distinctes.
- WordPress Reservations 2.27 : actions adaptées à l’état de disponibilité, confirmation explicite, résultat distinct pour la liste d’attente.
- Rattachement territorial par recherche nominative locale ; périodes explicites dans les bilans et comparaison des animations.
- SQLite 31 et agent OTA 1.2 inchangés.

## 2.26 — Candidate privée

- Les participants non inscrits sont inclus dans la participation réelle. Le suivi, les bilans et les exports distinguent les présences enregistrées, les absences constatées et les statuts à renseigner, sans créer de réservations ni de passages.
- Les Bilans se répartissent en trois vues : Synthèse, Fidélisation et Animations. Les filtres sont conservés entre les vues, le détail des animations se déplie et le taux d’occupation réelle exclut les animations à venir.
- Les champs des formulaires OpenFabLab sont mieux alignés ; l’astérisque d’obligation suit la configuration effective. Les règles de collecte, de réservation et de confidentialité ne changent pas.
- Application V2.26, SQLite 31 et agent OTA 1.2. WordPress Reservations 2.25 reste inchangé.

## 2.25 — Candidate privée

- Bilans et Territoire : navigation HTML, exports dédiés et fonctionnement sous `/stat`.
- Sélection nominative des intercommunalités et export SVG territorial protégé.
- Réglages de collecte plus lisibles ; réutilisation des paramètres de conservation. Formulaires OpenFabLab et WordPress réorganisés, liens notice et charte, écran après une demande de création de compte.
- Recherche et sélection nominative des intervenants ; suivi compact des réservations.
- Application et plugin 2.25. SQLite reste au schéma 31, avec agent OTA 1.2 inchangé.

## 2.24 — Candidate privée

- Collecte configurable, nationalité facultative, respect des données historiques et notice propre à la structure.
- Organisation interne des animations, suivi synthétique des inscriptions, comparaison des périodes et des taux de remplissage.
- Carte territoriale locale par commune et EPCI, fond administratif officiel et exports de diffusion.
- Nouveaux droits MCP dédiés aux bilans, au calendrier, aux notes, aux intervenants et à la maintenance.
- Migration additive SQLite 30 → 31. Agent 1.2 inchangé ; plugin WordPress 2.24.

## 2.23 — stable publique

Cette version reprend les travaux des étapes privées 2.19 à 2.22 ci-dessous.
Pour le résumé et les points de vigilance, voir [les notes de version](docs/version-2.23.md).

- Rattachement administratif d’une réservation existante sans réinscrire le participant ni fusionner les groupes. Les responsables familiaux déjà confirmés au même créneau sont reconnus, même si leur réservation est séparée.
- Dérogation avec confirmation et journalisation, réservée à l’administrateur lorsqu’aucun responsable ne peut être confirmé. Les règles des nouvelles inscriptions ne changent pas.
- L’identité et l’âge à l’animation proviennent de la fiche après rattachement dans les écrans et exports, sans effacer les informations d’origine ni créer de présence. Correction des liens sur les installations avec un préfixe.
- Reprend les fonctionnalités de la 2.22. Agent OTA 1.2, SQLite 30 et WordPress Reservations 2.20 inchangés. Import OTA direct depuis 2.21 ; depuis la stable 2.18, migration SQLite 29 → 30.

## 2.22 — candidate privée

- Approbation et refus groupés des opérations visibles et en attente, avec confirmation de la sélection et application locale atomique.
- Trois réglages d’approbation indépendants pour les animations ; publication et retrait de publication selon les permissions et préférences du client.
- Historique avec titres, intitulés de groupes, compteurs, filtre par statut et accès depuis le Résumé. Suppression des commandes d’annulation inutilisables sur une fiche disparue.
- Notifications Discord techniques et récapitulatives ; préférences et personnalisations conservées. Les limites de liste d’attente peuvent être modifiées sans retirer les personnes déjà inscrites.
- Schéma SQLite 30 ; agent OTA 1.2 et plugin WordPress Reservations 2.20 inchangés.

## 2.21 — candidate privée

- Annulations d’animations MCP en ordre inverse, avec vérification des révisions, des opérations dépendantes et des données liées.
- Notifications Discord MCP conditionnelles et raccourci vers Communication ; nouvelle alerte d’approbation. Les choix enregistrés sont prioritaires.
- Indication de reconnexion des clients MCP et précisions sur les options de réservation et l’absence de tarification par animation.
- SQLite 30 et agent OTA 1.2 ; plugin Reservations 2.20 inchangé pour cette candidate.

## 2.20 — candidate privée

- Reprend les fonctionnalités et finitions de la candidate 2.19 corrigée.
- Le ZIP local accepte le schéma 30 et ne déclenche pas de migration SQLite.
- L’assistant MCP prépare le fichier de confiance du NAS sans changer
  Docker ni transmettre la clé au serveur lors de sa génération.
- Application et plugin 2.20 ; agent OTA 1.2 inchangé.

## 2.18 — stable, 24 novembre 2026

Première version publique depuis 2.16.1 : elle reprend les nouveautés de
la 2.17 (étape privée) détaillées ci-dessous. OpenFabLab et le plugin
facultatif Reservations sont tous deux en **2.18**. Le ZIP OTA ne prend
que SQLite 29 en entrée : lire le [guide depuis SQLite 28](docs/upgrade-2.18.md).

- Intégration des demandes de comptes dans le Répertoire et finition du panneau « Éléments à traiter ».
- Demandes de comptes harmonisées, avec recherche d’un accès à révoquer par nom ou identifiant public et accès depuis le suivi de l’usager.
- Réglages des comptes en ligne harmonisés avec la navigation historique ;
  notifications des comptes et familles dans Communication, compteur dans Apparence et affichage.
- Liste des modules allégée : réglages des ressources accessibles par « Ressources et maintenance », sans raccourci redondant.
- Modèles de comptes et familles dans l’éditeur d’e-mails existant :
  objet, contenu, signature et aperçu fictif ; liens sécurisés ajoutés si omis.
- Mon compte : accueil rapide, navigation et formulaires adaptés aux mobiles ;
  récupération d’identifiant indépendante de l’activation d’un accès ;
  confirmation des liens dans un écran dédié et dans le navigateur initial.
- Fiches usagers et enfants enrichies dans les champs historiques, QR Code
  pour la borne, e-mail d’accueil au responsable et notifications Discord
  distinctes pour les créations, activations et rattachements.
- SQLite 29 et agent 1.2 inchangés. Plugin Reservations 2.18.

## 2.17 — étape privée, changements inclus dans la stable 2.18

- Espace WordPress « Mon compte », facultatif : confirmation d’adresse, accès par lien temporaire et récupération de l’identifiant de borne. Aucune création de compte WordPress.
- Comptes individuels et famille : ajout d’un enfant, examen des rapprochements incertains, choix des participants et confirmation atomique de leurs places.
- Demandes à examiner dans le Répertoire, le Résumé et le compteur de l’en-tête ; avis Discord facultatifs sans identité de mineur.
- Schéma SQLite 29, migration additive depuis 28 au démarrage manuel de la 2.18. Les anciennes fiches ne sont pas automatiquement activées sur Internet. Numéro technique à deux composants : l’ancien agent doit être adapté avant tout usage de l’OTA 2.18 sur une installation compatible.

## 2.16.1 — correctif candidat

- Rétablit l’accès à « Inscriptions » pour les administrateurs et modérateurs,
  y compris pour les animations sans configuration de réservation.
- Sépare les réglages de réservation de la configuration Flask dans le rendu.
  Les pieds de page conservent V2.16, les informations techniques V2.16.1.
- SQLite 28, sans migration ni modification des inscriptions. Plugin WordPress
  Reservations 2.15.3 et agent local existant inchangés.

## 2.16.0 — version stable

- Transitions directes des états et remise en service explicite, sans réutiliser
  le motif ni la date du précédent incident.
- Fiche ressource regroupée en trois espaces, historiques et rappels conservés.
- Tarifs permanents ou exceptionnels depuis le devis, avec prix enregistrés
  et protection des montants des dossiers signés ou facturés.
- Annonces vocales locales facultatives à la borne, désactivées par défaut.
- Kit d’activation générique pour une nouvelle installation. Protocole de
  l’agent et intégration WordPress inchangés. SQLite 28 conservé.
- Enregistrement des préférences initiales pour que l’assistant s’ouvre
  bien après création du premier accès administrateur.
- Trois libellés du Résumé simplifiés ; périodes et compteurs inchangés.
- Pieds de page : affichage V2.16 ; version technique 2.16.0 inchangée.
- Import du ZIP depuis la 2.15.5 validé sur le Synology du FougèresLab :
  20 étapes, sauvegardes PRE/POST et SQLite 28 sans migration. Le plugin
  Reservations 2.15.3 et l’agent déjà connecté restent en place.
  [Guide 2.16.0](docs/upgrade-2.16.0.md).

## 2.15.5 — version stable — 7 novembre 2026

- Un seul événement par état continu de maintenance ou d’indisponibilité.
  La date de retour estimée reste visible, sans générer de nouvelle journée.
- « Prochainement » s’adapte à la hauteur des cartes « À traiter » et
  « Activité récente » sur ordinateur ; six événements au plus sur mobile.
- Huit identifications visibles, jusqu’à quarante après dépliage, avec un
  seul en-tête de tableau. Bandeau du Résumé rapproché de l’en-tête sur Mac.
- SQLite 28 conservé. Agent et plugin Reservations 2.15.3 inchangés.
  Installation par import ZIP depuis la 2.15.4 validée sur Synology :
  `UPDATE_SUCCESS`, 20 étapes et sauvegardes PRE/POST validées.
  [Guide d’import](docs/upgrade-2.15.5.md).

## 2.15.4 — étape validée, sans release publique distincte

- Résumé et Mises à jour utilisent le thème commun de l’administration.
- Échéances du Résumé affichées à l’heure du FabLab, avec une liste qui
  s’adapte aux actions visibles ; noms autorisés dans l’activité récente.
- Maintenances planifiées privées, bandes multijours et retours estimés
  distincts ; rappels qualifiés selon la date locale sans changer leur état.
- Les refus sont distingués des échecs dans le suivi. Le moteur de l’agent
  et le plugin Reservations 2.15.3 restent inchangés.
- SQLite 27 → 28 : une seule table ajoutée pour les créneaux planifiés.
  [Mise à jour candidate](docs/upgrade-2.15.4.md).

## 2.15.3 — étape validée, sans release publique distincte

- Statut Indisponible distinct d’une panne ou d’un entretien ; palette
  cohérente et état du prêt réel conservé dans la disponibilité.
- Signalements facultatifs depuis les fiches QR, historique privé,
  modération, intervention liée et notification Discord facultative.
- Résumé compact, actions groupées par ressource, échéances et activité
  réelles ; prestations et devis datés dans le calendrier interne.
- Suivi graphique des étapes et confirmation fondée sur `UPDATE_SUCCESS`.
  Agent inchangé ; migration SQLite 26 → 27.
- Plugin Reservations 2.15.3 : nouveau badge négocié sans changement de
  protocole ni de révision. [Mise à jour candidate](docs/upgrade-2.15.3.md).

## 2.15.2

- Sur smartphone en portrait, l’en-tête d’administration et de modération
  organise logo, recherche, langue et commandes sur deux rangées. Les logos
  partenaires restent visibles sur la borne et sur les formats plus larges.
- Le Résumé distingue plus clairement les indicateurs et tâches à traiter :
  icônes cohérentes, liens identifiables, sections plus compactes et états vides
  harmonisés. Les cinq dernières identifications restent visibles d’emblée.
- Aucun changement métier ni migration : SQLite 26 et moteur de l’agent
  inchangés. La mise à jour 2.15.1 → 2.15.2 par import du ZIP a été validée
  sur le Synology du FougèresLab (`UPDATE_SUCCESS`).
- Plugin Reservations 2.15.2 : statuts colorés et libellés devant les noms des
  ressources, catégories facultatives indépendamment du titre du catalogue.
  Remplacement testé au FougèresLab. Protocole 4, révision 3, inchangé.
- Kit séparé pour l’activation initiale de l’agent sur une 2.15.2 déjà
  fonctionnelle. Voir [l’installation](docs/installation.md) et
  [le guide de mise à jour](docs/upgrade-2.15.2.md).

## 2.15.1

- Import d’un ZIP OpenFabLab dans l’administration, réservé à l’administrateur. Contrôle avant confirmation ; essai isolé, sauvegardes et contrôles après redémarrage via le même agent que les versions stables officielles GitHub.
- Suivi de la connexion et de la mise à jour, contrôles détaillés repliés et historique des dernières opérations. Actualiser le suivi ne déclenche aucune installation.
- Résumé : créneaux confirmés et matériels remis distingués, prêts gratuits inclus, liens de traitement et cinq dernières identifications visibles.
- Calendrier : une bande par location continue visible en semaine, horaires exacts et remise/restitution au clic, grille défilable et commandes regroupées.
- Recherche client et structure avec les seules relations déjà enregistrées ; réservée à l’administrateur pour les dossiers de facturation.
- Alignement des couleurs et des options de catégories ; choix d’adresse QR privée ou publique sans modification réseau.
- SQLite 26 inchangé. Plugin WordPress 2.15.0 inchangé ; protocole 4, révision 3.

## 2.15.0 — étape de la série 2.15, sans release publique distincte

- Agent de mise à jour séparé et facultatif : préparation, construction et migration isolées avant arrêt ; confirmation distincte ; PRE/POST vérifiées par restauration ; reprise indépendante sans ancienne base réinjectée automatiquement.
- Remise et restitution explicites sur les réservations et contrats existants ; disponibilité dérivée En prêt/Retour en retard, priorité des pannes et aucune restitution automatique.
- Une seule fiche Ressources pour configuration, disponibilité, interventions, rappels, prêts, QR et PDF ; anciennes adresses conservées, droits et saisies en erreur préservés.
- Visibilité publique cohérente avec la case affichée, y compris pour les anciennes permissions asymétriques ; aucune publication implicite lors d’une panne ou d’un rappel.
- Mode habituel Disponible à la location, indépendant des réservations, prix et publication ; conservé après le retour du matériel. Tri naturel alphabétique commun à la borne, l’administration et WordPress.
- Suivi usager repliable : locations, réservations et participations ; annulations distinctes des absences constatées ; restriction temporaire uniquement sur décision administrateur, jamais sur le pointage.
- Locations traversant plusieurs dates dans la bande supérieure du calendrier, heures réelles inchangées.
- Tableau de bord Résumé, recherche locale bornée selon rôles/modules, réglages regroupés et assistant uniquement pour nouvelles installations.
- Adresse QR UUID stable par ressource, étiquette PNG/SVG/PDF, fiche publique facultative filtrée ; tutoriels PDF partagés, dédupliqués, remplaçables et sauvegardés dans le stockage persistant.
- Catalogues locaux FR/EN/DE/ES/FI, formats adaptés, choix compact et contenus personnalisés inchangés. Traductions préparées hors ligne et termes critiques relus ; validation par locuteurs natifs encore souhaitable.
- SQLite 25 → 26 additif dans le moteur existant : remise/retour et lien usager d’un contrat, restrictions, documents liés et mode de disponibilité. Données historiques non réécrites ; anciennes ressources sur site par défaut.
- Plugin réellement modifié en 2.15.0 ; disponibilité effective négociée par `resource_availability_v1`, protocole 4/révision 3 inchangé, shortcodes et environnements préservés.
- [Guide de la candidate et limites](docs/evolution-2.15.0.md).

## 2.14.4 — version stable — 4 novembre 2026

Stable publique réunissant les étapes2.14.0 à2.14.4 validées sur le terrain.
Les étapes intermédiaires sont documentées ci-dessous, sans releases rétroactives.

- Ressources : archivage distinct d’une panne, filtre des archives, restauration sans perte de réglages ; réservations/locations/rappels à traiter bloquent l’archivage.
- Suppression définitive administrateur, confirmation explicite et absence de toute dépendance contrôlée côté serveur ; aucun effacement en cascade.
- Maintenance : retrait du texte historique sur la visibilité, sans changement de préférence publique.
- WordPress : sélecteur unique intégré à la première ressource sans titre automatique ; fermeture au second clic, clic extérieur, Échap et sélection, clavier et contraste renforcés.
- Calendrier public : survol/focus sans déplacement, réduction des animations respectée ; consultation jusqu’à un mois calendaire local, borne contrôlée côté serveur et historique public distinct des réservations.
- Après 24 h, l’historique ne reprend que les animations publiques non masquées avec participation constatée ; aucune information individuelle publiée. Catalogue de réservation et retrait à 24 h inchangés.
- Devis/factures PDF et DOCX : préfixe de téléchargement AAAAMMJJ ; contenu et dates imprimées inchangés.
- SQLite 24 → 25 : seul ajout nullable `resources.archived_at`, migration transactionnelle et réexécution sans modification des données existantes.
- Plugin Reservations 2.14.4 réellement modifié, protocole 4/révision 3 inchangé ; historique négocié avec la capacité facultative `public_calendar_history_v1`.
- [Guide et limites](docs/corrections-2.14.4.md).

## 2.14.3 — étape validée, intégrée à la stable 2.14.4

- Catalogue public : catégorie, nom et statut regroupés à gauche, noms longs et petits écrans pris en charge ; informations facultatives conservées dessous.
- Moyenne OpenLab : résumé dynamique compact FR/EN ; calcul, confidentialité et période de douze mois inchangés.
- Borne : deux commandes centrées sous leur module, mêmes colonnes et espacements, scanner QR inchangé.
- Discord maintenance : date française jj/mm/aaaa, anglais non ambigu, fuseau, planification et déduplication conservés.
- Calendrier interne : deux lignes de commandes rapprochées, filtres indépendants et navigation inchangés.
- Présence manuelle : suppression des indisponibilités sur « Choisissez votre nom », sans changer l’accueil ou l’identification classique.
- Inscription borne : identifiant occupé expliqué sous le champ, saisie conservée et nouvelle tentative possible ; erreurs serveur/connexion distinctes et protections de confidentialité maintenues.
- Départ : fenêtre bloquante au-dessus de l’en-tête et des langues, menu refermé, arrière-plan inaccessible, boucle clavier ; compte à rebours et enregistrement inchangés.
- Plugin : titre automatique du catalogue facultatif, choix existants conservés, désactivé initialement sur une nouvelle installation.
- Application et plugin réellement modifiés en 2.14.3 ; SQLite 24, protocole 4/révision 3 et capacités inchangés.
- [Détails et précautions](docs/corrections-2.14.3.md).

## 2.14.2 — étape validée, intégrée à la stable 2.14.4

- Structure : identité en premier, suivi des ressources sous Modules, programme public OpenLab dans Connexion WordPress.
- Borne : formulaires harmonisés, visibilité des indisponibilités regroupée avec l’affichage.
- Nom public central : Ressources, Machines, Équipements ou Salles ; singulier/pluriel et FR/EN, valeurs existantes conservées.
- Identification : bouton secondaire dans le contenu, sans réduction de la caméra QR.
- Moyennes publiques facultatives : douze mois calendaires glissants, seuils et règles de mesure inchangés, légende courte.
- Calendrier : cases homogènes et suppression d’une explication technique, sans changement des filtres ou horaires.
- Journal de sécurité : libellés lisibles sans réécriture de l’audit.
- Reservations 2.14.2 : titre personnalisé, moyenne 12 mois et compatibilité négociée ; protocole 4/révision 3.
- SQLite 24 inchangé ; paquet DSM distinct de la migration 23 → 24. [Guide](docs/corrections-2.14.2.md).

## 2.14.1 — étape validée, intégrée à la stable 2.14.4

- Registre unique de ressources : machines, salles et catégories personnalisées ; entretien sous Activités, liens directs et anciennes URL conservées.
- Disponible, En maintenance, Hors service : état distinct de l’activation des réservations, sans annulation silencieuse.
- Suivi en trois sections, formulaires repliés, historique lisible dans le fuseau de la structure et palette de couleur visuelle.
- Une seule visibilité par ressource, commune à la borne et au catalogue WordPress ; anciens canaux dissociés préservés sans élargissement automatique.
- Interventions : entretien/prévention, réparation, vérification et autre, historique conservé.
- Rappel associé explicitement à une intervention ; traitement après réussite, report, annulation ou classement sans intervention.
- Calendrier : commandes regroupées, filtre explicite conservé, horaires exceptionnels clarifiés.
- Réglages Structure compacts et formulaires indépendants.
- Sélecteur FR/EN compact et désactivable publiquement sans toucher à la langue de gestion.
- Reservations 2.14.1 : shortcodes enregistrés pendant init ; REST séparé, protocole 4/révision 3 inchangé.
- WordPress : un seul sélecteur FR/EN par page, catalogues vides masqués, alias compatible openfablab_resources et filtre par catégorie.
- Calendrier public : dates localisées, descriptions existantes et capacités propres aux créneaux ; informations OpenLab plus utiles.
- Moyenne publique de fréquentation facultative, désactivée par défaut ; données agrégées, séances observées comparables et seuils de publication.
- SQLite 24 : extension transactionnelle de la contrainte des types d’intervention, conservation des données et liens existants.
- [Détails et précautions](docs/corrections-2.14.1.md).


## 2.14.0 — évolution initiale, intégrée à la stable 2.14.4

- Interface native FR/EN, sessions de langue indépendantes et retour de la borne
  après inactivité ; données et contenus personnalisés non traduits.
- Carnet de maintenance facultatif : états techniques, interventions à date réelle,
  corrections tracées, rappels indépendants ou associés et annonces publiques choisies.
- Calendrier interne enrichi, exceptions d’ouverture OpenLab et filtre de maintenance.
- Rappel Discord facultatif et envoi durable anti-doublons ; envoi incertain non rejoué.
- Rappel e-mail unique configurable avant animation, modèle personnalisable et
  calendrier personnel .ics / Google après confirmation réelle.
- Confirmation de création de compte plus claire et diagnostic existant enrichi
  par des observations explicites, sans exposer de secret ni attester une restauration.
- Plugin Reservations 2.14 : calendrier public hebdomadaire, machines choisies,
  langues publiques indépendantes et calendrier personnel dans les pages privées.
- Migration additive SQLite 22 → 23, sauvegardes et données historiques préservées.
  Protocole 4/révision 3 inchangé ; ancien plugin 2.13 compatible avec ses fonctions.

[Guide et réglages](docs/evolution-2.14.0.md) · [WordPress](docs/wordpress-2.14.0.md).

---

<!-- Versions publiques précédentes conservées ci-dessous. -->

## 2.13.0 — version stable — 22 octobre 2026

- Inscriptions regroupées, détails repliables et présence toujours distincte
  de la réservation ; compteurs et échéances issus des données existantes.
- Six indicateurs compacts : places disponibles et propositions temporaires
  expliquées avec leur échéance, sans changer les règles d'attribution.
- Publication avant ouverture configurable, rétention publique de 24 heures
  après la dernière fin effective et choix du canal dans les options avancées.
- Réglages Affichage, Données, Borne, Structure et catalogue de machines allégés.
- Catalogue mobile repliable, modification de plusieurs machines et sauvegarde
  commune ; champs conservés au repli. Sélecteur de couleur aligné sur tablette.
- Panneaux WordPress, SMTP et profil privé accessibles ; erreurs importantes
  signalées sans imposer l'ouverture manuelle d'un panneau fermé.
- Retrait des machines utilisées sans perte des dossiers ; conservation des
  instantanés de nom, de tarif et de caution lors d’une modification de dossier.
- SQLite 22 inchangé, aucune nouvelle migration. Plugin Reservations 2.13.0
  réellement adapté au catalogue ; protocole 4/révision 3 conservé.

[Fonctionnement et limites](docs/ergonomie-2.13.0.md).

---

## 2.12.0 — version stable — 21 octobre 2026

- Fiche d’animation plus compacte : case d’attente et capacité unique mieux intégrées.
- Statuts de présence compacts et accessibles ; À confirmer garde la valeur Non renseigné.
- Animations passées selon leur fin locale, futures exclues ; participations renseignées
  distinctes des données manquantes et des réservations. Historiques conservés.
- Couverture de fréquentation calculée, périodes partielles et jours avec passages
  identifiés explicités ; mêmes chiffres pour écran, CSV et rapport annuel existant.
- Un seul nouvel export : bilan visuel de fréquentation PDF, agrégé, sans coordonnées
  ni compte individuel. Petits effectifs affichés,
  pourcentages et totaux explicites. Communes et nationalités : 20 valeurs détaillées,
  reliquat dans « Autres », données absentes séparées dans « Non renseigné ».
- Diagnostic administrateur en lecture seule, états du relais distingués des traces
  historiques ; guide de maintenance et tests réutilisables de migration/restauration.
- Application 2.12.0, plugin facultatif 2.11.0 inchangé, SQLite 22 sans nouvelle migration.
  Le plugin conserve son téléchargement existant ; les versions applicative et
  WordPress sont indépendantes du protocole 4/révision 3.

Voir [périmètre et limites](docs/consolidation-2.12.0.md).

## 2.11.0 — version stable — 20 octobre 2026

Version complète validée en utilisation réelle ; application et plugin
facultatif Reservations 2.11.0. Les réglages et données existants sont conservés.

- Présences des inscrits confirmés détectées par chevauchement avec les passages
  réels, sans nouvelle réservation ; priorité manuelle et protection des ambiguïtés.
- Réglage général activé par défaut, sans option par animation ni reprise historique.
- Places maximum unique, capacités propres aux créneaux et anciens comptages conservés.
- Participants non inscrits anonymes dans Inscriptions ; encore attendus et
  participation réelle distincts des places réservées et de la fréquentation.
- Cartes tactiles de 88 px minimum, nom et catégorie sur deux lignes stables.
- Sons synthétiques Pâques et Saint-Valentin ; Dark utilise Classique en automatique.
- SQLite 21 → 22 additif ; application et plugin facultatif 2.11.0,
  protocole 4/révision 3 inchangé.

Voir [les règles, précautions et limites](docs/evolution-2.11.0.md).

## 2.10.1 — version stable — 18 octobre 2026

Version corrective validée en utilisation réelle ; application et plugin
facultatif Reservations 2.10.1. SQLite 21 conservé, aucune migration nouvelle,
protocole 4/révision 3 inchangé. Les évolutions 2.10.0 restent intégralement présentes.

- Créneaux WordPress : état et compteurs par option native, synthèse des places
  disponibles et récapitulatif explicite pour réservation ou attente.
- Discord : instantané non nominatif du créneau dans le journal existant pour
  les horaires exacts, y compris les notifications différées de saturation.
- Borne : ambiances synthétiques Summer et Steampunk, suivi du thème visuel et
  son facultatif du timer de départ existant, sans second timer ni départ ajouté.
- Calendrier : action Enregistrer dans l’en-tête de note, actions générales
  compactes, permissions et protections inchangées.
- Version publique commune application/plugin 2.10.1, indépendante du protocole
  4/révision 3. SQLite 21 conservé, nouvelle préférence sans nouvelle migration.


## 2.10.0 — version stable — 18 octobre 2026

Version complète incluant la corrective 1 validée en utilisation réelle.
Module Abonnements et crédits facultatif et désactivé par défaut ; aucune
fonction de paiement bancaire en ligne. SQLite 21, migration additive depuis
20, plugin facultatif Reservations 2.9.0 inchangé, protocole 4/révision 3.

Corrective 1 après essais réels : bloc de note du calendrier allégé et action
secondaire rapprochée ; réglages de synchronisation Discord regroupés dans un
seul formulaire ; sons activés à 50 % pour les seules préférences absentes,
sans écraser les choix enregistrés. Schéma 21 inchangé, aucun changement du
module Abonnements et crédits, du moteur sonore ou du plugin WordPress.
L’enregistrement des notes est explicitement autorisé aux modérateurs du
calendrier, sans nouveau droit général d’administration et avec maintien du
contrôle serveur, du module Calendrier/Activités et de la protection CSRF.

- Module facultatif Abonnements et crédits : formules et conditions conservées,
  bénéficiaires familiaux explicites, soldes transactionnels, régularisations et
  notifications facultatives. Désactivé par défaut, aucune attribution automatique.
- Retour sonore synthétique local facultatif, volume et ambiances classique,
  Halloween, Noël/automatique ; confirmations après enregistrement réel.
- Temporisation des alertes Discord de synchronisation, états séparés Normal/Test.
- Notes internes par occurrence du calendrier, réservées à l’équipe.
- Migration additive SQLite20 →21 ; plugin2.9.0 et réservations inchangés.

## 2.9.0 — version stable — 15 octobre 2026

Finitions intégrées après essais réels : option Discord « Liste d’attente
complète » enregistrée et relue par le registre commun ; présentation de
Fréquentation → Usagers harmonisée sans changement des calculs ; préavis déplacé
après Conservation automatique et formulaire aéré ; filtres clients alignés ;
plafond personnalisé masqué hors mode personnalisé sans perte de sa valeur.
Application 2.9.0, SQLite 20, plugin facultatif 2.9.0 et protocole 4/révision 3.
Les archives approuvées sont distribuées sans reconstruction.

- Plafond d’attente automatique, personnalisé ou illimité ; dérogation par
  animation, groupes indivisibles, admissions concurrentes transactionnelles.
  Une baisse ne retire aucune inscription existante ni proposition.
- Plugin facultatif 2.9.0 : disponibilités négociées, cartes pastel réorganisées,
  boutons au pied et états de fermeture précis. Protocole 4/révision3 conservé.
- Discord : « Liste d’attente complète » indépendant, dédupliqué, sans identité.
- Fréquentation → Usagers : indicateurs réels, historique paginé, graphiques,
  comparaison égale et cohortes complètes 30/90 jours, recherche privée bornée.
- Catégories de clients facultatives personnalisables ; aucun droit, contrat,
  changement de tarif ou document historique implicite.
- Préavis SMTP facultatif avant effacement des coordonnées : échéance réelle,
  modèle simple, journal minimal, aucun blocage de purge ni renvoi ambigu.
- Migration additive SQLite19 →20. « Abonnements et crédits » reste à étudier.

Voir [le périmètre et les limites](docs/evolution-2.9.0.md).

## 2.8.6 — version stable — 12 octobre 2026

Distribution complète consolidant la version publique 2.8.4, les apports de la
2.8.5 utilisée localement (non publiée séparément) et les corrections ci-dessous.
Application **2.8.6**, plugin facultatif **2.8.5**, protocole **4 / révision 3**.
Depuis 2.8.4 : migration additive SQLite **18 → 19** ; depuis 2.8.5 : schéma 19
inchangé. Archives validées conservées sans reconstruction. Voir [mise à jour](docs/upgrade.md).

- Les recherches de participants ne chargent plus les 25 premiers comptes à vide.
  Effacement immédiat, anciennes réponses ignorées et sélections successives
  conservées ; recherche partielle, accents, casse, identifiant et droits inchangés.
- Discord : titre réel, date/horaires lisibles, participants et places disponibles ;
  prénom, nom ou initiale uniquement sur activation explicite, indépendamment des
  notifications de création de compte. Libellés principaux personnalisables.
- Annulations complètes/partielles et places réellement libérées, réservant distinct
  des participants. Journal transactionnel, anti-doublon et prudence en cas
  d’accusé perdu conservés. Erreurs techniques sans données nominatives.
- Réutilisation des instantanés d’e-mails existants, sans nouvelle table ni colonne.
  Schéma SQLite 19 et plugin Reservations 2.8.5 / protocole 4, révision 3 inchangés.

## 2.8.5 — étape locale non publiée séparément, intégrée à la 2.8.6

- Rattachement explicite d’une inscription sans compte à une fiche existante par
  Administrateur ou Modérateur : recherche, confirmation et trace, sans nouvelle
  place ni changement de réservation. Chaque participant vérifié, enfant compris,
  conserve sa propre fiche.

- Notifications Discord des réservations reliées au moteur commun, journal transactionnel anti-doublon, respect des réglages et messages sans coordonnées ni identité de participant.
- Suggestions de communes identiques dans les formulaires public et équipe, avec limitation des requêtes publiques et saisie manuelle de secours.
- Huit modèles natifs d’e-mails personnalisables : sujet, texte, variables, aperçu fictif et restauration ; un seul lien personnel, présenté en bouton HTML, dates françaises et lien d’information facultatif.
- Gestion personnelle des réservations enrichie, annulation en deux étapes et confirmation explicite ; état d’attente jusqu’à la décision réelle du moteur.
- Actions des inscriptions mieux espacées, Historique et Modifier les participants repliables et indépendants ; recherche autorisée, partielle et sans accents, résultats bornés et sélection conservée.
- Nouvelles installations : relève interactive 10 s et catalogue 60 s ; valeurs enregistrées des installations existantes préservées.
- ICS : capacité, confirmations, places restantes et présence distinguées ; bénévoles CSV : durée des présences terminées, sans extrapolation des visites en cours.
- Origine de compte sous la date, lien d’information HTTP/HTTPS facultatif des animations et guides multiplateformes 64 bits.
- Migration additive SQLite 18 → 19 : une colonne et un journal technique. Protocole 4 / révision 3 conservé, champ WordPress facultatif négocié ; plugin candidat 2.8.5, publié 2.8.2 inchangé. Aucune fonctionnalité de coworking ajoutée.

## 2.8.4 — version stable — 9 octobre 2026

- Inscription publique simplifiée ; identifiant proposé sur sa propre ligne, nom et prénom alignés, modes et personnalisation préservés.
- Responsable temporaire isolé par formulaire et révocable côté serveur ; abandon, nouvelle inscription, expiration et rejeu d'anciens cookies protégés sans supprimer les liens familiaux permanents.
- Structure de rattachement après les informations familiales dans les fiches de l'équipe ; annuaire des clients non exposé au public.
- Réservations locales plus lisibles, descriptions compactes, aide à l'identification, récapitulatif et actions mieux espacés.
- Réglage de fréquentation compact et dates hebdomadaires légèrement réduites ; badges pastel et vue mensuelle inchangés.
- Répertoire et fiche usager : libellé « Auto-inscription » plus universel et espacement entre la date et l'origine de création, sans changement des valeurs enregistrées ni des exports.
- SQLite **18 conservé**, aucun changement du moteur de réservation, du plugin **2.8.2** ou du protocole **4 / révision 3**. Voir [le guide](docs/corrections-2.8.4.md).

Archive approuvée conservée sans reconstruction. Les vérifications de publication portent sur la correspondance des sources, les versions, la confidentialité, les archives et les empreintes ; elles ne constituent pas une nouvelle campagne de tests fonctionnels.

## 2.8.3 — version stable — 8 octobre 2026

- Badges pastel sur une ligne, troncature des intitulés longs et ouverture du libellé complet au clavier ou au toucher ; liste des usagers adaptée en cartes sur les petites largeurs.
- Trois modes d'attribution du code public à quatre chiffres : automatique discret, visible ou personnalisable. Les installations existantes restent discrètes ; une nouvelle installation propose le mode visible. Unicité transactionnelle, zéros initiaux et identifiant technique permanent conservés.
- Rattachement informatif facultatif à une structure existante ou à un nom libre, sans création de client, de droit ou d'abonnement.
- Seuil de référence de fréquentation configurable, dix par défaut, sans bloquer les arrivées ni modifier la capacité des animations.
- Dates de création Discord en français dans le fuseau IANA de la structure, avec gestion des changements d'heure.
- Détails des dossiers dans les fenêtres des créneaux réservables, uniquement pour les administrateurs autorisés à les consulter.
- Migration additive SQLite 17 → 18 : deux champs d'affiliation dans les comptes et deux réglages exportables. Historique conservé ; sauvegarde PRE avant migration.

Application **2.8.3 stable**, SQLite **18**, plugin **2.8.2 inchangé**, protocole **4 / révision 3**. Aucun changement du moteur de réservation ni du relais exclusivement sortant ; cadences par défaut 15 et 90 secondes conservées.

## 2.8.2 — version stable — 7 octobre 2026

- Compte facultatif par défaut pour une nouvelle réservation publique : parcours avec compte et parcours simple sans compte, coordonnées obligatoires vérifiées par OpenFabLab, aucune création de fiche usager.
- QR Code/webcam dans le parcours avec compte : badges à quatre chiffres inchangés, caméra frontale préférée, décodage local jsQR, saisie manuelle disponible ; vérification e-mail/téléphone conservée.
- Moteur transactionnel commun, capacité, fermeture, autonomie, attente, propositions, annulation et reçu durable pour les demandes sans compte ; aucune décision de place WordPress.
- Protocole 4 / révision 3, incompatibilités détectées explicitement, communications exclusivement sortantes et cadences indépendantes inchangées.
- Badges de catégorie pastel sur la borne et les pages internes : fond fortement éclairci, texte sombre de la même teinte, pastille conservant la couleur configurée et contraste contrôlé, y compris catégories personnalisées.
- Couleur des visiteurs anonymes configurable dans Affichage, persistante et incluse dans le profil de configuration. Aucun compte ni catégorie assignable ajouté ; couleurs du calendrier inchangées.
- Migration SQLite additive 16 → 17, date de naissance de l’inscription sans compte et réglage exportable/importable. Historique conservé.

Application et plugin **2.8.2**, protocole **4 / révision 3**, SQLite **17**.
OpenFabLab reste l'unique moteur de réservation ; aucun accès entrant vers le NAS
n'est nécessaire. JavaScript est requis pour l'interface WordPress ; HTTPS et une
caméra autorisée sont nécessaires au scan, avec saisie manuelle disponible.
Lire les [instructions de mise à jour](docs/upgrade.md) avant installation.
La suppression transactionnelle d'une animation terminée, avec protection des
inscriptions actives, attentes, propositions et factures, est conservée.


## 2.8.1 — version stable — 6 octobre 2026

- Réservations WordPress par échanges HTTPS initiés uniquement par OpenFabLab : correction du parcours public qui exigeait une adresse entrante vers le NAS en 2.8.0.
- Protocole 4 et capacité `outbound_actions_v1`, requêtes et réponses authentifiées. Les anciennes versions ne confirment pas de nouvelles demandes par un moteur de secours.
- Catalogue public séparé de la relève légère des actions : 90 secondes et 15 secondes par défaut, relève configurable de 10 à 60 secondes.
- File WordPress InnoDB chiffrée, reprise par bail, résultat durable ; effet métier et reçu d'idempotence dans la même transaction SQLite. WordPress ne décide jamais des places.
- Suppression réelle des classes et routes de l'ancien moteur WordPress, de ses cron métier, e-mails, annuaire et interfaces. Le relais ne gère que catalogue, actions et nonces. Retrait verrouillé des anciennes tables uniquement si elles sont toutes vides ; les données non vides et l'historique OpenFabLab restent préservés.
- Administration WordPress allégée : Normal prioritaire, badges et compteurs compacts, Test/diagnostic repliables, secret jamais affiché. Régénération secondaire confirmée et bloquée pendant une demande/résultat utilisable ; aucune adresse du NAS requise.
- Liens personnels d'e-mail via une page WordPress dédiée, jeton dans le fragment, lecture sans mutation et actions explicites protégées. Les anciens liens OpenFabLab restent lisibles.
- Schéma SQLite 15 → 16 additif : deux tables techniques et réglages, sans purge ni réinterprétation de l'historique. Familles, capacité, groupes indivisibles, FIFO, SMTP et réservations locales restent gérés par le moteur existant.
- Suppression administrative d'une animation terminée sécurisée : retrait transactionnel des dépendances de ses inscriptions familiales annulées, expirées ou refusées ; les autres animations, comptes, passages et facturations restent intacts. Refus explicite en présence d'inscriptions actives, attente, places proposées, dossier incohérent ou facturation liée. Reçus anti-rejeu conservés.

- Confidentialité et packaging renforcés : liste explicite de fichiers publics, exclusion des fichiers privés et rejet des métadonnées macOS parasites dans les sources et archives.

Version corrective et d'architecture de la 2.8.0, déployée et vérifiée en conditions réelles au FougèresLab ; le dernier correctif de suppression a également été confirmé par l'exploitant. Dernière validation locale : **505 tests Python (dont 13 de suppression), 770 contrôles PHP, 622 JavaScript et 108 contrôles de suppression Chromium/WebKit**, sur neuf largeurs de 320 à 1920 px, sans erreur JavaScript ni débordement. Intégrité SQLite, clés étrangères et migration/restauration vers le schéma 16 vérifiées. Les validations antérieures WordPress/MariaDB isolé et du relais ne sont pas présentées comme de nouveaux passages du correctif. Aucun accès entrant, reverse proxy ni port public OpenFabLab n'est nécessaire pour le plugin. JavaScript est requis pour son interface publique ; utiliser **l'application et le plugin 2.8.1 ensemble**, protocole **4 / révision 2**, et lire les [instructions de mise à jour](docs/upgrade.md) avant installation. Les [résultats techniques détaillés](docs/development.md) précisent la couverture et ses limites ; cette publication ne modifie aucun service de production.

## 2.8.0 — version stable — 5 octobre 2026

Version validée localement, migrée depuis la 2.7.1 puis déployée et vérifiée au FougèresLab, avec le plugin WordPress 2.8.0 relié et testé en conditions réelles.

- Chaque participant conserve un vrai compte : une personne sélectionnée = une place. Responsables et membres rattachés, plusieurs responsables possibles, liens privés réciproques et fin manuelle conservant l'historique.
- Seuils d'autonomie/responsabilité et cinq politiques de coordonnées configurables ; naissance précise pour les nouveaux mineurs, année historique préservée.
- Moteur transactionnel commun borne/administration/plugin WordPress 2.8 : groupes indivisibles, capacité par créneau, doublons, autorisations temporaires et répétition sans double inscription.
- Le mécanisme spécifique d'accompagnateur reste uniquement lisible dans les anciennes réservations ; aucune conversion ou purge OpenFabLab.
- Plugin optionnel refondu en relais HTTPS ; nettoyage des six tables historiques du plugin seulement, manuel, protégé, avec sauvegarde préalable. Les options et secrets sont conservés. Aucun nettoyage à l'installation.
- Titre de borne configurable, accès publics depuis la page intermédiaire, catégories compactes et chronologie sans débordement de noms.
- Accueil tablette minimaliste : lien « Gestion » vers la page intermédiaire ; « Gestion des données » masqué uniquement dans son footer. Les pages internes et l'espace protégé conservent leurs libellés et leurs liens.
- Calendrier : couleurs par type, masquage par occurrence sans supprimer de données, OpenLab terminé sans présence masqué automatiquement, détails et titres améliorés.
- Une seule pièce jointe QR PNG dans le message de bienvenue ; suivi quotidien idempotent du passage au seuil de responsabilité lorsque des coordonnées manquent.
- Migration additive SQLite 14 → 15 avec sauvegarde PRE cohérente. Sauvegardes complètes/restauration adaptées au nouveau schéma.

- Liste d’attente automatique : FIFO compatible avec la capacité, propositions temporaires pour le groupe entier, acceptation/refus et expiration atomiques ; une place bloquée ne peut pas être vendue une seconde fois.
- E-mail valide obligatoire, téléphone obligatoire optionnel, complément de coordonnées après identification ; contact d’un responsable utilisable sans duplication sur le compte enfant.
- SMTP natif et journal durable des confirmations, attentes, propositions, modifications et annulations ; traitement indépendant de WordPress, reprises bornées, historique et échéances dans l’administration.
- Derniers ajustements : login sans aide PIN redondante, accès rapide sur une ligne, thème avant couleurs compactes puis horaires, formulaire animation simplifié et colonne Identifiant non coupée.
- Le menu de tri du répertoire reste contenu à 320 px ; les exports privés d’inscriptions utilisent le contact de la demande sans le recopier dans le compte enfant.

- Harmonisation finale des titres internes et champs numériques : âges, durées, montants en euros, conservation et sauvegardes ; lien direct vers les règles d'autonomie, corrections de tableaux et petits écrans WebKit.

Validation automatisée finale : **451 tests Python, 724 contrôles PHP et 622 contrôles JavaScript** ; contrôles responsive et parcours Chromium/WebKit de 320 à 1440 px, migration/restauration d'une copie privée et archives publiques vérifiées. WordPress nécessite JavaScript et un accès HTTPS vers OpenFabLab. PHP/SQL et SMTP sont simulés dans les suites locales ; pas de nouveau build Docker ni de WordPress/MySQL réel réalisé par ces suites. La validation NAS/WordPress réelle a été confirmée par l'exploitant. Voir [le guide de vérification](docs/candidate-2.8-guide.md).

## 2.7.1 — version stable

Version corrective et d’amélioration de la 2.7.0, testée localement puis déployée en conditions réelles au FougèresLab.

### Corrections

- Couleur du registre dynamique appliquée à tous les badges de catégorie, sans anciennes couleurs prioritaires.
- Catégories masquées cachées par défaut dans les statistiques, option explicite pour leur historique ; totaux historiques inchangés.
- Correction d’une session dans une ligne pleine largeur avec focus et fermeture clavier, sans déformer le tableau.
- Suppression de la provenance « Historique / inconnue » dans le répertoire ; formulation neutre dans la fiche.
- Badges symétriques à pastille pleine ; labels de correction Journée au-dessus des champs ; historique annuel et ombre des sous-onglets ajustés.

### Animations depuis la borne

- Option désactivée par défaut et lien de footer ; catalogue public sans participants ni coordonnées.
- Demande locale durable sans connexion Internet, explicitement en attente, puis traitement par le moteur WordPress existant (capacités, groupes, doublons, listes d’attente).
- Réconciliation des réponses perdues sans renvoi aveugle ; contrôle par l’équipe si le résultat reste incertain.
- Synchronisation à 90 secondes par défaut, demi-minutes administrables ; délai réel dépendant du réseau et du traitement.
- Modérateur : participants, ajout sur place et suivi des demandes autorisés ; réglages sensibles toujours protégés.

### Interface

- Connexion Administrateur/Modérateur par choix segmenté accessible ; PIN toujours masqué à quatre chiffres.
- Micro-interactions communes discrètes, focus visible et respect du mouvement réduit.
- Sept sous-onglets Réglages en deux rangées sur téléphone.
- Ombre équilibrée et statique sur le seul logo OpenFabLab d’en-tête ; logos personnalisés et partenaires inchangés.

### Ressources

- Sous-navigation clarifiée ; résumé compact des ressources et même formulaire pour ajout/modification.
- Tarifs saisis en euros, calcul décimal exact et stockage inchangé en centimes.
- Catégories et définitions réordonnables par poignées souris/tactiles ou flèches clavier, sauvegarde automatique et positions normalisées.

### Formations et habilitations

- Liste des habilitations, modification, ordre, archivage et réactivation ; cartes compactes avec commandes alignées.
- Suppression seulement sans historique ni dépendance ; ressource active associée protégée.
- Historique des formations et révocations motivées visible dans la fiche usager ; aucune suppression de validation.

### Calendrier

- Présentation plus lisible, jours nommés, aujourd’hui et week-ends discrets, détails accessibles au clic/clavier.
- Calculs horaires, fréquentation et règles métier conservés.
- Détail OpenLab enrichi avec pic et usagers, météo déjà enregistrée seulement ; participants des animations pour l’équipe ; rangée de journée entière masquée lorsqu’elle est vide.

### Notifications

- Webhook, nouvel usager puis événements ; cases homogènes et information explicite sur les données personnelles.
- Présentation mobile et enregistrement indépendant du webhook.

### E-mail

- Test SMTP simple distinct de l’exemple de bienvenue fictif avec QR.
- Les essais restent interdits dans une copie privée de test neutralisée.

### Compatibilité

- Schéma SQLite **14 inchangé**. Normalisation idempotente des seuls ordres de configuration ; classement des habilitations dans les paramètres existants.
- Sauvegardes privées compatibles avec les correctives 2.7.x ; fichiers persistants et PIN dérivés conservés.
- Plugin OpenFabLab Reservations **2.7.0 inchangé**.

### Distribution et validation

- Le Dockerfile copie maintenant le module de réservation depuis la borne, déjà présent dans les sources validées. Aucun changement métier associé.
- 396 tests Python, 461 contrôles PHP et 622 contrôles JavaScript réussis ; contrôles responsive Chromium/WebKit de 320 à 1440 px.
- Deux tests de packaging ajoutés : démarrage depuis les seuls fichiers copiés dans l’image et détection du module manquant.
- ZIP applicatif approuvé et plugin inchangé, empreintes SHA-256, contenu public, licences et reproductibilité vérifiés. Docker indisponible localement : contrôle réel du jeu de fichiers et de l’entrée WSGI, pas de build d’image local revendiqué.
- Familles, profils enfants et réservation pour un enfant restent en roadmap, non implémentés dans cette version.

## 2.7.0 — version stable

### Calendrier

- Calendrier centralisé en vues Semaine/Mois, navigation précédent/suivant/Aujourd’hui et liens vers les fiches.
- OpenLab et fréquentation, animations globales, prestations, réservations, locations et formations ; chevauchements séparés et événements sans horaire.
- Plage visible configurable, 09:00–19:00 par défaut, étendue aux événements hors plage sans modifier les préférences ; absence de double défilement vertical.
- Compteurs OpenLab issus du même calcul de fréquentation que les statistiques existantes ; aucun compteur fictif pour les créneaux futurs.

### Usagers

- Catégories configurables : clé stable, nom, couleur, ordre, activation/masquage et catégorie active par défaut.
- Suppression/réaffectation contrôlée, archivage des clés utilisées et conservation des statistiques historiques ; catégories indépendantes des droits.
- Installation neuve : Usager, Bénévole et Manager. Migration : catégories et affectations historiques conservées, même sans fiche actuelle.
- Inscription autonome facultative sur la borne : session privilégiée verrouillée, CSRF, limitation des tentatives, catégorie par défaut imposée et reçu QR temporaire.
- Date, origine et rôle créateur des nouvelles fiches ; provenance historique laissée inconnue lorsqu’elle n’est pas disponible.

### E-mails et notifications

- SMTP natif facultatif avec TLS/STARTTLS et vérification des certificats ; configuration privée hors SQLite et profil de structure.
- E-mail de bienvenue personnalisable avec identifiant, QR intégré et PNG joint ; état de l’envoi et renvoi confirmé. Un échec d’envoi ne supprime pas le compte.
- Notification Discord « nouvel usager » configurable et désactivée par défaut ; seuls les champs d’identité choisis sont envoyés, jamais les coordonnées, l’identifiant ou le QR.

### Ressources et réservations

- Machines et autres ressources, catégories activables, couleurs, ressources gratuites ou tarifées ; catalogue de locations historique préservé.
- Confirmation automatique ou validation par l’équipe, plages explicites et contrôle transactionnel des chevauchements par ressource.
- États En attente de validation, Confirmée, Effectuée, Refusée et Annulée, avec historique ; pas de réouverture implicite d’un état terminal.
- Lien unique vers les clients et dossiers de facturation existants pour une réservation tarifée ; pas de deuxième comptabilité.
- Module Ressources désactivable sans effacer ses données.

### Formations et habilitations

- Validation d’une formation pour un usager, validateur explicite, habilitation permanente ou date d’expiration facultative.
- Révocation motivée et historique ; habilitation valide sur toute la plage requise pour les ressources qui l’exigent.
- Dérogation Administrateur motivée et auditée, inaccessible au Modérateur.
- Module masquable sans suppression ; désactivation refusée lorsqu’une ressource active dépend encore d’une habilitation.

### WordPress

- OpenFabLab Reservations 2.7.0 : protocole 2 et capabilities de catalogue et catégories, sans nouvelle migration de schéma WordPress.
- Réconciliation du catalogue par environnement, absents masqués et configuration reconstruite, sans effacer réservations, événements ou tokens.
- Commandes obsolètes recalculées, suppressions prioritaires, accusés vérifiés, pagination explicite et reprise de la file après erreur.
- Diagnostics distincts : dernière tentative, dernière réussite, erreur et simple contact signé ; actualisation au prochain passage sortant du serveur.
- Purge/resynchronisation administrative confirmée de la seule configuration reconstruisible, Test et Normal séparés ; maintenance Test existante conservée.

### Sauvegardes

- Trois niveaux distincts : SQLite, sauvegarde complète privée et copie privée pour test/diagnostic.
- Sauvegarde du persistant avec manifeste, tailles et SHA-256 ; restauration contrôlée sans fusion, état de sécurité et journal de récupération.
- Copie de test conservant données, branding et dérivations PIN, avec WordPress/Discord/SMTP/météo neutralisés et connexions externes bloquées ; clé de session renouvelée.
- Avertissement de confidentialité explicite : archives privées sensibles et non chiffrées, jamais destinées aux distributions publiques.

### Interface

- Réglages regroupés en sept onglets courts, formulaires et contrôles compactés ; onglet Aperçu historique conservé.
- Lien d’inscription autonome discret dans le pied de borne ; modules facultatifs et protections de leurs routes conservés.
- Ajustements responsive et accessibilité, calendrier sans défilement imbriqué et navigation compacte sur téléphone.

### Migration

- SQLite 13 → 14 transactionnel et additif : sauvegarde pré-initialisation, registres et tables supplémentaires, anciennes colonnes et clés de catégories conservées.
- Données historiques, réglages et fichiers privés conservés ; profil version 1 enrichi de champs facultatifs et anciens profils compatibles.
- Une base schéma 14 ne doit jamais être utilisée par 2.6.x ; rollback uniquement avec la sauvegarde cohérente schéma 13 et prise en compte des nouvelles écritures.
- OpenBadges, abonnements et familles restent en roadmap, sans implémentation partielle.

## 2.6.3 — DPO et ressources complémentaires

- DPO libre, e-mail et téléphone facultatif dédiés, indépendants du contact général ; carte publique conditionnelle distincte du responsable du traitement.
- Intitulé « Représentant » simplifié, ponctuation adaptée aux renseignements disponibles.
- Trois cartes directement visibles : logo complémentaire des documents, signature des bilans et badge privé, avec aperçu, état, remplacement et retrait explicite.
- Désactivation/réactivation des trois ressources sans effacer leurs fichiers ; comportement existant conservé après mise à jour.
- Profil privé enrichi, reprise additive des anciennes clés DPO disponibles et schéma SQLite toujours 13.
- Mention explicite de l’absence de télémétrie vers le site du projet ; aucun mécanisme de collecte ajouté.
- Plugin Reservations 2.6.1 inchangé ; aucune modification des données métier, PIN ou secrets.

## 2.6.2 — identité et ressources privées persistantes

- Badge personnalisé SVG persistant, rendu SVG/PNG commun, erreurs explicites si le modèle configuré manque ; badge générique conservé pour les nouvelles installations.
- Quatre usages de logos indépendants, prévisualisations, remplacement, retrait explicite et visibilité des logos d’en-tête.
- Séparation additive du logo institutionnel historique d’en-tête et du logo documentaire.
- Personne morale responsable du traitement, adresse, représentant et fonction configurables ; profil privé enrichi.
- Schéma SQLite inchangé (13) ; aucun changement WordPress, PIN, secret ou donnée métier.

## 2.6.1 — première publication publique

- OpenFabLab est créé par William Aumand, sous licence MIT ; documentation pour les installations tierces.
- Valeurs initiales et ressources neutres : aucune banque, identité de structure, machine, tarif, usager, PIN ou secret préconfiguré. Les réglages enregistrés d'une installation existante restent conservés.
- Libre Franklin Regular/Bold sous SIL OFL 1.1 remplace les fontes propriétaires. Logos et signatures d'installations exclus ; badge générique.
- Tests autonomes, fixture SQLite fictive schéma 12, distributions autorisées/reproductibles et notices tierces.
- SQLite reste au schéma 13 ; aucun changement fonctionnel métier intentionnel par rapport à 2.6.0.
- Plugin inclus séparément : Reservations 2.6.1, runtime inchangé ; licence MIT complète ajoutée au ZIP public.

Fonctionnalités héritées de 2.6.0 : réservations classiques et par créneaux, attente par créneau, inscriptions et présence distinctes, exports CSV/PDF. Le plugin 2.6.1 propose six modèles d'e-mails personnalisables et une maintenance Test administrateur.

FougèresLab, FabLab de Fougères Agglomération, est la première installation réelle et le terrain de test du projet, non son éditeur.
