#!/usr/bin/env bash
# Production GCP Provisioning & Deployment Script for MYTHVERSE AI (Standard / Billed Project)
# Usage:
#   GCP_PROJECT_ID=graceful-flag-f4cnq GCP_REGION=asia-south1 ./infrastructure/scripts/deploy_gcp.sh
#
# Note: Requires a billed/upgraded Google Cloud project so Secret Manager, Cloud Tasks,
# Cloud Build, Artifact Registry, Cloud SQL, Cloud Storage, and Vertex AI can be enabled.

set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-graceful-flag-f4cnq}"
REGION="${GCP_REGION:-asia-south1}"
BUCKET_NAME="${GCS_MEDIA_BUCKET:-${PROJECT_ID}-mythverse-media}"
SQL_INSTANCE="mythverse-pg"
DB_NAME="mythverse_db"
DB_USER="mythverse"
SA_NAME="mythverse-runner"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
REPO_NAME="mythverse"
QUEUE_NAME="mythverse-video-jobs"

echo "==> Targeting GCP Project: ${PROJECT_ID} (${REGION})"
gcloud config set project "${PROJECT_ID}" --quiet

# 1. Verify project has exited Starter Tier / has active billing before enabling paid APIs
STARTER_TAG=$(gcloud resource-manager tags bindings list \
  --parent="//cloudresourcemanager.googleapis.com/projects/${PROJECT_ID}" \
  --effective \
  --filter="namespacedTagValue=google/system:managedBy/GCP-SaaS" \
  --format="value(namespacedTagValue)" \
  --quiet || true)

if [[ -n "${STARTER_TAG}" ]]; then
  echo "ERROR: Project ${PROJECT_ID} is still on Google Cloud Starter Tier."
  echo "Secret Manager, Cloud Tasks, Vertex AI, and custom Docker Cloud Run builds require upgrading first:"
  echo "  gcloud alpha express projects add-billing --project=${PROJECT_ID}"
  exit 1
fi

echo "==> 2. Enabling required GCP APIs..."
gcloud services enable \
  run.googleapis.com \
  sqladmin.googleapis.com \
  storage.googleapis.com \
  cloudtasks.googleapis.com \
  secretmanager.googleapis.com \
  aiplatform.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  --project="${PROJECT_ID}" --quiet

echo "==> 3. Creating dedicated least-privilege runtime Service Account..."
if ! gcloud iam service-accounts describe "${SA_EMAIL}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud iam service-accounts create "${SA_NAME}" \
    --display-name="MYTHVERSE AI Runtime Service Account" \
    --project="${PROJECT_ID}" --quiet
fi

for ROLE in \
  roles/cloudsql.client \
  roles/storage.objectAdmin \
  roles/cloudtasks.enqueuer \
  roles/aiplatform.user \
  roles/secretmanager.secretAccessor \
  roles/iam.serviceAccountTokenCreator \
  roles/run.invoker; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${ROLE}" --quiet >/dev/null
done

echo "==> 4. Provisioning private Cloud Storage bucket (${BUCKET_NAME})..."
if ! gcloud storage buckets describe "gs://${BUCKET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud storage buckets create "gs://${BUCKET_NAME}" \
    --project="${PROJECT_ID}" \
    --location="${REGION}" \
    --uniform-bucket-level-access --quiet
fi
gcloud storage buckets update "gs://${BUCKET_NAME}" \
  --cors-file=infrastructure/storage/cors.json \
  --lifecycle-file=infrastructure/storage/lifecycle.json --quiet

echo "==> 5. Creating Cloud Tasks queue (${QUEUE_NAME})..."
if ! gcloud tasks queues describe "${QUEUE_NAME}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud tasks queues create "${QUEUE_NAME}" \
    --location="${REGION}" \
    --project="${PROJECT_ID}" \
    --max-dispatches-per-second=5 \
    --max-concurrent-dispatches=10 \
    --max-attempts=5 \
    --min-backoff=10s \
    --max-backoff=300s \
    --max-doublings=4 --quiet
fi

echo "==> 6. Provisioning Cloud SQL PostgreSQL 16 (${SQL_INSTANCE})..."
if ! gcloud sql instances describe "${SQL_INSTANCE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud sql instances create "${SQL_INSTANCE}" \
    --project="${PROJECT_ID}" \
    --database-version=POSTGRES_16 \
    --tier=db-custom-1-3840 \
    --region="${REGION}" --quiet
fi
gcloud sql databases create "${DB_NAME}" --instance="${SQL_INSTANCE}" --project="${PROJECT_ID}" --quiet || true

