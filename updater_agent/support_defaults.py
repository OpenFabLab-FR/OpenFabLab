"""Pinned V2.28 -> V2.29 initial taxonomy; no user-supplied policy."""
import unicodedata

TABLE='support_taxonomy'
COLUMNS=('key','kind','name','color','active','position','normalized')
USES=('support_structures','support_exchanges','support_projects','support_project_categories','support_exchange_categories','support_photos')
ORIGINAL={
    'type': [('business','Entreprise'),('association','Association'),('education','Établissement scolaire'),
             ('government','Collectivité'),('individual','Porteur de projet'),('other_type','Autre')],
    'channel': [('phone','Téléphone'),('mail','E-mail'),('openlab','OpenLab'),('appointment','Rendez-vous'),
                ('visit','Visite'),('remote','À distance'),('out_of_hours','Hors ouverture'),('other_channel','Autre')],
    'category': [('information','Renseignement'),('advice','Conseil technique'),('feasibility','Étude de faisabilité'),
                 ('prototype','Prototypage'),('model','Modélisation 3D'),('repair','Réparation'),
                 ('fabrication','Fabrication numérique'),('training','Formation'),
                 ('customization','Personnalisation'),('referral','Orientation vers un partenaire')],
}
REVISED={
    'type':ORIGINAL['type'],
    'channel':[row for row in ORIGINAL['channel'] if row[0] not in ('remote','visit','out_of_hours')],
    'category':[(key,'Orientation' if key=='referral' else name) for key,name in ORIGINAL['category']
                if key not in ('feasibility','model','customization')],
}


def rows(definition):
    def normalized(name):
        return ''.join(c for c in unicodedata.normalize('NFKD',name).casefold() if not unicodedata.combining(c))
    return sorted((key,kind,name,'#307b9a',1,i,normalized(name)) for kind,values in definition.items()
                  for i,(key,name) in enumerate(values))
