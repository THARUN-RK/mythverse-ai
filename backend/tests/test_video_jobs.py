"""Automated tests for async Veo video jobs, Cloud Tasks dispatch, idempotency, retries, and cost caps."""

from decimal import Decimal
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.enums import VideoJobStatus
from app.models.project import Project
from app.models.user import User
from app.models.video import VideoJob
from app.schemas.video import VideoGenerateRequest
from app.services.gcs_service import GCSStorageService
from app.services.tasks_service import BaseTaskDispatcher
from app.services.veo_service import VeoProviderError, VertexAIVeoProvider
from app.services.video_job_service import (
    CostLimitExceededError,
    VideoJobConflictError,
    cancel_video_job,
    create_and_dispatch_video_job,
    retry_video_job,
    sync_and_get_video_job,
)
from app.workers.contracts import VideoJobDispatchPayload
from app.workers.video_worker import WorkerTransientError, execute_video_job_task


class MockTaskDispatcher(BaseTaskDispatcher):
    def __init__(self) -> None:
        self.dispatched: list[VideoJobDispatchPayload] = []

    def dispatch_video_job(self, payload: VideoJobDispatchPayload, timeout_seconds: int) -> str:
        self.dispatched.append(payload)
        return f"projects/test-proj/locations/asia-south1/queues/q/tasks/{payload.job_id}-a{payload.attempt}"


class MockGCSService(GCSStorageService):
    def __init__(self) -> None:
        super().__init__(
            Settings(
                gcp_project_id="test-proj",
                gcp_region="asia-south1",
                gcs_media_bucket="mythverse-test-bucket",
            )
        )
        self.uploaded: dict[str, bytes] = {}

    def upload_bytes(self, *, object_path: str, data: bytes, content_type: str = "video/mp4") -> str:
        self.uploaded[object_path] = data
        return f"gs://mythverse-test-bucket/{object_path}"

    def generate_signed_url(self, gcs_uri: str, ttl_minutes: int | None = None) -> str | None:
        if not gcs_uri.startswith("gs://"):
            return None
        return f"https://storage.googleapis.com/signed/{gcs_uri.removeprefix('gs://')}?X-Goog-Signature=mock"


class MockVeoProvider(VertexAIVeoProvider):
    def __init__(self, *, fail_retryable: bool = False, return_bytes: bool = False) -> None:
        super().__init__(Settings(gcp_project_id="test-proj", gcp_region="asia-south1"))
        self.fail_retryable = fail_retryable
        self.return_bytes = return_bytes
        self.poll_count = 0

    async def submit_clip_job(self, **kwargs) -> str:
        if self.fail_retryable:
            raise VeoProviderError("Quota transiently exceeded", retryable=True)
        return "projects/test-proj/locations/asia-south1/operations/veo-op-123"

    async def poll_operation(self, operation_id: str):
        self.poll_count += 1
        if self.poll_count == 1:
            return {"done": False, "error": None, "video_uri": None, "video_bytes": None, "mime_type": None}
        if self.return_bytes:
            return {
                "done": True,
                "error": None,
                "video_uri": None,
                "video_bytes": b"mock-mp4-binary",
                "mime_type": "video/mp4",
            }
        return {
            "done": True,
            "error": None,
            "video_uri": "gs://mythverse-test-bucket/projects/p/veo-clips/sample.mp4",
            "video_bytes": None,
            "mime_type": "video/mp4",
        }


def _create_user_and_project(client: TestClient, db_session: Session, cost_limit: float = 2.0):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "veo_tester@mythverse.ai",
            "full_name": "Veo Tester",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    proj_res = client.post(
        "/api/projects",
        headers=headers,
        json={
            "title": "Shiva Tandava Cosmic Dance",
            "topic_category": "lord_shiva",
            "topic_query": "Depict the cosmic rhythm of Nataraja with classical iconography.",
            "primary_language": "en",
            "target_languages": ["en", "hi"],
            "video_format": "youtube_shorts_9_16",
            "target_duration_seconds": 45,
            "cost_limit_usd": cost_limit,
        },
    )
    assert proj_res.status_code == 201
    project_id = UUID(proj_res.json()["id"])
    user = db_session.get(User, UUID(reg.json()["user"]["id"]))
    assert user is not None
    return headers, user, project_id


def test_generate_endpoint_returns_503_when_cloud_unconfigured(client: TestClient, db_session: Session):
    headers, _, project_id = _create_user_and_project(client, db_session)
    res = client.post(
        "/api/video/generate",
        headers=headers,
        json={
            "project_id": str(project_id),
            "prompt": "Wide shot of snow-clad Kailash peak at twilight with sacred golden diyas.",
            "duration_seconds": 6,
        },
    )
    assert res.status_code == 503
    assert "GCS_MEDIA_BUCKET" in res.json()["detail"]


