"""Staff-only, bounded participant search. Never used by public booking routes."""
import re
import unicodedata


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(value or '')).casefold()
                   if not unicodedata.combining(c))


def directory_matches(db,query,*,include_inactive=False,limit=26):
    """Search the staff directory; callers project only the fields they need."""
    query=str(query or '').strip()[:80]
    if not query:return []
    db.create_function('participant_search_key',1,normalized,deterministic=True)
    terms=normalized(query).split()
    if not terms:return []
    field="participant_search_key(u.first_name || ' ' || u.last_name || ' ' || u.public_id)"
    return db.execute("""SELECT u.*, c.name AS directory_category FROM users u
        LEFT JOIN user_categories c ON c.category_key=u.category WHERE (? OR u.active=1) AND """
        +' AND '.join(f'instr({field}, ?) > 0' for _ in terms)
        +""" ORDER BY participant_search_key(u.first_name),participant_search_key(u.last_name),u.id LIMIT ?""",
        [include_inactive,*terms,limit]).fetchall()


def search_users(db,query):
    rows=directory_matches(db,query)
    return dict(users=[{key:row[key] for key in ('id','public_id','first_name','last_name')} for row in rows[:25]],
                more=len(rows)>25)


def register(application,a):
    from flask import Blueprint,jsonify,request
    from evolution_routes import require_team
    bp=Blueprint('participant_search',__name__)
    @bp.get('/admin/api/participants')
    def search():
        require_team()
        response=jsonify(search_users(a.get_database(),request.args.get('q','')))
        response.headers['Cache-Control']='private, no-store'
        response.headers['X-Robots-Tag']='noindex, nofollow'
        return response
    application.register_blueprint(bp)
