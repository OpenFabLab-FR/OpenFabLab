# OpenFabLab 2.38 — candidate privée

- Gestion et MCP : inscriptions ordinaires et en attente, dérogation nominative distincte d’une modification de capacité, suivi des présences et des préparatifs.
- MCP : 66 fonctions au catalogue dont 25 ajouts. Permissions indépendantes, reçus d’opérations, vue du jour, historique et indicateurs internes sur autorisation.
- Borne : accès aux animations et au compte, récupération du badge par courriel lorsque configurée, ajustement du pied en portrait.
- Statistiques : calcul des graphiques allégé, adaptation à l’impression. Exports, rapports et facturation : choix de l’exercice et distinction entre facturation et règlement.
- SQLite 35 inchangé ; agent 1.3, protocole local 1 et extension Reservations 2.36 conservés. [Mise à jour](upgrade.md).

## Réserver sans ouvrir de place supplémentaire

Rechercher la personne et la séance, vérifier la date, les homonymes, le groupe, le créneau et les restrictions. Une séance complète reste visible. S’il y a une place, l’inscription est normale. Sans place, « uniquement si disponible » n’autorise ni attente ni dépassement. Demander une décision. Pour « inscris-la quand même », conserver les mêmes références et vérifier à nouveau. Seul un administrateur ou un client expressément habilité peut autoriser le dépassement. À 7/6 dont une exception, aucune place ne devient publique. Les propositions en cours réservent toujours leurs places. Une annulation ne dégage pas nécessairement de disponibilité. Un participant sans inscription, un visiteur anonyme et une présence nominative restent trois notions distinctes.

## Exercice et dates

Choisir l’année dans Exports puis dans le rapport. La vue Total ne représente pas un exercice. Enregistrer ses textes avant de changer d’année. Le rapport est recalculé avec les données et corrections disponibles ; ce n’est pas un PDF historique figé. Une durée traversant minuit se répartit entre les deux années ; une présence n’est pas une preuve d’inscription à un atelier.

En Facturation, le filtre du dossier tient compte des jalons ; la situation globale reste indépendante. L’état annuel suit l’émission de la facture, avec son règlement éventuel ultérieur. Une facture de décembre réglée en janvier reste dans le bilan de décembre ; la trésorerie est affectée au jour du paiement dans le fuseau de la structure. La signature configurée est une image, pas un certificat numérique.

## Identifiant oublié

Sur une borne configurée : Mon compte → Récupérer mon identifiant, ou lien de la page d’identification. Le retour ne révèle pas l’existence d’une fiche. Si aucun courriel ne parvient, vérifier les indésirables puis consulter l’équipe. Pas de demande d’adresse à transmettre à un assistant.

Consulter le [catalogue](catalogue-2.38.md), les [droits et notifications](mcp.md), les [sauvegardes](backup-restore.md) et le [relais facultatif](wordpress.md). Les essais locaux ne remplacent ni un essai Docker/DSM ni ceux sur borne Android, Safari ou assistant distant.
