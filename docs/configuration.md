# Configurer OpenFabLab

Dans la candidate 2.25, voir [le guide des territoires et de la collecte](ergonomie-2.25.md).
Les recherches nominatives restent locales. Les réglages de collecte et les
permissions MCP déjà enregistrés sont conservés.

Pour la stable **2.23**, retrouvez les horaires et la plage visible sous
**Réglages → Calendrier et activités**, et les couleurs sous **Affichage**.
**Intégrations → Connecteur MCP** gère l’accès local et les clients ;
**Communication** centralise les notifications Discord.
Consultez [les réglages et droits MCP](mcp.md) et [le guide d’usage](utilisation.md).

## Référence historique : candidate 2.15.0

Les huit groupes de réglages, l’assistant et les cinq langues sont décrits dans le [guide actuel](evolution-2.15.0.md). Les préférences existantes ne sont pas réinitialisées.

---

## Configuration de la stable 2.14.4

Les réglages de ressources se trouvent sous Structure → Modules ; le programme
public OpenLab et sa moyenne facultative sont dans Connexion WordPress. Dans
Borne, langues, accueil personnalisé, sons et informations de ressources restent
indépendants. [Guide actuel](utilisation.md) · [Ressources](resources-maintenance.md)
· [WordPress](wordpress-2.14.4.md). Les rubriques suivantes donnent l’historique
et les valeurs initiales ; les préférences enregistrées restent prioritaires.

## Réglages introduits en 2.14.0

Maintenance des machines : désactivée. Publication OpenLab : désactivée.
Langue de borne : français ; FR/EN disponibles ; retour après 10 minutes d’inactivité.
Informations machines : accueil et identification, uniquement sur annonce explicite.
Rappels Discord : désactivés, heure locale 9 h. Rappel e-mail : délai 48 h,
activation SMTP-aware sur installation neuve, pas d’activation rétroactive en migration.
Calendrier personnel : activé, réservé aux confirmations réelles.
Les choix enregistrés sont conservés. Le plugin gère séparément ses activations
de calendrier, machines et multilingue, toutes désactivées initialement.
Voir [le guide](evolution-2.14.0.md) et [les langues](i18n.md).

---

# Configuration de la structure

## Nouveautés de la stable 2.13.0

Activités → Modifier : choisir la visibilité avant ouverture des inscriptions.
Les animations terminées restent visibles 24 heures, sans réservation. Les
six indicateurs d'Inscriptions explicitent les places temporairement proposées.
Réglages : options de fréquentation réunies, catalogue mobile repliable et
panneaux techniques conservant leurs formulaires et autorisations.
[Fonctionnement détaillé](ergonomie-2.13.0.md).

## Fonctions conservées depuis 2.12.0

Réglages → Données → **État de l'installation** : diagnostic administrateur en
lecture seule. Fréquentation → Exports → **Bilan visuel de fréquentation (PDF)** :
choisir une année ou Total pour obtenir une synthèse agrégée. Les petits effectifs
sont affichés ; examiner le PDF avant diffusion extérieure. Les préférences
existantes, la borne et les intégrations restent inchangées.
[Détails](consolidation-2.12.0.md) · [Maintenance](maintenance.md).

## Fonctions introduites en 2.11.0 et conservées

Réglages → Structure : **Validation automatique des présences aux animations**,
activée par défaut et désactivable. Seuls les inscrits confirmés reliés à un compte
vérifié et effectivement présents pendant leur animation/créneau sont concernés.
Les choix manuels restent prioritaires, sans ajout d’usager non inscrit ni reprise
des anciennes animations. Réglages → Borne : ambiances **Pâques** et
**Saint-Valentin**, sélection automatique selon le thème ; Dark revient à Classique.
Les préférences enregistrées restent conservées. Voir [le guide](evolution-2.11.0.md).

## Fonctions introduites en 2.10.1 et conservées

Réglages → Borne → Retour sonore : Summer et Steampunk s’ajoutent aux ambiances
existantes. Le mode automatique suit le thème visuel ; « Son du compte à rebours »
active ou coupe seulement les ticks du timer de départ existant. Les choix
enregistrés et le volume logiciel restent conservés. Les sons restent facultatifs,
sans microphone ni serveur extérieur. Voir [le guide 2.10.1](corrections-2.10.1.md).
Les options Discord et les règles de réservation ne changent pas ; les notifications
par créneau conservent désormais leurs horaires précis.

## Fonctions introduites en 2.10.0 et conservées

- Réglages → Modules : Abonnements et crédits facultatif, désactivé par défaut.
  Son activation ouvre la gestion des formules et droits ; désactiver conserve
  les données et arrête contrôles, débits et notifications du module.
- Réglages → Notifications : activation de l’alerte de synchronisation WordPress,
  délai de 10 minutes par défaut et rétablissement facultatif dans le même groupe.
- Réglages → Borne : sons activés à 50 % pour les seules clés absentes, ambiances
  classique/Halloween/Noël ou automatique, volume et test volontaires.
