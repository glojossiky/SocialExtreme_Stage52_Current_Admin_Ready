"""Provider-neutral HTTP service client for Stage 51 service boundaries."""
import json, urllib.request
from .microservices_stage51 import service_url, signed_service_headers

def call_service(service, method='GET', path='/', payload=None, timeout=5):
    body = json.dumps(payload or {}).encode()
    url = service_url(service).rstrip('/') + '/' + path.lstrip('/')
    headers = signed_service_headers(service, body)
    req = urllib.request.Request(url, data=body if method.upper() != 'GET' else None,
                                 headers=headers, method=method.upper())
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read().decode('utf-8')
        return response.status, json.loads(raw) if raw else {}
