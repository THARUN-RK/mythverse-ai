# MYTHVERSE AI

**AI-Powered Multilingual Mythology Video Production SaaS**

MYTHVERSE AI transforms Indian mythology topics into cinematic, source-attributed, multilingual YouTube Shorts (`9:16`) and Long-Form (`16:9`) videos across **English**, **Hindi**, and **Kannada**.

---

## Core Product Scope

- **Initial Domains**: Mahabharata, Ramayana, Lord Shiva, Lord Vishnu, Bhagavad Gita, Indian mythology, Forgotten Indian legends, Mythological moral stories
- **Languages**: English (`en`), Hindi (`hi`), Kannada (`kn`)
- **Video Formats**: YouTube Shorts (`9:16`) & YouTube Long Videos (`16:9`)
- **Mythology Accuracy**: Every story source is explicitly classified (`primary_scripture`, `traditional_interpretation`, `regional_retelling`, `scholarly_interpretation`, `creative_fictional_addition`) with mandatory human script review before video generation.

---

## Repository Structure

```text
mythverse-ai/
├── frontend/                 # React + TypeScript + Tailwind CSS + Vite SaaS UI
├── backend/                  # FastAPI + Pydantic + SQLAlchemy 2.0 + Alembic
│   ├── alembic/              # Database schema migrations
│   ├── app/
│   │   ├── api/              # REST routers & JWT/RBAC dependencies
│   │   ├── agents/           # Modular AI agent contracts (Phases 2-5)
│   │   ├── core/             # Config, logging, bcrypt + JWT security
│   │   ├── database/         # SQLAlchemy engine, sessions, health checks
│   │   ├── models/           # 13 PostgreSQL ORM models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── services/         # Domain business logic
│   │   └── workers/          # Cloud Tasks / Cloud Run worker contracts
│   ├── tests/                # Pytest integration suite (real PostgreSQL)
│   ├── Dockerfile
│   └── requirements.txt
├── infrastructure/           # Cloud Run, Cloud SQL, GCS, Cloud Tasks docs/configs
├── docs/                     # 6-phase engineering plan
├── docker-compose.yml        # Optional containerized PostgreSQL 16
├── .env.example
└── .gitignore
```

---

## Local Development Setup (Phase 1)

### Prerequisites
- Python 3.12+
- Node.js 22+
- PostgreSQL 16 (`psql` / Docker)

### 1. Environment Configuration
```bash
cp .env.example .env
# Update JWT_SECRET_KEY and DATABASE_URL as needed. Never commit `.env`.
```

### 2. PostgreSQL Database
Using local PostgreSQL 16 (or `docker compose up -d postgres`):
```bash
psql -h localhost -U mythverse -d mythverse_db -c "SELECT 1;"
```

### 3. Backend Setup & Alembic Migrations
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Verify backend health:
```bash
curl -s http://localhost:8000/api/health
```

Run automated backend tests:
```bash
cd backend
.venv/bin/pytest -v
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` and `/health` requests to `http://localhost:8000` during local development.

---

