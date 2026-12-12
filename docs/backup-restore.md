# Sauvegarder et restaurer OpenFabLab

## 2.37 : quelle copie utiliser ?

- **SQLite** : instantané des données métier et des réglages dans la base.
  Il ne comprend pas les fichiers persistants associés à l’installation.
- **Sauvegarde complète privée** : base et fichiers persistants, à
  compléter par le runtime et les réglages du serveur pour une reprise
  complète. De 2.36 à 2.37, l’OTA vérifie ses copies PRE et POST au schéma 35.
- **Copie privée pour test** : intégrations neutralisées et clé de session
  renouvelée. Les données restent nominatives ; ne la publiez pas et ne la
  restaurez que sur une instance isolée.
- **Diagnostic technique expurgé** : synthèse non destructive, notamment
  via l’[outil autonome hors service](diagnostic-2.30.md). Il ne contient pas
  de base et ne permet pas de restaurer un serveur.

Même si le schéma ne change pas, ne restaurez pas la PRE sans avoir
préservé et évalué les écritures postérieures à la réouverture.

À partir de la 2.31, les thèmes importés se trouvent dans `kiosk-themes/` dans le stockage persistant. Une sauvegarde complète, une copie privée pour test et une PRE/POST de l’agent doivent inclure ce dossier. Le ZIP d’un thème ne contient que son habillage ; un export SQLite ne contient pas les ressources graphiques. Une copie privée pour test n’est pas anonymisée.

**Profil Gestion (facultatif)** : un profil valide est conservé dans le ZIP complet et exclu de la copie de test. L’autorisation locale du volume ne se transfère pas par ZIP. Vérifiez le propriétaire et les permissions après restauration. Les copies OTA du stockage persistant restent privées et ne sont pas des copies neutralisées. Ne modifiez pas le profil pendant la mise à jour. Voir le [guide MCP](mcp.md).

## Historique

Pour la [mise à jour vers 2.27](upgrade.md), la sauvegarde **PRE** contient
le schéma de départ : **29** en 2.18, **30** en 2.23, **31** en 2.24 à 2.26.
La **POST** correspond à la 2.27 au schéma **31**. Conservez aussi une copie
complète indépendante. Ne restaurez jamais la PRE avec le runtime 2.27
pour revenir à l’ancienne version : remettez le lot de départ correspondant.
Sauvegardez l’état courant et protégez les écritures postérieures à la PRE
avant toute décision de restauration. N’ouvrez pas une base migrée avec
l’ancien runtime.

## Référence historique : OpenFabLab 2.16.0

Les sauvegardes PRE et POST de l’agent couvrent SQLite, tutoriels PDF et autres
données persistantes, configuration et image. Elles sont vérifiées par
restauration isolée. Garder les archives privées : elles ne sont pas chiffrées.
Sans agent, effectuer la sauvegarde complète manuellement et vérifier sa
restauration sur une copie isolée avant toute mise à jour. Après réouverture,
ne jamais restaurer automatiquement une ancienne base. [Procédure et secours](update-agent.md).

1. Conserver la **sauvegarde complète privée**, pas seulement la base :
   SQLite, documents et tutoriels, logos, clés et paramètres persistants.
   Archiver à part le Compose, les paramètres du serveur et, si vous en
   utilisez un, l’état privé de l’agent. Garder le ZIP ou l’image exacte
   permettant de redémarrer la version correspondante.
2. Stocker une copie hors du serveur, avec accès restreint et chiffrement
   du support si nécessaire. Vérifier régulièrement qu’elle reste lisible.
3. Tester à l’écart : autre répertoire, autres volumes, port privé, actions
   externes et planificateur neutralisés avant restauration. Vérifier
   intégrité SQLite, comptes, pièces jointes, réglages et santé.
4. En cas d’échec, préserver les rapports et les nouvelles écritures.
   Ne jamais ouvrir une base migrée avec l’ancienne application. Même sans
   migration, restaurer une PRE après réouverture peut effacer de l’activité.

L’auto-hébergement ne garantit pas à lui seul la conformité au RGPD. La
structure décide des données nécessaires, des droits, des durées de
conservation et de l’information des personnes. Restreindre l’accès réseau,
réserver les droits d’administration, maintenir le serveur à jour et
ne jamais partager une sauvegarde sur un forum ou dans un ticket public.

---

# Sauvegarde et restauration

## Référence historique : 2.14.4 / SQLite 25

