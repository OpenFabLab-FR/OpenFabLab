import unittest

from family_model import local_day
from tests import test_openfablab_mcp as fixture


class BusinessMCP(unittest.TestCase):
    def setUp(self):
        self.f=fixture.ConnectorTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.rights=('accompaniments.structures.read','accompaniments.structures.edit',
                     'accompaniments.projects.read','accompaniments.projects.edit',
                     'accompaniments.exchanges.read','accompaniments.exchanges.edit',
                     'accompaniments.internal_report')
        self.token=self.f.configure(self.rights,False)
        self.ident=self.token.split('_')[1]
        self.settings(module_activities='1',module_accompaniments='1',module_maintenance='1')

    def settings(self,**values):
        with self.f.app.app_context():
            with self.f.db() as db:
                db.executemany('INSERT OR REPLACE INTO app_settings VALUES (?,?)',values.items())

    def call(self,tool,**args):
        return self.f.call(self.token,tool,**args)

    def test_support_approval_replay_edit_close_and_private_report(self):
        args=dict(request_key='new',fields={'name':'Établi fictif','type_key':'business','city':'Commune fictive'})
        pending=self.call('support_structure_save',**args)
        self.assertEqual(pending['status'],'pending')
        self.assertEqual(self.f.admin_action(pending['operation_id'],'approve').status_code,200)
        entity=self.call('support_structure_save',**args)['record_id']
        self.assertEqual(self.call('support_structures',query='etabli')['structures'][0]['id'],entity)
        self.assertEqual(self.call('support_structure_save',request_key='duplicate',fields=args['fields'])['code'],'DUPLICATE')
        self.settings(**{'mcp_approval_'+self.ident+'_support':'0'})
        ex=self.call('support_exchange_save',request_key='first-call',fields={'structure_id':entity,
            'exchanged_on':'2025-11-07','subject':'Découvrir les machines','direction':'received'})
        self.assertEqual(ex['status'],'applied')
        self.assertEqual(self.call('support_exchange_save',request_key='follow-up',fields={
            'structure_id':entity,'exchanged_on':'2025-11-08','subject':'Retour par mail','direction':'follow_up'})['status'],'applied')
        created=self.call('support_project_save',request_key='project',fields={'structure_id':entity,
            'title':'Prototype fictif','started_on':'2025-11-07','first_exchange':{
                'exchanged_on':'2025-11-17','subject':'Démonstration','direction':'response','minutes':15}})
        self.assertEqual(created['status'],'applied')
        pid=created['record_id']
        attached=self.call('support_exchange_save',request_key='link',fields={
            'id':ex['record_id'],'revision':1,'project_id':pid})
        self.assertEqual(attached['project_id'],pid)
        self.assertEqual(self.call('support_exchange_save',request_key='stale',fields={
            'id':ex['record_id'],'revision':1,'subject':'Autre'})['code'],'SOURCE_CHANGED')
        self.assertEqual(self.call('support_project_save',request_key='close',fields={
            'id':pid,'revision':1,'state':'done','closed_on':'2025-11-19','result':'Prototype terminé'})['status'],'applied')
        period=dict(from_date='2025-01-01',to_date='2025-12-31')
        report=self.call('support_internal_report',**period)['counts']
        self.assertEqual((report['structures'],report['received'],report['exchanges'],report['done']),(1,1,3,1))
        rows=self.call('support_exchanges',**period,received_only=True)['exchanges']
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['minutes'],None)
        self.assertEqual(rows[0]['project_state'],'done')
        self.assertNotIn('notes',rows[0]);self.assertNotIn('staff_id',rows[0])
        self.assertEqual(self.call('accompaniments_annual_statistics',year=2025)['code'],'PERMISSION')
        self.settings(module_accompaniments='0')
        self.assertEqual(self.call('support_exchanges',**period)['code'],'PERMISSION')

    def test_transaction_rolls_back_first_project_and_structure_on_exchange_error(self):
        self.settings(**{'mcp_approval_'+self.ident+'_support':'0'})
        value=dict(new_structure={'name':'Projet non sauvegardé','type_key':'business'},
                   title='Prototype de test',started_on='2025-11-01',
                   first_exchange={'exchanged_on':'2025-11-02','subject':'Échange non sauvegardé','channel_key':'unknown'})
        got=self.call('support_project_save',request_key='fault',fields=value)
        self.assertEqual(got['code'],'BUSINESS_VALIDATION')
        with self.f.app.app_context():
            db=self.f.db()
            self.assertEqual([db.execute('SELECT count(*) FROM support_'+name).fetchone()[0]
                for name in ('structures','projects','exchanges')],[0,0,0])
        limited=self.f.configure(('accompaniments.projects.edit',),False)
        self.assertEqual(self.f.call(limited,'support_project_save',request_key='fault',fields=value)['code'],'PERMISSION')

    def test_theme_selection_permissions_approval_history_and_safe_undo(self):
        token=self.f.configure(('themes.read','themes.edit'),False)
        apply=self.f.call(token,'kiosk_theme_select',request_key='fixed-path',fields={'theme':'autumn','ambiance':'chemin-fixe'})
        self.assertEqual(apply['status'],'pending')
        self.f.admin_action(apply['operation_id'],'approve')
        value=self.f.call(token,'kiosk_themes_list')
        self.assertEqual((value['active'],value['ambiance'],value['motion']),('autumn','chemin-fixe',False))
        self.assertEqual(self.f.call(token,'kiosk_theme_select',request_key='impossible',fields={'motion':True})['code'],'MOTION_UNAVAILABLE')
        self.assertEqual(self.f.call(token,'kiosk_theme_select',request_key='unknown',fields={'theme':'non-installe'})['code'],'THEME_UNKNOWN')
        self.assertEqual(self.f.admin_action(apply['operation_id'],'undo').status_code,200)
        self.assertEqual(self.f.call(token,'kiosk_themes_list')['active'],'classic')

    def test_release_uses_explicit_confirmation_and_one_administrative_intervention(self):
        from machine_maintenance import set_condition
        token=self.f.configure(('maintenance.release',),False)
        with self.f.app.app_context():
            db=self.f.db()
            columns=tuple(r['name'] for r in db.execute('PRAGMA table_info(resources)')
                          if r['notnull'] and r['dflt_value'] is None and r['name']!='resource_uuid')
            category=db.execute('SELECT type_key FROM resource_types ORDER BY type_key LIMIT 1').fetchone()[0]
            values={'name':'Machine fictive','type_key':category,'created_at':'2025-11-01','updated_at':'2025-11-01'}
            db.execute(f"INSERT INTO resources(resource_uuid,{','.join(columns)}) VALUES(?{',?'*len(columns)})",
                       ('machine-fictive',*(values[c] for c in columns)))
            set_condition(db,'machine-fictive',{'status':'maintenance'},'admin','fixture')
            day=local_day(db).isoformat()
            db.commit()
        args=dict(resource_id='machine-fictive',fields={'confirm_operational':False,
            'intervention':{'performed_on':day,'kind':'care','description':'Entretien d’un équipement fictif.'}})
        self.assertEqual(self.f.call(token,'maintenance_release',request_key='refused',**args)['code'],'RESOURCE_STATE')
        args['fields']['confirm_operational']=True
        self.assertEqual(self.f.call(self.token,'maintenance_release',request_key='no-rights',**args)['code'],'PERMISSION')
        done=self.f.call(token,'maintenance_release',request_key='release',**args)
        self.assertEqual(done['status'],'applied')
        self.assertEqual(self.f.call(token,'maintenance_release',request_key='release',**args),done)
        with self.f.app.app_context():
            db=self.f.db()
            self.assertEqual(db.execute("SELECT status FROM machine_condition WHERE resource_uuid='machine-fictive'").fetchone()[0],'operational')
            self.assertEqual(db.execute("SELECT count(*) FROM machine_interventions WHERE resource_uuid='machine-fictive'").fetchone()[0],1)