@pytest.mark.anyio
async def test_full_async_veo_lifecycle_with_mocked_cloud_services(client: TestClient, db_session: Session):
    headers, user, project_id = _create_user_and_project(client, db_session, cost_limit=1.50)
    dispatcher = MockTaskDispatcher()
    gcs = MockGCSService()
    veo = MockVeoProvider(return_bytes=True)
    cfg = Settings(
        gcp_project_id="test-proj",
        gcp_region="asia-south1",
        gcs_media_bucket="mythverse-test-bucket",
        cloud_tasks_queue="mythverse-video-jobs",
        cloud_run_worker_url="https://worker.example.run.app",
        veo_cost_estimate_per_clip_usd=0.75,
    )

    req = VideoGenerateRequest(
        project_id=project_id,
        prompt="Slow cinematic pan over ancient sandstone temple pillars lit by oil lamps.",
        duration_seconds=6,
        idempotency_key="idem-key-kailash-001",
    )

    # 1. Dispatch job
    job1 = create_and_dispatch_video_job(
        db_session, user, req, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
    )
    assert job1.generation_status == VideoJobStatus.DISPATCHED
    assert job1.model_id == "veo-3.1-fast-generate-001"
    assert len(dispatcher.dispatched) == 1

    # 2. Idempotent repeat returns existing job without dispatching twice
    job1_dup = create_and_dispatch_video_job(
        db_session, user, req, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
    )
    assert job1_dup.id == job1.id
    assert len(dispatcher.dispatched) == 1

    # 3. Worker executes Cloud Task and submits to Veo
    worker_res = await execute_video_job_task(
        db_session,
        dispatcher.dispatched[0],
        veo_provider=veo,
        gcs_service=gcs,
        settings=cfg,
    )
    assert worker_res["status"] == "polling"

    # 4. First poll: still running
    polled1 = await sync_and_get_video_job(
        db_session, job1.id, user, veo_provider=veo, gcs_service=gcs
    )
    assert polled1.generation_status == VideoJobStatus.POLLING

    # 5. Second poll: done with video bytes uploaded to GCS and signed URL generated
    polled2 = await sync_and_get_video_job(
        db_session, job1.id, user, veo_provider=veo, gcs_service=gcs
    )
    assert polled2.generation_status == VideoJobStatus.SUCCEEDED
    assert polled2.output_gcs_uri == f"gs://mythverse-test-bucket/projects/{project_id}/veo-clips/{job1.id}.mp4"
    assert polled2.signed_video_url and polled2.signed_video_url.startswith("https://storage.googleapis.com/signed/")

    # 6. Verify cost recorded on Project and UsageRecord ledger via GET /api/cost
    cost_res = client.get("/api/cost", headers=headers)
    assert cost_res.status_code == 200
    assert Decimal(cost_res.json()["total_estimated_cost_usd"]) == Decimal("0.7500")
    assert len(cost_res.json()["records"]) == 1

    # 7. Verify cost limit blocks a 3rd clip (0.75 used + 0.75 = 1.50 OK; then 1.50 + 0.75 = 2.25 > 1.50)
    req2 = VideoGenerateRequest(
        project_id=project_id,
        prompt="Second cinematic clip of sacred Nandi statue in moonlight.",
        idempotency_key="idem-key-kailash-002",
    )
    job2 = create_and_dispatch_video_job(
        db_session, user, req2, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
    )
    project = db_session.get(Project, project_id)
    assert project is not None
    project.estimated_cost_usd = Decimal("1.5000")
    db_session.commit()

    req3 = VideoGenerateRequest(
        project_id=project_id,
        prompt="Third clip that should exceed the project spending guardrail.",
        idempotency_key="idem-key-kailash-003",
    )
    with pytest.raises(CostLimitExceededError):
        create_and_dispatch_video_job(
            db_session, user, req3, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
        )

    # 8. Cancel job2 and verify retry flow
    cancelled = cancel_video_job(db_session, job2.id, user, gcs_service=gcs)
    assert cancelled.generation_status == VideoJobStatus.CANCELLED

    # Reset spend slightly so retry budget check passes
    project.estimated_cost_usd = Decimal("0.7500")
    db_session.commit()
    retried = retry_video_job(
        db_session, job2.id, user, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
    )
    assert retried.generation_status == VideoJobStatus.DISPATCHED

    # Cannot retry already succeeded job1
    with pytest.raises(VideoJobConflictError):
        retry_video_job(
            db_session, job1.id, user, dispatcher=dispatcher, gcs_service=gcs, settings=cfg
        )


