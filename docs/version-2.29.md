# OpenFabLab 2.29

## Accompagnements et organisation

- Enregistrez un échange depuis le Résumé ou retrouvez directement les
  structures suivies. Un projet n’est pas obligatoire pour consigner un accompagnement.
- Les quatre indicateurs, le bilan et le suivi des réservations restent
  accessibles selon les permissions des modules. Les affichages des
  inscriptions et de la borne ont été améliorés.

## Réservations

- Un membre non autonome peut être ajouté seul en liste d’attente si un
  responsable éligible a déjà une réservation confirmée pour la même
  animation et le même créneau. Le responsable conserve sa place.
- L’administrateur peut confirmer au-delà de la capacité en cochant
  explicitement la dérogation. L’action est journalisée ; le rattachement,
  les quotas et l’intégrité du groupe restent vérifiés. Les autres
  inscriptions ne peuvent pas dépasser la capacité.

## Compatibilité et sauvegardes

Application **2.29**, WordPress Reservations **2.29**, SQLite **33**,
agent OTA **1.3** séparé (protocole local **1**). Suivez le [guide de mise à
jour](upgrade.md) : depuis 2.27 avec agent 1.2, remplacez d’abord l’agent.
Gardez une sauvegarde indépendante ainsi que les copies PRE et POST. Ne
redémarrez pas un ancien runtime sur une base migrée et ne restaurez pas une
copie antérieure sans décider du sort des écritures intervenues depuis.
