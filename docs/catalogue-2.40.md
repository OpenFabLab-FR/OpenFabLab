# Connecteur MCP · complément 2.40 stable

[Guide de connexion et permissions](mcp.md) · [66 outils précédents](catalogue-2.38.md)

Le catalogue complet contient 73 outils et 70 permissions. L’assistant découvre seulement les outils autorisés par ses droits et les modules actifs. Il n’y a pas de modification des clients, jetons ou choix d’approbation existants. Les sept nouveaux droits sont désactivés pour chaque client tant qu’un administrateur ne les coche pas dans Réglages → Intégrations → Connecteur MCP.

| Outil | Nouveau droit | Autres droits nécessaires |
|---|---|---|
| `animation_cancel` | `animations.cancel` | `animations.read`, `animations.capacity` |
| `animation_reschedule` | `animations.reschedule` | `animations.read`, `animations.create` |
| `animation_cancellation_draft` (lecture) | `animations.notice.read` | `animations.read` |
| `loan_return` | `loans.return` | `loans.read`, et `billing.read` pour un contrat |
| `loan_receipt` (lecture) | `loans.receipts.read` | mêmes droits de lecture du prêt |
| `billing_payment_record` | `billing.payments.record` | `billing.read` |
| `billing_quote_status` | `billing.quotes.edit` | `billing.read` |

## Avant toute écriture

1. Rechercher la cible avec `animations_list` et `animation_details`, `loans_list` ou `billing_records`. Si plusieurs éléments correspondent, demander lequel. Ne jamais déduire une remise, un paiement ou une signature d’une échéance.
2. Appeler l’outil d’écriture avec une nouvelle `request_key`, les `fields` et, pour une animation, `animation_id`. Omettre `confirm` et `revision`. Le résultat `preview` indique l’effet prévu, la révision opaque et `approval_required`. L’aperçu est journalisé mais ne crée ni opération à approuver, ni changement métier, ni notification.
3. Vérifier la cible, la date et les effets. Uniquement sur instruction explicite, reprendre les mêmes arguments et ajouter `"confirm": true` et la `revision` reçue. Cette révision lie le client, la clé, les champs, la cible, l’état vérifié et le mode d’approbation. Elle ne constitue pas une preuve d’une action physique ou financière.
4. Si `pending`, attendre le choix de l’administrateur dans **Résumé → Historique MCP**. Ne pas annoncer une réussite. Les cinq approbations sont distinctes et activées par défaut. Les désactiver ne confère pas les permissions d’écriture. Les contrôles sont refaits lors de la décision. Une proposition dont la cible a changé doit être refusée puis préparée de nouveau.
5. Pour relire la décision ou après une coupure, rejouer **la confirmation identique**, clé et révision incluses. Le reçu déjà enregistré est renvoyé. Ne jamais créer une autre clé pour « réessayer » une action incertaine. Pour une nouvelle intention, reprendre à l’étape 1. Les reçus suivent la politique de rétention de l’historique ; une fois expurgés, seul le statut peut subsister.

Les deux lectures de ce complément n’utilisent ni clé ni confirmation. Les notifications techniques des écritures suivent les préférences Discord existantes, sans arguments, contacts, montants ni motif. Une notification ne valide pas la réalité d’un encaissement ou d’un retour.

## Séances

- `animation_cancel` ferme toute la séance et ses créneaux, pas l’inscription d’une personne. Exemple d’aperçu fictif : `{"animation_id":42,"request_key":"seance42-fermeture","fields":{}}`. Champ facultatif `reason` : motif interne, maximum 500 caractères. L’historique, les confirmations, l’attente et les pointages sont conservés. Une séance déjà visible reste signalée annulée ; aucune inscription ou promotion ne doit suivre.
- `animation_reschedule` ne s’applique qu’à une séance annulée. Avec `{"mode":"undated"}`, le report est enregistré sans inventer de date. Avec `{"mode":"dated","service_date":"2027-02-12","start_time":"14:00","end_time":"16:00"}`, il crée un brouillon lié, non publié, sans transfert. Heures locales, jour distinct. Les chevauchements sont signalés ; un doublon exact est refusé. L’identifiant de la nouvelle séance se trouve dans `new_animation_id`.
- `animation_cancellation_draft` reçoit `animation_id` et éventuellement `mode` : `none` (défaut), `later` (report envisagé) ou `date` avec `report_id` d’une séance liée, datée et non annulée. Ne choisir cette dernière option que si la date est confirmée. L’outil reconstitue le brouillon de Gestion, pas un texte modifié dans un navigateur. Il retourne objet, corps, nombre de contacts uniques, personnes couvertes par statut et nombre d’adresses manquantes. Les contacts familiaux sont dédoublonnés ; les demandes de test, retraits et offres déjà expirées à l’annulation sont exclus. Aucune adresse ni liste nominative. Les adresses restent dans la fiche de Gestion pour copie individuelle. Aucune messagerie déclenchée.

## Matériel et facturation

- Prêt : reprendre exactement `kind` (`booking` ou `contract`), `key` **chaîne** et `resource_uuid` de `loans_list`. Dans `fields` pour l’écriture, à la racine pour le reçu. Une remise effective doit précéder le retour. Le serveur date le retour ; la lecture restitue la remise et le retour, sans emprunteur. Pas de pilotage physique ni de changement de l’état de maintenance.
- Encaissement : `fields` contient `record_id`, `invoice_number`, `amount_cents` (entier strictement positif, euros exprimés en centimes) et `paid_at` (instant réel ISO 8601 avec décalage, par exemple `2026-03-18T14:35:00+01:00`). Ni montant approché, ni heure inventée. L’aperçu indique l’instant UTC et l’heure locale. Seule une facture existante, envoyée, non réglée et à règlement intégral convient. Ni partiel, ni trop-perçu, ni création ou envoi de facture. Contrôler ensuite dans `billing_records`, axe `payment`.
- Devis : `fields` contient `record_id`, `quote_number` et `action` : `signed` (signature déjà obtenue, aucune signature produite), `unsigned` (retirer la validation), `cancelled` (annuler), `reopen` (réouvrir en conservant la validation antérieure). Un dossier déjà facturé est refusé ; après remise du matériel, ni annulation ni retrait de validation par MCP. Pas d’état « envoyé » ou « refusé » pour un devis.

Ces écritures ne proposent pas d’annulation technique générique. Pour corriger un devis, utiliser une transition métier admissible avec nouvel aperçu. Pour un paiement erroné, contrôler le dossier dans Gestion avant tout retrait du règlement. Ni réouverture d’une séance annulée, ni remise fictive d’un prêt déjà rendu, ni suppression automatique pour corriger l’historique.
