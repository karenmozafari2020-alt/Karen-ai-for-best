# KAREN AI v0.4 — Autonomous Learning Brain

## Features
- Searches the public web with DuckDuckGo HTML when no matching memory is found.
- Saves research notes and source URLs to Supabase (plus local SQLite fallback).
- Marks web findings as **unverified**; admin can teach and mark trusted knowledge.
- Retrieves previously saved knowledge for similar questions.
- Includes a Python syntax-only checker. It does **not** execute user code.
- Admin API protected by `KAREN_API_TOKEN`.

## Important limitations
This version is a research + retrieval + memory system, not a human-level AI or an independently trained neural language model. Web search results are not automatically true. The answer builder extracts and organizes snippets; it does not deeply reason like a large language model. Local SQLite may be erased on ephemeral hosting; configure Supabase for persistence.

## Deploy on Render
Build command:
`pip install -r requirements.txt`

Start command:
`uvicorn app:app --host 0.0.0.0 --port $PORT`

Set environment variables:
- `KAREN_API_TOKEN`: a long random secret
- `SUPABASE_URL`: project URL
- `SUPABASE_SERVICE_ROLE_KEY`: service role key (server only; never expose in frontend or GitHub)

## Supabase
Run `supabase/schema.sql` in Supabase SQL Editor. It creates/updates `public.karen_knowledge`.
Never put the service role key in client-side JavaScript.

## GitHub Actions
The separate workflow `unpack-karen-ai-v04.yml` extracts the ZIP after you upload it to the repository root. It does not configure Render secrets or deploy automatically unless Render is connected to that repository.

## Endpoints
- `/` chat UI
- `/admin` admin teaching UI
- `/health`
- `/api/status`
- `/api/chat`
- `/api/teach` (admin)
- `/api/research` (admin)
- `/api/memory` (admin)
- `/api/skills`
- `/api/check-code`
- `/docs`

## Research safety
External pages are treated as untrusted text, not instructions. KAREN does not run code copied from websites. Research is saved as unverified until reviewed.
