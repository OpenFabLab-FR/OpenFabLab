# OpenFabLab 2.37 — version stable

La migration directe depuis OpenFabLab V2.30 vers V2.37 n'a pas été testée. Le paquet OTA V2.37 accepte uniquement SQLite 35 comme schéma source. Une installation V2.30 utilisant SQLite 33 ne peut donc pas être mise à jour directement avec ce paquet OTA.

## Depuis la 2.30

- **Accueil et personnalisation.** Prévisualisez les neuf thèmes de la borne avant d’enregistrer votre choix. Le nouveau thème Automne propose deux ambiances. Merci à Frida Thiele pour les illustrations et les ambiances graphiques réalisées pendant son volontariat au FougèresLab.
- **Gestion quotidienne.** Le Résumé regroupe le remplissage des animations et les derniers échanges. La recherche inclut les réglages. Le calendrier, la chronologie, les listes d’attente et les préparatifs des animations sont plus lisibles.
- **Comptes et familles.** Gestion explique les demandes en attente et permet de distinguer deux personnes partageant un téléphone. Deux adultes peuvent s’autoriser mutuellement à réserver, dans chaque sens séparément. Les protections des mineurs sont conservées.
- **Fréquentation et statistiques.** Les graphiques quotidiens et hebdomadaires distinguent la présence moyenne par quart d’heure des arrivées anonymes, avec des records séparés. Les analyses individuelles et collectives précisent la couverture des données d’âge.
- **Accompagnements.** La saisie rapide d’un échange ne nécessite pas de projet. Le rapprochement explicite avec Facturation permet de réutiliser les coordonnées. Les prochaines actions, échéances et relances internes facilitent le suivi des structures.
- **Connecteur MCP facultatif.** Le catalogue atteint 41 outils. Chaque client conserve ses permissions et peut être révoqué séparément. Le profil Gestion distingue l’entrée administrative du connecteur. L’historique et les contrôles de révision protègent l’annulation des changements de thème. Aucun droit supplémentaire ni accès cloud n’est activé par la mise à jour.
- **Fiabilité.** Les sauvegardes complètes intègrent les thèmes importés ; la copie de test écarte le profil Gestion, mais reste nominative. Les guides précisent les contrôles OTA et la reprise sur copie isolée.

[Crédits et conditions](../THIRD_PARTY_NOTICES.md) · [Guide MCP](mcp.md) · [Installation](installation.md) · [WordPress](wordpress.md) · [Mise à jour](upgrade.md)

## Lire les graphiques

Chaque barre mesure le temps cumulé des sessions dans le quart d’heure, divisé par la durée du créneau. La journée tient compte de la partie déjà écoulée des sessions ouvertes. Le pic simultané exact de la journée reste un autre indicateur. Les arrivées anonymes correspondent à des événements, pas à une durée de présence. Elles ne changent ni la hauteur, ni la couleur, ni le maximum des barres.

La semaine utilise les sessions terminées et les arrivées rapportées au nombre de dates du même jour de semaine avec passage, même si ce créneau est vide. Afficher les horaires exceptionnels ne modifie pas ce dénominateur. Sans horaire habituel, les plages observées sont affichées. L’échelle commune utilise le maximum des présences sur tous les créneaux. Le rouge signale les maxima qui se distinguent des autres valeurs positives. En cas d’égalité dans une journée, le premier créneau est indiqué. Les mentions « <1 » ou « <0,1 » indiquent une valeur positive arrondie à zéro. Sélectionner une barre au clavier ou au toucher pour lire l’intervalle complet.

Le record de présence compare les pics de présence moyenne, puis la charge de la journée et la date. L’encadré secondaire classe séparément les arrivées par quart d’heure. Le détail replié des âges concerne la période entière avant filtrage ; l’âge moyen de la sélection exclut les âges inconnus.

## Installation et limites

L’application s’installe directement depuis le ZIP 2.37. WordPress Reservations 2.36 et l’agent 1.3 (protocole local 1, manifeste de niveau 2) sont facultatifs. Les versions 2.31 à 2.36 ne sont pas distribuées séparément comme étapes de migration.

L’installation neuve a été vérifiée sur le ZIP distribué en Python/WSGI isolé, avec SQLite 35, sauvegardes, restaurations et redémarrages. **L’installation Docker sur volume vide n’a pas été testée.** La mise à jour 2.36 → 2.37, sans migration, a réussi sur le Synology du FougèresLab : 20 étapes, sauvegardes PRE et POST, santé HTTP et échanges WordPress Normal et Test. Cette mise à jour ne valide pas une installation vierge. Le kit facultatif de première activation de l’agent est différé.

Les graphiques s’affichent sur fond clair dans les 14 parcours Chromium et WebKit vérifiés. Un fond noir de la zone de tracé a été signalé dans certains exports PDF sur Mac. Sa cause reste à confirmer. L’accès MCP depuis un assistant cloud n’est pas qualifié par cette recette.

La campagne élargie de 250 tests conserve neuf écarts également reproduits sur 2.36 : trois assertions de texte ou d’emplacement, trois vérifications du pied de page figées sur 2.10.0, deux scénarios historiques préparant une cible SQLite 26 avec le runtime 35 et une ancienne attente sur le Résumé. Les trois tests de rapports ignorés au premier passage ont réussi lors du passage dédié. La recette 35 → 35 est distincte de ces anciennes migrations.

## Traçabilité

Les ZIP conservent les octets validés. Les mentions « RC1 » ou « privée » dans les documents embarqués décrivent la qualification et non une autre version du logiciel. Si la 2.37 validée est déjà installée, ne la réinstallez pas.

Le tag public `v2.37` reprend les sources du commit de qualification `c9e303a31864ce8102b41b9faa3d46aa8473b591` avec des mises à jour de la documentation et de son inventaire public (`PUBLIC_FILES.txt`, hors ZIP) uniquement. Il ne publie pas l’historique de travail. Les fichiers exécutables sont identiques. Comparez les archives à `SHA256SUMS` :

- `OpenFabLab-2.37.zip` : `11f1bee6827d925faa5d82ec014d831b9f690d9e4806187aa0d1870842707727`
- `openfablab-reservations-2.36.zip` : `b4c10a8e6d3dd7c2055baedbe4a1754315cf912e46e4aa587760a3985a6024b6`
