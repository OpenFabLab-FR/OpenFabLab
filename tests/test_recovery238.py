"""Fictional mailbox and transport: no external actions."""
import re
import unittest
from unittest.mock import patch
from tests import test_families
import welcome_mail as mail


class Recovery(unittest.TestCase):
    url = '/identifiant/recuperation'
    adult = 'person0@example.invalid'

    def setUp(self):
        self.f = test_families.FamilyTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.db = self.f.db
        self.client = self.f.client
        self.conf = dict(host='smtp.example.invalid', security='tls', sender_email='mail@example.invalid')
        self.ready = patch.object(mail, 'recovery_enabled', return_value=True)
        self.ready.start()
        self.addCleanup(self.ready.stop)

    def form(self, email):
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200)
        fields = dict(re.findall('name="(evolution_csrf|nonce)" value="([^"]+)"', page.get_data(as_text=True)))
        return dict(fields, email=email)

    def test_public_neutral_and_limits(self):
        with patch.object(mail,'queue_recovery') as queue:
            for address in [self.adult, 'unknown@example.invalid', self.adult, self.adult]:
                data = self.form(address)
                response = self.client.post(self.url, data=data)
                self.assertEqual((response.status_code,response.location),(303,self.url+'?fin=1'))
                result = self.client.get(response.location).get_data(as_text=True)
                self.assertIn('Demande prise en compte', result)
                self.assertNotIn(address,result)
                self.assertEqual(self.client.post(self.url, data=data).status_code,400)
            self.assertEqual(queue.call_count,3)
            self.assertEqual(self.client.post(self.url,data={'email':self.adult}).status_code,400)
            self.assertIn('invalide',self.client.post(self.url,data=self.form('bad')).get_data(as_text=True))
            self.assertEqual(queue.call_count,3)

    def test_delivery(self):
        def deliver(email):
            return mail.deliver_recovery(self.db, 'fictional.db', email, 'fr')
        with patch.object(mail, 'load_config', return_value=self.conf), patch.object(mail,'send') as send:
            self.assertFalse(deliver('person2@example.invalid'))
            self.assertFalse(deliver('unknown@example.invalid'))
            self.assertTrue(deliver(self.adult))
            message = send.call_args.args[1]
            self.assertEqual(message['To'],self.adult)
            self.assertIn('2001',message.get_body(('plain',)).get_content())
            self.assertEqual(next(message.iter_attachments()).get_content_type(),'image/png')
            send.side_effect=OSError()
            self.assertFalse(deliver(self.adult))
            self.db.execute('UPDATE users SET email=? WHERE id=?',(self.adult,self.f.b))
            self.assertFalse(deliver(self.adult))
            self.db.execute('UPDATE users SET active=0 WHERE email=?',(self.adult,))
            self.assertFalse(deliver(self.adult))
            self.assertEqual(send.call_count,2)

    def test_disabled(self):
        with patch.object(mail,'recovery_enabled',return_value=False):
            self.assertEqual(self.client.get(self.url).status_code,404)
            self.assertNotIn(self.url,self.client.get('/identification').get_data(as_text=True))
