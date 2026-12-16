# OpenFabLab — perspectives 2027

[2.39 stable](docs/version-2.39.md) est le point de départ. Le périmètre de la 2.40 sera défini après les fêtes à partir des usages quotidiens. Aucune échéance n’est engagée pour les pistes ci-dessous.

- **Assistants MCP :** tirer les enseignements des usages réels, vérifier séparément les écritures, approbations et notifications, préserver les droits minimaux.
- **Courriels :** personnalisation nominative et variantes multilingues des modèles, sans écraser les textes existants.
- **Territoire :** étudier le géocodage précis avec maîtrise de la confidentialité et des services externes.
- **Installation :** qualifier Docker Compose sur volume entièrement vide, la persistance, la restauration et le retour arrière. Vérifier séparément la première activation de l’agent avant de distribuer un kit facultatif.
- **Impression :** suivre les autres exports Safari et la pagination des semaines chargées.

## Cartes usagers numériques · piste sans échéance ni engagement

- Envisager des cartes statiques avec le QR classique de pointage, jamais comme preuve d’identité ou authentification en ligne. Aucune dépendance pour utiliser OpenFabLab ou son QR habituel. Intégrations facultatives, indépendantes, désactivées par défaut, par structure (éventuellement Réglages → Intégrations → Cartes numériques). Pas de NFC, de push ou de mise à jour dynamique pour une première version.
- Éléments à étudier : logo et nom du lieu, prénom, nom, identifiant, catégorie au choix et date d’inscription disponible. Remise possible par les messages de bienvenue ou de récupération, la fiche administrative ou l’espace personnel.
- Apple Wallet : PassKit, .pkpass signé, compte développeur, identifiant de type de carte, gestion et renouvellement des certificats. Google Wallet : compte émetteur, API, cartes et liens d’ajout signés, autorisations de diffusion. Étudier les autres portefeuilles compatibles, la minimisation des données et la dépendance externe. Certificats et secrets uniquement en stockage privé, jamais dans Git ou les paquets publics.
- Aucun compte requis ni développement engagé. Avant un éventuel guide de création manuelle à partir du QR reçu, vérifier les applications et versions iOS/Android compatibles.

## Autres pistes

Relances et listes d’attente, annotations des animations et paiements externes éventuels restent à étudier séparément. Les choix livrés et les jalons antérieurs figurent dans le [journal des versions](CHANGELOG.md).
