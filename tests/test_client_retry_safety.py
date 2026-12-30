import io
import json
import socket
import unittest
from contextlib import redirect_stdout

import requests

import razorpay

try:  # urllib3 2.x only: 1.26 raises NewConnectionError for a failed lookup
    from urllib3.exceptions import MaxRetryError as _MaxRetryError
    from urllib3.exceptions import NameResolutionError as _NameResolutionError
except ImportError:  # pragma: no cover - urllib3 1.x on Python 3.6
    _MaxRetryError = None
    _NameResolutionError = None


class StubSession(object):
    """Session stub that raises a given exception for the first N calls."""

    def __init__(self, exc, fail_times=None, body=None):
        self.exc = exc
        self.fail_times = fail_times
        self.body = body if body is not None else {"id": "fake_id"}
        self.calls = []

    def _respond(self, method, url, **kwargs):
        self.calls.append((method, url))
        if self.fail_times is None or len(self.calls) <= self.fail_times:
            raise self.exc
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(self.body).encode()
        response.headers["Content-Type"] = "application/json"
        return response

    def get(self, url, **kwargs):
        return self._respond("get", url, **kwargs)

    def post(self, url, **kwargs):
        return self._respond("post", url, **kwargs)

    def patch(self, url, **kwargs):
        return self._respond("patch", url, **kwargs)

    def put(self, url, **kwargs):
        return self._respond("put", url, **kwargs)

    def delete(self, url, **kwargs):
        return self._respond("delete", url, **kwargs)


def make_client(session, retry=True):
    client = razorpay.Client(session=session, auth=("key_id", "key_secret"),
                             initial_delay=0.001, max_delay=0.001, jitter=0)
    client.enable_retry(retry)
    return client


class TestRetrySafety(unittest.TestCase):
    """A request that may already have been processed must not be replayed.

    A read timeout or a connection reset after the request was sent leaves the
    outcome unknown: the API may have applied it. Replaying a POST or PATCH
    then moves money twice. Only a connection that was never established
    (ConnectTimeout) is safe to replay for every method.
    """

    def setUp(self):
        self.max_retries = razorpay.Client.DEFAULTS["max_retries"]

    def _call(self, fn):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                return fn(), None
            except Exception as exc:  # noqa: BLE001 - the exception is the assertion
                return None, exc

    def test_post_read_timeout_is_not_retried(self):
        session = StubSession(requests.exceptions.ReadTimeout("read timed out"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ReadTimeout)
        self.assertEqual(len(session.calls), 1)

    def test_post_connection_reset_is_not_retried(self):
        session = StubSession(requests.exceptions.ConnectionError("connection reset by peer"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.capture("pay_1", 100))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), 1)

    def test_patch_read_timeout_is_not_retried(self):
        session = StubSession(requests.exceptions.ReadTimeout("read timed out"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.order.edit("order_1", {"notes": {"a": "b"}}))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ReadTimeout)
        self.assertEqual(len(session.calls), 1)

    def test_post_connect_timeout_is_retried(self):
        session = StubSession(requests.exceptions.ConnectTimeout("connect timed out"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ConnectTimeout)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_retries_after_connect_timeout_that_recovers(self):
        session = StubSession(requests.exceptions.ConnectTimeout("connect timed out"),
                              fail_times=1, body={"id": "rfnd_1"})
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(exc)
        self.assertEqual(result, {"id": "rfnd_1"})
        self.assertEqual(len(session.calls), 2)

    @unittest.skipIf(_NameResolutionError is None,
                     "urllib3 1.x has no NameResolutionError")
    def test_post_dns_failure_is_retried(self):
        """urllib3 2.x reports a failed DNS lookup as NameResolutionError.

        It subclasses NewConnectionError, so a name check that only looks at the
        exact class name misses it and a POST is not retried even though nothing
        was sent.
        """
        cause = _NameResolutionError(
            "api.razorpay.com", None,
            socket.gaierror(-2, "Name or service not known"))
        exc = requests.exceptions.ConnectionError(
            _MaxRetryError(None, "/v1/payments", cause))
        session = StubSession(exc)
        client = make_client(session)
        result, error = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(error, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_dns_failure_by_class_name_is_retried(self):
        """An error whose own class is NameResolutionError is pre-send.

        This runs on every supported urllib3 version without needing the 2.x
        class: the stand-in carries that class name and a message with none of
        the known markers, so only the class-name check can match it.
        """

        class NameResolutionError(Exception):
            """Stand-in for urllib3 2.x's NameResolutionError."""

        session = StubSession(requests.exceptions.ConnectionError(
            NameResolutionError("lookup failed")))
        client = make_client(session)
        result, error = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(error, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_dns_failure_of_a_subclass_is_retried(self):
        """A subclass of NameResolutionError matches through the MRO walk.

        The concrete error's own class name is different, so an exact class-name
        check would miss it; only walking the MRO finds the parent it inherits
        from.
        """

        class NameResolutionError(Exception):
            """Stand-in for urllib3 2.x's NameResolutionError."""

        class ResolverFailed(NameResolutionError):
            """Own name differs from the class the check looks for."""

        session = StubSession(requests.exceptions.ConnectionError(
            ResolverFailed("lookup failed")))
        client = make_client(session)
        result, error = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(error, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_dns_failure_message_only_is_retried(self):
        """Older urllib3 carries the same failure only in the message text."""
        exc = requests.exceptions.ConnectionError(
            "Failed to establish a new connection: [Errno -2] Name or service not known")
        session = StubSession(exc)
        client = make_client(session)
        result, error = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(error, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_get_read_timeout_is_still_retried(self):
        session = StubSession(requests.exceptions.ReadTimeout("read timed out"))
        client = make_client(session)
        result, exc = self._call(lambda: client.payment.fetch("pay_1"))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ReadTimeout)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_delete_read_timeout_is_still_retried(self):
        session = StubSession(requests.exceptions.ReadTimeout("read timed out"))
        client = make_client(session)
        result, exc = self._call(lambda: client.item.delete("item_1"))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ReadTimeout)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_read_timeout_with_retry_disabled_unchanged(self):
        session = StubSession(requests.exceptions.ReadTimeout("read timed out"))
        client = make_client(session, retry=False)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ReadTimeout)
        self.assertEqual(len(session.calls), 1)

    def test_post_refused_connection_is_retried(self):
        # A refused connection or a DNS failure never reaches the API, so a
        # POST is safe to replay. requests reports both as a plain
        # ConnectionError wrapping urllib3's NewConnectionError.
        session = StubSession(requests.exceptions.ConnectionError(
            "HTTPConnectionPool(host='127.0.0.1', port=9): Max retries exceeded "
            "(Caused by NewConnectionError(\"Failed to establish a new connection: "
            "[Errno 111] Connection refused\"))"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertIsInstance(exc, requests.exceptions.ConnectionError)
        self.assertEqual(len(session.calls), self.max_retries)

    def test_post_connection_reset_is_still_not_retried(self):
        session = StubSession(requests.exceptions.ConnectionError(
            "('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer'))"))
        client = make_client(session)
        result, exc = self._call(
            lambda: client.payment.refund("pay_1", {"amount": 100}))
        self.assertIsNone(result)
        self.assertEqual(len(session.calls), 1)


if __name__ == "__main__":
    unittest.main()
