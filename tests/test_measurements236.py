import unittest
from datetime import datetime, date, timedelta, timezone
from app import build_single_day_attendance_bars, demographic_age


class Measurements(unittest.TestCase):
    def test_separate_series(self):
        t = datetime(2026,1,1,22,tzinfo=timezone.utc)
        def at(minutes): return t+timedelta(minutes=minutes)
        def graph(intervals):
            return build_single_day_attendance_bars(t.date(), intervals,
                [at(0),at(3),at(5),at(15)],1320,1350,True,timezone.utc)
        # 2 x 5 minutes, separated: 10/15; 2 x 15 simultaneously: 30/15.
        a=graph([(t,at(5)),(at(10),at(15))])
        self.assertAlmostEqual(a['peak']['average_users'],2/3)
        self.assertNotIn('average_people',a['peak'])
        b=graph([(t,at(15)),(t,at(20))])
        self.assertEqual(b['peak']['average_users'],2)
        self.assertAlmostEqual(b['bars'][1]['average_users'],1/3)
        self.assertEqual([x['average_visitors'] for x in b['bars']],[3,1])
        self.assertIsNone(graph([])['peak'])
        self.assertIsNotNone(graph([(t,at(0.1))])['peak'])

    def test_age(self):
        ref=date(2026,12,12)
        for day,year,result in [('2008-12-13',2008,(17,'exact')),('2008-12-12',2008,(18,'exact')),
                                (None,2008,(18,'estimated')),(None,None,(None,'unknown'))]:
            self.assertEqual(demographic_age(dict(birth_date=day,birth_year=year),ref),result)