Une sauvegarde complète cohérente est nécessaire avant la migration, puis après
contrôle du nouveau runtime. La copie SQLite seule n’inclut pas tous les secrets,
PIN et logos. Les archives privées ne sont pas chiffrées et ne doivent jamais
être publiées. Tester une restauration dans un répertoire/volumes isolés, avec
le runtime compatible et les communications externes désactivées avant import.
Vérifier intégrité, clés étrangères, réglages et données connues : un ZIP valide
n’est pas une preuve suffisante de restauration. Ne jamais supprimer les WAL/SHM
d’une base ouverte. Après réouverture publique, préserver les nouvelles écritures
avant toute décision de retour. [Parcours actuel](upgrade.md).
Les numéros des paragraphes historiques ci-dessous décrivent leurs anciennes versions.

En **2.8.0**, ces formats incluent le schéma **15**, les dates de naissance, rattachements privés, groupes, propositions et journal d'e-mails. Migration additive avec PRE 14 ; restauration POST 15 dans un dossier distinct à vérifier. Rien n'est purgé dans OpenFabLab. Voir [la mise à jour](upgrade.md) et [les vérifications isolées](candidate-2.8-guide.md).

Depuis OpenFabLab 2.7.0, **Réglages → Données** distingue trois niveaux.

Avant le passage de **2.7.1/schéma 14 à 2.8.0/schéma 15**, arrêter proprement et conserver une PRE 14 complète, le runtime et la configuration précédents. Ne jamais donner une base 15 à la 2.7.1. Une restauration ancienne après de nouvelles écritures exige une décision explicite.

## 1. Sauvegarde SQLite

Exporte les données métier et réglages présents dans la base. Elle ne contient
pas nécessairement les fichiers privés externes : PIN dérivés, clé Flask,
secrets de synchronisation, SMTP, logos, signatures et modèle de badge.
Elle reste utile, mais ne reproduit pas à elle seule une installation complète.

## 2. Sauvegarde complète privée

Transporte la base cohérente et le dossier persistant, avec les fichiers requis
par l’installation. Un manifeste indique version du format, OpenFabLab, schéma,
type, composants et taille/SHA-256 de chaque fichier, sans recopier les valeurs
des secrets dans le manifeste. La restauration vérifie ces éléments et SQLite,
crée un état de sécurité puis remplace l’installation sans fusion arbitraire.

**Cette archive peut contenir données personnelles, dérivations PIN, clé Flask,
secrets WordPress, webhook Discord et mot de passe SMTP. Elle n’est pas chiffrée :
stockage protégé et accès restreint sont indispensables. Ne jamais la publier.**
Conserver séparément le runtime et sa configuration externe au dossier persistant.

## 3. Copie privée pour test/diagnostic

Conserve données, historique, identité et ressources disponibles, avec les PIN
dérivés pour éviter une nouvelle initialisation. WordPress et ses workers,
Discord, SMTP et météo sont neutralisés ; secrets d’intégration retirés et clé
de session renouvelée. Le marqueur persistant bloque les connexions externes,
même après réactivation accidentelle d’un réglage. Une restauration de type
test réimpose cette isolation.

Cette copie **reste privée** puisqu’elle conserve des données personnelles et
l’authentification locale. Ne jamais l’inclure dans GitHub, un ZIP public, un
rapport public ou une capture. Pour un diagnostic local, utiliser ce format
plutôt qu’une sauvegarde complète avec ses intégrations de production.

Voir [le format, les exclusions et la restauration](private-backup.md).
Le profil de structure ne remplace aucun de ces niveaux : il ne contient pas
les données métier ni tous les secrets d’une installation.

## Ce qui doit être conservé

- `openfablab.db`, avec tout éventuel WAL/journal lors d'une copie à froid.
- Fichiers privés persistants : clé Flask, dérivations PIN, webhook, secret de synchronisation, ressources `branding/`, signature et autres fichiers utilisés par l'installation.
- Configuration de déploiement, `.env` privé, version du code/image et archives correspondantes.

Un export SQLite **n'inclut pas** les secrets séparés. Un profil `.openfablab-profile.zip` contient des réglages/assets mais n'est pas une sauvegarde métier ni de credentials. Ces deux types d'export doivent rester privés.