@pytest.mark.anyio
async def test_worker_retries_transient_error_and_marks_failed_after_max_attempts(
    client: TestClient, db_session: Session
):
    _, user, project_id = _create_user_and_project(client, db_session)
    dispatcher = MockTaskDispatcher()
    gcs = MockGCSService()
    failing_veo = MockVeoProvider(fail_retryable=True)
    cfg = Settings(
        gcp_project_id="test-proj",
        gcp_region="asia-south1",
        gcs_media_bucket="mythverse-test-bucket",
        cloud_tasks_queue="mythverse-video-jobs",
        cloud_run_worker_url="https://worker.example.run.app",
    )

    job = create_and_dispatch_video_job(
        db_session,
        user,
        VideoGenerateRequest(
            project_id=project_id,
            prompt="Cinematic shot of cosmic milky ocean with golden light.",
            max_attempts=2,
            idempotency_key="idem-retry-test-001",
        ),
        dispatcher=dispatcher,
        gcs_service=gcs,
        settings=cfg,
    )

    # Attempt 1 raises WorkerTransientError so Cloud Tasks retries
    with pytest.raises(WorkerTransientError):
        await execute_video_job_task(
            db_session,
            dispatcher.dispatched[0],
            veo_provider=failing_veo,
            gcs_service=gcs,
            settings=cfg,
        )

    # Attempt 2 exhausts max_attempts=2 and marks job FAILED cleanly
    res2 = await execute_video_job_task(
        db_session,
        dispatcher.dispatched[0],
        veo_provider=failing_veo,
        gcs_service=gcs,
        settings=cfg,
    )
    assert res2["status"] == "failed"
    db_job = db_session.get(VideoJob, job.id)
    assert db_job is not None
    assert db_job.generation_status == VideoJobStatus.FAILED
    assert db_job.attempt_count == 2


def test_worker_endpoint_rejects_missing_or_invalid_secret(client: TestClient):
    payload = {
        "job_id": "00000000-0000-0000-0000-000000000001",
        "project_id": "00000000-0000-0000-0000-000000000002",
        "idempotency_key": "test-idem-key-1234",
        "model_id": "veo-3.1-fast-generate-001",
    }
    res_missing = client.post("/api/workers/video-jobs/execute", json=payload)
    assert res_missing.status_code == 401

    res_wrong = client.post(
        "/api/workers/video-jobs/execute",
        json=payload,
        headers={"X-Mythverse-Worker-Secret": "wrong-secret"},
    )
    assert res_wrong.status_code == 401


@pytest.mark.anyio
async def test_video_worker_skips_local_reference_image_uri(client: TestClient, db_session: Session):
    from app.models.scene import Scene

    _, user, project_id = _create_user_and_project(client, db_session, cost_limit=5.0)
    scene = Scene(
        project_id=project_id,
        scene_number=1,
        title="Local Fallback Frame",
        setting_description="Temple courtyard at dawn.",
        narration_text="Golden light touches the carved pillars.",
        visual_prompt="Slow cinematic pan over stone temple pillars at sunrise.",
        duration_seconds=6,
        reference_image_gcs_uri=f"local://projects/{project_id}/scene-references/local.png",
    )
    db_session.add(scene)
    db_session.commit()
    db_session.refresh(scene)

    dispatcher = MockTaskDispatcher()
    gcs = MockGCSService()
    captured: dict = {}

    class CapturingVeoProvider(MockVeoProvider):
        async def submit_clip_job(self, **kwargs) -> str:
            captured.update(kwargs)
            return "projects/test-proj/locations/asia-south1/operations/veo-op-local-skip"

    cfg = Settings(
        gcp_project_id="test-proj",
        gcp_region="asia-south1",
        gcs_media_bucket="mythverse-test-bucket",
        cloud_tasks_queue="mythverse-video-jobs",
        cloud_run_worker_url="https://worker.example.run.app",
    )
    create_and_dispatch_video_job(
        db_session,
        user,
        VideoGenerateRequest(
            project_id=project_id,
            scene_id=scene.id,
            prompt="Slow cinematic pan over stone temple pillars at sunrise.",
            idempotency_key="idem-local-ref-skip-001",
        ),
        dispatcher=dispatcher,
        gcs_service=gcs,
        settings=cfg,
    )
    res = await execute_video_job_task(
        db_session,
        dispatcher.dispatched[0],
        veo_provider=CapturingVeoProvider(),
        gcs_service=gcs,
        settings=cfg,
    )
    assert res["status"] == "polling"
    assert captured["reference_image_uri"] is None