## Phase 1 Implemented Endpoints

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health`, `/api/health` | Public | Verifies API liveness, PostgreSQL `SELECT 1`, and integration readiness flags |
| `POST` | `/api/auth/register` | Public | Creates creator account (`bcrypt` hash) and returns JWT |
| `POST` | `/api/auth/login` | Public | Verifies credentials and issues signed JWT |
| `GET` | `/api/auth/me` | Bearer | Returns authenticated user profile |
| `POST` | `/api/projects` | Bearer | Creates a new mythology video project (Step 1) |
| `GET` | `/api/projects` | Bearer | Lists owned projects + real PostgreSQL aggregates |
| `GET` | `/api/projects/{project_id}` | Bearer | Returns project details and pipeline stage counts |
| `PATCH` | `/api/projects/{project_id}` | Bearer | Updates project settings |
| `DELETE` | `/api/projects/{project_id}` | Bearer | Deletes owned project and child records |
| `POST` | `/api/stories/generate` | Bearer | Runs LangGraph Research + Story agents (`503` if `GEMINI_API_KEY` unset) |
| `POST` | `/api/stories` | Bearer | Saves authored screenplay + classified mythology citations |
| `GET` | `/api/stories/project/{project_id}` | Bearer | Lists project screenplay drafts & source ledger |
| `GET` | `/api/stories/{story_id}` | Bearer | Fetches single screenplay & classified citations |
| `PATCH` | `/api/stories/{story_id}` | Bearer | Edits screenplay text (resets approval gate) |
| `POST` | `/api/stories/{story_id}/approve` | Bearer | Approves screenplay before scene/video generation |
| `POST` | `/api/scenes/generate` | Bearer | Runs LangGraph Character + Scene breakdown on approved story |
| `GET` | `/api/scenes/{project_id}` | Bearer | Lists ordered scene beats |
| `POST` | `/api/scenes/item/{scene_id}/reference-image` | Bearer | Step 7 Image Agent reference frame generation |
| `GET` | `/api/characters/{project_id}` | Bearer | Lists canonical character profiles & portraits |
| `POST` | `/api/translation/generate` | Bearer | Localizes screenplay across EN/HI/KN + generates SRT tracks |
| `GET` | `/api/translation/{project_id}` | Bearer | Lists localized stories and timed subtitle tracks |
| `POST` | `/api/voice/generate` | Bearer | Synthesizes Gemini 3.8 TTS narration and archives to GCS |
| `GET` | `/api/voice/{project_id}` | Bearer | Lists project narration audio tracks |
| `POST` | `/api/render/{project_id}` | Bearer | Assembles clips + narration + BGM + SRT via FFmpeg |
| `GET` | `/api/render/{project_id}` | Bearer | Lists rendered videos & FFmpeg host availability |
| `POST` | `/api/publishing/{project_id}/videos/{video_id}/qa` | Bearer | Runs Quality Agent checks & optional Gemini policy/faithfulness audit |
| `POST` | `/api/publishing/{project_id}/videos/{video_id}/approve` | Bearer | Step 14 manual user preview & approval gate before publishing |
| `POST` | `/api/publishing/youtube/connect` | Bearer | Starts Google OAuth2 flow or exchanges code for encrypted channel tokens |
| `GET` | `/api/publishing/youtube/callback` | Public | Completes YouTube OAuth2 redirect and returns to Publishing Studio |
| `GET` | `/api/publishing/youtube/status` | Bearer | Returns connected YouTube channel metadata (never exposes tokens) |
| `POST` | `/api/publishing/youtube/upload` | Bearer | Resumable Data API v3 upload of approved render to YouTube |
| `GET` | `/api/publishing/{project_id}` | Bearer | Lists project publishing jobs and channel status |
| `GET` | `/api/analytics/{project_id}` | Bearer | Aggregates pipeline, source tiers, cost telemetry, and YouTube stats |
| `POST` | `/api/video/generate` | Bearer | Queues async Veo clip job via Cloud Tasks (`202 Accepted`) |
| `GET` | `/api/video/projects/{project_id}/jobs` | Bearer | Lists project video generation history |
| `GET` | `/api/video/jobs/{job_id}` | Bearer | Polls live Vertex AI Veo operation status & signed GCS URL |
| `POST` | `/api/video/jobs/{job_id}/retry` | Bearer | Retries a failed/cancelled video job within max attempts & budget |
| `POST` | `/api/video/jobs/{job_id}/cancel` | Bearer | Cancels a queued or running video job |
| `POST` | `/api/workers/video-jobs/execute` | Worker Secret | Cloud Tasks HTTP worker executing Vertex AI Veo submission |
| `GET` | `/api/media/{project_id}` | Bearer | Lists project media assets with short-lived V4 GCS signed URLs |
| `GET` | `/api/cost` | Bearer | Returns PostgreSQL `usage_records` and project budget status |
| `GET` | `/api/settings/providers` | Bearer | Returns non-sensitive GCP/Veo model configuration and readiness |

---

## Phased Rollout Status

- [x] **Phase 1**: Project scaffolding, FastAPI + SQLAlchemy + Alembic 13-table PostgreSQL schema, JWT/RBAC auth, health endpoint, and dark cinematic React dashboard connected to real APIs.
- [x] **Phase 2 (Code & Mocked Tests Complete — Live GCP Execution Awaits Billing Upgrade)**: `google-genai` Vertex AI Veo (`veo-3.1-fast-generate-001`), Cloud Tasks dispatcher & worker, GCS signed URLs, Video Studio, Cost Monitoring, and API Settings UI.
- [x] **Phase 3 (Code & Mocked Tests Complete — Live Gemini Execution Awaits `GEMINI_API_KEY`)**: LangGraph Research, Story, Scene, Character & Step 7 Image Agents, 5-tier source classification, script approval gate, and Studio UIs.
- [x] **Phase 4**: Multilingual Translation (EN/HI/KN) + SRT generation, Gemini 3.8 TTS Voice Narration, real FFmpeg 6.1 composition + Cloud Run Job entrypoint, and Language/Voice/Editor Studio UIs.
- [x] **Phase 5**: Quality Assurance Agent, Step 14 Preview Approval Gate, Fernet-encrypted YouTube OAuth2 & Data API v3 Resumable Upload, Publishing Studio, and Project Analytics (`GET /api/analytics/{project_id}`).
- [x] **Phase 6**: Full-stack Dockerization (`backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`), GCP Cloud Run / Cloud Run Jobs / Cloud SQL / Cloud Storage / Cloud Tasks / Secret Manager configs & deploy script, and E2E integration tests (live GCP deployment requires billing upgrade on Starter Tier projects).

---

## Containerized Full-Stack Run (Docker Compose)

```bash
cp .env.example .env
# If PostgreSQL is already running locally on port 5432, pass POSTGRES_HOST_PORT=5433:
POSTGRES_HOST_PORT=5433 BACKEND_HOST_PORT=8080 FRONTEND_HOST_PORT=3000 \
  docker compose up --build -d
