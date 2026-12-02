import re
import unittest

from app import normalize_text_key
from localized_formats import period_name,statistical_number
from territory_statistics import cache_reference,declaration_snapshot,directory,geographical_mapping,resolve_commune,search_communes
from tests import test_families


class FinalTouches(unittest.TestCase):
    def setUp(self):
        state=test_families.FamilyTests()
        state.setUp()
        self.addCleanup(state.doCleanups)
        self.state,self.db,self.client=state,state.db,state.client
        self.towns=[['35001','Éexample',['35000'],'200072452'],['35002','Éexample',['35020'],'200072452'],
                    ['35003','Autre commune',['35000'],'200070688']]
        self.state.f.login_admin()
        with self.db:
            cache_reference(self.db,{'catalogue':self.towns},'2026-11-30')
            self.db.execute("UPDATE users SET city='Eexample',postal_code='35000' WHERE id=?",(self.state.a,))

    def test_accents_postcodes_homonyms_and_epci(self):
        names,code=geographical_mapping(self.towns,normalize_text_key)
        resolve=lambda place,postal:resolve_commune(place,postal,None,names,code,normalize_text_key)
        self.assertEqual(resolve('Eexample','35000'),('35001','automatic'))
        self.assertEqual(resolve('Eexample',''),('','ambiguous'))
        self.assertEqual(resolve('Eex','35001'),('','unresolved'))
        search=lambda term:search_communes(self.towns,directory(self.db),term,normalize_text_key)
        self.assertEqual({row['code'] for row in search('eex')},{'35001','35002'})
        self.assertEqual({row['code'] for row in search('35000')},{'35001','35003'})
        self.assertEqual({row['code'] for row in search('fougeres agg')},{'35001','35002'})
        response=self.client.get('/admin/usagers/communes-territoriales?q=Eex')
        self.assertEqual(len(response.json),2)
        self.assertEqual(response.headers['Cache-Control'],'private, no-store')

    def test_correction_not_recently_changed_and_reset(self):
        uid=self.state.a
        target=f'/admin/usagers/{uid}/commune-statistique'
        page=self.client.get(f'/admin/usagers/{uid}/modifier')
        self.assertIn('Correspondance automatique',page.text)
        csrf=re.search(r'name="evolution_csrf"[^>]*value="([^"]+)"',page.text)[1]
        before=self.db.execute('SELECT city,postal_code FROM users WHERE id=?',(uid,)).fetchone()
        def save(code,snapshot=None):
            payload=dict(evolution_csrf=csrf,territory_commune=code)
            if snapshot is not None:payload['territory_snapshot']=snapshot
            return self.client.post(target,data=payload,follow_redirects=True)
        self.assertIn('Correspondance corrigée manuellement',save('35003',declaration_snapshot(before)).text)
        self.assertEqual(tuple(self.db.execute('SELECT city,postal_code FROM users WHERE id=?',(uid,)).fetchone()),tuple(before))
        with self.db:self.db.execute("UPDATE users SET postal_code='35020' WHERE id=?",(uid,))
        self.assertIn('ancienne correction ne correspond plus',save('35001',declaration_snapshot(before)).text)
        self.assertEqual(self.db.execute('SELECT commune_code FROM territory_user_corrections').fetchone()[0],'35003')
        self.assertIn('Correspondance automatique',save('').text)
        self.assertFalse(self.db.execute('SELECT 1 FROM territory_user_corrections').fetchone())
        with self.db:self.db.execute("UPDATE users SET postal_code='' WHERE id=?",(uid,))
        territory=self.client.get('/admin/statistiques/rayonnement/correspondances')
        self.assertIn('Plusieurs communes correspondent',territory.text)

    def test_periods_and_french_formats(self):
        self.assertEqual(period_name(('2026-11-01','2026-11-30'),'fr'),'Novembre 2026')
        self.assertEqual(period_name(('2026-10-01','2026-12-31'),'en'),'Q4 2026')
        self.assertEqual(period_name(('2026-01-01','2026-12-31'),'es'),'2026')
        self.assertEqual(period_name(('2026-10-02','2026-11-29'),'fr'),'02/10/2026 – 29/11/2026')
        self.assertEqual(statistical_number(91.1,'fr'),'91,1')
        self.assertEqual(statistical_number(91.1,'en'),'91.1')
        params='debut=2025-11-01&fin=2025-11-30&reference_debut=2025-10-01&reference_fin=2025-10-31&categorie=user'
        page=self.client.get('/admin/statistiques/bilans?'+params+'&vue=animations')
        self.assertEqual(page.status_code,200)
        self.assertIn('Comparaison des animations',page.text)
        self.assertIn('Novembre 2025',page.text)
        self.assertIn('<input type="hidden" name="categorie" value="user">',page.text)
        summary=self.client.get('/admin/statistiques/bilans?'+params)
        self.assertIn('<select name="categorie">',summary.text)
