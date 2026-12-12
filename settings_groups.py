"""Presentation registry; existing settings endpoints and preferences remain."""
from flask import url_for
GROUPS=[
 ('structure','Structure et identité','admin_settings_structure',{'admin_settings_structure','admin_territory_configuration'}),
 ('kiosk','Accueil et borne','admin_settings_kiosk',{'admin_settings_kiosk','admin_settings_display'}),
 ('activities','Calendrier et activités','v215.calendar_settings',{'v215.calendar_settings','admin_settings_tariffs'}),
 ('resources','Ressources et maintenance','resource_portal.settings',{'resource_portal.settings'}),
 ('communication','Communication','admin_notifications',{'admin_notifications','reservation_emails.settings'}),
 ('wordpress','Intégrations','v215.wordpress_settings',{'v215.wordpress_settings','admin_settings_reservations','evolution.integrations','mcp_admin.settings','mcp_admin.history'}),
 ('users','Usagers et permissions','evolution.users_settings',{'evolution.users_settings','online_admin.settings','data_collection.settings'}),
 ('system','Système et sauvegardes','v215.updates',{'v215.updates','admin_settings_data'}),
]

def navigation(endpoint):
    return [dict(key=key,label=label,url=url_for(target),active=endpoint in endpoints) for key,label,target,endpoints in GROUPS]

def secondary(endpoint):
    for key,_,_,endpoints in GROUPS:
        if endpoint not in endpoints:continue
        choices={
          'structure':[('admin_settings_structure','Structure et identité'),('admin_territory_configuration','Territoires')],
          'kiosk':[('admin_settings_kiosk','Borne et sécurité'),('admin_settings_display','Apparence et affichage')],
          'activities':[('v215.calendar_settings','Calendrier et inscriptions'),('admin_settings_tariffs','Tarifs de facturation')],
          'wordpress':[('v215.wordpress_settings','WordPress'),('mcp_admin.settings','Connecteur MCP'),('mcp_admin.history','Historique MCP')],
          'users':[('evolution.users_settings','Comptes et catégories'),('data_collection.settings','Informations collectées'),('admin_settings_kiosk','Codes d’accès à l’administration'),('online_admin.settings','Comptes en ligne')],
          'system':[('v215.updates','Mises à jour'),('admin_settings_data','Santé, sauvegardes et données')],
        }.get(key,[])
        return [dict(label=label,url=url_for(target)+('#sensitive-access' if key=='users' and target=='admin_settings_kiosk' else ''),active=endpoint==target) for target,label in choices]
    return []