- Calendrier : notes internes par occurrence pour administrateurs et modérateurs
  autorisés, sans diffusion ni conséquence métier automatique.

Les préférences enregistrées et le profil importé sont conservés ; aucune
activation de paiement bancaire. Voir [le guide et les exemples](evolution-2.10.0.md).

## Référence 2.9.0

Réservations : plafond général automatique/personnalisé/sans limite et dérogation
par animation. Les cadences enregistrées restent inchangées, notamment 90/15 s.
Fréquentation → Usagers : analyse privée en lecture seule. Annuaire des clients :
catégories facultatives indépendantes des usagers, sans droit implicite.
Gestion des données : préavis SMTP désactivé par défaut, modèle et délai 1–90 jours,
sans changer les durées de conservation. Le profil exporte les nouveaux réglages
et catégories clients, jamais les secrets. Voir [guide 2.9.0](evolution-2.9.0.md).

## Réservations publiques — relais sortant depuis 2.8.1

Dans Structure, conserver l’URL HTTPS du **site WordPress** et le secret déjà partagé ; aucune URL publique du NAS n’est nécessaire. En 2.8.5, une installation neuve publie le catalogue toutes les 60 secondes et relève séparément les demandes toutes les 10 secondes, réglables de 10 à 60 secondes entières. Les valeurs déjà enregistrées sont conservées, notamment 90/15 secondes. Le bouton de vérification force une publication du catalogue et une relève, sans créer de réservation fictive.

Le choix « Liens personnels dans les e-mails » permet de revenir vers WordPress (automatique si configuré), ou de conserver des liens OpenFabLab lorsque cette adresse est réellement accessible aux participants. Les anciennes URL restent enregistrées. Les diagnostics distinguent Normal et Test, le catalogue, la relève, les retours et les demandes en cours ; un contact signé seul ne prouve jamais qu’une réservation a réussi. Voir [le guide sortant 2.8.1](outbound-2.8.1.md).

Après initialisation Admin, ouvrir **Réglages → Structure et modules**. Compléter nom/nom court, description, coordonnées publiques, fuseau horaire, lieu et couleur. Les valeurs initiales sont « Mon FabLab » et une description générique ; les coordonnées, paramètres bancaires et localisation sont vides. Aucun catalogue ou tarif n'est imposé.

Importer uniquement des logos et une signature que votre structure est autorisée à utiliser. Les fichiers sont persistants dans `data/branding/`, pas dans les assets publics du logiciel. Le pied de page utilise le nom et la description configurés. Les documents utilisent l'identité enregistrée, pas celle d'une installation de référence.

Configurer séparément les horaires et bornes, PIN Admin/Modérateur, tarifs, machines, facturation, conservation des données et sauvegardes. Vérifier les mentions légales et contacts de protection des données propres à votre structure ; les textes génériques ne remplacent pas ces informations.

Les modules peuvent être désactivés sans convertir les données historiques. Réservations publiques est désactivé par défaut. Discord et la météo sont facultatifs ; ne fournir de webhook que dans le réglage privé prévu. La météo utilise la localisation configurée.

Les valeurs déjà enregistrées en base sont conservées lors d'une mise à jour ; les valeurs neutres ne remplacent que les clés absentes. Une remise à zéro volontaire revient aux valeurs génériques et ne restaure pas les anciennes constantes d'une structure.

Variables d'installation utiles : `OPENFABLAB_DATABASE`, `OPENFABLAB_SECRET_KEY_FILE`, `OPENFABLAB_URL_PREFIX`, `OPENFABLAB_ENABLE_SCHEDULER`, `OPENFABLAB_BACKUP_ROOT`, `OPENFABLAB_BACKUP_HOST_ROOT` (Compose). Préférer les fichiers privés et l'interface pour les secrets/PIN ; les anciens alias `COMPTEUR_*` sont conservés uniquement pour compatibilité. Ne les utiliser ni dans un exemple neuf ni dans un rapport public.

Pour les sauvegardes automatiques, définissez la racine autorisée dans l’hébergement. Avec Compose, `OPENFABLAB_BACKUP_HOST_ROOT` définit le dossier monté ; l’application écrit sous `OPENFABLAB_BACKUP_ROOT` dans le conteneur. Sans conteneur, définissez directement ce dernier chemin. L’administrateur choisit le sous-dossier et la fréquence dans **Réglages → Système et sauvegardes**. Un chemin hôte indiqué dans Gestion est déclaratif : seul le chemin accessible à l’application peut être vérifié.

**Tester l’emplacement** vérifie l’écriture et l’espace disponible dans le dossier déjà enregistré, sans changer les réglages ni créer d’archive. Si le dossier manque, créez-le côté hébergement ou attendez la première sauvegarde planifiée lorsque le montage l’autorise. Ce contrôle ne teste pas une restauration ; la sauvegarde automatique reste une copie SQLite, distincte d’une sauvegarde complète privée ou d’une sauvegarde OTA.
# Identité et ressources privées

