import json
import unittest
from tests import test_families as fixtures


class ProgrammeTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.FamilyTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db,self.client=self.f.db,self.f.client
        self.original=self.f.service
        self.f.f.login_admin()

    def post(self, route, data):
        page=self.client.get(route)
        self.assertEqual(page.status_code,200)
        with self.client.session_transaction() as session:
            token=session['evolution_csrf']
        return self.client.post(route,data={'evolution_csrf':token,**data})

    def test_duplicate_is_a_draft_without_participants(self):
        self.f.book([self.f.a])
        route=f'/admin/animations/{self.original}/dupliquer'
        page=self.client.get(route).get_data(as_text=True)
        self.assertIn('name="service_date" value=""',page)
        original=self.db.execute('SELECT * FROM fablab_services WHERE id=?',(self.original,)).fetchone()
        self.assertEqual(self.post(route,dict(service_date=original['service_date'],start_time='14:00',end_time='16:00')).status_code,200)
        result=self.post(route,dict(service_date='2099-10-12',start_time='14:00',end_time='16:00'))
        self.assertEqual(result.status_code,302,result.get_data(as_text=True)[:500])
        new=int(result.location.split('/')[-2])
        self.assertNotEqual(new,self.original)
        self.assertEqual(self.db.execute('SELECT count(*) FROM animation_bookings WHERE service_id=?',(new,)).fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM family_booking_groups WHERE service_id=?',(new,)).fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT enabled FROM animation_reservation_config WHERE service_id=?',(new,)).fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM animation_bookings WHERE service_id=?',(self.original,)).fetchone()[0],1)
        self.assertTrue(result.location.endswith('/modifier'))

    def test_preview_and_exports_do_not_publish_or_export_participants(self):
        self.f.book([self.f.a])
        self.db.execute("UPDATE fablab_services SET title='=Un titre fictif',service_date='2099-12-14' WHERE id=?",(self.original,));self.db.commit()
        before=self.db.execute('SELECT count(*) FROM reservation_outbox').fetchone()[0]
        route=f'/admin/animations/{self.original}/apercu'
        result=self.client.get(route)
        self.assertEqual(result.status_code,200)
        self.assertIn('no-store',result.headers['Cache-Control'])
        self.assertIn('disabled>Réserver',result.get_data(as_text=True))
        self.assertEqual(self.db.execute('SELECT count(*) FROM reservation_outbox').fetchone()[0],before)
        args=dict(from_date='2099-12-01',to_date='2099-12-31',animations=[str(self.original)],fields=['title','service_date'])
        for fmt in ('json','txt','csv'):
            result=self.post('/admin/animations/programme',dict(args,format=fmt))
            self.assertIn('attachment',result.headers['Content-Disposition'])
            text=result.get_data(as_text=True)
            if fmt=='json':self.assertEqual(json.loads(text),[dict(title='=Un titre fictif',service_date='2099-12-14')])
            elif fmt=='csv':self.assertIn("'=Un titre fictif",text)
            else:self.assertIn('Titre : =Un titre fictif',text)
