# Global Deployment Blueprint

Users -> DNS/edge CDN -> regional load balancer -> application workers. Public media -> object storage -> CDN. Private media -> signed URLs. Live video/radio -> dedicated streaming provider/CDN.

Start with one primary region for the Nigeria/Africa pilot plus global CDN coverage. Add regional application replicas and database read scaling as traffic justifies them. Keep transactional data authoritative and audited.
