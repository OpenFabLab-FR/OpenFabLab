"""Cumulative speaker associations for the existing volunteer list export."""


def associated_animations(db):
    # A cancelled animation retains its speakers for history only;
    # booking cancellations do not cancel the underlying animation.
    return dict(db.execute("""SELECT a.user_id, count(DISTINCT a.service_id)
        FROM animation_speakers a JOIN users u ON u.id=a.user_id
        JOIN fablab_services s ON s.id=a.service_id
        WHERE u.category='volunteer' AND s.service_type='animation'
        AND s.id NOT IN (SELECT service_id FROM animation_cancellations)
        GROUP BY a.user_id""").fetchall())
