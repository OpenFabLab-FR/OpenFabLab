# Disponibilité des services WordPress

Le mode manuel reste prioritaire et fonctionne même si le NAS est arrêté. L’automatisme est **désactivé par défaut** ; configurez-le seulement avec le plugin et l’application 2.31, relais Normal opérationnel et catalogue renouvelé en moins de 15 minutes. Réglez la coupure de 5 à 60 min, puis une reprise de 5, 10 ou 15 min. Une connexion perdue pendant la reprise remet le délai à zéro.

Le signal provient d’un relevé signé, achevé côté OpenFabLab, après acquittement des résultats si nécessaire. Ni les sondes interactives, ni l’environnement Test, ni les appels de simple connectivité ne qualifient une reprise. Un catalogue Normal actualisé et des relevés réguliers sont également requis. Le catalogue ne peut pas être utilisé plus de 15 minutes dans le parcours public ; même si le délai de coupure est plus long, un catalogue périmé peut rendre les réservations indisponibles. L’évaluation se fait au prochain échange ou accès et via WP-Cron quand il s’exécute, pas à une seconde garantie.

En maintenance, les cinq shortcodes affichent une notice et l’API publique bloque avec un HTTP 503. Le site et les échanges techniques ne sont pas arrêtés. Les demandes antérieures restent soumises à leurs délais habituels : aucune place n’est confirmée par WordPress seul. Excluez du cache intégral les pages contenant ces shortcodes et les routes de l’API du plugin.

## Commande indépendante du NAS

En HTTPS, utilisez la route WordPress `/wp-json/openfablab/v1/service-availability` en GET (état) ou POST avec `{"manual":true}` ou `{"manual":false}`. Identifiez-vous comme compte WordPress possédant la capacité `openfablab_service_maintenance` ou comme administrateur `manage_options`. Pour une intégration, préférez un compte dédié et un mot de passe d’application WordPress avec cette capacité uniquement. Le secret du relais ne donne pas accès à la commande. Après un POST, vérifiez l’état effectif : éteindre le mode manuel ne désactive pas l’automatisme. Les changements manuels sont journalisés sans jeton ni secret.

[Royal MCP documente](https://royalplugins.com/support/royal-mcp/protocol-insights/) la découverte d’aptitudes WordPress et ses propres mécanismes d’extension. Une route REST privée ordinaire ne devient pas automatiquement un outil Royal MCP. La commande de secours REST ne dépend pas de Royal MCP ; aucune compatibilité directe n’est revendiquée sans configuration et essai isolé de l’adaptateur.
