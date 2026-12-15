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
pip install -e .
python -m unittest
```

Install the package itself before running the tests. Without `pip install -e .`, `Client._get_version` raises `UnboundLocalError` and 150 of the 158 tests error. CI avoids this by running `setup.py install` first.

Tests use `responses` with JSON fixtures in `tests/mocks/`; `mock_file('name')` returns the raw text of a fixture. Test classes subclass `ClientTestCase` in `tests/helpers.py`. `.github/workflows/ci.yml` tests Python 3.10. `.github/workflows/python.yml` lists a version matrix but never passes it to `setup-python`, so every one of its jobs runs the runner's default Python 3.

## Add a resource

1. `razorpay/resources/<snake>.py`, with `base_url` built from `URL` (add any new fragment to `razorpay/constants/url.py`).
2. Import it in `razorpay/resources/__init__.py` (and `__all__`) and in `razorpay/__init__.py`.
3. `tests/test_client_<snake>.py` and fixtures in `tests/mocks/`.
4. `documents/<name>.md` and a link in `README.md`.

## Gotchas

- Signature verifiers raise `SignatureVerificationError` on a mismatch and return True on a match. A missing parameter is handled differently: most verifiers raise `KeyError`, and `verify_payment_link_signature` returns False when `razorpay_payment_id`, `payment_link_reference_id` or `payment_link_status` is missing.
- Existing methods share a mutable `data={}` default. In new methods use `data=None`.
- `razorpay/resources/payment.py` defines `refund` twice and the second definition wins. Check which one you are editing.

## Compatibility

Changes must not break existing users. Merchants upgrade on their own schedule, so a release has to be safe to install over the previous one.

- Keep every public method, parameter name, return shape and exception type working as before.
- Add new parameters as optional, with defaults that keep the old behaviour.
- To retire something, deprecate it and keep it working. Do not remove or rename it.
- Do not raise the minimum supported runtime or dependency versions. No minimum is written down: `setup.py` sets no `python_requires` and still lists Python 3.4 to 3.6, but `client.py` uses f-strings, so nothing below 3.6 can import the package. CI tests only 3.10 and the runner's default Python 3, so it will not catch a change that breaks an older version.
- Keep deprecated methods such as `fetch_all()` working. If you fix `payment.refund`, every call form that works today must still work.

## Pull requests

- Branch: a short slug (`added-cancel-token`, `fix/pkg_resource-deprecation`), or `bump_version_X.Y.Z` for a release.
- Title: a plain sentence, with an optional `feat:` or `fix:` prefix.
- A feature or fix PR holds the code, tests and `documents/` only. Leave `CHANGELOG.md` and the version to the release PR.
- A release is its own PR titled `bump version X.Y.Z`. It changes `setup.py` and `CHANGELOG.md` (Keep a Changelog style, Unreleased moved under the new version). Then tag `vX.Y.Z`; the `publish` job in `.github/workflows/ci.yml` uploads with twine on `v*` tags. Afterwards check that https://pypi.org/project/razorpay/ lists the new version: 1.5.0 was tagged but never reached PyPI. If it is missing, a maintainer uploads it by hand with twine.
- Link the Razorpay API doc page in the description and keep the template's test-case-document table.
