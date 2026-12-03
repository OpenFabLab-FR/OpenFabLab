# OpenFabLab 2.30 — candidate privée

- Résumé plus compact, raccourcis Accompagnements, calendrier hebdomadaire
  et détail des animations par groupes de trois. Les calculs et les exports
  ne sont pas limités à l’affichage.
- Territoire : comptage des comptes inscrits, période complète dès l’ouverture,
  couleurs par parts du total filtré. Les CSV, SVG et cartes des rapports
  masquent les valeurs de 0 à 2. Les données administratives restent exactes ;
  les seuils MCP et Accompagnements n’ont pas changé.
- Le rapport annuel est dans **Fréquentation → Exports** ; ses six rubriques
  existantes sont conservées. Les sections automatiques sont facultatives.
  La liste des bénévoles indique le nombre d’animations distinctes associées,
  sans l’assimiler à des heures de bénévolat.
- Deux variantes de Noël, avec options accessibles au modérateur et
  animations décoratives désactivables. Signalement des machines inchangé.
- WordPress Reservations dispose d’un [mode maintenance](wordpress.md).
  L’[export de diagnostic](diagnostic-2.30.md) peut aussi être lancé depuis
  le serveur lorsque l’application ne répond plus.
- Le forçage administratif volontaire des inscriptions familiales, issu
  de la V2.29 publique, est conservé.
- Les copies privées pour test respectent les liens SQLite lors de la
  neutralisation des actions de compte WordPress. L’historique des réservations
  et le fonctionnement des sauvegardes complètes restent inchangés.

Application et plugin **2.30**. SQLite **33**, agent **1.3**, protocole
local **1**. Le ZIP applicatif de la candidate n’est pas publié sur GitHub.
