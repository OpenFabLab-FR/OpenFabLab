"""Use explicit historical categories and actual associations, not inferred work."""
MIN_GROUP = 3


def report(db, period, person_id=None):
    from activity_metrics import window
    before, after = window(db,*period)
    if person_id is not None and not db.execute("SELECT 1 FROM users WHERE id=? AND category='volunteer'",(person_id,)).fetchone():
        raise LookupError('Bénévole introuvable.')
    condition=' AND statistical_user_key=(SELECT statistics_key FROM users WHERE id=?)' if person_id is not None else ''
    sessions=db.execute("""SELECT count(DISTINCT statistical_user_key) AS people,count(*) AS visits,
        COALESCE(SUM(CASE WHEN check_out IS NOT NULL THEN MAX(0,unixepoch(check_out)-unixepoch(check_in)) ELSE 0 END),0) AS seconds
        FROM sessions WHERE statistical_category='volunteer' AND check_in>=? AND check_in<?""" + condition,
        (before,after,*((person_id,) if person_id is not None else ()))).fetchone()
    speakers=db.execute("""SELECT COUNT(DISTINCT a.user_id),COUNT(*),COUNT(DISTINCT a.service_id)
        FROM animation_speakers a JOIN users u ON u.id=a.user_id JOIN fablab_services s ON s.id=a.service_id
        WHERE u.category='volunteer' AND s.service_type='animation' AND s.service_date BETWEEN ? AND ?"""
        + (' AND a.user_id=?' if person_id is not None else ''),
        (*period,*((person_id,) if person_id is not None else ()))).fetchone()
    visible=lambda count: person_id is not None or not 0<count<MIN_GROUP
    return dict(visits=sessions['visits'] if visible(sessions['people']) else None,
                minutes=round(sessions['seconds']/60) if visible(sessions['people']) else None,
                animations=speakers[2] if visible(speakers[0]) else None,
                associations=speakers[1] if visible(speakers[0]) else None)