OpenFabLab 2.7.0 ajoute `.openfablab_smtp.json` aux fichiers privés du dossier de données, inclus dans la sauvegarde complète mais neutralisé dans la copie de test. Ne jamais le joindre à un export public ni à un profil. Le profil version 1 accepte désormais les catégories/types et les préférences d’inscription/bienvenue/Discord ; les profils anciens restent compatibles. La copie SQLite de sécurité `migration-backups/` ne remplace pas la sauvegarde complète à froid. Voir [migration et contrôles 2.7](evolution-2.7.md).

## Sauvegardes de l'application

Dans **Réglages → Données**, choisir la racine montée par l'administrateur et le sous-dossier pour les sauvegardes SQLite automatiques. Par défaut : `OpenFabLab` à l'intérieur de `/nas-backups` dans Docker, soit `./backups/OpenFabLab` avec le compose fourni. Aucun emplacement Synology absolu n'est requis. Les nouveaux fichiers utilisent `openfablab-sauvegarde-*`. Ces sauvegardes automatiques SQLite restent distinctes des archives complètes privées.

Pour une sauvegarde complète avant mise à jour, arrêter proprement l'application et copier **tout** le dossier persistant vers un dossier de sauvegarde distinct, sans déplacer ni supprimer l'original. Protéger les permissions et stocker une copie hors machine selon vos besoins.

## Contrôles

Sur une copie isolée de la sauvegarde, avec SQLite :

```sql
PRAGMA user_version;
PRAGMA integrity_check;
PRAGMA foreign_key_check;
```

Attendus : version compatible, `ok`, aucune ligne FK. Comparer également les volumes/données métier ; un contrôle d'intégrité ne prouve pas à lui seul l'absence de perte. Conserver les empreintes et les rapports sans coordonnées ni secrets.

## Restauration

Tester d'abord dans un environnement isolé, avec réseau/scheduler désactivés et sans synchronisation vers le WordPress réel. L'interface Admin conserve la restauration SQLite explicite avec copie de sécurité et propose une restauration complète privée avec confirmation `RESTAURER INSTALLATION`. Le manifeste, les empreintes, versions, intégrité et clés étrangères sont vérifiés avant remplacement ; une archive invalide est refusée. Le type test reste isolé après restauration. Réauthentification avec le PIN de l’archive après une restauration complète.

Avec SQLite seul, restaurer séparément les fichiers privés nécessaires pour une reprise complète. Ne jamais restaurer un schéma plus récent dans une ancienne version : utiliser la sauvegarde cohérente correspondant à la version choisie. Les ensembles de fichiers sont journalisés pour récupération en cas d’interruption ; ils ne constituent pas une transaction unique de système de fichiers. Voir [les limites et la récupération hors ligne](private-backup.md).

Les anciens noms de sauvegardes/base restent reconnus pour migration ; ne pas renommer ou nettoyer une ancienne archive pour la rendre artificiellement « nouvelle ».
## Ressources privées

Depuis 2.6.3, le profil privé inclut le contact DPO libre, son e-mail/téléphone et les cases d’utilisation du logo complémentaire, de la signature et du badge privé. Les ressources configurées mais désactivées sont également exportées/importées. Une sauvegarde complète du dossier `data` conserve leurs fichiers, leurs paramètres et les secrets séparés. Les profils précédents restent importables sans convertir ni effacer leurs données métier.

Conserver également `data/branding/` : logos d’en-tête, de réseau, de documents, signature et éventuel `badge-template.svg`. Une sauvegarde SQLite ne suffit pas à restaurer ces fichiers. Le profil privé exporte l’identité et ces ressources, mais pas les secrets ni les données métier ; il doit rester confidentiel. Voir [Branding](branding.md).
# Restaurer après une mise à jour 2.18

Voir [la procédure 2.18](upgrade-2.18.md#revenir-en-arrière) : conserver
le runtime, les montages, la base et les fichiers privés cohérents d’une
même sauvegarde. Le retour à 2.16.1 exige SQLite **28** ; 2.17 et 2.18 utilisent
SQLite **29**. Préserver avant toute restauration les écritures récentes.

## SQLite 35 (2.36 et 2.37)

Conserver le volume privé complet, y compris les thèmes, les documents et les configurations, et une copie de la configuration de déploiement hors volume. Les suivis et la révision de thème sont dans SQLite. Une copie de test neutralise les intégrations, mais ne rend pas anonymes les données. Ne jamais la publier. Comparer les restaurations séparées avec la source avant toute reprise. Un repli 2.35 nécessite un état cohérent du schéma 34 et la prise en compte des nouvelles écritures ; voir [mise à jour](upgrade.md).
