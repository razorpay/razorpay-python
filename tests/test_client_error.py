import responses
import json

from .helpers import ClientTestCase
from razorpay.errors import BadRequestError, GatewayError, ServerError


class TestClientError(ClientTestCase):

    def setUp(self):
        super(TestClientError, self).setUp()
        self.base_url = '{}/payments'.format(self.base_url)

    @responses.activate
    def test_payment_with_invalid_options(self):
        count = 10000
        result = {
            'error':
            {
                'field': 'count',
                'code': 'BAD_REQUEST_ERROR',
                'description': 'The count may not be greater than 100.'
            }
        }

        url = '{}?count={}'.format(self.base_url, count)
        responses.add(responses.GET, url, status=400, body=json.dumps(result),
                      match_querystring=True)
        self.assertRaises(
            BadRequestError,
            self.client.payment.all,
            {'count': count})

    @responses.activate
    def test_gateway_error(self):
        count = 10
        result = {
            'error':
            {
                'code': 'GATEWAY_ERROR',
                'description': 'Payment processing failed due to error at bank/wallet gateway'
            }
        }

        url = '{}?count={}'.format(self.base_url, count)
        responses.add(responses.GET, url, status=504, body=json.dumps(result),
                      match_querystring=True)
        self.assertRaises(
            GatewayError,
            self.client.payment.all,
            {'count': count})

    @responses.activate
    def test_server_error(self):
        count = 10
        result = {
            'error':
            {
                'code': 'SERVER_ERROR',
                'description': 'The server encountered an error. The incident has been reported to admins.'
            }
        }

        url = '{}?count={}'.format(self.base_url, count)
        responses.add(responses.GET, url, status=500, body=json.dumps(result),
                      match_querystring=True)
        self.assertRaises(
            ServerError,
            self.client.payment.all,
            {'count': count})

    @responses.activate
    def test_unknown_error(self):
        count = 10
        result = {
            'error':
            {
                'code': 'UNKNOWN_ERROR',
                'description': 'No Description'
            }
        }

        url = '{}?count={}'.format(self.base_url, count)
        responses.add(responses.GET, url, status=500, body=json.dumps(result),
                      match_querystring=True)
        self.assertRaises(
            ServerError,
            self.client.payment.all,
            {'count': count})

    @responses.activate
    def test_html_gateway_error_body(self):
        url = '{}/{}'.format(self.base_url, self.payment_id)
        responses.add(responses.GET, url, status=502,
                      body='<html><body><h1>502 Bad Gateway</h1></body></html>',
                      content_type='text/html')

        with self.assertRaises(GatewayError) as error:
            self.client.payment.fetch(self.payment_id)

        self.assertIn('502', str(error.exception))

    @responses.activate
    def test_empty_gateway_timeout_body(self):
        url = '{}/{}'.format(self.base_url, self.payment_id)
        responses.add(responses.GET, url, status=504, body='',
                      content_type='text/html')

        with self.assertRaises(GatewayError) as error:
            self.client.payment.fetch(self.payment_id)

        self.assertIn('504', str(error.exception))

    @responses.activate
    def test_html_server_error_body(self):
        url = '{}/{}'.format(self.base_url, self.payment_id)
        responses.add(responses.GET, url, status=500,
                      body='<html><body>Internal Server Error</body></html>',
                      content_type='text/html')

        with self.assertRaises(ServerError) as error:
            self.client.payment.fetch(self.payment_id)

        self.assertIn('500', str(error.exception))

    @responses.activate
    def test_json_body_without_description_keeps_the_status_message(self):
        # A JSON body that carries no description used to raise with an empty
        # message, which tells the caller nothing about what failed.
        url = '{}/{}'.format(self.base_url, self.payment_id)
        responses.add(responses.GET, url, status=500, body=json.dumps({}))

        with self.assertRaises(ServerError) as error:
            self.client.payment.fetch(self.payment_id)

        self.assertIn('500', str(error.exception))
        self.assertIn(self.payment_id, str(error.exception))

    @responses.activate
    def test_json_error_body_keeps_its_exception_type(self):
        # A JSON error envelope keeps raising the exception type it always did,
        # even on a 502, so existing `except ServerError` handlers still catch it.
        result = {
            'error': {
                'code': 'UNKNOWN_ERROR',
                'description': 'No Description'
            }
        }

        url = '{}/{}'.format(self.base_url, self.payment_id)
        responses.add(responses.GET, url, status=502, body=json.dumps(result))

        self.assertRaises(
            ServerError,
            self.client.payment.fetch,
            self.payment_id)