# Static metadata only. The endpoint must belong to GROUPS; never read values.
SEARCH_SETTINGS = (
    # endpoint, anchor, title, section, synonyms, required module
    ('v215.wordpress_settings','waitlist-wp','Règles par défaut des listes d’attente','Règles par défaut',
     "liste d'attente quantité de places en attente nombre maximal en liste limite inscriptions waitlist", 'activities'),
    ('v215.wordpress_settings','confirmation-wp','Délai pour accepter une place libérée','Confirmation et liste d’attente',
     "liste d'attente délai de confirmation proposition", 'activities'),
    ('v215.calendar_settings','booking-quota-heading','Quota de réservations actives','',
     "liste d'attente maximum réservations par participant", 'activities'),
    ('v215.wordpress_settings','defaults-wp','Âge minimum','Règles par défaut','clôture inscriptions', 'activities'),
    ('v215.wordpress_settings','account-required','Compte OpenFabLab obligatoire pour réserver une animation','Confirmation et liste d’attente','compte obligatoire téléphone','activities'),
    ('v215.wordpress_settings','reservations','Réservations publiques','','connexion wordpress synchronisation','activities'),
    ('v215.wordpress_settings','openlab-public-settings','Programme des OpenLab','','publication wordpress','activities'),
    ('v215.calendar_settings','weekly-hours','Horaires habituels des OpenLab','','horaires openlab ouverture fermeture','activities'),
    ('v214.openings','','Horaires exceptionnels','','fermetures exceptions','activities'),
    ('v215.calendar_settings','calendar-range','Plage affichée dans le calendrier','','plage du calendrier', 'activities'),
    ('admin_settings_tariffs','tarifs-facturation','Tarifs de facturation','','prix tarifs','billing'),
    ('admin_settings_structure','structure-id','Identité de la structure','','nom adresse',None),
    ('admin_settings_structure','logo-settings','Logos : quatre usages indépendants','','logo en-tête',None),
    ('admin_settings_structure','complementary-resources','Modèle privé du badge','','badge signature',None),
    ('admin_settings_structure','modules-ofl','Modules','','activation désactivation',None),
    ('admin_settings_display','affichage','Apparence et affichage','','thème ambiance noël automne christmas autumn',None),
    ('admin_settings_kiosk','sound-settings','Retour sonore','','sons de la borne volume sonore',None),
    ('admin_settings_kiosk','voice-settings','Annonces vocales','','voix',None),
    ('admin_settings_kiosk','borne-et-horaires','Maintenir l’écran actif sur la borne','','mise en veille',None),
    ('admin_settings_kiosk','options214','Langues de la borne','','langue',None),
    ('resource_portal.settings','resource-display-settings','Gestion et suivi des ressources','','maintenance nom public', 'resources'),
    ('resource_portal.settings','public-qr','Fiches QR et tutoriels publics','','fiche qr signalement de problème','resources'),
    ('admin_notifications','discord-webhook','Webhook du salon compteur','','discord webhook',None),
    ('admin_notifications','smtp-settings','E-mails SMTP','','e-mail de bienvenue serveur messagerie',None),
    ('admin_notifications','options214','Rappels et calendriers','','rappel des animations', 'activities'),
    ('evolution.users_settings','ages-autonomie-familles','Âges, autonomie et familles','','famille responsable enfant', 'users'),
    ('online_admin.settings','access-title','Comptes en ligne','','accès usager', 'users'),
    ('mcp_admin.settings','diagnostic-mcp','Connecteur MCP','','jeton diagnostic',None),
    ('mcp_admin.history','','Historique MCP','','approbations',None),
    ('admin_settings_data','donnees-sauvegardes','Conservation des données','','rétention',None),
    ('admin_settings_data','manual-backups','Exports et sauvegardes manuelles','','sauvegarde privée copie test',None),
    ('admin_settings_data','sauvegarde-automatique','Sauvegarde automatique','','planifiée',None),
    ('v215.updates','ota-update','Système et mises à jour','','mise à jour ota',None),
)


def search_settings(query, modules):
    from admin_search import folded
    from i18n import t
    import re

    def normalize(text):
        return ' '.join(re.findall(r'[^\W_]+',folded(text)))

    terms = normalize(query)
    if not terms:
        return []
    def score(label, aliases):
        names = {normalize(label),normalize(t(label))}
        if terms in names:
            return 0
        if any(terms in name for name in names):
            return 1
        corpus = ' '.join((*names,normalize(aliases)))
        if all(word in corpus for word in terms.split()):
            return 2
        return None

    hits = []
    groups = {target:(label,main) for _,label,main,targets in GROUPS for target in targets}
    groups['v214.openings'] = groups['v215.calendar_settings']
    for endpoint,anchor,label,section,aliases,module in SEARCH_SETTINGS:
        if module and not modules.get(module):
            continue
        rank = score(label,aliases)
        if rank is None:
            continue
        group,main = groups[endpoint]
        trail = [t('Réglages'),t(group)]
        for tab in secondary(endpoint):
            if tab['active'] and t(tab['label']) not in trail:
                trail.append(t(tab['label']))
        if section:
            trail.append(t(section))
        link = url_for(endpoint, _anchor=anchor or None)
        hits.append((rank,dict(title=t(label), detail=' → '.join(trail),url=link)))
    items = [item for _,item in sorted(hits,key=lambda hit: hit[0])]
    for key,label,endpoint,_ in GROUPS:
        if key in ('activities','resources','users') and not modules.get(key):
            continue
        if score(label,'') is not None and not any(i['url'].split('#')[0]==url_for(endpoint) for i in items):
            items.append(dict(title=t(label),detail=t('Réglages'),url=url_for(endpoint)))
    return items[:8]
