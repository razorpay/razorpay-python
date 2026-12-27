import contextlib
import io
import json

import requests
import responses

import razorpay

from .helpers import ClientTestCase


class TestClientLogging(ClientTestCase):

    def setUp(self):
        super(TestClientLogging, self).setUp()
        self.url = '{}/payments/{}'.format(self.base_url, self.payment_id)

    @responses.activate
    def test_retry_is_logged_and_not_printed(self):
        responses.add(responses.GET, self.url,
                      body=requests.exceptions.ConnectionError('connection reset'))
        responses.add(responses.GET, self.url, status=200,
                      body=json.dumps({'id': self.payment_id}))

        client = razorpay.Client(auth=('key_id', 'key_secret'), initial_delay=0)
        client.enable_retry(True)

        stdout = io.StringIO()
        with self.assertLogs('razorpay.client', level='WARNING') as logs:
            with contextlib.redirect_stdout(stdout):
                result = client.payment.fetch(self.payment_id)

        self.assertEqual(result, {'id': self.payment_id})
        self.assertEqual(stdout.getvalue(), '')
        self.assertTrue(any('ConnectionError' in line for line in logs.output))

    @responses.activate
    def test_failed_request_is_logged_and_not_printed(self):
        responses.add(responses.GET, self.url,
                      body=requests.exceptions.ConnectionError('connection reset'))

        stdout = io.StringIO()
        with self.assertLogs('razorpay.client', level='WARNING') as logs:
            with contextlib.redirect_stdout(stdout):
                with self.assertRaises(requests.exceptions.ConnectionError):
                    self.client.payment.fetch(self.payment_id)

        self.assertEqual(stdout.getvalue(), '')
        self.assertTrue(any('Connection failed' in line for line in logs.output))

    @responses.activate
    def test_timeout_is_logged_and_not_printed(self):
        responses.add(responses.GET, self.url,
                      body=requests.exceptions.ReadTimeout('read timed out'))

        stdout = io.StringIO()
        with self.assertLogs('razorpay.client', level='WARNING') as logs:
            with contextlib.redirect_stdout(stdout):
                with self.assertRaises(requests.exceptions.ReadTimeout):
                    self.client.payment.fetch(self.payment_id)

        self.assertEqual(stdout.getvalue(), '')
        self.assertTrue(any('Request timed out' in line for line in logs.output))
