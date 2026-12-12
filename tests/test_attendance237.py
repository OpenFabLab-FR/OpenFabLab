"""Fictional 15-minute observations, without a relay or external data."""
from datetime import date, datetime, timedelta, timezone
import unittest

import app
from tests import test_app


class Attendance237(unittest.TestCase):
    def setUp(self):
        lab = self.lab = test_app.OpenFabLabTestCase()
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        ctx = lab.app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.db = app.get_database()
        self.day = date(2025, 12, 30)
        for key, _ in app.WEEKDAYS:
            for field in ("start", "end"):
                app.write_setting(self.db, f"openlab_attendance_{key}_{field}", "")
        self.db.commit()

    def test_empty_and_visitors_only(self):
        graph = app.build_day_attendance_graph
        self.assertIsNone(graph(self.db, self.day, [], []))
        v = [{"created_at": "2025-12-30T09:30:00+00:00"}] * 5
        day = graph(self.db, self.day, [], v)
        self.assertEqual(day["total_visitors"], 5)
        self.assertIsNone(day["peak"])
        self.assertEqual(day["bars"][0]["daily_height_percentage"], 0)
        self.assertEqual(day["arrivals_peak"]["average_visitors"], 5)

    def test_raw_ties_short_visits_and_display(self):
        start = datetime(2025, 12, 30, 12, tzinfo=timezone.utc)
        intervals = [(start, start+timedelta(minutes=30, seconds=2))]
        for decimals in (False, True):
            def chart(arrivals):
                return app.build_single_day_attendance_bars(
                    self.day, intervals, arrivals, 720, 765, decimals, timezone.utc)
            ref, other = chart([]), chart([start+timedelta(minutes=32)]*90)
            self.assertEqual(other["peak"]["start"], "12:00")
            bars = other["bars"]
            self.assertEqual([b["is_daily_peak"] for b in bars], [True, True, False])
            for key in ("daily_height_percentage", "daily_color", "is_daily_peak"):
                self.assertEqual([b[key] for b in bars], [b[key] for b in ref["bars"]])
            self.assertAlmostEqual(bars[-1]["daily_height_percentage"], 200/900)
            with self.lab.app.test_request_context():
                template = self.lab.app.jinja_env.get_template("_traffic236.html")
                out = str(template.module.series(other))
                self.assertIn("&lt;0,1" if decimals else "&lt;1", out)
                self.assertNotIn("combined", out)

    def test_period_exception_and_fixed_denominator(self):
        db = self.db
        db.execute("""INSERT INTO users(public_id,first_name,last_name,active,category,created_at,updated_at)
                      VALUES('6832','Adèle','Exemple',1,'user','2025-01-01','2025-01-01')""")
        uid = db.execute("SELECT id FROM users WHERE public_id='6832'").fetchone()[0]
        for day, hour in (('2025-12-23',13),('2025-12-30',19),('2025-12-31',14),('2026-01-01',15)):
            db.execute("INSERT INTO sessions(user_id,check_in,check_out,entry_method,exit_method) VALUES(?,?,?,'manual','manual')",
                       (uid, f"{day}T{hour}:00:00+00:00", f"{day}T{hour}:30:00+00:00"))
        db.execute("INSERT INTO visitors(created_at) VALUES('2025-12-16T13:03:00+00:00')")
        db.commit()
        def stats(y):
            return app.load_statistics(db, y)["openlab_attendance"]
        before = stats(2025)
        self.assertFalse(before["has_extras"])
        self.assertEqual([d["weekday"] for d in before["days"]], [1, 2])
        self.assertEqual(stats(2026)["record"]["users"]["date"], "2026-01-01")
        for field, value in (("start","14:15"),("end","15:00")):
            app.write_setting(db,"openlab_attendance_tuesday_"+field,value)
        db.commit()
        after = stats(2025)
        tuesday, wednesday = after["days"]
        self.assertTrue(after["has_extras"] and wednesday["extra_day"] and tuesday["extended"])
        self.assertEqual(tuesday["open_labs"], 3)
        self.assertTrue(tuesday["peak"]["outside"])
        self.assertAlmostEqual(tuesday["peak"]["average_users"], 1/3)
        self.assertAlmostEqual(tuesday["peak"]["weekly_height_percentage"], 100/3)
        self.assertEqual(tuesday["peak"]["daily_height_percentage"], 100)
        self.assertEqual(tuesday["peak"]["average_users"], before["days"][0]["peak"]["average_users"])
        self.assertEqual(after["record"]["arrivals"]["date"], "2025-12-16")
        self.assertEqual(after["record"]["users"]["date"], "2025-12-31")

    def test_open_session_at_midnight_confined_to_day(self):
        day = app.build_day_attendance_graph(self.db, self.day,
            [dict(check_in="2025-12-30T22:52:30+00:00", check_out=None)], [])
        self.assertEqual(day["end"], "24:00")
        self.assertAlmostEqual(day["peak"]["average_users"], .5)
