"""Administrative edit/search must not offer or re-display a self-link."""
from html.parser import HTMLParser
import unittest
from urllib.parse import urlencode
from tests import test_families


class Choices(HTMLParser):
    def __init__(self):
        super().__init__()
        self.offered=set()
        self.selected=set()

    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='input' and attrs.get('name')=='responsible_ids':
            self.offered.add(int(attrs['value']))
            if 'checked' in attrs:self.selected.add(int(attrs['value']))


class EditFamily(unittest.TestCase):
    def test_self_not_offered_or_echoed_and_valid_selection_preserved(self):
        lab=test_families.FamilyTests()
        lab.setUp()
        self.addCleanup(lab.doCleanups)
        lab.f.login_admin()
        route=f'/admin/usagers/{lab.a}/modifier'
        self.assertEqual(lab.client.get(route).status_code,200)
        with lab.client.session_transaction() as state:csrf=state['evolution_csrf']
        data=urlencode([('family_step','search'),('responsible_search','EXEMPLE'),('evolution_csrf',csrf),
                        ('responsible_ids',str(lab.a)),('responsible_ids',str(lab.b))]).encode()
        page=lab.client.post(route,data=data,content_type='application/x-www-form-urlencoded')
        self.assertEqual(page.status_code,200)
        form=Choices();form.feed(page.text)
        self.assertNotIn(lab.a,form.selected)
        self.assertNotIn(lab.a,form.offered)
        self.assertIn(lab.b,form.selected)
        self.assertFalse(any(row['id']==lab.a for row in test_families.family.responsibles(lab.db,lab.a)))
