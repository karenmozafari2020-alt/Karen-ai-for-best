import json
import re
import urllib.error
import urllib.parse
import urllib.request


class SupabaseUnavailable(RuntimeError):
    pass


def normalize(text):
    text = text.lower().replace("ي", "ی").replace("ك", "ک")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class SupabaseKnowledgeStore:
    """Uses Supabase PostgREST with the service-role key kept server-side."""

    def __init__(self, url, service_role_key):
        self.url = url.rstrip("/")
        self.key = service_role_key.strip()

    @property
    def configured(self):
        return bool(self.url and self.key)

    def _request(self, method, params=None, payload=None, prefer=None):
        if not self.configured:
            raise SupabaseUnavailable(
                "Supabase تنظیم نشده است؛ SUPABASE_URL و SUPABASE_SERVICE_ROLE_KEY را در Render اضافه کن."
            )
        query = "?" + urllib.parse.urlencode(params or {}, doseq=True) if params else ""
        endpoint = self.url + "/rest/v1/karen_knowledge" + query
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        headers = {
            "apikey": self.key,
            "Authorization": "Bearer " + self.key,
            "Accept": "application/json",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer
        req = urllib.request.Request(endpoint, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else []
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            raise SupabaseUnavailable(f"Supabase HTTP {exc.code}: {detail}") from exc
        except Exception as exc:
            raise SupabaseUnavailable(f"اتصال به Supabase ناموفق بود: {exc}") from exc

    def add(self, trigger, answer, keywords):
        clean_keywords = [str(x).strip()[:60] for x in keywords if str(x).strip()]
        rows = self._request(
            "POST",
            payload={
                "trigger_text": trigger.strip(),
                "answer_text": answer.strip(),
                "keywords": clean_keywords,
            },
            prefer="return=representation",
        )
        return rows[0] if rows else {"ok": True}

    def latest(self, limit=50):
        return self._request(
            "GET",
            params={
                "select": "id,trigger_text,answer_text,keywords,created_at",
                "order": "created_at.desc",
                "limit": str(limit),
            },
        )

    def find_best(self, query):
        rows = self.latest(500)
        q = normalize(query)
        q_words = set(q.split())
        if not q_words:
            return None

        best_row = None
        best_score = 0.0
        for row in rows:
            trigger = normalize(row.get("trigger_text", ""))
            keys = [normalize(x) for x in (row.get("keywords") or [])]
            haystack = " ".join([trigger] + keys)
            h_words = set(haystack.split())
            overlap = len(q_words & h_words)
            score = overlap / max(1, min(len(q_words), 5))
            if trigger and trigger in q:
                score += 0.8
            if q and q in trigger:
                score += 0.5
            if score > best_score:
                best_score, best_row = score, row

        return best_row if best_score >= 0.34 else None
