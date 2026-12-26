from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import re
import unittest

from tests import test_openfablab_mcp
from app import write_setting
from family_model import local_day
from reservation_overview import report, upcoming_bookings


class VisibleLinks(HTMLParser):
    def __init__(self, value):
        super().__init__()
        self.details=0
        self.window=0
        self.booking_links=[]
        self.feed(value)

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='details' and 'open' not in attrs:
            self.details+=1
        if tag=='div' and 'data-overview-bookings-more' in attrs:
            assert 'hidden' in attrs
            self.window+=1
        if tag=='a' and attrs.get('class')=='overview-booking-title':
            self.booking_links.append((self.details+self.window,attrs['href']))

    def handle_endtag(self, tag):
        if tag=='details':
            self.details=max(0,self.details-1)


class Summary(unittest.TestCase):
    def setUp(self):
        self.mcp=test_openfablab_mcp.ConnectorTests()
        self.mcp.setUp()
        self.addCleanup(self.mcp.doCleanups)
        self.f=self.mcp.fixture
        self.client=self.f.client
        self.db=self.f.database()
        self.addCleanup(self.db.close)
        self.day=local_day(self.db)
        self.now=datetime.now(timezone.utc)
        with self.db:
            for key in ('setup_completed','module_activities','module_public_reservations','module_accompaniments'):
                write_setting(self.db,key,'1')
        self.assertEqual(self.f.login_admin().status_code,200)

    def animation(self, delta, *, title='Atelier fictif', cap=4, enabled=True, mode='whole', opening=''):
        on=str(self.day+timedelta(days=delta))
        with self.db:
            key=self.db.execute("""INSERT INTO fablab_services(service_type,title,service_date,start_time,end_time,
                expected_participants,created_at,updated_at) VALUES('animation',?,?,'14:00','16:00',?,?,?)""",
                (title,on,cap,on,on)).lastrowid
            self.db.execute("""INSERT INTO animation_reservation_config(service_id,enabled,environment,capacity,
                waitlist_enabled,booking_mode,signup_open_at,updated_at) VALUES(?,?,'production',?,1,?,?,?)""",
                (key,int(enabled),cap,mode,opening,on))
        return key

    def booking(self, service, status, number, slot=None):
        with self.db:
            self.db.execute("""INSERT INTO animation_bookings(external_uuid,service_id,environment,first_name,last_name,email,
                status,link_status,slot_uuid,created_at,updated_at) VALUES(?,?,'production','Marie','Fictive',
                'secret@example.invalid',?,'unmatched',?,?,?)""",
                (f'synthetic-{service}-{number}',service,status,slot,self.now.isoformat(),self.now.isoformat()))

    def test_dashboard_links_disclosure_and_window(self):
        def hrefs(response):
            self.assertEqual(response.status_code,200)
            return VisibleLinks(response.text).booking_links
        start=self.client.get('/admin')
        self.assertEqual(hrefs(start),[])
        self.assertIn('Aucune animation avec réservations',start.text)
        for day in (30,32):
            self.animation(day,title='Hors fenêtre')
        self.animation(1,title='Brouillon',enabled=False)
        keys=[]
        for count,delta in enumerate((2,12,29,25,26,27,24,7,9,10,6,8,11,13,16,19),1):
            keys.append(self.animation(delta,title=f'Atelier {count}'))
            if count in (1,3,4,16):
                page=self.client.get('/admin')
                links=hrefs(page)
                self.assertEqual(len(links),count)
                self.assertEqual(sum(depth==0 for depth,_ in links),min(count,3))
                self.assertEqual('data-overview-bookings-toggle' in page.text,count>3)
                self.assertIn('Réservations à venir · 30 jours',page.text)
                self.assertNotIn('Hors fenêtre',page.text)
        for _,url in links[:3]:
            self.assertEqual(self.client.get(url).status_code,200)
        shortcut=re.search(r'href="([^"]+)">Suivi des réservations</a>',page.text)[1].replace('&amp;','&')
        self.assertEqual(self.client.get(shortcut).status_code,200)
        with self.db:write_setting(self.db,'module_public_reservations','0')
        self.assertEqual(hrefs(self.client.get('/admin')),[])

    def test_dashboard_headings_keep_distinct_horizons(self):
        self.animation(2)
        self.animation(20)
        self.animation(32)
        page=self.client.get('/admin')
        card=page.text.split('data-indicator="calendar"',1)[1].split('</a>',1)[0]
        self.assertIn('<strong>1</strong>',card)
        self.assertIn('Animations à venir · 14 jours',card)
        self.assertEqual(len(VisibleLinks(page.text).booking_links),2)
        heading=page.text.split('<h2 id="bookings-overview-title">',1)[1].split('</h2>',1)[0]
        self.assertIn('Réservations à venir · 30 jours',heading)
        for language, unit in [('en','days'), ('de','Tage'), ('es','días'), ('fi','päivää')]:
            with self.subTest(language=language):
                with self.client.session_transaction() as session:
                    session['admin_language']=language
                localized=self.client.get('/admin').text
                self.assertIn('14 '+unit,localized.split('data-indicator="calendar"',1)[1].split('</a>',1)[0])
                self.assertIn('30 '+unit,localized.split('id="bookings-overview-title"',1)[1].split('</h2>',1)[0])

    def test_counts_progress_closed_and_late_slots(self):
        overflow=self.animation(2)
        hold=self.animation(3)
        future=self.animation(4,opening=(self.now+timedelta(days=1)).isoformat())
        multi=self.animation(5,mode='slots')
        closed=self.animation(6)
        with self.db:
            self.db.execute("UPDATE animation_reservation_config SET close_minutes=1440 WHERE service_id=?",(closed,))
            current=str(self.day+timedelta(days=5))
            for slot,hour,capacity in [('alpha','11',2),('beta','15',3)]:
                self.db.execute("INSERT INTO animation_slots VALUES(?,?,?,?,?,1)",
                    (slot,multi,f'{current}T{hour}:00:00+00:00',f'{current}T{hour}:30:00+00:00',capacity))
        for n in range(5): self.booking(overflow,'confirmed',n)
        self.booking(overflow,'cancelled',6)
        self.booking(overflow,'waitlisted',7)
        for n in range(3): self.booking(hold,'confirmed',n)
        self.booking(hold,'offer_pending',3)
        self.booking(multi,'confirmed',1,'alpha')
        self.booking(multi,'offer_pending',2,'beta')
        result=upcoming_bookings(self.db,self.day,now=self.now)
        rows={r['id']:r for r in result['rows']}
        self.assertEqual((rows[overflow]['confirmed'],rows[overflow]['confirmed_progress'],rows[overflow]['waiting']),(5,100,1))
        self.assertEqual((rows[hold]['confirmed'],rows[hold]['held'],rows[hold]['available'],rows[hold]['confirmed_progress']),(3,1,0,75))
        self.assertEqual(rows[future]['state'],'not_open')
        self.assertEqual((rows[multi]['capacity'],rows[multi]['held'],rows[multi]['slots']),(5,1,2))
        self.assertEqual(result['confirmed'],9)
        self.assertEqual(result['waiting'],1)
        self.assertEqual(result['confirmed'],report(self.db,result['start'],result['end'],now=self.now,charts=False)['summary']['confirmed'])
        from datetime import date
        near=datetime.fromisoformat((self.day+timedelta(days=6)).isoformat()+'T08:00:00+00:00')
        later=upcoming_bookings(self.db,date.fromisoformat(str(self.day)),now=near)
        self.assertEqual(next(row for row in later['rows'] if row['id']==closed)['state'],'closed')

    def test_mcp_scope_projection_and_revocation(self):
        target=self.animation(20,title='Publiée')
        self.animation(20,title='Fiche privée',enabled=False)
        self.booking(target,'confirmed',1)
        ordinary=self.mcp.configure(('animations.read','animations.capacity'))
        granted=self.mcp.configure(('animations.booking_status',))
        args=dict(from_date=str(self.day),to_date=str(self.day+timedelta(days=30)))
        listed=lambda token: {x['name'] for x in self.mcp.request(token,'tools/list').json['result']['tools']}
        self.assertNotIn('reservation_overview',listed(ordinary))
        self.assertIn('reservation_overview',listed(granted))
        self.assertEqual(self.mcp.call(ordinary,'reservation_overview',**args)['code'],'PERMISSION')
        result=self.mcp.call(granted,'reservation_overview',**args)
        self.assertEqual([(r['id'],r['confirmed'],r['available']) for r in result['animations']],[(target,1,3)])
        self.assertNotRegex(str(result),r'Marie|Fictive|secret@example\.invalid|synthetic-')
        self.assertEqual(self.mcp.call(granted,'reservation_overview',from_date=str(self.day),to_date='2099-12-30')['code'],'DATE_RANGE')
        with self.db:
            self.db.execute('UPDATE mcp_clients SET revoked_at=1 WHERE permissions LIKE ?',('%animations.booking_status%',))
            write_setting(self.db,'module_public_reservations','0')
        self.assertEqual(self.mcp.request(granted,'tools/list').status_code,401)
        self.assertNotIn('reservation_overview',listed(self.mcp.configure(('animations.booking_status',))))

    def test_explicit_diagnostic_and_themes_permissions(self):
        baseline=self.mcp.configure(('animations.read',))
        rights=self.mcp.configure(('diagnostic.read','themes.read'))
        self.assertEqual(self.mcp.call(baseline,'technical_status')['code'],'PERMISSION')
        self.assertEqual(self.mcp.call(baseline,'kiosk_themes_list')['code'],'PERMISSION')
        with self.db:
            write_setting(self.db,'home_theme','christmas')
            write_setting(self.db,'winter_intensity','light')
        technical=self.mcp.call(rights,'technical_status')
        self.assertEqual(set(technical),{'application','sqlite_schema','ota_agent','application_online','modules','wordpress_extensions',
                                         'last_job','observations','wordpress','mcp_online'})
        from unittest.mock import patch
        response=dict(agent_version='1.3',phase='success',result='success',code='UPDATE_SUCCESS',
                      version='2.38',target_schema=35,notes='PRIVE',confirmation='PRIVE',
                      post_backup='PRIVE',last_error='PRIVE',events=[])
        with patch('updater_client.request',return_value=response):
            observed=self.mcp.call(rights,'technical_status')
        self.assertNotIn('PRIVE',str(observed))
        self.assertEqual(observed['last_job']['code'],'UPDATE_SUCCESS')
        self.assertTrue(observed['last_job']['indique_post'])
        from openfablab import __version__
        from family_model import SCHEMA
        self.assertEqual((technical['application'],technical['sqlite_schema']),(__version__,SCHEMA))
        self.assertNotIn(self.f.database_path,str(technical))
        themes=self.mcp.call(rights,'kiosk_themes_list')
        self.assertEqual((themes['active'],themes['ambiance'],len(themes['themes'])),('christmas','light',9))
        autumn=next(theme for theme in themes['themes'] if theme['id']=='autumn')
        self.assertTrue(autumn['official'])
        self.assertEqual([a['id'] for a in autumn['ambiances']],['foret-animee','chemin-fixe'])
        self.assertNotIn('author',str(themes))

    def test_reminder_requires_scope_preserves_machine_and_cancels_without_deleting(self):
        from resource_booking import save_resource
        from machine_maintenance import set_condition
        read=self.mcp.configure(('maintenance.read',))
        writer=self.mcp.configure(('maintenance.read','maintenance.reminder.create'))
        with self.db:
            write_setting(self.db,'module_maintenance','1')
            key=save_resource(self.db,dict(name='Machine fictive',type_key='machine',active='1'),'admin')
            set_condition(self.db,key,{'status':'maintenance'},'admin','fixture')
        args=dict(resource_id=key,request_key='reminder',fields={'due_on':'2080-02-20','subject':'Consigne interne fictive'})
        self.assertEqual(self.mcp.call(read,'maintenance_reminder_create',**args)['code'],'PERMISSION')
        first=self.mcp.call(writer,'maintenance_reminder_create',**args)
        self.assertEqual(first['status'],'pending')
        self.assertEqual(self.mcp.call(writer,'maintenance_reminder_create',**args)['operation_id'],first['operation_id'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM machine_reminders').fetchone()[0],0)
        response=self.mcp.admin_action(first['operation_id'],'approve')
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.mcp.call(writer,'maintenance_reminder_create',**args)['status'],'applied')
        duplicate=self.mcp.call(writer,'maintenance_reminder_create',**(args|{'request_key':'another'}))
        self.assertEqual(duplicate['code'],'DUPLICATE')
        details=self.mcp.call(read,'maintenance_operations',resource_id=key)
        self.assertEqual((details['status'],len(details['reminders'])),('maintenance',1))
        self.assertNotIn('Consigne interne',str(details))
        self.assertEqual(self.mcp.admin_action(first['operation_id'],'undo').status_code,200)
        self.assertEqual(self.db.execute('SELECT state FROM machine_reminders').fetchone()[0],'cancelled')
        self.assertEqual(self.mcp.call(read,'maintenance_operations',resource_id=key)['status'],'maintenance')
