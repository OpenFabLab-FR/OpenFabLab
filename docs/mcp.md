# Connecter un assistant à OpenFabLab avec MCP

Le **Model Context Protocol (MCP)** est un standard qui permet à un
assistant compatible d’utiliser les outils d’une autre application. Au
FabLab, demandez par exemple de consulter les ressources ou de préparer
plusieurs animations à la fois. OpenFabLab applique ses propres droits et
règles de validation ; l’assistant n’accède pas directement à la base.

Le connecteur est facultatif et désactivé par défaut. Lorsqu’il est désactivé, son adresse ne
répond pas. Il ne demande ni service cloud OpenFabLab ni port Internet.
OpenFabLab reste utilisable sans assistant.

Depuis la 2.23, des droits séparés permettent de consulter les statistiques
agrégées et le calendrier, de gérer les notes et les intervenants d’une
animation ou de suivre la maintenance des ressources. Ils ne sont pas
activés pour les clients existants par défaut. Voir [les opérations et
leurs limites](operations-2.24.md).

## 2.40 stable · 73 outils et 70 permissions

Le [complément au catalogue](catalogue-2.40.md) ajoute cinq écritures avec aperçu et deux lectures.
Il couvre l’annulation et le report d’une séance, le brouillon sans envoi, le retour d’un prêt et
son reçu, les devis et les encaissements. Aucun droit n’est ajouté aux clients existants.
Chaque écriture exige une confirmation explicite ; l’approbation dans Gestion reste activée par défaut.

## Historique de la 2.39 · 66 outils et 63 permissions

Catalogue 2.38 conservé (66 outils et 63 permissions). Aucun renouvellement de jeton ni reprovisionnement. Chaque assistant local ou distant doit disposer de son propre accès révocable. Commencez en lecture seule. La publication n’ouvre aucun port, ne configure aucun accès cloud et ne donne aucun droit à un client. La consultation n’entraîne pas de notification Discord ; les écritures disposent de messages dédiés lorsque les notifications sont configurées.

## Accès par mission

[Catalogue des 66 fonctions](catalogue-2.38.md) · [Parcours et changements](version-2.38.md). Les 41 fonctions historiques gardent leurs droits. Les nouveaux droits ne sont pas attribués aux clients existants. Un client peut devoir se reconnecter pour rafraîchir son catalogue ; la vérification des droits côté serveur ne dépend pas de cet affichage. Renommer un client dans Gestion ne change ni son jeton ni ses droits.

- Commencer par « Quelle version répond ? » avec `diagnostic.read`. Pour le point du jour : `summary.read` et `summary.internal`, puis les seules rubriques autorisées. Les chiffres internes exacts ne constituent pas une synthèse publique.
- Pour rechercher une personne, autoriser `users.identity`. Les fenêtres de 30 et 90 jours sont des indices de classement, pas une preuve d’identité. Pour son numéro de borne, droit distinct `users.identifier`. Ne pas demander d’identifiant pour une réservation si la fiche est déjà résolue.
- Une inscription passe par `animation_booking` ; la dérogation impose **en plus** `animations.bookings.exception` et `authorize_overflow: true`. Une demande explicite ne dispense pas de choisir le bon groupe ni d’une approbation imposée. L’ouverture publique d’une place par `animation_capacity` est une autre action.
- Pour un visiteur anonyme, `visitor_add` accepte de 1 à 100 passages dans le lot. Des permissions distinctes protègent l’antériorité et la correction ciblée. Une correction nécessite les références précises ; ne pas supprimer les dernières entrées au hasard.
- Notifications Discord : autoriser séparément les événements souhaités. Les résumés par fonction ne reprennent pas les arguments privés. L’affichage du nom de client est facultatif, désactivé par défaut ; choisir un intitulé non personnel. Pas d’envoi à un vrai serveur pendant la recette.
- Les accès distants restent optionnels, sans synchronisation automatique d’autorité ni télémétrie de projet. Aucun changement de preuve, de profil Gestion, d’autorisation de volume ou de jeton ne fait partie de la mise à jour.

## Historique 2.37 · continuité du connecteur et du profil Gestion

