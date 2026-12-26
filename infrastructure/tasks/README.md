# Google Cloud Tasks Notes (Phase 2 & Phase 6)

Queue: `mythverse-video-jobs` (`asia-south1`).
Dispatch pipeline: `FastAPI -> Cloud Tasks -> Cloud Run Worker -> Vertex AI Veo -> Cloud Storage -> PostgreSQL`.
Supports idempotency keys, exponential retry backoff, max attempt limits, and timeout enforcement.
