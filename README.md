# KAREN AI 0.2 — independent experimental model

No OpenAI/Google/third-party model API is used. KAREN CORE is a tiny character n-gram model whose transition counts are learned from the supplied corpus and administrator-added text.

**Honest capability note:** this is not a ChatGPT-class assistant. It does not understand facts like a large transformer model and cannot reliably answer arbitrary questions. Training from scratch at ChatGPT scale is not feasible on free hosting. This release is a working learning prototype and a foundation for later experiments.

## GitHub Actions auto-extract workflow

The workflow file is included at `.github/workflows/unpack-and-prepare.yml`.
Important bootstrap step: GitHub Actions only runs workflow YAML files that already exist in the repository under `.github/workflows/`. Upload the ZIP, then add this one workflow file at that path (or upload the extracted workflow file). After that, each ZIP update triggers automatic extraction and commit.

The workflow extracts the archive into the repository root, preserving `.github` and `KAREN-AI-v0.2.zip`, then commits generated project files. Connect the repository to Render; Render will deploy when the generated files are pushed.

## Render deployment
1. Create a GitHub repository named `KAREN-AI`.
2. Upload `KAREN-AI-v0.2.zip` to the repository root.
3. Add `.github/workflows/unpack-and-prepare.yml` to the repository (this one-time bootstrap is required).
4. Run Actions once or update the ZIP; workflow extracts and commits project files.
5. In Render, create a Web Service connected to this repository. Use the included `render.yaml` Blueprint if desired.
6. Set a strong private `KAREN_API_TOKEN` in Render Environment. Never publish it in GitHub or the frontend.
7. Render free services can sleep after inactivity. UptimeRobot checks `/health` but does not guarantee permanent uptime or bypass hosting limits.

## API
- `GET /health`
- `GET /api/status`
- `POST /api/chat` with JSON `{"message":"سلام"}`
- `POST /api/learn` with JSON `{"text":"...","source":"admin"}` and `Authorization: Bearer TOKEN`
- `GET /api/memory` with the same authorization header

The training text and SQLite memory are stored under `data/`. Render free filesystem is ephemeral; do not rely on it for durable learning. Use persistent storage/database for production.