41 outils au catalogue, seule la partie autorisée est visible par un client. La mise à jour 2.36 → 2.37 ne requiert ni création ni renouvellement de jeton. Garder les permissions, l’épinglage, le profil Gestion, l’autorisation du volume et le journal ; ne pas provisionner de fichier pendant l’OTA. Les révisions et déclencheurs de thème restent actifs. Aucun accès cloud supplémentaire n’est activé ni qualifié. Une nouvelle installation ne demande ni client MCP ni profil Gestion.

## Inventaire historique 2.31

| État | Outils et permissions |
|---|---|
| Conservés | Animations et calendrier (`animations.*`, `calendar.read`), ressources (`resources.read`, `resources.edit`), profil public (`resources.profile.edit` avec approbation), maintenance (`maintenance.*`), statistiques agrégées (`statistics.*`), synthèse annuelle (`accompaniments.statistics`). |
| Nouveau | `reservation_overview` exige `animations.booking_status` : chiffres opérationnels exacts pour la production publiée, période de 31 jours maximum. Pas d’identités, croisements ou détails de groupes. Les seuils de statistiques démographiques ne changent pas. |
| Nouveau | `technical_status` exige `diagnostic.read` : versions, modules, schéma et disponibilité de l’agent, sans chemins ni journaux. Si OpenFabLab est hors ligne, utiliser le diagnostic autonome. |
| Nouveau | `kiosk_themes_list` exige `themes.read` : choix disponibles et actif, sans jeux d’images ni auteurs. Les ZIP restent administrés depuis l’interface. |
| Enrichi | `maintenance_operations` expose les dates des rappels en attente, sans leurs sujets, avec le droit existant `maintenance.read`. `maintenance_reminder_create` exige le nouveau droit `maintenance.reminder.create`, utilise l’approbation ressources, n’agit pas sur les machines et se termine par une annulation journalisée si le rappel n’a pas changé. |
| RC2 · Thèmes | `kiosk_theme_select` exige `themes.edit` ; thème, ambiance et mouvement, sans import de ZIP. Approbation par client et retour arrière si les préférences n’ont pas changé. |
| RC2 · Ressources | `maintenance_release` exige `maintenance.release` et une confirmation explicite, avec intervention datée existante ou nouvelle. L’écriture est administrative : elle ne pilote ni ne démarre une machine et ne clôt pas de prêt. |
| RC2 · Répertoire | `support_structures`, `support_options` : `accompaniments.structures.read`. `support_structure_save` : `accompaniments.structures.edit`. Pas de fusion, de géolocalisation précise, de contacts, de notes, de facturation ou de photos. |
| RC2 · Échanges | `support_exchanges` : `accompaniments.exchanges.read` ; option `received_only` pour séparer les sollicitations reçues. `support_exchange_save` : `accompaniments.exchanges.edit`. Les fiches créées avec l’échange exigent leurs propres permissions. |
| RC2 · Projets | `support_projects` : `accompaniments.projects.read`. `support_project_save` : `accompaniments.projects.edit`. Un premier échange est facultatif et l’opération est transactionnelle. |
| RC2 · Bilans | `support_internal_report` : `accompaniments.internal_report`, chiffres exacts internes, avec les filtres de Gestion. La synthèse annuelle agrégée conserve la permission et les protections précédentes. |
| WordPress | La [gestion manuelle de la disponibilité WordPress](availability-wordpress-2.31.md) passe par WordPress, et non le NAS. L’adaptation Royal MCP reste reportée. |

Les nouveaux droits sont désactivés pour tous les clients existants. Accordez uniquement ceux nécessaires, puis reconnectez le client si sa liste d’outils est ancienne.

Pour l’accès facultatif hors site, voir [le guide HTTPS et proxy](mcp-distant-2.31.md). Tant que ce mode n’est pas activé, l’accès reste local. L’outil `tools/list` ne rend visibles que les permissions effectivement disponibles pour le jeton et les modules activés.

## Préparer la connexion

1. Sur un serveur de test ou une installation autorisée, ouvrez
   **Réglages → Intégrations → Connecteur MCP**. Renseignez l’adresse
   HTTPS locale se terminant par `/mcp`. Incluez le chemin de montage
   si nécessaire, par exemple `https://fablab.local/stat/mcp`.
