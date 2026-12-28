import json

import responses
from requests.structures import CaseInsensitiveDict

from .helpers import ClientTestCase, mock_file


class RequestHeaderIsolationTest(ClientTestCase):
    def mock_device_status_and_order(self):
        responses.add(responses.GET,
                      self.base_url + '/devices/activity/activity_test',
                      status=200, body=mock_file('fake_device_activity_status'))
        responses.add(responses.GET, self.base_url + '/orders/order_test',
                      status=200, body=mock_file('fake_order'))

    @responses.activate
    def test_device_mode_does_not_leak_from_get(self):
        self.mock_device_status_and_order()
        headers = {'X-Trace': 'trace'}
        self.client.device_activity.get_status('activity_test',
                                               device_mode='wired', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = responses.calls[0].request.headers
        second = responses.calls[1].request.headers
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wired')
        self.assertNotIn('X-Razorpay-Device-Mode', second)
        self.assertEqual(headers, {'X-Trace': 'trace'})

    @responses.activate
    def test_device_mode_and_content_type_do_not_leak_from_post(self):
        responses.add(responses.POST, self.base_url + '/devices/activity',
                      status=200, body=mock_file('fake_device_activity'))
        responses.add(responses.GET, self.base_url + '/orders/order_test',
                      status=200, body=mock_file('fake_order'))
        headers = CaseInsensitiveDict({'X-Trace': 'trace'})
        self.client.device_activity.create({'action': 'test'},
                                           device_mode='wireless', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = responses.calls[0].request.headers
        second = responses.calls[1].request.headers
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wireless')
        self.assertEqual(first['Content-Type'], 'application/json')
        self.assertNotIn('X-Razorpay-Device-Mode', second)
        self.assertNotIn('Content-Type', second)
        self.assertEqual(dict(headers), {'X-Trace': 'trace'})

    @responses.activate
    def test_all_request_methods_leave_caller_headers_unchanged(self):
        result_body = mock_file('fake_order')
        for method in ('get', 'post', 'patch', 'put', 'delete', 'file'):
            with self.subTest(method=method):
                path = '/v1/test/' + method
                url = self.base_url + '/test/' + method
                http_method = 'POST' if method == 'file' else method.upper()
                responses.add(http_method, url, status=200, body=result_body)
                headers = {'X-Trace': 'trace'}
                data = {'file': b'synthetic'} if method == 'file' else {}
                result = getattr(self.client, method)(path, data, headers=headers)
                self.assertEqual(result, json.loads(result_body))
                sent = responses.calls[-1].request.headers
                self.assertEqual(sent['X-Trace'], 'trace')
                self.assertIn('Razorpay-Python/', sent['User-Agent'])
                if method in ('post', 'patch', 'put', 'delete'):
                    self.assertEqual(sent['Content-Type'], 'application/json')
                if method == 'file':
                    self.assertTrue(sent['Content-Type'].startswith('multipart/form-data;'))
                self.assertEqual(headers, {'X-Trace': 'trace'})

    @responses.activate
    def test_explicit_caller_device_mode_is_preserved(self):
        self.mock_device_status_and_order()
        headers = {'X-Razorpay-Device-Mode': 'wired'}
        self.client.device_activity.get_status('activity_test',
                                               device_mode='wireless', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = responses.calls[0].request.headers
        second = responses.calls[1].request.headers
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wireless')
        self.assertEqual(second['X-Razorpay-Device-Mode'], 'wired')
        self.assertEqual(headers, {'X-Razorpay-Device-Mode': 'wired'})
