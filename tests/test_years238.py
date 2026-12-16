from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
from zoneinfo import ZoneInfo
from tests import test_app as fixtures
import app
from reporting_years import accounting, duration_years


class Annual(TestCase):
    def setUp(self):
        self.f=fixtures.OpenFabLabTestCase()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)
        self.client=self.f.client
        self.f.login_admin()
        self.db=self.f.database()
        self.addCleanup(self.db.close)
        self.db.execute("""INSERT INTO billing_records(quote_number,quote_date,quote_signed_at,activity_date,
            invoice_number,invoice_date,paid_at,client_contact,client_structure,address_line,postal_code,city,
            title,description,rate_category,rate_unit,amount_cents,created_at,updated_at)
            VALUES('2025.9','2025-12-10','2026-01-03','2026-02-01','2026.1','2026-02-02',
            '2026-12-31T23:15:00+00:00','Exemple','Structure fictive','Rue fictive','00000','Ville',
            'Atelier transverse','Démonstration','normal','hourly',12345,'2025-12-10','2026-02-02')""")
        self.db.commit()

    def test_accounting(self):
        for year in (2025,2026,2027,2028):
            page=self.client.get(f'/admin/facturation?year={year}&q=transverse')
            self.assertEqual(page.status_code,200)
            self.assertEqual(page.text.count('Atelier transverse'),int(year!=2028))
            self.assertEqual(page.text.count('id="balance-year"'),1)
            totals=accounting(self.db,f'{year}-01-01',f'{year}-12-31')
            self.assertEqual(totals['billed'],12345 if year==2026 else 0)
            self.assertEqual(totals['cash'],12345 if year==2027 else 0)
        self.assertEqual(app.next_billing_number(self.db,'invoice_number',2027),'2027.1')
        self.assertEqual(app.next_billing_number(self.db,'invoice_number',2026),'2026.2')
        self.assertEqual(app.next_billing_number(self.db,'invoice_number',2026,True),'2026.L1')

    def test_time(self):
        zone=ZoneInfo('Europe/Paris')
        def part(left,right):
            a=datetime.fromisoformat(left)
            b=datetime.fromisoformat(right)
            return duration_years([dict(check_in=a,check_out=b,year=a.astimezone(zone).year,
                duration_seconds=(b-a).total_seconds())],zone)
        self.assertEqual(part('2026-12-31T22:30Z','2026-12-31T23:30Z'),{2026:1800,2027:1800})
        self.assertEqual(part('2028-02-28T23:00Z','2028-02-29T23:00Z'),{2028:86400})
        self.assertEqual(part('2026-03-29T00:30Z','2026-03-29T01:30Z'),{2026:3600})
        self.assertEqual(part('2026-10-25T00:30Z','2026-10-25T01:30Z'),{2026:3600})

    def test_rollover(self):
        for instant in ('2026-12-31T22:59Z','2026-12-31T23:00Z','2028-02-29T10:00Z','2029-03-02T12:00Z'):
            now=datetime.fromisoformat(instant)
            class Clock(datetime):
                @classmethod
                def now(cls,tz=None):return now.astimezone(tz)
            with patch('family_model.datetime',Clock),patch('app.datetime',Clock):
                page=self.client.get('/admin/frequentation/exports')
                year=now.astimezone(ZoneInfo('Europe/Paris')).year
                self.assertIn(f'rapport/{year}/',page.text)
                self.assertNotIn(f'rapport/{year+1}/',page.text)
                self.assertIn('/rapport/2026/',self.client.get('/admin/frequentation/exports?year=2026').text)

    def test_invoice_files_by_issue_year_and_local_payment_day(self):
        from zipfile import ZipFile
        from io import BytesIO
        from pypdf import PdfReader
        for signed in (True,False):
            app.write_setting(self.db,'structure_use_signature',str(int(signed)))
            self.db.commit()
            for year in (2026,2027,2028):
                url=f'/admin/facturation/facdepot/bilan?year={year}&format='
                for ext in ('xlsx','pdf'):
                    with self.subTest(signed=signed,year=year,ext=ext):
                        result=self.client.get(url+ext,follow_redirects=True)
                        self.assertEqual(result.status_code,200)
                        self.assertIn(f'BilanFacturation{year}.{ext}',result.headers['Content-Disposition'])
                        stream=BytesIO(result.data)
                        if ext=='pdf':
                            pdf=PdfReader(stream)
                            content=' '.join(p.extract_text() for p in pdf.pages)
                            self.assertEqual(any(p.images for p in pdf.pages),signed)
                        else:
                            with ZipFile(stream) as z:
                                self.assertIsNone(z.testzip())
                                self.assertEqual('xl/media/signature.png' in z.namelist(),signed)
                                content=z.read('xl/worksheets/sheet1.xml').decode()
                        self.assertIn(str(year),content)
                        self.assertEqual('Atelier transverse' in content,year==2026)
                        self.assertEqual('123.45' in content.replace(',','.'),year==2026)
                        self.assertEqual('01/01/2027' in content,year==2026)
        self.assertEqual(self.db.execute("SELECT paid_at FROM billing_records WHERE invoice_number='2026.1'").fetchone()[0],'2026-12-31T23:15:00+00:00')

    def test_documents(self):
        from zipfile import ZipFile
        from io import BytesIO
        for year in (2026,2027):
            self.client.get(f'/admin/rapport-activite/{year}/modifier')
            with self.client.session_transaction() as state:csrf=state['evolution_csrf']
            saved=self.client.post(f'/admin/rapport-activite/{year}/modifier',
                data=dict(evolution_csrf=csrf,introduction=f'BilanUnique{year}'),follow_redirects=True)
            self.assertIn(f'BilanUnique{year}',saved.text)
            self.assertIn('id="report-year"',saved.text)
            self.assertRegex(saved.text,rf'<option value="{year}" data-url="[^"]+/{year}/modifier" selected>{year}</option>')
        self.assertIn('value="2026" data-url=',saved.text)
        self.assertIn('value="2027" data-url=',self.client.get('/admin/rapport-activite/2026/modifier').text)
        for year in (2026,2027):
            for fmt in ('xlsx','pdf','docx'):
                uri=(f'/admin/facturation/facdepot/bilan?year={year}&format=xlsx' if fmt=='xlsx'
                     else f'/admin/frequentation/exports/rapport/{year}.{fmt}')
                result=self.client.get(uri,follow_redirects=True)
                self.assertEqual(result.status_code,200)
                self.assertIn(str(year),result.headers['Content-Disposition'])
                if fmt=='pdf':self.assertTrue(result.data.startswith(b'%PDF'))
                else:
                    with ZipFile(BytesIO(result.data)) as z:
                        self.assertIsNone(z.testzip())
                        if fmt=='docx':
                            self.assertIn(f'BilanUnique{year}'.encode(),z.read('word/document.xml'))
                            self.assertNotIn(f'BilanUnique{4053-year}'.encode(),z.read('word/document.xml'))
        total=self.client.get('/admin/frequentation/exports?year=total')
        self.assertNotIn('/rapport/',total.text)
