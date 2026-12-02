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