```

- **Frontend (NGINX SPA)**: `http://localhost:3000`
- **Backend API (FastAPI + FFmpeg 6.1)**: `http://localhost:8080/api/health`
- **PostgreSQL 16**: `localhost:${POSTGRES_HOST_PORT}` (with automatic `alembic upgrade head` on backend startup)

## Google Cloud Production Deployment

Manifests and provisioning automation live under [`infrastructure/`](infrastructure/):
- [`infrastructure/scripts/deploy_gcp.sh`](infrastructure/scripts/deploy_gcp.sh): Provisions least-privilege IAM, private GCS bucket ([`cors.json`](infrastructure/storage/cors.json), [`lifecycle.json`](infrastructure/storage/lifecycle.json)), Cloud Tasks queue ([`queue.yaml`](infrastructure/tasks/queue.yaml)), Cloud SQL PostgreSQL 16, Artifact Registry builds, Cloud Run services (`mythverse-api`, `mythverse-worker`, `mythverse-web`), and Cloud Run FFmpeg Job (`mythverse-ffmpeg-job`).
- Note: Starter Tier projects block Secret Manager, custom Dockerfile builds, Cloud Tasks, and Vertex AI until upgraded via `gcloud alpha express projects add-billing --project=<PROJECT_ID>`.

## Render + Vercel Deployment (Recommended Without Billing Upgrade)

Deploy the backend + PostgreSQL on **Render** using [`render.yaml`](render.yaml) and the React frontend on **Vercel** using [`frontend/vercel.json`](frontend/vercel.json):

1. **Backend & PostgreSQL on Render**:
   - Open `https://dashboard.render.com/blueprint/new?repo=https://github.com/THARUN-RK/mythverse-ai` to provision `mythverse-db` (PostgreSQL 16) and `mythverse-api` (Docker FastAPI + FFmpeg service running automatic `alembic upgrade head` migrations on boot).
   - Provide your optional `GEMINI_API_KEY` and YouTube OAuth variables (or leave blank initially and configure later under Render Environment).
   - Render `postgresql://` connection strings are automatically normalized to `postgresql+psycopg://` by [`Settings`](backend/app/core/config.py), and `CORS_ORIGIN_REGEX=^https://.*\.vercel\.app$` is enabled by default.
2. **Frontend on Vercel**:
   - Import `THARUN-RK/mythverse-ai` in Vercel with **Root Directory** set to `frontend` (preconfigured via [`frontend/vercel.json`](frontend/vercel.json) with React Router SPA rewrites).
   - Set environment variable `VITE_API_BASE_URL=https://<YOUR_RENDER_OR_CLOUD_RUN_API_URL>` in Vercel Project Settings (without a trailing slash).
   - After Vercel assigns your production domain (`https://<your-project>.vercel.app`), set `FRONTEND_ORIGIN` to that URL on your backend (and add `https://<your-project>.vercel.app` to `CORS_ORIGINS` if running on Cloud Run).

