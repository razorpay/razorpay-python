import hashlib
import hmac

import responses

import razorpay
from .helpers import mock_file, ClientTestCase
from razorpay.errors import SignatureVerificationError


def _hmac(key, msg):
    """HMAC-SHA256 hexdigest, the way the SDK signs/verifies."""
    return hmac.new(key.encode('utf-8'), msg.encode('utf-8'),
                    hashlib.sha256).hexdigest()


class TestClientValidator(ClientTestCase):

    def setUp(self):
        super(TestClientValidator, self).setUp()

    @responses.activate
    def test_verify_payment_signature(self):
        sig = 'b2335e3b0801106b84a7faff035df56ecffde06918c9ddd1f0fafbb37a51cc89'
        parameters = {}
        parameters['razorpay_order_id'] = 'fake_order_id'
        parameters['razorpay_payment_id'] = 'fake_payment_id'
        parameters['razorpay_signature'] = sig

        self.assertEqual(
             self.client.utility.verify_payment_signature(parameters),
             True)

    @responses.activate
    def test_subscription_payment_signature(self):
        # Signature is computed with the merchant API secret (client.auth[1]),
        # not a secret passed inside the callback params.
        sig = '1b6f8e6414622b8f0813a8d76ec974b7e3dc45da0c6ea88fa34d6186f582e14f'
        parameters = {}
        parameters['razorpay_subscription_id'] = 'sub_ID6MOhgkcoHj9I'
        parameters['razorpay_payment_id'] = 'pay_IDZNwZZFtnjyym'
        parameters['razorpay_signature'] = sig

        self.assertEqual(
             self.client.utility.verify_subscription_payment_signature(parameters),
             True)

    @responses.activate
    def test_verify_payment_link_signature(self):
        # Signature is computed with the merchant API secret (client.auth[1]),
        # not a secret passed inside the callback params.
        sig = 'ceb0382c4ad551c2ee2081825d01a1a38c5348ff5965c44f5fe14818eed1962f'
        parameters = {}
        parameters['razorpay_payment_id'] = 'pay_IH3d0ara9bSsjQ'
        parameters['payment_link_id'] = 'plink_IH3cNucfVEgV68'
        parameters['payment_link_reference_id'] = 'TSsd1989'
        parameters['payment_link_status'] = 'paid'
        parameters['razorpay_signature'] = sig

        self.assertEqual(
             self.client.utility.verify_payment_link_signature(parameters),
             True)

    @responses.activate
    def test_verify_payment_signature_with_exception(self):
        parameters = {}
        parameters['razorpay_order_id'] = 'fake_order_id'
        parameters['razorpay_payment_id'] = 'fake_payment_id'
        parameters['razorpay_signature'] = 'test_signature'

        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_payment_signature,
            parameters)

    @responses.activate
    def test_verify_invoice_payment_signature(self):
        sig = '25618cd49232eecb71991ac33e580ce9484f59c7000e494b8253bfccba817881'
        parameters = {
            'razorpay_invoice_id': 'inv_TestInvoiceId',
            'razorpay_invoice_receipt': 'receipt_123',
            'razorpay_invoice_status': 'paid',
            'razorpay_payment_id': 'pay_TestPaymentId',
            'razorpay_signature': sig,
            'secret': 'EnLs21M47BllR3X8PSFtjtbd'
        }
        self.assertEqual(
            self.client.utility.verify_invoice_payment_signature(parameters),
            True)

    @responses.activate
    def test_verify_invoice_payment_signature_null_receipt(self):
        sig = 'd99457d5e9ba484cc6ebc981647946ba1b32c93975c33135ff00eb11256967cd'
        parameters = {
            'razorpay_invoice_id': 'inv_TestInvoiceId',
            'razorpay_invoice_receipt': None,
            'razorpay_invoice_status': 'paid',
            'razorpay_payment_id': 'pay_TestPaymentId',
            'razorpay_signature': sig,
            'secret': 'EnLs21M47BllR3X8PSFtjtbd'
        }
        self.assertEqual(
            self.client.utility.verify_invoice_payment_signature(parameters),
            True)

    @responses.activate
    def test_verify_invoice_payment_signature_with_exception(self):
        parameters = {
            'razorpay_invoice_id': 'inv_TestInvoiceId',
            'razorpay_invoice_receipt': 'receipt_123',
            'razorpay_invoice_status': 'paid',
            'razorpay_payment_id': 'pay_TestPaymentId',
            'razorpay_signature': 'wrong_signature',
            'secret': 'EnLs21M47BllR3X8PSFtjtbd'
        }
        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_invoice_payment_signature,
            parameters)

    @responses.activate
    def test_verify_webhook_signature(self):
        secret = self.client.auth[1]
        sig = 'd60e67fd884556c045e9be7dad57903e33efc7172c17c6e3ef77db42d2b366e9'
        body = mock_file('fake_payment_authorized_webhook')

        self.assertEqual(
             self.client.utility.verify_webhook_signature(body, sig, secret),
             True)

    @responses.activate
    def test_verify_webhook_signature_with_exception(self):
        secret = self.client.auth[1]
        sig = 'test_signature'
        body = ''

        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_webhook_signature,
            body,
            sig,
            secret)

    @responses.activate
    def test_payment_link_signature_ignores_params_secret(self):
        # A 'secret' injected into the callback params must NOT be used as the
        # HMAC key. A signature forged with an attacker-chosen secret must be
        # rejected, because verification uses the merchant secret (client.auth).
        import hmac
        import hashlib
        attacker_secret = 'attacker_chosen_secret'
        msg = 'plink_IH3cNucfVEgV68|TSsd1989|paid|pay_IH3d0ara9bSsjQ'
        forged = hmac.new(attacker_secret.encode(), msg.encode(),
                          hashlib.sha256).hexdigest()
        parameters = {
            'razorpay_payment_id': 'pay_IH3d0ara9bSsjQ',
            'payment_link_id': 'plink_IH3cNucfVEgV68',
            'payment_link_reference_id': 'TSsd1989',
            'payment_link_status': 'paid',
            'razorpay_signature': forged,
            'secret': attacker_secret,
        }
        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_payment_link_signature,
            parameters)

    @responses.activate
    def test_subscription_signature_ignores_params_secret(self):
        # Subscription equivalent of the payment-link test: a 'secret' injected
        # into the callback params must not be used as the HMAC key.
        import hmac
        import hashlib
        attacker_secret = 'attacker_chosen_secret'
        msg = 'pay_IDZNwZZFtnjyym|sub_ID6MOhgkcoHj9I'
        forged = hmac.new(attacker_secret.encode(), msg.encode(),
                          hashlib.sha256).hexdigest()
        parameters = {
            'razorpay_subscription_id': 'sub_ID6MOhgkcoHj9I',
            'razorpay_payment_id': 'pay_IDZNwZZFtnjyym',
            'razorpay_signature': forged,
            'secret': attacker_secret,
        }
        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_subscription_payment_signature,
            parameters)

    @responses.activate
    def test_payment_link_signature_unsigned_fails_closed(self):
        # A callback missing the signed fields must raise (fail closed), not
        # return False, so an unsigned callback cannot be treated as valid.
        self.assertRaises(
            SignatureVerificationError,
            self.client.utility.verify_payment_link_signature,
            {'razorpay_signature': 'whatever'})

    @responses.activate
    def test_payment_link_signature_missing_field_raises_verification_error(self):
        # Every signed field is required; a payload missing one (here
        # razorpay_signature / payment_link_id) must raise
        # SignatureVerificationError, not a raw KeyError.
        base = {
            'razorpay_payment_id': 'pay_IH3d0ara9bSsjQ',
            'payment_link_id': 'plink_IH3cNucfVEgV68',
            'payment_link_reference_id': 'TSsd1989',
            'payment_link_status': 'paid',
            'razorpay_signature': 'sig',
        }
        for missing in ('razorpay_signature', 'payment_link_id'):
            params = dict(base)
            del params[missing]
            self.assertRaises(
                SignatureVerificationError,
                self.client.utility.verify_payment_link_signature,
                params)

    @responses.activate
    def test_webhook_signature_empty_secret_fails_closed(self):
        # A webhook configured without a secret leads callers to pass an empty
        # secret. The signature below is what an attacker forges with the
        # publicly-known empty key -- without the guard it would be accepted,
        # so this test fails if the guard is removed.
        body = '{"event":"payment.captured"}'
        forged = _hmac('', body)
        for secret in ('', None):
            self.assertRaises(
                SignatureVerificationError,
                self.client.utility.verify_webhook_signature,
                body, forged, secret)

    @responses.activate
    def test_payment_signature_empty_secret_fails_closed(self):
        # SDK set up with an empty key secret. The signature is forged with the
        # empty key, so without the guard verification would return True.
        client = razorpay.Client(auth=('key_id', ''))
        msg = 'fake_order_id|fake_payment_id'
        parameters = {
            'razorpay_order_id': 'fake_order_id',
            'razorpay_payment_id': 'fake_payment_id',
            'razorpay_signature': _hmac('', msg),
        }
        self.assertRaises(
            SignatureVerificationError,
            client.utility.verify_payment_signature,
            parameters)

    @responses.activate
    def test_payment_signature_none_secret_fails_closed(self):
        # SDK set up with a None key secret. Before the fix, str(None) == 'None'
        # was used as the HMAC key, so a signature forged with the literal key
        # 'None' was accepted. This test forges with 'None' and must be rejected.
        client = razorpay.Client(auth=('key_id', None))
        msg = 'fake_order_id|fake_payment_id'
        parameters = {
            'razorpay_order_id': 'fake_order_id',
            'razorpay_payment_id': 'fake_payment_id',
            'razorpay_signature': _hmac('None', msg),
        }
        self.assertRaises(
            SignatureVerificationError,
            client.utility.verify_payment_signature,
            parameters)

    @responses.activate
    def test_subscription_signature_empty_secret_fails_closed(self):
        # Subscription verifier must also fail closed on an empty key secret,
        # against a signature forged with the empty key.
        client = razorpay.Client(auth=('key_id', ''))
        msg = 'pay_x|sub_x'
        parameters = {
            'razorpay_subscription_id': 'sub_x',
            'razorpay_payment_id': 'pay_x',
            'razorpay_signature': _hmac('', msg),
        }
        self.assertRaises(
            SignatureVerificationError,
            client.utility.verify_subscription_payment_signature,
            parameters)
