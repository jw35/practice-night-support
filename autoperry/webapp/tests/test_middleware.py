from django.core import mail
from django.test import SimpleTestCase, override_settings


@override_settings(DEBUG=False, MANAGERS=[('Manager', 'manager@example.com')])
class BrokenLinkEmailTests(SimpleTestCase):

    def test_missing_slash_redirect_does_not_send_email(self):
        response = self.client.get('/help/shortcuts', HTTP_REFERER='http://testserver/')

        self.assertRedirects(response, '/help/shortcuts/', status_code=301)
        self.assertEqual(len(mail.outbox), 0)

    def test_broken_internal_link_still_sends_email(self):
        response = self.client.get('/help/missing', HTTP_REFERER='http://testserver/')

        self.assertEqual(response.status_code, 404)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Requested URL: /help/missing', mail.outbox[0].body)
