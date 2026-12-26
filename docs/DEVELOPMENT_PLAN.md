# MYTHVERSE AI — 6-Phase Engineering Plan

## Architecture Decisions

1. **Modular Provider-Agnostic AI Layer (`backend/app/agents/`)**
   - Abstract gateway interfaces decouple domain workflows (Research, Story, Translation, Scene, Character, Image, Video, Voice, Quality) from specific vendor SDKs so Gemini, Vertex AI Veo, or future models can be swapped cleanly.
2. **PostgreSQL + Alembic Migrations (`backend/app/models/`, `backend/alembic/`)**
   - Normalized 13-table schema capturing users, projects, stories, explicit mythology source classifications (`story_sources`), scenes, characters, character references, async Veo job tracking (`video_jobs`), generated videos, narrations, subtitles, YouTube publishing jobs, and cost telemetry (`usage_records`).
3. **Mythology Integrity By Design**
   - Every story source carries a classification enum (`primary_scripture`, `traditional_interpretation`, `regional_retelling`, `scholarly_interpretation`, `creative_fictional_addition`) and requires explicit user review/approval before video generation.
4. **Asynchronous Cloud-Native Execution (Phase 2 & Phase 6)**
   - API requests never block on video rendering or Veo generation: `FastAPI -> Cloud Tasks -> Cloud Run Worker -> Vertex AI Veo -> Cloud Storage -> PostgreSQL`.

## Phased Roadmap

- **Phase 1 (Current — Foundation & Core Persistence)**:
  - Project structure (`frontend/`, `backend/`, `infrastructure/`, `docs/`)
  - FastAPI core configuration, structured logging, JWT authentication + RBAC
  - Complete 13-table SQLAlchemy schema + Alembic initial migration on PostgreSQL 16
  - `/health` and `/api/health` database-verified endpoints
  - Auth (`/api/auth/*`) & Project (`/api/projects/*`) endpoints
  - Dark cinematic React + TypeScript + Tailwind + Vite SaaS UI connected to real endpoints
  - Pytest suite + end-to-end verification

- **Phase 2 (Google Cloud, Vertex AI Veo & Async Jobs)**:
  - Upgrade / configure GCP billing & APIs (`aiplatform.googleapis.com`, `storage.googleapis.com`, `cloudtasks.googleapis.com`, `secretmanager.googleapis.com`)
  - Implement `google-genai` Vertex AI Veo client (`veo-3.1-fast-generate-001` configurable)
  - Cloud Tasks dispatcher + Cloud Run worker handler + operation polling + retries + idempotency + GCS signed URLs

- **Phase 3 (LangGraph Research, Story, Scene & Character Agents)**:
  - Gemini Research Agent with mandatory source classification
  - Story Agent screenplay generation + user review gate
  - Scene Breakdown Agent + Character & Reference Image Agent

- **Phase 4 (Multilingual Localization, Voice & FFmpeg Assembly)**:
  - Translation Agent (English, Hindi, Kannada)
  - Voice Agent narration generation & subtitle alignment (`.srt` / `.vtt`)
  - FFmpeg Cloud Run Job composition (clips + narration + BGM + subtitles)

- **Phase 5 (Quality Assurance, YouTube Publishing & Analytics)**:
  - Quality Agent automated audio/video/subtitle checks + preview/approval gate
  - YouTube OAuth2 integration + Publishing Agent
  - Real project analytics & cost monitoring dashboards

- **Phase 6 (Production Cloud Deployment)**:
  - Dockerized FastAPI API + worker + FFmpeg job
  - Cloud SQL PostgreSQL, private GCS buckets, Cloud Tasks queues, Secret Manager, Cloud Run deployment & integration testing
