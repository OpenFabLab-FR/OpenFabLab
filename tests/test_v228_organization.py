"""V2.28 private preparation and read-only reservation summaries."""
from datetime import datetime, timezone
import unittest

import animation_preparation as prep
import reservation_overview as overview
from tests import test_animation_slots


class OrganizationTests(unittest.TestCase):
    def setUp(self):
        self.f=test_animation_slots.AnimationSlotTests()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)
        self.service,_,_,response=self.f.create(online_environment='production',booking_mode='whole')
        self.assertEqual(response.status_code,302)
        self.assertIsNotNone(self.service)

    def test_checklist_copies_template_independently_and_rejects_stale_form(self):
        with self.f.database() as db:
            prep.save_template(db,dict(action='add',name='Atelier fictif',tasks='Vérifier\nPréparer'))
            item=prep.templates(db)[0]
            initial=prep.state(db,self.service)
            prep.update(db,self.service,dict(action='apply',template=item['id'],template_revision=item['revision'],
                                             revision=initial['revision']))
            prep.save_template(db,dict(action='save',key=item['id'],revision=item['revision'],
                                      name='Atelier fictif',tasks='Nouvelle tâche'))
            self.assertEqual(prep.state(db,self.service)['tasks'],[('Vérifier',0),('Préparer',0)])
            with self.assertRaisesRegex(ValueError,'a changé'):
                prep.update(db,self.service,dict(action='add',label='Fantôme',revision=initial['revision']))
            for action,position,label in [('down',0,''),('toggle',0,''),('save',0,'Tester'),('remove',1,'')]:
                prep.update(db,self.service,dict(action=action,position=position,label=label,
                                                revision=prep.state(db,self.service)['revision']))
            self.assertEqual(prep.state(db,self.service)['tasks'],[('Tester',1)])
            self.assertEqual(db.execute('SELECT COUNT(*) FROM animation_bookings').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT capacity FROM animation_reservation_config WHERE service_id=?',(self.service,)).fetchone()[0],4)
            from reservations_sync import animation_payload
            self.assertNotIn('Tester',str(animation_payload(db,self.service)))

    def test_real_route_permissions_and_csrf(self):
        client=self.f.client
        form=f'/admin/animations/{self.service}/modifier'
        route=f'/admin/animations/{self.service}/preparation'
        html=client.get(form)
        self.assertEqual(html.status_code,200)
        self.assertIn('Préparation de l’animation',html.get_data(as_text=True))
        with client.session_transaction() as session: token=session['evolution_csrf']
        with self.f.database() as db: revision=prep.state(db,self.service)['revision']
        data=dict(action='add',label='Tâche fictive',revision=revision)
        self.assertEqual(client.post(route,data=data).status_code,400)
        success=client.post(route,data=dict(data,evolution_csrf=token))
        self.assertEqual(success.status_code,302)
        self.assertIn('Tâche fictive',client.get(form).get_data(as_text=True))
        with client.session_transaction() as session: session['access_role']='moderator'
        self.assertIn(client.post(route,data=dict(data,evolution_csrf=token)).status_code,(302,403))
        with self.f.database() as db: self.assertEqual(prep.state(db,self.service)['tasks'],[('Tâche fictive',0)])

    def test_graph_uses_booking_creation_date_and_separates_reservation_states(self):
        for state in ('confirmed','waitlisted','cancelled'):
            self.f._animation_booking_row(self.service,state)
        with self.f.database() as db:
            db.execute("UPDATE animation_bookings SET environment='production',created_at='2027-09-10T09:00:00+00:00',source='family_wordpress' WHERE service_id=?",(self.service,))
            result=overview.report(db,'2027-10-08','2027-10-08',animation=self.service,
                                   now=datetime(2027,10,1,tzinfo=timezone.utc))
        self.assertEqual(result['summary']['confirmed'],1)
        self.assertEqual(result['summary']['waiting'],1)
        self.assertEqual(result['summary']['cancelled'],1)
        self.assertEqual(result['summary']['fill'],25)
        self.assertEqual(result['daily'],[dict(key='2027-09-10',count=3,scale=3)])
        self.assertEqual(result['channels'],[('WordPress avec compte',3)])
        self.assertEqual(result['milestones'],[(None,0),(None,0)])
        route='/admin/animations/suivi-des-reservations?debut=2027-10-08&fin=2027-10-08'
        response=self.f.client.get(route)
        self.assertEqual(response.status_code,200)
        self.assertIn('Inscriptions enregistrées',response.get_data(as_text=True))
