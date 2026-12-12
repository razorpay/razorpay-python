# razorpay-python

Official Python SDK for the Razorpay API (PyPI `razorpay`, MIT). The only runtime dependency is `requests`.

## Layout

- `razorpay/client.py`: `Client(auth=(key_id, key_secret))`. Resource classes are found by module name at import, so `client.token` exists once `Token` does.
- `razorpay/resources/<snake>.py`: one class per resource, named in CamelCase after the file (`device_activity.py` holds `DeviceActivity`), subclassing `Resource`.
- `razorpay/constants/url.py`: URL fragments. `razorpay/utility/utility.py`: signature checks.
- `documents/<name>.md`: per-resource docs, linked from `README.md`.

## Commands

```bash
pip install requests responses coverage
python -m unittest
```

Tests use `responses` with JSON fixtures in `tests/mocks/`; `mock_file('name')` returns the raw text of a fixture. Test classes subclass `ClientTestCase` in `tests/helpers.py`. CI runs Python 3.10.

## Add a resource

1. `razorpay/resources/<snake>.py`, with `base_url` built from `URL` (add any new fragment to `razorpay/constants/url.py`).
2. Import it in `razorpay/resources/__init__.py` (and `__all__`) and in `razorpay/__init__.py`.
3. `tests/test_client_<snake>.py` and fixtures in `tests/mocks/`.
4. `documents/<name>.md` and a link in `README.md`.

## Gotchas

- Signature verifiers raise `SignatureVerificationError` on a mismatch. They never return False.
- Existing methods share a mutable `data={}` default. In new methods use `data=None`.
- `razorpay/resources/payment.py` defines `refund` twice and the second definition wins. Check which one you are editing.

## Compatibility

Changes must not break existing users. Merchants upgrade on their own schedule, so a release has to be safe to install over the previous one.

- Keep every public method, parameter name, return shape and exception type working as before.
- Add new parameters as optional, with defaults that keep the old behaviour.
- To retire something, deprecate it and keep it working. Do not remove or rename it.
- Do not raise the minimum supported runtime or dependency versions.
- Keep deprecated methods such as `fetch_all()` working. If you fix `payment.refund`, every call form that works today must still work.

## Pull requests

- Branch: a short slug (`added-cancel-token`, `fix/pkg_resource-deprecation`), or `bump_version_X.Y.Z` for a release.
- Title: a plain sentence, with an optional `feat:` or `fix:` prefix.
- A feature or fix PR holds the code, tests and `documents/` only. Leave `CHANGELOG.md` and the version to the release PR.
- A release is its own PR titled `bump version X.Y.Z`. It changes `setup.py` and `CHANGELOG.md` (Keep a Changelog style, Unreleased moved under the new version). Then tag `vX.Y.Z`; the `publish` job in `.github/workflows/ci.yml` uploads with twine on `v*` tags.
- Link the Razorpay API doc page in the description and keep the template's test-case-document table.
