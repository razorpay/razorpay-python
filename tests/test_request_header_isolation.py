import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests
from requests.structures import CaseInsensitiveDict

import razorpay


class RequestHeaderIsolationTest(unittest.TestCase):
    def setUp(self):
        self.received = []
        received = self.received

        class Handler(BaseHTTPRequestHandler):
            def handle_request(self):
                length = int(self.headers.get('Content-Length', 0))
                self.rfile.read(length)
                received.append((self.command, dict(self.headers)))
                payload = json.dumps({'ok': True}).encode()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_request

            def log_message(self, *args):
                pass

        self.server = HTTPServer(('127.0.0.1', 0), Handler)
        self.worker = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.worker.start()
        self.session = requests.Session()
        self.session.trust_env = False
        self.client = razorpay.Client(
            session=self.session,
            auth=('test_key', 'test_secret'),
            base_url='http://127.0.0.1:{}'.format(self.server.server_port)
        )

    def tearDown(self):
        self.session.close()
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()

    def test_device_mode_does_not_leak_from_get(self):
        headers = {'X-Trace': 'trace'}
        self.client.device_activity.get_status('activity_test',
                                               device_mode='wired', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = CaseInsensitiveDict(self.received[0][1])
        second = CaseInsensitiveDict(self.received[1][1])
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wired')
        self.assertNotIn('X-Razorpay-Device-Mode', second)
        self.assertEqual(headers, {'X-Trace': 'trace'})

    def test_device_mode_and_content_type_do_not_leak_from_post(self):
        headers = CaseInsensitiveDict({'X-Trace': 'trace'})
        self.client.device_activity.create({'action': 'test'},
                                           device_mode='wireless', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = CaseInsensitiveDict(self.received[0][1])
        second = CaseInsensitiveDict(self.received[1][1])
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wireless')
        self.assertEqual(first['Content-Type'], 'application/json')
        self.assertNotIn('X-Razorpay-Device-Mode', second)
        self.assertNotIn('Content-Type', second)
        self.assertEqual(dict(headers), {'X-Trace': 'trace'})

    def test_all_request_methods_leave_caller_headers_unchanged(self):
        for method in ('get', 'post', 'patch', 'put', 'delete', 'file'):
            with self.subTest(method=method):
                headers = {'X-Trace': 'trace'}
                data = {'file': b'synthetic'} if method == 'file' else {}
                result = getattr(self.client, method)('/test', data, headers=headers)
                self.assertEqual(result, {'ok': True})
                sent = CaseInsensitiveDict(self.received[-1][1])
                self.assertEqual(sent['X-Trace'], 'trace')
                self.assertIn('Razorpay-Python/', sent['User-Agent'])
                if method in ('post', 'patch', 'put', 'delete'):
                    self.assertEqual(sent['Content-Type'], 'application/json')
                self.assertEqual(headers, {'X-Trace': 'trace'})

    def test_explicit_caller_device_mode_is_preserved(self):
        headers = {'X-Razorpay-Device-Mode': 'wired'}
        self.client.device_activity.get_status('activity_test',
                                               device_mode='wireless', headers=headers)
        self.client.order.fetch('order_test', headers=headers)
        first = CaseInsensitiveDict(self.received[0][1])
        second = CaseInsensitiveDict(self.received[1][1])
        self.assertEqual(first['X-Razorpay-Device-Mode'], 'wireless')
        self.assertEqual(second['X-Razorpay-Device-Mode'], 'wired')
        self.assertEqual(headers, {'X-Razorpay-Device-Mode': 'wired'})
