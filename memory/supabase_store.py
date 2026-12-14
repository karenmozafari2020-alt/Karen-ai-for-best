"""Small server-side Supabase REST helper; never expose its key to the browser."""
import requests

class SupabaseUnavailable(RuntimeError):
    pass

class SupabaseKnowledgeStore:
    def __init__(self, url, service_role_key):
        self.url = (url or "").rstrip("/")
        self.key = (service_role_key or "").strip()

    @property
    def configured(self):
        return bool(self.url and self.key)

    def _headers(self):
        if not self.configured:
            raise SupabaseUnavailable("Supabase is not configured")
        return {"apikey": self.key, "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json"}

    def add(self, payload):
        r = requests.post(self.url + "/rest/v1/karen_knowledge",
                          headers={**self._headers(), "Prefer": "return=representation"},
                          json=payload, timeout=15)
        if not r.ok:
            raise SupabaseUnavailable(f"Supabase HTTP {r.status_code}: {r.text[:300]}")
        return r.json() if r.text else []

    def latest(self, limit=100):
        r = requests.get(self.url + "/rest/v1/karen_knowledge",
                         headers=self._headers(),
                         params={"select":"id,trigger_text,answer_text,keywords,source_urls,verified,created_at",
                                 "order":"created_at.desc","limit":str(max(1,min(int(limit),500)))},
                         timeout=15)
        if not r.ok:
            raise SupabaseUnavailable(f"Supabase HTTP {r.status_code}: {r.text[:300]}")
        return r.json()
