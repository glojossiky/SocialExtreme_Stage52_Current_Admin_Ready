# Stage 54 — Automated Testing & Quality Assurance

Stage 54 establishes repeatable backend, browser, payment, mobile, and load
checks with a GitHub Actions quality pipeline.

## Python/API/payment tests

From the repository root on Windows:

```powershell
python -m pip install -r requirements-test.txt
python -m playwright install chromium
python -m pytest
```

The suite uses isolated SQLite databases, exercises public health and
authenticated mobile APIs, and verifies sandbox checkout, signed/duplicate
webhooks, ledger crediting, idempotent payouts, and account balances. Payment
tests use test-only provider tokens and a local webhook secret; they never call
a real payment provider or transfer funds.

## Browser frontend checks

The `frontend` test runs Chromium against the Flask operations dashboard,
checks rendered dashboard sections, and submits an SLO through the real CSRF
protected form. Install the browser binary with the Playwright command above.

## Android and iOS

- Android local JVM tests cover verified deep links and live-publishing policy
  with Robolectric. Run `gradle testDebugUnitTest` from `mobile/android`; CI also
  assembles the debug APK.
- iOS Swift package tests cover deep links, share routing, and live-publishing
  policy. Run `swift test` from `mobile/ios` on macOS with Xcode/Swift installed.
- These are unit/contract tests, not substitutes for simulator/device UI,
  permission, signing, push, camera, or store-release testing.

## Load/stress testing

The test suite runs a bounded concurrent health-endpoint smoke test. For
controlled local or staging load checks:

```powershell
python scripts/load_test.py --url http://127.0.0.1:5000/api/health/live --requests 1000 --concurrency 40
```

The runner reports status counts, error rate, throughput, and p50/p95/max
latency; it exits non-zero when its configured error-rate or p95 threshold is
exceeded. Use an isolated staging environment for higher-volume tests and
coordinate any test against shared infrastructure.

## Continuous integration

`.github/workflows/ci.yml` runs Python unit/integration/API/payment/browser/load
tests on Python 3.12 and 3.13, Android unit tests plus a debug build, and iOS
Swift package tests on macOS for pushes, pull requests, and manual dispatch.