2. Ouvrez l’administration en HTTPS sur le réseau local. Activez le
   connecteur, créez un client et copiez une seule fois
   son jeton dans un gestionnaire de mots de passe. Ne le communiquez
   pas dans un chat. Attribuez les permissions nécessaires. Les
   modifications demandent une approbation par défaut.
3. Dans **Codex Desktop → Réglages → Serveurs MCP → Ajouter un serveur**,
   choisissez **Streamable HTTP**, nommez le serveur et collez son adresse.
   Le connecteur s’authentifie par jeton Bearer, pas par OAuth. Si votre
   interface ne propose pas de renseigner le nom d’une variable de jeton,
   enregistrez ce serveur depuis le Terminal à la place :

   ```sh
   codex mcp add openfablab --url https://fablab.local/stat/mcp --bearer-token-env-var OPENFABLAB_MCP_TOKEN
   ```

   Voir [la documentation Codex sur MCP](https://developers.openai.com/codex/mcp).
   Pour un autre client, il faut pouvoir joindre le réseau local et
   configurer un serveur **Streamable HTTP** avec un jeton Bearer.

   La configuration contient le **nom** de la variable, pas le jeton.
   Chargez la variable dans le même terminal que celui qui lancera
   Codex. Sur Mac (zsh) ou Linux (bash) :

   ```sh
   printf 'Jeton OpenFabLab : '
   IFS= read -rs OPENFABLAB_MCP_TOKEN
   printf '\n'
   export OPENFABLAB_MCP_TOKEN
   codex
   unset OPENFABLAB_MCP_TOKEN
   ```

   Sur Windows (PowerShell 7) :

   ```powershell
   $env:OPENFABLAB_MCP_TOKEN = Read-Host 'Jeton OpenFabLab' -MaskInput
   codex
   Remove-Item Env:OPENFABLAB_MCP_TOKEN
   ```

Une interface Codex lancée autrement doit recevoir le jeton dans
son environnement d’exécution ; le terminal ne peut pas injecter
une variable dans une application déjà lancée. Le client CLI testé
peut découvrir les outils sans envoyer une demande au modèle.

Pour relancer l’interface graphique sur **macOS**, quittez d’abord
complètement l’application. Si la configuration du serveur nomme
`OPENFABLAB_MCP_TOKEN`, utilisez ces commandes dans le Terminal :

```sh
printf 'Jeton OpenFabLab : '
IFS= read -rs ofl_mcp_token
printf '\n'
launchctl setenv OPENFABLAB_MCP_TOKEN "$ofl_mcp_token"
unset ofl_mcp_token
```

Rouvrez ensuite Codex normalement et vérifiez le serveur dans la liste MCP.
La valeur est chargée pour la session macOS, pas écrite dans le fichier
Codex ou dans l’historique du Terminal. Quand vous n'en avez plus besoin,
quittez Codex puis retirez-la avec `launchctl unsetenv OPENFABLAB_MCP_TOKEN`.
Ne collez pas le jeton dans un chat, une commande littérale ou une capture.

Depuis votre MacBook, le serveur cible est **l’adresse du Synology** et
non `localhost` (qui désigne le Mac). Employez un nom local qui correspond
au certificat HTTPS, approuvé dans le trousseau du Mac. Vérifiez dans Codex
que le connecteur apparaît avant d’autoriser des écritures. Si HTTPS ou
la résolution du nom local manque, demandez à l’administrateur réseau de
les mettre en place ; n’ouvrez pas de port Internet et ne contournez pas
la vérification du certificat.

La connexion réseau est **locale** ; l’assistant lui-même peut traiter
les données dans le cloud selon votre client et votre espace de travail.
N’y transmettez pas de programme confidentiel. Un ChatGPT hébergé ne
rejoint pas directement une adresse privée de votre réseau. La connexion
ChatGPT distante n’est ni activée ni qualifiée dans ce lot.

## Permissions et retour arrière

Un jeton est lié à un client. Dans **Connecteur MCP**, utilisez **Révoquer**
pour mettre fin à son accès ; créez ensuite un nouveau jeton si nécessaire.
Commencez en lecture seule. Ajoutez séparément les droits de création,
modification, duplication, publication ou retrait de publication dont le
client a besoin. Lisez le résultat de chaque demande : une opération peut
être appliquée, en attente d’approbation, ou refusée.

La liste des outils est recalculée à chaque demande du client. Si elle
reste en mémoire dans Codex ou dans un autre client, reconnectez le serveur
MCP ; si nécessaire, quittez puis rouvrez le client. Retirer un droit ou
révoquer un jeton prend effet au prochain appel, même si l’outil apparaît
encore à l’écran. Le [protocole MCP](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#list-changed-notification)
prévoit l’envoi de `notifications/tools/list_changed`. OpenFabLab conserve
son transport JSON sans flux SSE ni session persistante : il n’annonce
donc pas une notification qu’il ne peut pas livrer.

Accordez la lecture seule tant que vous vérifiez la connexion. Les droits
définissent ce que le client peut faire ; les trois approbations définissent
si OpenFabLab doit vous demander de confirmer pour les brouillons, les
animations déjà publiées et les changements de visibilité. Les nouveaux
clients demandent les trois approbations par défaut. Après mise à jour,
les clients existants gardent leur comportement précédent. Retirer une
animation de la publication est un droit distinct, à accorder explicitement.
Une modification qui concerne des inscriptions ou une remise en service à
l’issue d’une maintenance reste en principe à traiter depuis la fiche. Seule
la limite d’une liste d’attente déjà active peut être ajustée sans changer
les inscriptions ; si elle passe sous le nombre de personnes déjà en attente,
aucune personne n’est retirée et aucune nouvelle entrée n’est acceptée tant
que la liste a atteint la nouvelle limite. Le retour arrière MCP reste refusé
lorsque des inscriptions ou d’autres données sont liées à l’animation.

Chaque création ou modification utilise une clé propre à cette
opération. En cas de délai ou de reprise, réutilisez la même clé.
Pour un programme, utilisez en plus une même clé de groupe et une clé
distincte par animation. L’assistant signale les chevauchements mais
ne bloque pas deux ateliers simultanés ; un doublon exact est refusé.
Le champ facultatif `group_label` donne un intitulé lisible au lot, sans
remplacer `group_key`. Gardez le même intitulé pour la même clé.
Les descriptions et documents ne confèrent aucune nouvelle permission.

Dans **Historique MCP**, examinez la proposition, puis approuvez,
refusez ou annulez. Un retour arrière ne remplace pas une retouche
manuelle et ne supprime pas des inscriptions ajoutées entre-temps.
Pour traiter un groupe, vérifiez les opérations visibles et en attente avant
de confirmer ; les opérations masquées par les filtres ne sont pas incluses.
Si l’une d’elles échoue, aucune opération du lot n’est appliquée. Une
publication est ensuite relayée vers WordPress de manière asynchrone ;
l’approbation locale n’est pas une preuve de synchronisation externe.
Pour une même animation, annulez les opérations les plus récentes en
premier ; traitez les propositions en attente avant l’annulation. Si la
continuité du journal d’une ancienne opération ne peut pas être vérifiée,
l’annulation est refusée sans écriture.
Une annulation de groupe est entièrement appliquée ou annulée.
Une notification déjà envoyée ne peut pas être reprise. L’interface
propose une conservation de 7, 15, 30, 60 ou 90 jours (30 par défaut).
Une preuve technique de rejeu, sans texte ni état de restauration,
est conservée au plus un an. Les notifications sont configurables
dans **Communication → Notifications MCP**. Les événements sans choix
enregistré s’activent lorsque le MCP et Discord sont actifs et qu’un
webhook est configuré. Les choix explicites priment. Les messages ne
contiennent ni titre, ni donnée personnelle, ni jeton.
Les opérations rapprochées d’un même groupe sont récapitulées après une
courte période d’attente ; un lot très long peut produire plusieurs messages.
Les textes personnalisés acceptent `{nombre}`, `{action}` et `{total}`.

Une animation n’a pas de tarif configuré dans OpenFabLab. Le champ de
lecture `amount_cents` peut refléter un ancien montant dans la table
commune aux prestations ; `pricing: not_managed` ne signifie pas « tarif
explicitement fixé à zéro ». Le MCP ne modifie pas un ancien montant.
Les outils de création et modification acceptent l’ouverture des
inscriptions (`signup_open_at`, date et heure ISO ; préciser le décalage
horaire si possible), la fermeture, le public, l’environnement, la liste
d’attente et les options de créneaux. La fiche est créée en brouillon ; la
publication est une opération distincte avec sa propre permission et son
réglage d’approbation. Les règles
du formulaire s’appliquent et la reconfiguration des créneaux existants
reste réservée à la fiche.

## Pour l’administrateur du serveur

- Transport Streamable HTTP avec JSON, sans flux de diffusion persistant
  ni session MCP côté serveur. Compatibilité du dialogue testé avec Codex :
  initialisation standard, découverte filtrée et jeton Bearer par requête.
- Autorisez `/mcp` uniquement sur le réseau local approuvé. Si le
  proxy termine HTTPS, la 2.20 permet de préparer son fichier de
  confiance dans **Configurer le proxy de confiance**. Ce fichier
  contient une empreinte, pas la clé à coller dans le proxy. Il est
  activé par un administrateur du serveur, hors de l’interface web ;
  une session sur le port HTTP ne peut pas autoriser un proxy.
  Pour un NAS déployé avec OpenFabLab sous Docker, utilisez la
  commande locale `python -m mcp_proxy_operator` dans le conteneur
  d’OpenFabLab (diagnostic `check`, puis `install` avec le fichier
  sur l’entrée standard, ou `rollback`). Aucune variable n’est
  nécessaire pour ce parcours.
- Variante pour une installation déjà configurée par l’hébergeur :
  le service web peut recevoir
  `OPENFABLAB_MCP_TRUSTED_PROXY` (une seule IP exacte, telle que vue
  par OpenFabLab), `OPENFABLAB_MCP_ALLOWED_LAN` (réseau privé autorisé,
  notation CIDR) et `OPENFABLAB_MCP_PROXY_KEY` (64 caractères
  hexadécimaux minuscules produits par `openssl rand -hex 32`).
  Ce dernier secret est distinct du jeton de chaque client.
  Si ces variables sont présentes, elles restent prioritaires sur
  le fichier : ne configurez pas les deux à la fois.
- Sur le proxy, **remplacez** l’en-tête de requête
  `X-OpenFabLab-Proxy-Key` par ce secret ; ne le renvoyez jamais au
  navigateur. Le proxy doit **écraser** `X-Forwarded-Proto` par
  `https` après terminaison TLS, transmettre le nom d’hôte attendu
  (en-tête `X-Forwarded-Host` écrasé ou `Host` conservé), et
  **écraser** `X-Forwarded-For` avec l’adresse réelle du client ou
  l’ajouter comme **dernière** entrée de la liste. Ne transmettez pas
  tel quel un en-tête contrôlé par le navigateur. N’installez pas
  de confiance globale pour les en-têtes de Gunicorn ou Flask.
- Protégez la liaison proxy→application. Sur DSM, gardez les deux
  extrémités sur le même NAS. Le port HTTP direct ne permet pas de
  contourner les contrôles MCP, même derrière une passerelle Docker
  partagée. HTTP reste réservé à la boucle locale explicite pour
  les essais, jamais à un accès LAN au connecteur.
- La 2.22 conserve le schéma SQLite 30 de la 2.21. Le fichier de
  confiance reste dans le volume de données et les sauvegardes
  complètes ; il n’est pas copié dans les sauvegardes de test.
- Références : [spécification MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
  et [configuration MCP de Codex](https://developers.openai.com/codex/mcp).

## Demandes de comptes (développement 2.33)

Les nouveaux outils n’accordent aucun droit aux clients existants. `account_requests` exige `accounts.requests.read` : il fournit les identifiants opaques, états, motifs et comparaisons, sans nom, date de naissance, numéro de téléphone ni adresse e-mail. Avec le paramètre `request_id`, il permet aussi de vérifier le résultat d’une demande déjà traitée.

`account_request_decide` exige aussi `accounts.requests.decide` et une clé d’idempotence. Un refus est soumis aux approbations du client. Pour créer une fiche ou rattacher un accès, un administrateur doit d’abord contrôler l’identité et, pour une demande familiale, l’autorité du responsable par un canal indépendant. Dans **Gestion → Usagers → Demandes de comptes**, il sélectionne la décision ou la fiche admissible, coche la vérification et choisit **Déléguer le traitement au MCP → Consigner la vérification**. Cette preuve ne traite pas la demande. Elle expire après 48 heures ou lorsque les données utilisées pour la décision changent.

Le client peut alors appliquer exactement la décision consignée. Si l’approbation **Demandes de comptes** est désactivée pour ce client, aucune deuxième confirmation n’est requise. L’outil ne peut ni modifier la fiche choisie ni produire une preuve de vérification. Les contrôles de Gestion et la journalisation restent appliqués. La vérification ne suffit pas à autoriser une création sous un e-mail déjà utilisé ou un rapprochement avec une identité incompatible.

## Recherche Facturation depuis les Accompagnements

Les droits Accompagnements ne donnent pas accès à la Facturation. L’option `include_billing` et la réutilisation d’une organisation exigent `accompaniments.directory.link` en plus des droits Accompagnements nécessaires. Seuls le nom de l’organisation, la commune, le code postal, le type et les identifiants techniques sont accessibles ; ni contacts privés, ni factures, ni paiements.

## Créer et renouveler les jetons sur une entrée Gestion distincte (2.33)

Option à provisionner par l’opérateur côté serveur, pas dans les réglages de l’application. Sans aucune des variables ci-dessous, le comportement historique reste inchangé. Une configuration partielle bloque l’émission et le renouvellement ; elle n’altère pas les jetons en service.

- `OPENFABLAB_MANAGEMENT_ORIGIN` : origine de Gestion, par exemple `https://gestion.example.invalid:5443`, sans chemin. Utiliser le port **public** exact, même si le proxy écoute sur un autre port en interne.
- `OPENFABLAB_MANAGEMENT_PROXY` : adresse IP du pair direct du proxy Gestion telle que vue par le serveur, pas l’adresse du navigateur.
- `OPENFABLAB_MANAGEMENT_PROOF_SHA256` : SHA-256, en hexadécimal, des 64 caractères ASCII du marqueur aléatoire du proxy Gestion. Ce marqueur est distinct de la clé MCP ; sa valeur brute n’est fournie qu’au proxy Gestion. Ne pas confondre l’empreinte et la valeur brute. Ne journaliser ni l’une ni l’autre.
- `OPENFABLAB_MANAGEMENT_ALLOWED_LAN` : un à huit réseaux privés, au format CIDR, séparés par des virgules. Le réglage distant du MCP ne donne aucun droit d’émission hors de ces réseaux.

La règle **Gestion** doit supprimer les valeurs client et imposer exactement une valeur par en-tête : `X-OpenFabLab-Management-Proof`, `X-Forwarded-Host` (autorité publique), `X-Forwarded-Port`, `X-Forwarded-Proto` (`https`) et `X-Forwarded-For` (une seule IP, observée par le proxy de confiance). Ne recopier ni un port interne ni un en-tête fourni par le navigateur ; neutraliser aussi les variantes ambiguës susceptibles d’être normalisées vers le même nom. Restreindre l’accès direct à l’amont. Les autres entrées ne doivent jamais injecter ni relayer la preuve Gestion. L’entrée **MCP** dédiée ne relaie que sa route MCP et garde la configuration de confiance existante.

Une session administrateur, le CSRF et la confirmation du renouvellement restent requis. Un en-tête `Origin` fourni doit également correspondre à l’origine déclarée. L’autorité et le chemin MCP restent contrôlés pour les appels des assistants ; en mode fichier, l’adresse enregistrée et l’épinglage doivent toujours concorder. L’application ne modifie pas le fichier d’épinglage et cette option ne synchronise pas l’adresse du connecteur. Dans les deux modes, l’ancien jeton cesse de fonctionner dès le renouvellement ; les permissions et approbations du client sont conservées.

Sur un proxy non qualifié, ne pas activer l’option en supposant qu’un en-tête personnalisé écrase la valeur du navigateur. Tester l’écrasement, y compris les doublons, et l’absence de preuve sur les autres entrées. S’il n’est pas garanti, prévoir un amont Gestion dédié et isolé qui applique cette normalisation. Un banc local ne valide ni le proxy DSM ni la disponibilité depuis le cloud.

Depuis le LAN, le navigateur doit joindre **la même origine HTTPS** sur le **même port** avec un certificat valide. Un DNS local peut changer l’IP retournée, pas le port : si le point d’entrée local n’écoute qu’en 443, il faut une redirection locale du port externe ou une entrée TLS locale sur le port configuré. Un rebouclage NAT n’est acceptable que si la provenance LAN est vérifiable ; ne pas autoriser indistinctement l’adresse d’une passerelle qui masquerait aussi des clients externes. À défaut, l’opérateur peut provisionner une **autre** origine administrateur HTTPS, interne et joignable, jamais une seconde adresse implicite. Ne pas élargir les réseaux pour débloquer un poste.

L’import OTA ne configure pas le proxy ni les variables du conteneur en service. Pour activer ultérieurement cette option, injecter les quatre variables dans l’environnement effectif du processus OpenFabLab par le mécanisme de déploiement administré. Les inscrire dans un fichier `.env` que le service ne consomme pas ne suffit pas. Pour revenir au comportement historique sans changer le runtime, retirer ensemble les quatre variables du service et retirer le marqueur de la règle Gestion, sans toucher ni au point d’entrée MCP ni à son fichier de confiance. Un jeton déjà renouvelé ne revient pas à sa valeur précédente.

## Profil Gestion privé dans le volume persistant (depuis 2.34)

L’opérateur peut remplacer les quatre variables Gestion par un fichier `.openfablab-management-trust.json` dans le répertoire persistant qui contient SQLite. Ne pas le mettre dans le code, l’image Docker, une archive de distribution ou un répertoire web. L’application le lit, ne l’écrit pas et n’en journalise ni le contenu ni l’empreinte. Ce fichier est distinct de la confiance du transport MCP.

Format exact, **valeurs fictives uniquement** :

```json
{
  "version": 1,
  "origin": "https://gestion.example.invalid",
  "proxy_peer": "172.20.13.2",
  "proof_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "allowed_lan": "172.20.13.0/24"
}
```

`origin` est une origine HTTPS sans chemin, avec le port explicite s’il diffère de 443. `proxy_peer` est le pair direct observé par le runtime. `allowed_lan` contient un à huit CIDR privés, séparés par des virgules sans espaces. `proof_sha256` est l’empreinte du marqueur dédié connu du seul proxy Gestion ; ne jamais écrire la valeur brute ou un jeton dans le fichier. L’empreinte de l’exemple n’est pas à utiliser.

**Provisionnement ou remplacement.** Qualifier d’abord l’entrée Gestion et le remplacement des en-têtes par le proxy, sans modifier le MCP. Vérifier la vue réelle du volume depuis le conteneur : le répertoire et le fichier appartiennent à root ou à l’identité effective du service ; le répertoire ne peut être modifié ni par le groupe ni par les autres. Préparer un fichier temporaire privé dans ce même répertoire, sans lien, de taille maximale 4 096 octets, en mode 0600 (0400 possible pour la lecture). Après vérification des octets, du propriétaire et du mode, le renommer dans le même répertoire par remplacement atomique. Ne jamais rendre le répertoire accessible en écriture à tous. Le processus relit le profil à la demande ; aucun changement d’environnement Docker ni redémarrage n’est nécessaire pour un ajout ou remplacement valide.

**Retrait.** Retirer le fichier par une opération atomique, ou le déplacer vers un emplacement de quarantaine privé sur le même système de fichiers, hors du dossier de données. Ne pas le vider sur place. Sans aucune des quatre variables et sans fichier, la politique historique revient. Si les deux formes sont présentes, même avec une variable vide, ou si le fichier est illisible ou invalide, l’émission et le renouvellement sont refusés ; aucun repli implicite. Ne pas changer le transport MCP ni faire une rotation de jeton pour corriger ce diagnostic.

Les sauvegardes complètes de la 2.34 préservent les octets et les droits privés du profil. Les instantanés SQLite seuls ne contiennent pas le fichier. Les copies neutralisées de la 2.34 l’excluent de l’archive et du manifeste ; une copie déjà marquée neutralisée reste neutralisée lors d’une restauration complète. Ne pas distribuer une ancienne copie de test contenant ce fichier. **Avant de produire une copie neutralisée depuis la 2.33 ou une version antérieure, retirer ou isoler le profil sur l’instance qui exporte : ces versions ne savent pas l’exclure.** Avant un retour arrière, ne pas restaurer une sauvegarde plus récente avec la 2.33.

## Volume Linux avec propriétaire distinct du service (depuis 2.35)

Le propriétaire normal reste root ou celui du service. L’exception ci-dessous vise **uniquement** le dossier persistant qui contient SQLite, sur Linux, lorsque le service tourne comme root. Le dossier doit être en mode **0700** ; ce mode ne vaut pas autorisation. Le profil reste un fichier ordinaire **root:root**, sans lien, privé, d’au plus 4 096 octets. L’application n’écrit aucun fichier d’autorisation.

Avant tout provisionnement, l’administrateur système root doit identifier le propriétaire effectif du dossier, confirmer qu’il s’agit d’un opérateur de confiance de ce volume et vérifier les ACL DSM et l’isolation des montages indépendamment de l’application. Un propriétaire du dossier peut déplacer ou retirer ses entrées, même lorsqu’un fichier appartient à root : ne déléguez pas cette confiance à un compte partagé ou non maîtrisé. Le runtime refuse les ACL visibles et les erreurs de lecture des attributs ; il ne sait pas certifier l’absence de règles propriétaires DSM invisibles depuis le conteneur. **Sans vérification indépendante, ne pas approuver le volume.** Aucun UID de Synology n’est prédéfini.

Après ces vérifications seulement, root peut déposer dans le dossier SQLite un fichier `.openfablab-management-volume-trust.json`, root:root, mode **0600**, par remplacement atomique dans le même dossier. Ce document approuve la combinaison exacte périphérique, inode, UID et GID du dossier **vus depuis le runtime** ; relever ces quatre valeurs sur ce dossier, pas sur le fichier SQLite ni depuis un nom Windows/SMB. Exemple fictif qui n’autorise aucun volume réel :

```json
{
  "version": 1,
  "acl_reviewed": true,
  "device": 123,
  "inode": 456,
  "operator_uid": 1500,
  "operator_gid": 1500
}
```

Le marqueur approuve un volume, pas un secret. Ne pas y copier le marqueur du proxy ni un jeton. L’autorisation ne suit pas le dossier si son identité ou son propriétaire changent. Retirer l’autorisation puis le profil pour revenir à l’absence de profil ; si le propriétaire cesse d’être digne de confiance, ne plus utiliser ce volume pour l’émission. Ne jamais rendre le dossier accessible en écriture au groupe ou à tous.

Un ZIP privé complet conserve le profil valide, **jamais l’autorisation locale du volume**. Ni cette autorisation ni le profil ne sont exportables sous une autre liaison privée ; une autorisation fournie par une archive est refusée. Une restauration relit le profil avec les protections du dossier cible, dont le propriétaire n’est pas modifié. Une copie neutralisée n’embarque aucun des deux. Les temporaires de provisionnement doivent se terminer par `.tmp`.

La copie brute de sécurité OTA 1.3, contrairement à un ZIP privé, inventorie tous les fichiers persistants ordinaires, y compris autorisation et éventuel temporaire. Elle préserve leurs octets pour le contrôle OTA, pas l’identité physique du volume. Ce n’est ni une sauvegarde neutralisée ni un moyen d’autoriser un autre volume. **Ne provisionner, ne remplacer ni ne retirer le profil ou son autorisation pendant une OTA.** Pour un retour vers la 2.34, retirer ou isoler ces deux fichiers avant de redémarrer la 2.34 et avant tout nouvel export avec son ancien runtime.

## Diagnostic et annulation de thème 2.36

Le nombre d’outils ne détermine pas les droits d’un client. Ne pas confondre le diagnostic du navigateur Gestion, la validité structurelle du profil et de l’autorisation du volume, ni une dernière opération réussie connue avec une sonde du connecteur ou un test cloud. Aucun test réseau supplémentaire n’est lancé. Le pair direct, le marqueur distinct et les autorisations restent requis.

La révision transactionnelle suit home_theme, kiosk_theme_motion, kiosk_theme_ambiance, winter_intensity et winter_motion. Les écritures SQL applicatives (y compris depuis Gestion) font avancer cette révision. L’annulation vérifie l’état, la révision attendue et les dépendances avant de rétablir les préférences et la révision précédentes. Annuler dans l’ordre inverse des changements. Un aller-retour manuel interdit de réutiliser l’ancienne opération. Les anciennes opérations dépourvues de preuve restent consultables ; ne pas en forcer l’annulation.
