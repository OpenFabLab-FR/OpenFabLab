# Bilans et suivi des animations

Dans **Fréquentation → Bilans**, choisissez la période analysée et sa référence.
Les dates et la catégorie d’usagers sont conservées lorsque vous changez de vue.

- **Synthèse** : passages identifiés et visites anonymes à la borne, usagers uniques identifiés, nouveaux comptes et temps de présence. Le nombre de comptes actuels est présenté à part. Une référence nulle ne donne pas de pourcentage d’évolution.
- **Fidélisation** : les proportions ont pour base les usagers identifiés de la période. Les groupes peuvent se recouper : une première visite peut être suivie d’une seconde dans la même période.
- **Animations** : vue toutes catégories. Réservation et occupation réelle sont deux mesures différentes. Dépliez une animation pour voir les présences, la liste d’attente et les délais de réservation quand des jalons existent.

## Lire le suivi d’une animation

Avant le début, le suivi affiche les réservations et les places disponibles. Une fois l’animation commencée, il distingue les présents sur inscription, les présents non inscrits et les statuts de présence non renseignés. Un statut non renseigné n’est pas une absence. Si le suivi est incomplet, la participation affichée est provisoire. Certaines anciennes fiches ne contiennent qu’un total : lorsqu’il est le seul chiffre disponible, il apparaît séparément comme historique sans détail.

Le taux d’occupation réelle rapporte les présences constatées à la capacité connue : le dépassement peut dépasser 100 %. Dans le bilan agrégé, seules les animations terminées dont la capacité est connue entrent dans ce taux. Le taux de présence compare uniquement les inscrits dont la présence ou l’absence a été renseignée.

Le comptage des non-inscrits ne crée ni compte, ni réservation, ni passage à la borne. Ces personnes n’ont ni catégorie ni commune connues : elles ne sont pas affectées arbitrairement à un groupe ou une zone. Les exports territoriaux de diffusion et les statistiques MCP continuent de protéger les faibles effectifs. Les exports nominatifs ne contiennent aucune fiche fictive pour ces personnes ; le CSV des Bilans et le PDF de suivi donnent les totaux correspondants.

## OpenFabLab 2.30 : territoire et documents

Dans **Fréquentation → Territoire**, « Comptes inscrits » utilise le
répertoire conservé, actifs et inactifs, quelle que soit l’origine des
fiches. « Tout » inclut aussi les dates d’inscription inconnues. Un filtre
daté n’attribue pas ces fiches à une période. Les nouveaux comptes
des bilans et les usagers distincts provenant de la fréquentation ont
leurs propres définitions.

Les couleurs de la carte administrative représentent la part du total
filtré. Dans les exports territoriaux destinés à la diffusion, les
effectifs inférieurs à trois sont masqués ; les autres sont regroupés
en tranches. Cette protection ne garantit pas une anonymisation complète
ni une conformité automatique. MCP et Accompagnements gardent leurs règles.

Dans **Fréquentation → Exports**, sélectionnez une année pour accéder aux
actions Éditer, PDF et DOCX du rapport annuel. Sans récit enregistré, le
téléchargement utilise les données automatiques et ne crée pas de
brouillon. Le Bilan visuel PDF et les cartes du rapport annuel utilisent
les usagers uniques, pas l’ensemble du répertoire. Les fichiers de rapport
sont nommés à la date locale d’export, `AAAAMMJJ_RapportActiviteAAAA`.
La Liste des bénévoles reste exportable en CSV et indique les animations
associées distinctes, sans les assimiler à des heures de bénévolat.
