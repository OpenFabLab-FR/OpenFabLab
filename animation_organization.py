"""Private logistics; deliberately not part of any public animation projection."""
import re
import secrets
import unicodedata


def snapshot(db, service_id):
    if not db.execute("SELECT 1 FROM fablab_services WHERE id=? AND service_type='animation'",(service_id,)).fetchone():
        raise LookupError('Animation introuvable.')
    row=db.execute('SELECT notes,revision FROM animation_organization WHERE service_id=?',(service_id,)).fetchone()
    speakers=[dict(member) for member in db.execute("""SELECT s.user_id, u.public_id, u.first_name, u.last_name, s.external_name
        FROM animation_speakers s LEFT JOIN users u ON u.id=s.user_id WHERE s.service_id=? ORDER BY s.position""",(service_id,))]
    return {'notes':row['notes'] if row else '', 'revision':row['revision'] if row else '', 'speakers':speakers}


def notes(value):
    if not isinstance(value,str):
        raise ValueError('Les notes doivent être saisies sous forme de texte.')
    value=value.replace('\r\n','\n').replace('\r','\n').strip()
    if len(value)>6000 or any(unicodedata.category(c).startswith('C') and c not in '\n\t' for c in value):
        raise ValueError('Les notes sont limitées à 6 000 caractères de texte.')
    return value


def speakers(db, codes, external):
    code_list=list(dict.fromkeys(filter(None,re.split(r'[;,\s]+',codes.strip()))))
    names=list(dict.fromkeys(' '.join(name.split()) for name in external.splitlines() if name.strip()))
    if len(code_list)+len(names)>20:
        raise ValueError('Vous pouvez associer jusqu’à 20 intervenants.')
    result=[]
    for key in code_list:
        row=db.execute('SELECT id FROM users WHERE public_id=?',(key,)).fetchone() if re.fullmatch(r'[0-9]{4}',key) else None
        if not row:
            raise ValueError('Vérifiez les identifiants des fiches usagers (quatre chiffres par intervenant).')
        result.append((row[0],None))
    for value in names:
        if len(value)>120 or any(unicodedata.category(c).startswith('C') for c in value):
            raise ValueError('Chaque nom d’intervenant extérieur est limité à 120 caractères.')
        result.append((None,value))
    return result


def state(db, service_id):
    record=snapshot(db,service_id)
    return {'notes':record['notes'],'revision':record['revision'],
            'speakers':[[item['user_id'],item['external_name']] for item in record['speakers']]}


def save(db, service_id, content, people, expected):
    """Business revision separate from public bookings and schedule."""
    if not db.in_transaction:
        raise RuntimeError('Une transaction est nécessaire.')
    current=state(db,service_id)
    if current['revision']!=expected:
        raise ValueError('L’organisation interne a changé. Rechargez la fiche avant de réessayer.')
    if current['notes']==content and current['speakers']==[list(item) for item in people]:
        return current
    revision=secrets.token_hex(16)
    db.execute("""INSERT INTO animation_organization VALUES(?,?,?)
        ON CONFLICT(service_id) DO UPDATE SET notes=excluded.notes,revision=excluded.revision""",(service_id,content,revision))
    db.execute('DELETE FROM animation_speakers WHERE service_id=?',(service_id,))
    db.executemany('INSERT INTO animation_speakers VALUES(?,?,?,?)',
                   [(service_id,i,key,name) for i,(key,name) in enumerate(people)])
    return state(db,service_id)


def form(db,service_id=None):
    result={'internal_notes':'','internal_codes':'','internal_external':'','internal_revision':'','internal_names':[]}
    if service_id is None:return result
    current=snapshot(db,service_id)
    result.update(internal_notes=current['notes'],internal_revision=current['revision'],
        internal_codes=', '.join(row['public_id'] for row in current['speakers'] if row['public_id']),
        internal_external='\n'.join(row['external_name'] for row in current['speakers'] if row['external_name']),
        internal_names=[row['first_name']+' '+row['last_name'] for row in current['speakers'] if row['user_id']])
    return result


def speaker_choice(row):
    from i18n import t
    return dict(code=row['public_id'],name=f"{row['first_name']} {row['last_name']}",
                detail=t(row['directory_category'] or 'Usager'))


def current_choices(db,codes):
    keys=list(dict.fromkeys(filter(None,re.split(r'[;,\s]+',codes[:140]))))[:20]
    matches={}
    if keys:
        rows=db.execute("""SELECT u.public_id,u.first_name,u.last_name,c.name AS directory_category
            FROM users u LEFT JOIN user_categories c ON c.category_key=u.category
            WHERE u.public_id IN ("""+','.join('?'*len(keys))+')',keys)
        matches={row['public_id']:speaker_choice(row) for row in rows}
    return [matches[key] for key in keys if key in matches]
