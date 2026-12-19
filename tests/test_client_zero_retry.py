from unittest.mock import patch
import responses
import requests

from .helpers import ClientTestCase


class TestClientZeroRetry(ClientTestCase):

    def setUp(self):
        super().setUp()
        self.client.max_retries = 0
        self.client.enable_retry(True)
        self.url = "{}/payments/{}".format(
            self.base_url, self.payment_id
        )

    @responses.activate
    def test_negative_retries_performs_initial_request(self):
        self.client.max_retries = -1
        expected = {"id": self.payment_id, "status": "captured"}
        responses.add(responses.GET, self.url, json=expected, status=200)

        result = self.client.payment.fetch(self.payment_id)

        self.assertEqual(len(responses.calls), 1)
        self.assertEqual(result, expected)

    @responses.activate
    def test_zero_retries_performs_initial_request(self):
        expected = {
            "id": self.payment_id,
            "status": "captured"
        }

        responses.add(
            responses.GET,
            self.url,
            json=expected,
            status=200
        )

        result = self.client.payment.fetch(self.payment_id)

        self.assertEqual(len(responses.calls), 1)
        self.assertEqual(result, expected)

    @responses.activate
    def test_zero_retries_propagates_connection_error(self):
        responses.add(
            responses.GET,
            self.url,
            body=requests.exceptions.ConnectionError(
                "Connection failed"
            )
        )

        with self.assertRaises(requests.exceptions.ConnectionError):
            self.client.payment.fetch(self.payment_id)

        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_zero_retries_propagates_timeout(self):
        responses.add(
            responses.GET,
            self.url,
            body=requests.exceptions.Timeout("Request timed out")
        )

        with self.assertRaises(requests.exceptions.Timeout):
            self.client.payment.fetch(self.payment_id)

        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_zero_retries_does_not_sleep(self):

        responses.add(
            responses.GET,
            self.url,
            body=requests.exceptions.ConnectionError(
                "Connection failed"
            )
        )

        with patch("razorpay.client.time.sleep") as sleep:
            with self.assertRaises(requests.exceptions.ConnectionError):
                self.client.payment.fetch(self.payment_id)

            sleep.assert_not_called()

        self.assertEqual(len(responses.calls), 1)

    @responses.activate
    def test_positive_retry_configuration_is_preserved(self):
        self.client.max_retries = 3

        responses.add(
            responses.GET,
            self.url,
            body=requests.exceptions.ConnectionError(
                "Connection failed"
            )
        )

        with patch("razorpay.client.time.sleep") as sleep:
            with self.assertRaises(requests.exceptions.ConnectionError):
                self.client.payment.fetch(self.payment_id)

        self.assertEqual(len(responses.calls), 3)
        self.assertEqual(sleep.call_count, 2)
