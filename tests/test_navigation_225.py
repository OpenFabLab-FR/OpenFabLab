"""Use the rendered menu and its links, rather than calling internal URLs."""
import re
from html import unescape
from unittest import TestCase
from urllib.parse import urlsplit

from werkzeug.test import Client
from werkzeug.wrappers import Response

from tests import test_app as fixture


def link(response, label):
    for href, name in re.findall(r'<a\b[^>]*\bhref="([^"]*)"[^>]*>\s*([^<>]+?)\s*</a>', response.get_data(as_text=True)):
        if unescape(name) == label:
            return unescape(href)
    raise AssertionError(f'Lien absent : {label}')


class Navigation(TestCase):
    def test_statistics_navigation_and_exports(self):
        state = fixture.OpenFabLabTestCase()
        state.setUp()
        self.addCleanup(state.tearDown)
        with state.database() as db:
            db.execute("UPDATE app_settings SET value='1' WHERE key='setup_completed'")
        # Two actual WSGI mounts, with HTTPS as received from the simulated proxy.
        original = state.app.config['SESSION_COOKIE_PATH']
        self.addCleanup(state.app.config.__setitem__, 'SESSION_COOKIE_PATH', original)
        for prefix, origin in [('', 'http://localhost'), ('/stat', 'https://localhost')]:
            with self.subTest(prefix=prefix, origin=origin):
                client = Client(fixture.create_deployment_application(state.app, prefix), Response)
                state.app.config['SESSION_COOKIE_PATH'] = prefix or '/'
                def get(path):
                    self.assertTrue(urlsplit(path).path.startswith(prefix+'/'))
                    return client.get(path, base_url=origin)

                login = get(prefix+'/admin/connexion')
                token = re.search(r'name="csrf_token" value="([^"]+)"', login.text)[1]
                result = client.post(prefix+'/admin/connexion', base_url=origin,
                                     data={'pin':'1379','csrf_token':token}, follow_redirects=True)
                self.assertEqual(result.status_code, 200)
                frequency = get(link(result, 'Fréquentation'))
                self.assertEqual(frequency.status_code, 200)
                for tab, heading, filename in [
                    ('Bilans', 'Bilans et comparaisons', 'bilans.csv'),
                    ('Territoire', 'Rayonnement territorial', 'rayonnement-commune.csv'),
                ]:
                    target = link(frequency, tab)
                    for query in ('', '?debut=2025-11-01&fin=2025-11-30&format=csv'):
                        page = get(target+query)
                        self.assertEqual((page.status_code, page.mimetype), (200, 'text/html'))
                        self.assertNotIn('Content-Disposition', page.headers)
                        self.assertIn(heading, page.text)
                        self.assertEqual(get(link(page, 'Journée')).mimetype, 'text/html')
                    path = (unescape(re.search(r'formaction="([^"]+)"[^>]*>Exporter le CSV', page.text)[1])
                            if tab=='Bilans' else link(page, 'CSV des communes'))
                    csv = get(path)
                    self.assertEqual((csv.status_code, csv.mimetype), (200, 'text/csv'))
                    self.assertIn(f'filename="{filename}"', csv.headers['Content-Disposition'])
