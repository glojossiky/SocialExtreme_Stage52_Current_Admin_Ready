"""Stage 37 FCM/APNs provider adapters.

Provider credentials are read only from server-side environment variables/files.
Adapters return a normalized result and are safe to call from a background worker.
"""
import json, os, time, urllib.request, urllib.error

class PushError(RuntimeError): pass

def _post_json(url, payload, headers):
    req=urllib.request.Request(url, data=json.dumps(payload).encode(), headers={**headers,'Content-Type':'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=15) as r: return r.status, json.loads(r.read().decode() or '{}')
    except urllib.error.HTTPError as e:
        body=e.read().decode(errors='replace'); raise PushError(f'push_http_{e.code}:{body[:500]}')

class FCMProvider:
    name='fcm'
    def __init__(self):
        self.project=os.environ['FCM_PROJECT_ID']; self.service_account=os.environ['FCM_SERVICE_ACCOUNT_JSON']
    def _access_token(self):
        from google.oauth2 import service_account
        from google.auth.transport.requests import Request
        info=json.loads(self.service_account) if self.service_account.strip().startswith('{') else None
        creds=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/firebase.messaging']) if info else service_account.Credentials.from_service_account_file(self.service_account, scopes=['https://www.googleapis.com/auth/firebase.messaging'])
        creds.refresh(Request()); return creds.token
    def send(self, token, title, body, data=None):
        payload={'message':{'token':token,'notification':{'title':title,'body':body},'data':{str(k):str(v) for k,v in (data or {}).items()}}}
        status,res=_post_json(f'https://fcm.googleapis.com/v1/projects/{self.project}/messages:send',payload,{'Authorization':f'Bearer {self._access_token()}'})
        return {'provider':self.name,'ok':200 <= status < 300,'response':res}

class APNsProvider:
    name='apns'
    def __init__(self):
        self.team=os.environ['APNS_TEAM_ID']; self.key_id=os.environ['APNS_KEY_ID']; self.bundle=os.environ['APNS_BUNDLE_ID']; self.key_path=os.environ['APNS_PRIVATE_KEY_PATH']; self.production=os.getenv('APNS_PRODUCTION','false').lower()=='true'
    def _jwt(self):
        import time, jwt
        with open(self.key_path,'rb') as f: key=f.read()
        return jwt.encode({'iss':self.team,'iat':int(time.time())},key,algorithm='ES256',headers={'alg':'ES256','kid':self.key_id})
    def send(self, token, title, body, data=None):
        host='api.push.apple.com' if self.production else 'api.sandbox.push.apple.com'
        payload={'aps':{'alert':{'title':title,'body':body},'sound':'default'}, **(data or {})}
        status,res=_post_json(f'https://{host}/3/device/{token}',payload,{'authorization':f'bearer {self._jwt()}','apns-topic':self.bundle,'apns-push-type':'alert','apns-priority':'10'})
        return {'provider':self.name,'ok':200 <= status < 300,'response':res}

def provider(name):
    name=(name or '').lower()
    if name=='fcm': return FCMProvider()
    if name=='apns': return APNsProvider()
    raise PushError('unsupported_push_provider')
