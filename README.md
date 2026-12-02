# KAREN AI v0.3 — Supabase Knowledge Memory

This is an experimental teachable knowledge/retrieval system, not a ChatGPT-scale model.
It stores reusable question/answer skills in Supabase and retrieves a matching saved skill
when a later message contains enough overlapping words.

## 1. Create the Supabase table
Open Supabase Dashboard → SQL Editor and run `supabase/schema.sql`.

## 2. Configure Render environment variables
In Render → your KAREN AI service → Environment, add:
- `SUPABASE_URL`: Project URL from Supabase Project Settings → API.
- `SUPABASE_SERVICE_ROLE_KEY`: service-role/secret key from the same API settings.
- `KAREN_API_TOKEN`: a long private admin token. Keep it secret.

Do not put the service-role key in the website or commit it to GitHub.
After saving variables, redeploy the service.

## 3. Teach KAREN
Open `/admin` on your deployed site.
Enter `KAREN_API_TOKEN`, a sample trigger/question, keywords, and the complete answer.
For example:
- Trigger: `کد HTML یک وب‌سایت کامل بده`
- Keywords: `html, وب سایت, سایت, css, javascript`
- Answer: include the HTML/CSS/JS code and instructions.

Click save. The skill is stored in Supabase and remains available across Render restarts.

## 4. Chat
When a later chat message is similar enough to a stored trigger/keyword, KAREN returns
the stored answer. It currently retrieves an existing answer; it does not autonomously
write new code or retrain neural-network weights. Add multiple carefully written examples
to improve coverage.

## API
- `GET /health`
- `GET /api/status`
- `POST /api/chat` with `{"message":"..."}`
- `POST /api/teach` with Bearer admin token and `{"trigger":"...","answer":"...","keywords":["..."]}`
- `GET /api/skills` with Bearer admin token
- `GET /admin` teaching page

## Important
The Supabase service-role key bypasses Row Level Security. Keep it only in Render's
server-side environment variables. Free hosting storage may be temporary; Supabase is
the persistent store for learned skills. Local SQLite conversation logs are only a
secondary local log and may be lost when the host replaces its filesystem.
