"""Exercise the actual local JSON-RPC endpoint on a disposable directory."""
from tests import test_family_waitlist as data, test_openfablab_mcp as rpc
from app import write_setting
import mcp_238 as ops
import openfablab_mcp as mcp
import unittest


class Actions(unittest.TestCase):
    def setUp(self):
        q=self.q=data.WaitlistTests()
        q.setUp()
        self.addCleanup(q.doCleanups)
        self.db,self.f,self.sid=q.db,q.f,q.service
        http=self.http=rpc.ConnectorTests()
        http.client=q.client
        http.fixture=self.f.f
        http.headers={'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25'}
        for key,value in [('mcp_enabled','1'),('mcp_url','http://localhost/mcp'),('module_activities','1')]:
            write_setting(self.db,key,value)
        self.token=self.grant(set(ops.PERMISSIONS)|{'animations.read','animations.capacity'})

    def grant(self,rights,approve=False):
        token=mcp.new_client(self.db,'Exemple',rights)
        key=mcp.authenticate(self.db,token)['id']
        if not approve:
            for name in ops.APPROVALS:write_setting(self.db,f'mcp_approval_{key}_{name}','0')
        self.db.commit()
        return token

    def change(self,tool,key,token=None,**fields):
        return self.http.call(token or self.token,tool,request_key=key,animation_id=self.sid,fields=fields)

    def test_denials_replay_and_confirmation(self):
        self.q.full()
        who=[self.f.a]
        self.assertEqual(self.change('animation_booking','a',user_ids=who,action='register')['code'],'CAPACITY')
        self.assertFalse(self.db.execute("SELECT 1 FROM animation_bookings WHERE status='waitlisted'").fetchone())
        limited=self.grant([ops.PEOPLE,ops.BOOK,ops.ROSTER])
        self.assertEqual(self.change('animation_exception','x',limited,user_ids=who,authorize_overflow=True)['code'],'PERMISSION')
        self.assertEqual(self.change('animation_exception','x',user_ids=who,authorize_overflow=False)['code'],'INTENT')
        r=self.change('animation_exception','x',user_ids=who,authorize_overflow=True)
        self.assertEqual((r['status'],r['confirmed'],r['capacity'],r['exceptional']),('applied',5,4,1))
        self.assertEqual(self.change('animation_exception','x',user_ids=who,authorize_overflow=True),r)
        self.assertEqual(self.change('animation_exception','x',user_ids=[self.f.other],authorize_overflow=True)['code'],'REQUEST_KEY_REUSED')
        self.assertEqual(self.change('animation_booking','cancel',user_ids=who,action='cancel')['available'],0)
        self.assertEqual(self.change('animation_booking','queue',user_ids=who,action='wait')['waiting'],1)
        self.assertEqual(self.change('animation_exception','again',user_ids=who,authorize_overflow=True)['waiting'],0)

    def test_approval_and_capacity(self):
        self.q.full()
        self.q.book([self.f.a])
        client=self.grant([ops.CAPACITY],True)
        item=self.change('animation_capacity','one',client,action='add',quantity=1)
        self.assertEqual(item['status'],'pending')
        self.assertEqual(ops.overview(self.db,self.sid)['capacity'],4)
        self.http.admin_action(item['operation_id'],'approve')
        updated=self.change('animation_capacity','one',client,action='add',quantity=1)
        self.assertEqual((updated['capacity'],updated['offers'],updated['confirmed']),(5,1,4))
        item=self.change('animation_capacity','two',client,action='add',quantity=1)
        self.change('animation_capacity','set',action='set',quantity=8)
        self.http.admin_action(item['operation_id'],'approve')
        self.assertEqual(ops.overview(self.db,self.sid)['capacity'],8)

    def test_roster_and_attendance(self):
        a,b,*_=self.q.full()
        waiting=self.q.book([self.f.a])
        def mark(r,state):return dict(booking_uuid=r['booking_uuids'][0],status=state)
        entries=[mark(a,'present'),mark(b,'absent')]
        self.assertEqual(self.change('animation_attendance','bad',entries=entries+[mark(waiting,'absent')])['code'],'SELECTION')
        r=self.change('animation_attendance','mark',entries=entries)
        self.assertEqual(r['changed'],2)
        roster=self.http.call(self.token,'animation_participants',animation_id=self.sid)
        self.assertCountEqual([e['presence'] for e in roster['items']],['present','absent','unknown','unknown','unknown'])
        self.assertNotIn('birth_date',str(roster))
        self.assertNotIn('@example',str(roster))
        for key,action,count,total in [('n','add',5,5),('n','add',5,5),('m','add',5,10),('z','set',2,2)]:
            self.assertEqual(self.change('animation_walkins',key,action=action,quantity=count)['walkins'],total)

    def test_identity(self):
        self.db.execute("UPDATE users SET first_name='Émilie' WHERE id IN (?,?)",(self.f.a,self.f.b))
        self.db.commit()
        out=self.http.call(self.token,'user_search',query='emilie EXEM')
        self.assertEqual(out['total'],2)
        self.assertTrue(out['choice_required'])
        self.assertNotIn('public_id',str(out))
        self.assertEqual(self.http.call(self.grant(['animations.read']),'user_search',query='emilie')['code'],'PERMISSION')

    def test_separate_identifier_and_roster(self):
        limited=self.grant([ops.PEOPLE,ops.HISTORY])
        number=self.db.execute('SELECT public_id FROM users WHERE id=?',(self.f.a,)).fetchone()[0]
        self.assertEqual(self.http.call(limited,'user_search',query=number)['total'],0)
        self.assertEqual(self.http.call(self.token,'user_search',query=number)['total'],1)
        self.assertEqual(self.http.call(limited,'user_history',user_id=self.f.a,include_identifier=True)['code'],'PERMISSION')
        history=self.http.call(limited,'user_history',user_id=self.f.a)
        self.assertIn('metrics',history)
        self.assertNotIn('animations',history)
        write_setting(self.db,'module_activities','0')
        self.db.commit()
        self.assertNotIn('animations',self.http.call(self.token,'user_history',user_id=self.f.a))

    def test_upcoming_full_and_description(self):
        self.q.full()
        self.db.execute("UPDATE fablab_services SET description='Modélisation 3D' WHERE id=?",(self.sid,))
        self.db.commit()
        data=self.http.call(self.token,'animations_list',query='modelisation 3D')
        self.assertEqual(data['animations'][0]['id'],self.sid)
        self.assertEqual(data['animations'][0]['availability']['available'],0)
        self.assertEqual(data['animations'][0]['match'],'description')

    def test_checklist(self):
        import animation_preparation as prep
        prep.update(self.db,self.sid,dict(action='add',label='Préparer',revision=prep.state(self.db,self.sid)['revision']))
        self.db.commit()
        item=self.http.call(self.token,'animation_preparation',animation_id=self.sid)
        fields=dict(revision=item['revision'],position=0,complete=True)
        self.assertEqual(self.change('animation_task','t1',**fields)['changed'],True)
        self.assertEqual(self.change('animation_task','t2',**fields)['code'],'SOURCE_CHANGED')

    def test_arrival_departure(self):
        def clock(key,action):
            return self.http.call(self.token,'presence_record',request_key=key,fields=dict(user_id=self.f.a,action=action))
        self.assertTrue(clock('i','arrival')['changed'])
        self.assertFalse(clock('i2','arrival')['changed'])
        self.assertEqual(self.http.call(self.token,'presence_list',query='Fictif0')['total'],1)
        self.assertTrue(clock('o','departure')['changed'])
        self.assertFalse(clock('o2','departure')['changed'])
        result=self.http.call(self.token,'user_history',user_id=self.f.a)
        self.assertNotIn('public_id',result)
        self.assertIn('animations',result)

    def test_exact_visitor_batch(self):
        def add(key,count):
            return self.http.call(self.token,'visitor_add',request_key=key,fields=dict(quantity=count))
        r=add('a',3)
        self.assertEqual(r['added'],3)
        self.assertEqual(r,add('a',3))
        self.assertEqual(add('a',2)['code'],'REQUEST_KEY_REUSED')
        self.assertEqual(add('b',3)['total'],r['total']+3)
        self.assertEqual(add('c',True)['code'],'INVALID_ARGUMENT')
        events=[dict(id=k,created_at=r['created_at']) for k in r['event_ids']]
        def remove(key):
            return self.http.call(self.token,'visitor_correct',request_key=key,fields=dict(events=events))
        correction=remove('remove')
        self.assertEqual(correction.get('removed'),3,correction)
        self.assertEqual(remove('remove')['removed'],3)
        self.assertEqual(remove('again')['code'],'SOURCE_CHANGED')
        self.assertEqual(self.http.call(self.token,'visitor_events')['total'],r['total'])
        for d in ['2026-03-29','2026-10-25','2099-12-01']:
            self.assertEqual(self.http.call(self.token,'visitor_record_past',request_key='p'+d,
                fields=dict(date=d,time='02:30',quantity=3))['code'],'DATETIME')

    def test_scoped_views(self):
        for key in ('module_maintenance','module_accompaniments','online_accounts_enabled'):
            write_setting(self.db,key,'1')
        rights=set(mcp.PERMISSIONS)
        token=self.grant(rights)
        minimal=self.grant({'summary.read',ops.mcp_briefing.DAILY})
        day=self.f.day
        for tool in sorted(ops.mcp_briefing.READS):
            args=dict(from_date=day,to_date=day) if tool=='agenda_details' else {}
            with self.subTest(tool=tool):
                result=self.http.call(token,tool,**args)
                self.assertIn('observed_at',result,str(result)[:150])
                if tool not in ('day_brief','followups'):
                    self.assertEqual(self.http.call(minimal,tool,**args)['code'],'PERMISSION')
        brief=self.http.call(minimal,'day_brief')
        self.assertNotIn('traffic',brief)
        self.assertNotIn('activities',brief)
        self.assertNotIn('present',brief)
        self.assertEqual(self.http.call(minimal,'followups')['total'],0)
        self.assertEqual(self.http.call(token,'attendance_period',period='all')['timezone'],'Europe/Paris')
        self.assertIn('observations',self.http.call(token,'technical_status'))

    def test_notice_summary_for_mixed_outcomes(self):
        import reservation_notifications as notices
        from mcp_routes import TOOLS,READ_TOOLS
        self.assertEqual(set(TOOLS)-READ_TOOLS,set(notices.MCP_FUNCTION_LABELS))
        data=dict(ids=['1','2','3'],functions={
            'animation_booking':{'total':2,'unchanged':1,'name':'PRIVE'},
            'animation_walkins':{'total':1,'unchanged':0,'raw':'PRIVE'}})
        for kind,state in [('mcp_failure','Non appliqué'),('mcp_change','Traité'),('mcp_approval','À approuver')]:
            text=notices.mcp_message(kind,notices.MCP_LABELS[kind],data)
            self.assertIn(state,text)
            self.assertIn('Réservations × 2 (sans effet : 1) (animation_booking)',text)
            self.assertIn('Participants sans inscription (animation_walkins)',text)
            self.assertNotIn('PRIVE',text)

    def test_rename_and_redacted_notice(self):
        import re
        import reservation_notifications as n
        from unittest.mock import patch
        key=mcp.authenticate(self.db,self.token)['id']
        before=dict(mcp.authenticate(self.db,self.token))
        self.f.f.login_admin()
        url='/admin/reglages/mcp'
        page=self.q.client.get(url).get_data(as_text=True)
        csrf=re.search('name="evolution_csrf" value="([^"]+)"',page)[1]
        answer=self.q.client.post(url,data=dict(action='rename',client_id=key,evolution_csrf=csrf,label='Fiction @everyone'))
        self.assertEqual(answer.status_code,302)
        self.assertEqual(dict(mcp.authenticate(self.db,self.token)),before|dict(label='Fiction @everyone'))
        for k in ('discord_notifications_enabled','module_discord','discord_reservation_mcp_change'):
            write_setting(self.db,k,'1')
        self.db.commit()
        with patch('app.read_discord_webhook',return_value='fixture'):
            for index in range(2):
                result=self.http.call(self.token,'visitor_add',request_key='fic'+str(index),fields=dict(quantity=3))
                self.assertEqual(result['added'],3)
                row=self.db.execute("SELECT * FROM reservation_discord_events WHERE event_type='mcp_change' ORDER BY rowid DESC LIMIT 1").fetchone()
                notice=n.message(self.db,row)
                self.assertIn('visitor_add',notice)
                self.assertIn('3 visiteurs',notice)
                self.assertNotIn('@',notice)
                self.assertEqual('Fiction' in notice,bool(index))
                write_setting(self.db,'mcp_show_client_label','1')
                self.db.commit()
