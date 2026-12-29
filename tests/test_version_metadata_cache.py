import importlib.metadata
from unittest.mock import patch

import responses

from razorpay import Client
from .helpers import ClientTestCase, mock_file


class VersionMetadataCacheTest(ClientTestCase):
    @responses.activate
    def test_repeated_requests_cache_metadata_per_client_and_keep_user_agent(self):
        url = self.base_url + '/payments/' + self.payment_id
        responses.add(responses.GET, url, body=mock_file('fake_payment'), status=200,
                      content_type='application/json')
        self.client.set_app_details({'title': 'app', 'version': '1'})
        with patch('importlib.metadata.version', wraps=importlib.metadata.version) as lookup:
            for _ in range(4):
                self.client.payment.fetch(self.payment_id)
            self.client.set_app_details({'title': 'second-app', 'version': '2'})
            self.client.payment.fetch(self.payment_id)
            other = Client(auth=('key_id', 'key_secret'))
            other.payment.fetch(self.payment_id)
            calls = lookup.call_count
        version = importlib.metadata.version('razorpay')
        self.assertEqual(6, len(responses.calls))
        self.assertTrue(all(call.request.headers['User-Agent'].startswith(
            'Razorpay-Python/' + version + ' ') for call in responses.calls))
        self.assertIn('app/1', responses.calls[0].request.headers['User-Agent'])
        self.assertIn('second-app/2', responses.calls[4].request.headers['User-Agent'])
        self.assertNotIn('app/1', responses.calls[5].request.headers['User-Agent'])
        self.assertEqual(2, calls)