Les logos de structure, d’en-tête institutionnel, de réseau et des documents sont indépendants. Les champs du responsable du traitement distinguent personne morale et représentant. Le badge générique peut être remplacé par un gabarit privé persistant. Voir [Branding](branding.md) pour les emplacements, les contrôles de sécurité, le profil privé et la conservation lors des mises à jour.

## Protection des données personnelles (2.6.3)

Renseigner la personne morale responsable du traitement, son adresse, le **Représentant** et sa fonction. Renseigner séparément **DPO / délégué à la protection des données**, **E-mail du DPO** et, facultativement, **Téléphone du DPO**. Le premier champ est libre : un service, un organisme, une personne ou toute formulation souhaitée, conservée sans découpage ni reformulation et échappée à l’affichage. L’e-mail général ne sert jamais de repli. Si ces trois champs sont vides, la carte DPO est masquée. Ces renseignements sont publics une fois configurés ; ne pas y saisir de secret.

La page Gestion des données distingue le responsable du traitement et le DPO. Elle précise qu’aucune télémétrie n’est transmise automatiquement à `https://openfablab.fr`. Les échanges facultatifs météo/Discord/WordPress restent ceux configurés pour le fonctionnement de l’installation.

## Couleurs des catégories et des visiteurs

Les badges partagent un rendu pastel : fond mélangé à 90 % de blanc, texte assombri de la même teinte et pastille conservant la couleur choisie. Le calcul est réalisé dans l’application, avec contrôle de contraste d’au moins 4,5:1, sans palette de catégories imposée ni dépendance à une fonction CSS expérimentale.

**Réglages → Affichage → Visiteurs anonymes** permet de choisir leur couleur de référence (gris bleuté par défaut). Ce réglage ne crée ni compte ni catégorie assignable ; il est conservé au redémarrage et inclus dans l’export/import du profil de configuration. Un ancien profil qui ne le contient pas laisse sa valeur actuelle inchangée. Les couleurs des événements du calendrier restent indépendantes.

## OpenFabLab 2.7.0 : usagers, intégrations et ressources

**Réglages → Usagers** regroupe les catégories (clés stables, couleur compacte, ordre, activation et catégorie par défaut), l’auto-inscription sur borne et le sujet/message de bienvenue. Installation neuve : Usager, Bénévole, Manager. Migration : toutes les catégories historiques restent conservées, y compris celles sans fiche actuelle. La borne et les notifications de création sont désactivées initialement ; les catégories ne confèrent jamais un droit d’administration.

**Réglages → Structure → SMTP natif** contient SMTP TLS/STARTTLS et son test fictif ; **Notifications** contient la sélection explicite des renseignements de création autorisés à partir vers Discord. Les coordonnées publiques de la structure peuvent être reprises dans le message de bienvenue ; le texte personnalisable permet aussi d’y préciser un lien et des informations pratiques. Les credentials SMTP ne font pas partie du profil de structure.

**Activités → Aperçu / Ressources / Réservations de ressources / Formations et habilitations** permet de choisir les catégories de ressources, forfaits, validations et autorisations nécessaires. Les deux nouveaux modules sont activés initialement ; leur désactivation masque sans supprimer. Une habilitation exigée par une ressource active interdit de masquer silencieusement le module habilitations.

Réglages : **Affichage, Usagers, Borne, Notifications, Tarifs, Données, Structure**. Protection des données/DPO dans Données ; SMTP et WordPress dans Structure ; tous les événements Discord dans Notifications. Le **Calendrier** affiche 09:00–19:00 par défaut (réglable dans Affichage), s’étend aux événements exceptionnels hors plage, et réutilise les compteurs de fréquentation pour les OpenLab passés/en cours. Consulter [le guide 2.7](evolution-2.7.md) pour les limites, la migration et un essai isolé avant toute utilisation réelle.
# Présentation Discord et recherches — version 2.8.6

Dans **Notifications → Réservations des animations**, conserver les événements
activés/désactivés puis choisir les informations affichées. Titre/date et
compteurs sont activés par défaut ; prénom, nom complet et initiale sont
désactivés. Ces options sont indépendantes des notifications de création de
compte et se transportent dans le profil de structure. **Nom et messages →
Textes principaux des réservations** permet de personnaliser les libellés sans
variables : les informations cochées sont ajoutées automatiquement. Les erreurs
techniques restent courtes et sans identité. [Détails et limites](corrections-2.8.6.md).
## Réglages de l’espace usager en 2.18

- **Usagers et permissions → Comptes en ligne** : URL de la page,
  activation, créations autorisées, mode de validation et durées.
- **Accueil et borne → Apparence et affichage** : activer ou masquer
  le compteur de l’administration.
- **Communication → E-mails SMTP → Modèles automatiques** : onglet
  Comptes et familles, aperçu fictif, dont le modèle QR Code de l’enfant.
- **Communication → Discord → Comptes et familles** : choix et
  textes de chaque événement. N’insérez ni nom, ni contact, ni lien
  personnel. Les préférences en place restent inchangées lors
  d’une mise à jour.
