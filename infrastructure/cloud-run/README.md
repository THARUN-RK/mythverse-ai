# Cloud Run Deployment Architecture (Phase 6)

Target GCP Project: `graceful-flag-f4cnq` (Region: `asia-south1`).

## Deployed Services & Jobs
1. **`mythverse-api`** ([`service-api.yaml`](service-api.yaml)): Public FastAPI REST gateway (`backend/Dockerfile`), reading runtime secrets exclusively from Google Secret Manager (`JWT_SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`).
2. **`mythverse-worker`** ([`service-worker.yaml`](service-worker.yaml)): Private `--no-allow-unauthenticated` worker service invoked solely by Google Cloud Tasks via OIDC service account token (`mythverse-runner`) + `WORKER_SHARED_SECRET`. Executes Google Veo async jobs on Vertex AI.
3. **`mythverse-ffmpeg-job`** ([`ffmpeg-render-job.yaml`](ffmpeg-render-job.yaml)): Cloud Run Job (`2 vCPU / 4Gi RAM`) running `python3 -m app.workers.render_job` to combine Veo scene clips, Gemini TTS narrations, BGM, and `.srt` subtitles using FFmpeg 6.1.
4. **`mythverse-web`** ([`frontend/Dockerfile`](../../frontend/Dockerfile)): Public NGINX container serving the compiled React + Vite SaaS frontend.

## Starter Tier vs. Standard Billing Requirement
- Starter Tier enforces `max=1` instances, blocks `secretmanager.googleapis.com` (`--set-secrets`), blocks custom `Dockerfile` Cloud Build uploads, and blocks `aiplatform.googleapis.com` / `cloudtasks.googleapis.com`.
- Upgrade the project first (`gcloud alpha express projects add-billing --project=graceful-flag-f4cnq`), then run [`../scripts/deploy_gcp.sh`](../scripts/deploy_gcp.sh).
