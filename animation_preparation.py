"""Private animation checklist. No booking or public catalogue writes."""
import hashlib
import json
import sqlite3


MAX_TASKS = 60
MAX_TEMPLATES = 40


def version(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


def clean(value, limit=160):
    value = ' '.join(value.split())
    if not value or len(value) > limit:
        raise ValueError('Renseignez un intitulé non vide qui respecte la longueur indiquée.')
    return value


def state(db, service):
    rows = [tuple(row) for row in db.execute(
        'SELECT label,complete FROM animation_preparation WHERE service_id=? ORDER BY position', (service,))]
    return {'tasks': rows, 'checked': sum(complete for _, complete in rows), 'revision': version(rows)}


def templates(db):
    return [dict(id=key, name=name, tasks=tasks, revision=version((name,tasks)))
            for key, name, tasks in db.execute(
                'SELECT id,name,tasks FROM animation_preparation_templates ORDER BY name COLLATE NOCASE,id')]


def _validate_template(db, key, revision):
    row = db.execute('SELECT name,tasks FROM animation_preparation_templates WHERE id=?', (key,)).fetchone()
    if not row or version(tuple(row)) != revision:
        raise ValueError('Ce modèle a changé. Rechargez la page pour voir la version actuelle.')
    return row


def save_template(db, form):
    action = form.get('action')
    if action not in ('add', 'save', 'remove'):
        raise ValueError('Action inconnue.')
    key = form.get('key')
    if action != 'add':
        _validate_template(db,key,form.get('revision'))
    if action == 'remove':
        db.execute('DELETE FROM animation_preparation_templates WHERE id=?',(key,))
        return
    name = clean(form.get('name',''),80)
    tasks = [clean(line) for line in form.get('tasks','').splitlines() if line.strip()]
    if not 1 <= len(tasks) <= MAX_TASKS:
        raise ValueError('Indiquez de 1 à 60 tâches.')
    try:
        if action == 'add':
            if db.execute('SELECT COUNT(*) FROM animation_preparation_templates').fetchone()[0] >= MAX_TEMPLATES:
                raise ValueError('Vous pouvez enregistrer jusqu’à 40 modèles.')
            db.execute('INSERT INTO animation_preparation_templates(name,tasks) VALUES(?,?)',(name,'\n'.join(tasks)))
        else:
            db.execute('UPDATE animation_preparation_templates SET name=?,tasks=? WHERE id=?',
                       (name,'\n'.join(tasks),key))
    except sqlite3.IntegrityError as exc:
        raise ValueError('Un modèle porte déjà ce nom.') from exc


def update(db, service, form):
    current = state(db, service)
    if current['revision'] != form.get('revision'):
        raise ValueError('La checklist a changé. Rechargez la page avant de la modifier.')
    tasks = current['tasks']
    action = form.get('action')
    if action == 'add':
        tasks.append((clean(form.get('label','')),0))
    elif action == 'apply':
        row = _validate_template(db,form.get('template'),form.get('template_revision'))
        tasks.extend((label,0) for label in row['tasks'].splitlines())
    else:
        position = int(form.get('position','-1'))
        if not 0 <= position < len(tasks):
            raise ValueError('Cette tâche est introuvable.')
        label, complete = tasks[position]
        if action == 'save':
            tasks[position] = (clean(form.get('label','')),complete)
        elif action == 'toggle':
            tasks[position] = (label,1-complete)
        elif action == 'remove':
            tasks.pop(position)
        elif action in ('up','down'):
            other = position + (-1 if action == 'up' else 1)
            if 0 <= other < len(tasks):
                tasks[position], tasks[other] = tasks[other], tasks[position]
        else:
            raise ValueError('Action inconnue.')
    if len(tasks) > MAX_TASKS:
        raise ValueError('Une animation peut comporter jusqu’à 60 tâches de préparation.')
    db.execute('DELETE FROM animation_preparation WHERE service_id=?',(service,))
    db.executemany('INSERT INTO animation_preparation VALUES(?,?,?,?)',
        ((service, index, label, complete) for index,(label,complete) in enumerate(tasks)))
