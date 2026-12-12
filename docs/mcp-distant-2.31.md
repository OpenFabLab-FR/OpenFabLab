# Une seule adresse MCP, au FabLab et à distance

L’accès local continue de fonctionner comme auparavant. Le mode distant est **désactivé par défaut** et réutilise exactement le même connecteur, le même client, le même jeton et les mêmes permissions. Il nécessite un reverse proxy HTTPS qui joint l’application sur le réseau interne. **N’ouvrez pas le port Docker au public.**

## 1. Choisir l’adresse

Exemple fictif : `https://mcp.atelier.example:5443/connecteur/fablab`. Enregistrez exactement cette adresse dans OpenFabLab et dans le fichier de confiance du proxy si vous l’utilisez. Le nom doit figurer dans le certificat TLS et le client doit faire confiance à sa chaîne.

- DNS public : le nom rejoint l’entrée autorisée de votre installation. Vérifier la possibilité d’une connexion entrante (adresse publique, NAT, éventuel CGNAT et, si pertinent, IPv6).
- DNS interne : utilisez le même nom et le même port HTTPS. Employez le NAT loopback uniquement s’il fonctionne, sinon un enregistrement DNS local vers l’adresse privée du proxy (par exemple dans UniFi si votre configuration le permet). Le DNS ne change pas le port du client.
- DSM : ne remplacez pas un proxy partagé existant par une règle générale. Publiez une entrée dédiée au connecteur, avec **une seule route**. Si votre configuration DSM ne sait pas isoler et réécrire un chemin exact, placez cette règle dans un proxy de bordure qui le permet, ou gardez le mode local. Ne publiez pas Gestion, DSM, le relais WordPress, le port Docker ni les fichiers statiques sur cette entrée.

## 2. Reconnaître le proxy, sans faire confiance au navigateur

Reprenez la configuration du [proxy de confiance](mcp.md) : adresse IP exacte du pair côté application, clé dédiée côté proxy, réseau local admis. N’incluez pas cette clé dans les réponses, captures ou journaux. Le proxy doit écraser les en-têtes spécifiés, ne pas relayer de valeurs déclarées par le client et ne pas inscrire les en-têtes d’authentification dans ses journaux.

Exemple pour une entrée Nginx distincte. La destination interne ci-dessous suppose qu’OpenFabLab est monté sous `/stat` ; utilisez `/mcp` en interne si l’application est à la racine. Le fournisseur TLS, le pare-feu, la limitation du débit et l’URL interne relèvent de l’installation ; ce bloc n’est pas à appliquer tel quel.

```nginx
location = /connecteur/fablab {
    if ($http_host != "mcp.atelier.example:5443") { return 421; }
    proxy_pass http://openfablab_interne/stat/mcp;
    proxy_set_header Host mcp.atelier.example:5443;
    proxy_set_header X-Forwarded-Host mcp.atelier.example:5443;
    proxy_set_header X-Forwarded-Port 5443;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header Forwarded "";
    proxy_set_header X-Real-IP "";
    proxy_set_header X-Forwarded-Ssl "";
    proxy_set_header X-OpenFabLab-MCP-Path /connecteur/fablab;
    proxy_set_header X-OpenFabLab-Proxy-Key "<clé réservée au proxy>";
    client_max_body_size 16k;
}
location / { return 404; }
```

Le proxy doit voir le véritable pair ou le vérifier selon votre chaîne réseau avant de définir `X-Forwarded-For`. Ne reprenez pas un premier élément fourni par un client. Le chemin externe et l’autorité publique doivent correspondre à l’adresse enregistrée ; le contrôleur vérifie aussi l’en-tête Origin quand il est présent. Un jeton MCP ne crée jamais une session dans Gestion.

## 3. Choisir le filtre

Dans **Réglages → Intégrations → Connecteur MCP → Accès distant facultatif** :

- **Réseau local uniquement** : réglage par défaut ; utile aussi derrière un accès privé qui présente une plage reconnue.
- **Réseaux Internet explicitement listés** : préférer des CIDR connus et étroits, sans inventer des plages opérateur. Les adresses de la fibre et du mobile peuvent changer.
- **Adresses Internet changeantes** : uniquement après confirmation explicite. Le proxy peut accepter tout pair Internet mondialement routable sur cette route ; l’authentification, les permissions et la limitation du débit restent obligatoires. N’activez pas ce mode si votre politique exige un filtrage IP. Un VPN ou une passerelle gérée peut satisfaire cette politique sans plage mobile étendue.

La configuration de chaque client est indépendante. Créez un jeton séparé pour un assistant cloud et accordez les permissions minimales. Si vous renouvelez un jeton, l’ancien cesse de fonctionner immédiatement ; les droits et l’historique restent associés au même client.

## 4. Recette sur trois réseaux

Dans chaque réseau, ouvrez le même client configuré et renseignez le même jeton depuis son stockage sécurisé. Ne le collez pas dans la conversation.

1. Réseau du FabLab, domicile, puis partage mobile : redécouvrir les outils et lancer `technical_status` ou `resources_list` (avec le droit de lecture correspondant).
2. Vérifier que le catalogue est identique. Pour chaque réseau, choisir un brouillon non publié et réservé à cet essai, puis proposer une modification bénigne avec une clé d’opération distincte ; tester en mode approbation si vous ne voulez pas appliquer la modification.
3. Vérifier le client, le résultat et l’identifiant dans l’historique. Annuler les modifications d’essai seulement si le retour arrière est autorisé.
4. Pour couper l’accès Internet, repasser à « Réseau local uniquement » et retirer l’exposition de la route au proxy/pare-feu, sans toucher aux jetons et permissions si ces derniers ne sont pas compromis.

Moka ou un autre assistant cloud nécessite séparément une URL joignable depuis son environnement, la prise en charge effective de MCP HTTP et un stockage persistant et sûr du jeton. L’hébergement local d’OpenFabLab n’implique pas que le traitement par un assistant externe soit local. Les essais sur les trois réseaux et depuis le cloud restent à réaliser sur votre environnement ; le banc local n’en tient pas lieu.

## 5. Option macOS : conserver le jeton dans le Trousseau

Utilisez un élément de mot de passe générique dans le Trousseau de session, réservé à ce client (par exemple service `openfablab-mcp-demo`). Sur un client Codex dont la version prend en charge les connecteurs HTTP locaux et [`http_headers_helper`](https://learn.chatgpt.com/docs/config-file/config-reference), la configuration contient l’URL et le chemin d’un programme de confiance, pas le jeton. Le programme lit l’élément à la demande (sur macOS, `security find-generic-password`) et transmet à Codex un objet JSON avec l’en-tête `Authorization` de type Bearer.

Ne mettez pas le jeton dans le programme, dans les arguments d’une commande enregistrée ou dans les journaux. Ne lancez pas le programme dans un terminal si sa sortie affiche l’en-tête. N’utilisez pas en parallèle une autre source d’authentification qui prendrait le dessus. Au redémarrage, la nouvelle connexion relit le Trousseau de session ; macOS peut demander de déverrouiller ce trousseau ou d’autoriser l’accès. N’accordez pas d’accès général au Trousseau. Après renouvellement, mettez à jour l’entrée dédiée puis rouvrez la connexion et vérifiez une opération de lecture. En cas de perte de confiance, révoquez le jeton côté OpenFabLab.

Cette option dépend de la version et du mode d’exécution du client. Elle n’est pas requise par OpenFabLab, ne s’applique pas à un environnement uniquement distant, et ne remplace ni les règles réseau ni la validation de l’URL. Les clients sans fonction équivalente doivent utiliser leur propre stockage de secrets.
