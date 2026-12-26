"""Provider-neutral streaming adapter contracts.

This module deliberately does not contact a real streaming vendor. Production adapters
can implement the interface and keep provider secrets outside the Social Extreme DB.
"""
from dataclasses import dataclass

@dataclass
class StreamProvision:
    provider: str
    ingest_url: str
    playback_url: str
    stream_name: str

class StreamingProvider:
    name='abstract'
    def provision(self, broadcast): raise NotImplementedError
    def revoke(self, broadcast): raise NotImplementedError
    def health(self, broadcast): raise NotImplementedError

class SandboxStreamingProvider(StreamingProvider):
    name='sandbox'
    def provision(self, broadcast):
        return StreamProvision(self.name, broadcast.ingest_url or 'rtmp://sandbox.invalid/live', broadcast.playback_url or '', f'sxt-{broadcast.id}')
    def revoke(self, broadcast): return True
    def health(self, broadcast):
        return {'ok':bool(broadcast.playback_url),'provider':self.name,'status':broadcast.status}

PROVIDERS={'sandbox':SandboxStreamingProvider()}

def get_provider(name='sandbox'):
    return PROVIDERS.get(name, PROVIDERS['sandbox'])
