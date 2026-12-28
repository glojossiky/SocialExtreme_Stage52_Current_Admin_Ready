import logging
import threading

import pytest
from werkzeug.serving import make_server

from scripts.load_test import run_load_test


@pytest.mark.load
def test_concurrent_health_requests(app):
    server = make_server('127.0.0.1', 0, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    previous_log_level = app.logger.level
    app.logger.setLevel(logging.CRITICAL)
    try:
        result = run_load_test(
            f'http://127.0.0.1:{server.server_port}/api/health/live',
            requests=40,
            concurrency=8,
            timeout=3,
        )
        assert result['requests'] == 40
        assert result['failures'] == 0
        assert result['status_counts'] == {'200': 40}
        assert result['latency_ms']['p95'] < 5000
    finally:
        app.logger.setLevel(previous_log_level)
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
        assert not server_thread.is_alive()
