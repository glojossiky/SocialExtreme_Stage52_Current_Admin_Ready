"""Bounded concurrent HTTP smoke/load tester for configured service endpoints."""
import argparse
import json
import math
import os
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def _request_once(url, timeout, headers):
    started = time.perf_counter()
    try:
        with urlopen(Request(url, headers=headers), timeout=timeout) as response:
            status = response.status
        return time.perf_counter() - started, status, 200 <= status < 400
    except HTTPError as exc:
        return time.perf_counter() - started, exc.code, False
    except (URLError, TimeoutError, OSError):
        return time.perf_counter() - started, None, False


def run_load_test(url, requests=200, concurrency=20, timeout=5, bearer_token=None):
    parts = urlsplit(url)
    if parts.scheme not in {'http', 'https'} or not parts.netloc:
        raise ValueError('url must be an absolute HTTP(S) URL')
    if not 1 <= requests <= 1_000_000:
        raise ValueError('requests must be between 1 and 1000000')
    if not 1 <= concurrency <= 500:
        raise ValueError('concurrency must be between 1 and 500')
    if not 0.1 <= timeout <= 60:
        raise ValueError('timeout must be between 0.1 and 60 seconds')

    headers = {'User-Agent': 'SocialExtreme-QA-LoadTest/54'}
    if bearer_token:
        headers['Authorization'] = f'Bearer {bearer_token}'
    latencies = []
    statuses = {}
    failures = 0
    submitted = 0
    started = time.perf_counter()

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        pending = {}
        while submitted < min(requests, concurrency):
            pending[executor.submit(_request_once, url, timeout, headers)] = None
            submitted += 1
        while pending:
            completed, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in completed:
                pending.pop(future)
                latency, status, succeeded = future.result()
                latencies.append(latency)
                status_label = str(status) if status is not None else 'network_error'
                statuses[status_label] = statuses.get(status_label, 0) + 1
                failures += not succeeded
                if submitted < requests:
                    pending[executor.submit(_request_once, url, timeout, headers)] = None
                    submitted += 1

    elapsed = max(time.perf_counter() - started, 0.000001)
    ordered = sorted(latencies)
    p50 = ordered[math.ceil(0.50 * len(ordered)) - 1]
    p95 = ordered[math.ceil(0.95 * len(ordered)) - 1]
    return {
        'url': f'{parts.scheme}://{parts.netloc}{parts.path}',
        'requests': requests,
        'concurrency': concurrency,
        'failures': failures,
        'error_rate': failures / requests,
        'status_counts': statuses,
        'duration_seconds': round(elapsed, 3),
        'requests_per_second': round(requests / elapsed, 2),
        'latency_ms': {
            'p50': round(p50 * 1000, 2),
            'p95': round(p95 * 1000, 2),
            'max': round(max(ordered) * 1000, 2),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True, help='Absolute HTTP(S) endpoint to test')
    parser.add_argument('--requests', type=int, default=200)
    parser.add_argument('--concurrency', type=int, default=20)
    parser.add_argument('--timeout', type=float, default=5)
    parser.add_argument('--bearer-token-env', help='Environment variable holding an optional bearer token')
    parser.add_argument('--max-error-rate', type=float, default=0)
    parser.add_argument('--max-p95-ms', type=float, default=2000)
    args = parser.parse_args()
    if not 0 <= args.max_error_rate <= 1 or args.max_p95_ms <= 0:
        parser.error('error-rate and p95 thresholds must be positive values in range')
    token = os.getenv(args.bearer_token_env, '') if args.bearer_token_env else ''
    if args.bearer_token_env and not token:
        parser.error(f'{args.bearer_token_env} is empty or unset')
    try:
        result = run_load_test(
            args.url,
            requests=args.requests,
            concurrency=args.concurrency,
            timeout=args.timeout,
            bearer_token=token,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, separators=(',', ':')))
    return int(
        result['error_rate'] > args.max_error_rate
        or result['latency_ms']['p95'] > args.max_p95_ms
    )


if __name__ == '__main__':
    raise SystemExit(main())
