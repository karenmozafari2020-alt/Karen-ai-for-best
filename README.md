# KAREN AI v0.4.1 — rebuilt

A small research + retrieval + memory application. It is not a trained large language model.

## What changed
- Search tries several named DDGS backends independently; a failure in one does not stop the others.
- Wikipedia is not requested as a search backend.
- Empty/error search results are never stored as knowledge.
- Supabase failures do not erase or block local SQLite memory.
- Memory results prioritize verified entries.
- Chat UI uses a button click handler (not form submission), preventing page reloads.
- Status and error messages are clearer.

## Render
Build: `pip install -r requirements.txt`
Start: `uvicorn app:app --host 0.0.0.0 --port $PORT`

Set `KAREN_API_TOKEN`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY` in Render Environment.
Never put the service-role key in browser JavaScript or commit it to GitHub.

## Supabase
Run `supabase/schema.sql` in the Supabase SQL Editor. It upgrades the existing table without deleting rows.

## Endpoints
`/`, `/admin`, `/health`, `/api/status`, `/api/chat`, `/api/teach`, `/api/research`, `/api/memory`, `/api/skills`, `/api/check-code`, `/docs`.

## Honest limitations
KAREN v0.4.1 searches, extracts snippets, stores information, and retrieves similar memories. It does not train neural-network weights or reason like a frontier LLM. Search providers can still be unreachable if Render's outbound DNS/network is failing. Search findings remain unverified until an administrator reviews them.
