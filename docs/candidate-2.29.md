# Candidate privée OpenFabLab 2.29

**Candidate privée.** La version publique de référence reste la 2.27.
Sur un NAS avec un échec OTA préservé de la V2.28, suivez le guide de
la candidate et attendez la confirmation de la préparation DSM avant tout
import. Le parcours des conteneurs n’a pas été exécuté sur un Synology réel.

## Mise à jour : ce qui a changé

L’agent 1.2 a arrêté la V2.28 alors que le nouveau service répondait. Les contrôles
ont identifié quatre compteurs techniques expirés, puis un réglage neutre créé
au démarrage. L’agent 1.3 vérifie les échéances des clés techniques une par une ;
une clé encore valide, une réservation, un reçu du relais ou un fichier privé
manquant ne sont pas des expirations autorisées. Le schéma SQLite 33 initialise
les nouveaux réglages avant démarrage sans écraser un choix explicite.

L’agent 1.2 refuse intentionnellement le manifeste V2.29 avant extraction. Le
protocole de la connexion locale authentifiée reste inchangé. L’agent doit
être mis à niveau séparément ; une mise à jour de l’application ne le remplace pas.
Sur une V2.28 rétablie après cet incident, une vérification opérateur identifiera
le service en cours et sauvegardera son état actuel. L’ancien échec reste
visible ; la migration 31 → 32 n’est pas rejouée. Une divergence non expliquée
impose une revue avant toute installation, sans effacement de verrou ni
restauration automatique.

## Réservations et Accompagnements

- Un mineur seul peut demander une place en liste d’attente si son responsable
  éligible est déjà confirmé sur la même animation et le même créneau. Le
  groupe confirmé n’est pas modifié. Si le lien ou la réservation du responsable
  ne permet plus l’accompagnement, aucune promotion n’est accordée sur cette base.
- Le rattachement historique reste nominatif, explicite et journalisé. Un
  dépassement de quota n’annule pas une réservation existante. Les nouvelles
  réservations ordinaires continuent de respecter le quota.
- Les [Accompagnements](accompagnements.md) mettent en avant quatre indicateurs,
  le bilan descriptif et la saisie rapide. Le Résumé offre des raccourcis
  seulement à un administrateur autorisé. Le suivi des réservations conserve
  ses filtres et les états calculés par le moteur de réservation.
