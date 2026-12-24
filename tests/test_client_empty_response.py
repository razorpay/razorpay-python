import responses

from .helpers import ClientTestCase


class TestEmptyResponse(ClientTestCase):
    """A 204 No Content response has no JSON body, so it must come back as an empty dict."""

    @responses.activate
    def test_204_returns_empty_dict(self):
        url = "{}/virtual_accounts/{}/allowed_payers/{}".format(
            self.base_url, 'fake_virtual_account_id', 'fake_allowed_player_id')
        responses.add(responses.DELETE, url, status=204)

        response = self.client.virtual_account.delete_allowed_player(
            'fake_virtual_account_id', 'fake_allowed_player_id')

        self.assertIsInstance(response, dict)
        self.assertEqual(response, {})

    @responses.activate
    def test_json_body_is_still_parsed(self):
        url = "{}/customers/{}".format(self.base_url, self.customer_id)
        responses.add(responses.GET, url, status=200,
                      body='{"id": "fake_customer_id", "entity": "customer"}')

        response = self.client.customer.fetch(self.customer_id)

        self.assertIsInstance(response, dict)
        self.assertEqual(response['id'], self.customer_id)