echo "==> 7. Creating Artifact Registry repository and building containers..."
if ! gcloud artifacts repositories describe "${REPO_NAME}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${REPO_NAME}" \
    --repository-format=docker \
    --location="${REGION}" \
    --project="${PROJECT_ID}" --quiet
fi

BACKEND_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/backend:latest"
FRONTEND_IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO_NAME}/frontend:latest"

gcloud builds submit ./backend --tag="${BACKEND_IMAGE}" --project="${PROJECT_ID}" --quiet

echo "==> 8. Deploying Private Worker & Cloud Run API + FFmpeg Job..."
# Secrets (mythverse-jwt-secret, mythverse-worker-secret, mythverse-database-url, mythverse-gemini-key,
# mythverse-youtube-client-id, mythverse-youtube-client-secret) must be populated in Secret Manager prior to deploy.
gcloud run deploy mythverse-worker \
  --image="${BACKEND_IMAGE}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --add-cloudsql-instances="${PROJECT_ID}:${REGION}:${SQL_INSTANCE}" \
  --no-allow-unauthenticated \
  --memory=2Gi --cpu=2 --timeout=900 \
  --set-env-vars="APP_ENV=production,GCP_PROJECT_ID=${PROJECT_ID},GCP_REGION=${REGION},GCS_MEDIA_BUCKET=${BUCKET_NAME}" \
  --set-secrets="JWT_SECRET_KEY=mythverse-jwt-secret:latest,WORKER_SHARED_SECRET=mythverse-worker-secret:latest,DATABASE_URL=mythverse-database-url:latest,GEMINI_API_KEY=mythverse-gemini-key:latest" \
  --quiet

WORKER_URL=$(gcloud run services describe mythverse-worker --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")

gcloud run deploy mythverse-api \
  --image="${BACKEND_IMAGE}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --add-cloudsql-instances="${PROJECT_ID}:${REGION}:${SQL_INSTANCE}" \
  --allow-unauthenticated \
  --memory=1Gi --cpu=1 --timeout=300 \
  --set-env-vars="APP_ENV=production,GCP_PROJECT_ID=${PROJECT_ID},GCP_REGION=${REGION},GCS_MEDIA_BUCKET=${BUCKET_NAME},CLOUD_TASKS_QUEUE=${QUEUE_NAME},CLOUD_RUN_WORKER_URL=${WORKER_URL}/api/workers/video-jobs/execute,CLOUD_TASKS_SERVICE_ACCOUNT_EMAIL=${SA_EMAIL}" \
  --set-secrets="JWT_SECRET_KEY=mythverse-jwt-secret:latest,WORKER_SHARED_SECRET=mythverse-worker-secret:latest,DATABASE_URL=mythverse-database-url:latest,GEMINI_API_KEY=mythverse-gemini-key:latest,YOUTUBE_CLIENT_ID=mythverse-youtube-client-id:latest,YOUTUBE_CLIENT_SECRET=mythverse-youtube-client-secret:latest" \
  --quiet

API_URL=$(gcloud run services describe mythverse-api --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")

gcloud run jobs deploy mythverse-ffmpeg-job \
  --image="${BACKEND_IMAGE}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --set-cloudsql-instances="${PROJECT_ID}:${REGION}:${SQL_INSTANCE}" \
  --memory=4Gi --cpu=2 --task-timeout=1800 \
  --command="python3,-m,app.workers.render_job" \
  --set-env-vars="APP_ENV=production,GCP_PROJECT_ID=${PROJECT_ID},GCP_REGION=${REGION},GCS_MEDIA_BUCKET=${BUCKET_NAME}" \
  --set-secrets="JWT_SECRET_KEY=mythverse-jwt-secret:latest,DATABASE_URL=mythverse-database-url:latest" \
  --quiet

gcloud builds submit ./frontend \
  --substitutions="_VITE_API_BASE_URL=${API_URL}" \
  --tag="${FRONTEND_IMAGE}" \
  --project="${PROJECT_ID}" --quiet || docker build --build-arg VITE_API_BASE_URL="${API_URL}" -t "${FRONTEND_IMAGE}" ./frontend && docker push "${FRONTEND_IMAGE}"

gcloud run deploy mythverse-web \
  --image="${FRONTEND_IMAGE}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --allow-unauthenticated \
  --memory=512Mi --cpu=1 --quiet

echo "==> Deployment complete!"
echo "API URL: ${API_URL}"
echo "Web URL: $(gcloud run services describe mythverse-web --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")"
