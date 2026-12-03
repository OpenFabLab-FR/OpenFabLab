# Préparation de la V2.28 privée

Référence publique : application et plugin **2.27**. Cible privée :
application et plugin **2.28**, agent OTA **1.2**, schéma SQLite **32**.

## Réservations et relais

Le protocole 4 construit le catalogue depuis les animations et leurs créneaux.
Il n’a pas besoin d’empiler des commandes historiques `upsert` ou `delete`.
La V2.28 conserve les anciennes lignes ; elle ne les rejoue ni ne les purge.
Les chemins historiques de confirmation ne sont pas retirés. Une suppression
explicite d’animation continue de traiter ses dépendances.

Le diagnostic distingue la file active observée, les acquittements, les
incidents de transport, les refus métier et les résultats techniques identifiés.
Motif non attesté ne signifie ni incident ni refus métier. Le compteur distant
`failed` n’offre pas à lui seul cette distinction. Les catégories locales sont
conservées sur la fenêtre de diagnostic de 24 heures ; elles ne recopient pas
les données privées des demandes.

Le quota des réservations actives est facultatif. Il s’applique à chaque
participant identifié, pas au compte qui réserve pour la famille. Une
réservation compte jusqu’à la fin du créneau ou de l’animation. Les réservations
existantes ne sont jamais annulées en cas de dépassement. La liste d’attente
peut être incluse ; sinon, les offres encore valides comptent comme des places
retenues. Une promotion bloquée ne déplace ni ne supprime le groupe en attente.
Pour appliquer le quota à toute nouvelle réservation publique, activez en
plus l’obligation d’identification du compte. Aucun rapprochement automatique
des réservations sans compte par e-mail ou téléphone n’est effectué.

## Administration et MCP

- Le tableau de bord distingue créations de réservations, confirmation et
  occupation réelle. Il ne reconstitue pas de solde historique.
- La checklist et ses modèles restent privés. Appliquer un modèle crée une copie.
- Les bilans de bénévolat distinguent présence, durée et association comme
  intervenant. Ils ne déduisent pas des heures de bénévolat.
- La modification MCP des fiches ressources est distincte de la disponibilité.
  Seules les présentations déjà publiques peuvent être modifiées ; une
  approbation est obligatoire et la photo ne change pas.
- Le transport MCP reste sans flux SSE. Une reconnexion du client peut être
  nécessaire après une modification de permissions. La vérification serveur
  s’applique immédiatement à chaque appel. Voir [transport MCP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
  et [notifications de liste d’outils](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
- [Accompagnements](accompagnements.md) reste un module séparé de la fréquentation.

## Mise à jour et retour arrière

Le manifeste vise SQLite 29 à 31 ; le parcours principal est **2.27 / 31 → 2.28 / 32**.
La qualification exacte du ZIP et de la restauration est un préalable à sa
livraison. N’installez pas un état de travail. Ne modifiez jamais
`PRAGMA user_version` pour contourner les contrôles.

Conservez une sauvegarde indépendante et l’image précédente. Après un
déploiement qualifié, contrôlez `UPDATE_SUCCESS`, PRE/POST, la version
affichée, les réglages, les réservations et le relais. Ne démarrez jamais la
V2.27 sur une base 32 ; ne restaurez pas la PRE après de nouvelles écritures
sans sauvegarder et analyser l’état courant.
