from io import BytesIO

import requests
import responses
import json

from .helpers import mock_file, ClientTestCase


class TestClientDocument(ClientTestCase):

    def setUp(self):
        super(TestClientDocument, self).setUp()
        self.base_url = f"{self.base_url}/documents"

    @responses.activate
    def test_document_fetch(self):
        result = mock_file('document')
        id = 'fake_document_id'
        url = f"{self.base_url}/{id}"
        responses.add(responses.GET, url, status=200, body=json.dumps(result),
                      match_querystring=True)
        self.assertEqual(self.client.document.fetch(id), result)

    @responses.activate
    def test_document_create(self):
        request = {
         'file': '',
         'purpose': 'dispute_evidence'
        }
        result = mock_file('document')
        url = self.base_url
        responses.add(responses.POST, url, status=200, body=json.dumps(result),
                      match_querystring=True)
        self.assertEqual(self.client.document.create(request), result)

    @responses.activate
    def test_document_retry_preserves_file_contents(self):
        self.client.enable_retry(True)
        self.client.initial_delay = 0
        responses.add(responses.POST, self.base_url, body=requests.Timeout())
        responses.add(responses.POST, self.base_url, json={'id': 'doc_test'})

        stream = BytesIO(b'skip this:evidence contents')
        stream.seek(len(b'skip this:'))
        upload = ('proof.pdf', stream, 'application/pdf')
        self.client.document.create({'file': upload, 'purpose': 'dispute_evidence'})

        self.assertEqual(len(responses.calls), 2)
        for call in responses.calls:
            body = call.request.body
            self.assertIn(b'evidence contents', body)
            self.assertNotIn(b'skip this:', body)
            self.assertIn(b'filename="proof.pdf"', body)
            self.assertIn(b'Content-Type: application/pdf', body)

    @responses.activate
    def test_document_retry_preserves_named_stream(self):
        self.client.enable_retry(True)
        self.client.initial_delay = 0
        responses.add(responses.POST, self.base_url, body=requests.ConnectionError())
        responses.add(responses.POST, self.base_url, json={'id': 'doc_test'})

        stream = BytesIO(b'proof contents')
        stream.name = 'proof.txt'
        self.client.document.create({'file': stream, 'purpose': 'dispute_evidence'})

        self.assertEqual(len(responses.calls), 2)
        for call in responses.calls:
            self.assertIn(b'proof contents', call.request.body)
            self.assertIn(b'filename="proof.txt"', call.request.body)
