"""Google Cloud Tasks asynchronous job dispatcher."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod

from google.api_core.exceptions import AlreadyExists, GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud import tasks_v2
from google.protobuf import duration_pb2

from app.core.config import Settings, get_settings
from app.workers.contracts import VideoJobDispatchPayload

logger = logging.getLogger(__name__)


class TaskDispatchError(Exception):
    """Raised when enqueuing a background Cloud Task fails or configuration is incomplete."""


class BaseTaskDispatcher(ABC):
    """Abstract task dispatcher enabling Cloud Tasks in prod and deterministic mocks in tests."""

    @abstractmethod
    def dispatch_video_job(self, payload: VideoJobDispatchPayload, timeout_seconds: int) -> str:
        """Enqueue a video generation job asynchronously and return the task resource name."""


class CloudTasksDispatcher(BaseTaskDispatcher):
    """Dispatches async video jobs to Cloud Tasks -> Cloud Run Worker."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: tasks_v2.CloudTasksClient | None = None

    def _get_client(self) -> tasks_v2.CloudTasksClient:
        if self._client is None:
            try:
                self._client = tasks_v2.CloudTasksClient()
            except (GoogleAuthError, GoogleAPIError) as exc:
                raise TaskDispatchError(
                    "Unable to initialize Google Cloud Tasks client with ADC."
                ) from exc
        return self._client

    def dispatch_video_job(self, payload: VideoJobDispatchPayload, timeout_seconds: int) -> str:
        if not self.settings.cloud_tasks_configured:
            raise TaskDispatchError(
                "Cloud Tasks requires GCP_PROJECT_ID, CLOUD_TASKS_QUEUE, and CLOUD_RUN_WORKER_URL."
            )

        client = self._get_client()
        parent = client.queue_path(
            self.settings.gcp_project_id,
            self.settings.gcp_region,
            self.settings.cloud_tasks_queue,
        )
        worker_endpoint = (
            f"{self.settings.cloud_run_worker_url.rstrip('/')}/api/workers/video-jobs/execute"
        )
        task_name = f"{parent}/tasks/mythverse-job-{payload.job_id}-a{payload.attempt}"

        headers = {"Content-Type": "application/json"}
        if self.settings.worker_shared_secret:
            headers["X-Mythverse-Worker-Secret"] = self.settings.worker_shared_secret

        http_request: dict = {
            "http_method": tasks_v2.HttpMethod.POST,
            "url": worker_endpoint,
            "headers": headers,
            "body": json.dumps(payload.model_dump()).encode("utf-8"),
        }
        if self.settings.cloud_tasks_service_account_email:
            http_request["oidc_token"] = {
                "service_account_email": self.settings.cloud_tasks_service_account_email,
                "audience": self.settings.cloud_run_worker_url.rstrip("/"),
            }

        task = {
            "name": task_name,
            "http_request": http_request,
            "dispatch_deadline": duration_pb2.Duration(
                seconds=max(15, min(int(timeout_seconds), 1800))
            ),
        }

        try:
            created = client.create_task(request={"parent": parent, "task": task})
            return created.name
        except AlreadyExists:
            # Idempotent retry protection: task for this job & attempt already queued.
            return task_name
        except GoogleAPIError as exc:
            logger.error("Cloud Tasks create_task failed: %s", exc)
            raise TaskDispatchError(
                f"Cloud Tasks API error ({getattr(exc, 'code', 'unknown')}): {exc.message}"
            ) from exc
