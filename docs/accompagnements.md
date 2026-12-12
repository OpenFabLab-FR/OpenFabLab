# Accompagnements — V2.29 (candidate privée)

Activez **Accompagnements** dans **Réglages → Structure et identité → Modules**.

## Utilisation par MCP à partir de la 2.31

Un client peut se voir attribuer séparément la recherche des structures, la lecture des échanges et des projets, les écritures et les chiffres exacts internes. Chaque écriture a une clé d’idempotence. L’approbation du module est configurable par client et activée par défaut. Une création de projet avec premier échange peut aussi créer la structure dans la même transaction si les trois droits sont accordés. Une rencontre seule reste un échange sans projet. Si aucun sens n’est donné, l’échange reste « Non précisé », pas « Sollicitation reçue ».

La consultation détaillée n’est pas destinée à la diffusion. Elle n’ouvre pas les notes confidentielles, les photos, les contacts, les coordonnées précises ni la facturation. Une durée inconnue reste inconnue. Utilisez les filtres de période, puis l’option des sollicitations reçues ou le bilan interne. Le [connecteur MCP](mcp.md) détaille les droits et la différence avec la synthèse annuelle agrégée.
Dans **Activités → Accompagnements**, créez une fiche ou réutilisez-la par son
nom. La saisie minimale est une structure, la date et l’objet. Le mode
d’échange, les catégories et le projet restent facultatifs. Un
échange ne nécessite ni projet, ni réservation, ni facture. Le module est
désactivé par défaut ; le désactiver masque les routes sans effacer les fiches.
Ces écrans sont réservés aux administrateurs et ne sont pas publiés.

## Fiches, échanges et projets

- Une fiche représente une structure ou un établissement identifié, pas une
  société mère. Un SIRET renseigné ne peut être utilisé deux fois. Une fiche
  client peut être liée explicitement, sans modification de la facturation.
  Deux noms proches ne déclenchent jamais de fusion automatique.
- Marquez les demandes initiales « Sollicitation reçue ». Une réponse, un suivi
  ou une initiative ne s’ajoute pas au nombre de sollicitations. Vous pouvez
  rattacher un échange existant à un projet du même établissement, sans
  changer sa date. Un projet peut aussi être créé avec son premier échange.
- La date de clôture est explicite. Une orientation ou un abandon ne compte
  pas comme un projet terminé. Un projet commencé avant la période peut
  figurer parmi les projets accompagnés s’il a eu un échange sur celle-ci.
- Les durées existantes sont conservées. Pour les saisir, activez « Afficher
  la durée des échanges » dans les options de saisie. Une durée vide reste inconnue. Aucun temps
  n’est reconstitué à partir des passages au FabLab. Les catégories se recoupent :
  un échange avec deux catégories apparaît dans chacune.
- L’administrateur peut renommer, colorer ou ordonner les catégories, types
  et modes. Une option jamais utilisée peut être supprimée. L’archivage
  la retire des choix courants sans réécrire les anciennes affectations.
  Un remplacement est explicite et journalisé ; les anciens échanges sont
  reclassés, donc les répartitions historiques peuvent changer.

## Territoire et confidentialité

Les communes sont rapprochées à partir du référentiel local utilisé par
Territoire. Les contours ne couvrent que les intercommunalités configurées ;
les autres lieux restent visibles dans les listes s’ils sont identifiables.
Une structure non résolue reste dans le bilan. Une épingle précise ne remplace
pas une commune : elle exige une paire de coordonnées saisie et vérifiée
manuellement pour un établissement professionnel. Aucun géocodage externe n’est
appelé. N’utilisez pas les coordonnées du domicile d’un contact. Les champs
vides retirent une localisation précise lorsque l’option est active.

Les photos facultatives sont rattachées aux projets. Elles sont réencodées
en WebP sans métadonnées EXIF/GPS, puis stockées dans la base privée. Une
sauvegarde SQLite cohérente comprend donc aussi ces photos. Les téléchargements
sont protégés par le rôle administrateur, sans mise en cache. Les photos ne
sont ni dans les CSV ni dans la synthèse diffusée. Évitez les noms de personnes
ou les informations confidentielles dans les libellés de catégories.

## Résultats et diffusion

Le tableau de bord compte une seule fois chaque fiche ayant au moins un échange
dans la période. « Structures ayant sollicité » ne compte que les fiches ayant
une demande entrante. Une première sollicitation est la première demande datée
connue pour la fiche, et non la date de saisie.

Les trois CSV détaillés et le CSV descriptif sont destinés à un usage interne.
Le CSV descriptif comporte une ligne par projet ou échange sans projet. Ils suivent les
filtres et omettent les champs de contact, les notes et les localisations
précises. L’aide et les résultats peuvent malgré tout contenir des
informations sensibles que l’administrateur doit relire avant partage.
Préférez **Synthèse de diffusion → Imprimer** pour un bilan agrégé : elle
masque les petites cellules et ne comprend ni noms ni coordonnées.

Une autorisation distincte du module puis une permission par client sont
nécessaires pour la consultation MCP. Pour l’année en cours, l’administrateur
peut figer une seule synthèse, arrêtée à la fin du dernier mois complet, si
au moins cinq structures ont eu un échange. Le résultat ne permet ni filtre
d’entreprise ni changement de période ; les chiffres supplémentaires sont
masqués si leur population est trop faible. Ce même instantané est renvoyé
après la clôture de l’année. Pour une année terminée sans instantané, le
filtre entreprises existant reste disponible. Les résultats sont exprimés
en tranches, sans contacts, noms ni géographie fine. Le MCP ne peut pas
créer ou modifier un accompagnement.
