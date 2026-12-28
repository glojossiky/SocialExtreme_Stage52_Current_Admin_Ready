import threading

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


@pytest.mark.frontend
def test_admin_operations_dashboard_and_slo_form(app, admin_user):
    session_client = app.test_client()
    with session_client.session_transaction() as session:
        session['_user_id'] = str(admin_user.id)
        session['_fresh'] = True
    cookie = session_client.get_cookie(app.config['SESSION_COOKIE_NAME'])
    assert cookie is not None

    server = make_server('127.0.0.1', 0, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base_url = f'http://127.0.0.1:{server.server_port}'
    browser = None
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context()
            context.add_cookies([{
                'name': app.config['SESSION_COOKIE_NAME'],
                'value': cookie.value,
                'url': base_url,
            }])
            page = context.new_page()
            page.goto(f'{base_url}/enterprise/observability/', wait_until='domcontentloaded')
            expect(page.get_by_role('heading', name='Enterprise Operations')).to_be_visible()
            expect(page.get_by_role('heading', name='Service health')).to_be_visible()

            form = page.locator('form[action="/enterprise/observability/api/slos"]')
            form.locator('input[name="name"]').fill('browser availability')
            form.get_by_role('button', name='Create SLO').click()
            expect(page.get_by_text('SLO created.', exact=True)).to_be_visible()
            expect(page.get_by_text('social-extreme · browser availability')).to_be_visible()
            context.close()
            browser.close()
            browser = None
    finally:
        if browser is not None:
            browser.close()
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
        assert not server_thread.is_alive()
