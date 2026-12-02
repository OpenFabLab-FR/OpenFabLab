# OpenFabLab 2.24 — organisation des animations et bilans

Depuis la 2.25, [recherchez les intervenants et les territoires par nom](ergonomie-2.25.md).
Les onglets Bilans et Territoire ouvrent les pages et les exports disposent de boutons dédiés.

## Activités

Dans **Activités → Ajouter ou modifier une animation → Organisation interne**, l’administrateur peut noter les préparatifs et associer des intervenants : par l’identifiant à quatre chiffres d’une fiche existante, ou par un nom saisi sur une ligne pour un intervenant extérieur. Cette association n’inscrit personne, ne consomme pas de place et ne modifie pas les droits. Les notes et intervenants ne figurent ni dans le catalogue WordPress ni dans les exports du programme ; ils ne sont pas recopiés à la duplication.

Dans **Activités → Suivi des réservations**, choisissez une période et un état. La capacité est celle de l’animation ou la somme des créneaux actifs. Les nouvelles places réservables n’incluent pas les créneaux fermés ni ceux dont l’ouverture est future. Les places retenues par une proposition figurent dans l’occupation ; une personne en attente n’est pas un participant présent.

## Fréquentation

**Bilans et comparaisons** distingue fiches inscrites (actuelles), comptes créés avec une provenance connue, premiers passages enregistrés, visiteurs anonymes, usagers revenus et usagers réguliers selon le seuil choisi. Les visiteurs anonymes comptent comme des visites, jamais comme des personnes distinctes. La référence à zéro ne produit pas de pourcentage. Les comparaisons préremplies utilisent des périodes calendaires complètes, hors mois/trimestre/année en cours.

Le remplissage correspond aux inscriptions confirmées rapportées à la capacité ; le taux de présence se rapporte aux statuts effectivement renseignés. Pour les prochaines animations, une mesure à partir d’une ouverture programmée est possible lorsque le logiciel observe la première réservation depuis une animation sans historique : première confirmation, puis premier instant où toutes les places sont confirmées ou retenues. Le premier remplissage n’est pas une disponibilité définitive. Un changement de capacité ou d’ouverture invalide la comparaison. Sans preuve exploitable, le délai reste indéterminé ; aucun nombre n’est reconstruit à partir d’un historique incomplet.

## Rayonnement territorial

Dans **Fréquentation → Rayonnement territorial → Territoires et référentiel**, saisissez les codes EPCI : le premier est le territoire principal. Enregistrez, puis choisissez **Actualiser les contours**. À titre d’exemples, Fougères Agglomération est le **200072452** et Couesnon Marches de Bretagne le **200070688**. Le logiciel ne préconfigure pas ces territoires.

Le téléchargement ne transmet que les codes EPCI. Il récupère un catalogue national compact pour résoudre les homonymes, mais uniquement les contours des zones sélectionnées et de leurs communes. La carte est ensuite rendue localement, sans fond distant, abonnement ou clé. Crédits : [IGN / Etalab — Contours administratifs](https://www.data.gouv.fr/datasets/contours-administratifs), COG de l’INSEE et [API Découpage administratif](https://geo.api.gouv.fr/decoupage-administratif), Licence Ouverte 2.0. La vue affiche la date de récupération. En cas d’échec, on conserve le cache précédent.

La déclaration d’origine reste intacte. Une commune homonyme sans code postal compatible reste non identifiée ; les anciennes appellations et localités étrangères non reconnues ne sont pas résolues automatiquement. L’administrateur peut associer manuellement un code INSEE depuis une fiche. Une modification ultérieure de la déclaration invalide cette association. La carte et le classement ne présentent pas de localisations ou de profils individuels. Les taux incluent les communes non renseignées ou incertaines dans leur dénominateur ; les CSV de diffusion excluent les petites lignes communales et masquent ou groupent les effectifs. Ne publiez pas de croisements répétés et détaillés qui rendraient une réidentification possible.

## MCP : nouveaux droits facultatifs

Dans les réglages, attribuez séparément à chaque client les droits de statistiques, de rayonnement, de calendrier, de notes, d’intervenants extérieurs et de maintenance dont il a besoin. Les clients existants n’obtiennent aucun nouveau droit. Le calendrier ne révèle ni descriptions internes ni identité de réservation. La consultation des intervenants ne renvoie que des nombres ; la saisie MCP concerne les intervenants extérieurs, tandis que les comptes liés se gèrent dans l’administration. Le connecteur ne transmet pas les observations anciennes de maintenance, ne remet pas les machines en service et ne les pilote pas.

Les bilans MCP utilisent des mois civils terminés et renvoient des tranches : en dessous de cinq, zéro et petits effectifs ne sont pas distingués. Ne transmettez pas d’informations nominatives, de secrets ou de données de santé dans les notes auxquelles un assistant aura accès. Un assistant externe n’exécute pas forcément son traitement sur le NAS.

Le système d’approbation, l’historique, le retour arrière contrôlé et les notifications génériques restent en place. La modification des notes n’ouvre aucun droit sur les inscriptions. Une écriture manuelle ultérieure, une opération encore active ou une dépendance peut bloquer le retour arrière. L’annulation d’une intervention nouvelle conserve sa trace dans le journal de maintenance.
