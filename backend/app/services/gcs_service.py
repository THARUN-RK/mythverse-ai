"""Google Cloud Storage media upload and short-lived V4 signed URL service."""

from __future__ import annotations

import logging
from datetime import timedelta

import google.auth
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_auth_requests
from google.cloud import storage
from google.cloud.exceptions import GoogleCloudError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class GCSStorageError(Exception):
    """Raised when uploading to or reading from Google Cloud Storage fails."""


class GCSStorageService:
    """Private GCS bucket integration using Application Default Credentials (ADC)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: storage.Client | None = None

    def _get_client(self) -> storage.Client:
        if self._client is None:
            if not self.settings.gcp_project_id:
                raise GCSStorageError("GCP_PROJECT_ID is not configured.")
            try:
                self._client = storage.Client(project=self.settings.gcp_project_id)
            except (GoogleAuthError, GoogleCloudError) as exc:
                raise GCSStorageError(
                    "Unable to initialize Google Cloud Storage client with ADC."
                ) from exc
        return self._client

    @staticmethod
    def parse_gcs_uri(gcs_uri: str) -> tuple[str, str]:
        """Parse a gs://bucket/object_path URI into (bucket_name, blob_path)."""
        if not gcs_uri.startswith("gs://"):
            raise ValueError(f"Invalid GCS URI: {gcs_uri}")
        without_scheme = gcs_uri[5:]
        parts = without_scheme.split("/", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise ValueError(f"GCS URI must include bucket and object key: {gcs_uri}")
        return parts[0], parts[1]

    def build_clip_prefix_uri(self, project_id: str, job_id: str) -> str:
        """Return canonical private GCS prefix URI for Veo clip generation."""
        if not self.settings.gcs_media_bucket:
            raise GCSStorageError(
                "GCS_MEDIA_BUCKET is not configured. Configure a private bucket before video generation."
            )
        return f"gs://{self.settings.gcs_media_bucket}/projects/{project_id}/veo-clips/{job_id}/"

    def upload_bytes(
        self,
        *,
        object_path: str,
        data: bytes,
        content_type: str = "video/mp4",
    ) -> str:
        """Upload raw media bytes to the configured private GCS bucket."""
        if not self.settings.gcs_media_bucket:
            raise GCSStorageError("GCS_MEDIA_BUCKET is not configured.")

        client = self._get_client()
        try:
            bucket = client.bucket(self.settings.gcs_media_bucket)
            blob = bucket.blob(object_path.lstrip("/"))
            blob.upload_from_string(data, content_type=content_type)
            return f"gs://{self.settings.gcs_media_bucket}/{blob.name}"
        except GoogleCloudError as exc:
            logger.exception("GCS upload failed for %s", object_path)
            raise GCSStorageError(f"Cloud Storage upload failed: {exc}") from exc

    def download_to_file(self, *, gcs_uri: str, destination_path: str) -> str:
        """Download a private GCS object to a local temporary file for FFmpeg processing."""
        bucket_name, blob_path = self.parse_gcs_uri(gcs_uri)
        client = self._get_client()
        try:
            blob = client.bucket(bucket_name).blob(blob_path)
            blob.download_to_filename(destination_path)
            return destination_path
        except GoogleCloudError as exc:
            logger.exception("GCS download failed for %s", gcs_uri)
            raise GCSStorageError(f"Cloud Storage download failed: {exc}") from exc

    def generate_signed_url(
        self,
        gcs_uri: str,
        ttl_minutes: int | None = None,
    ) -> str | None:
        """Generate a short-lived V4 signed URL for a private GCS object.

        Returns None cleanly when running locally without signing-capable IAM/ADC credentials,
        so callers can surface exact GCS URI status instead of fabricating URLs.
        """
        try:
            bucket_name, blob_path = self.parse_gcs_uri(gcs_uri)
        except ValueError:
            return None

        if not self.settings.gcp_project_id:
            return None

        expiration = timedelta(minutes=ttl_minutes or self.settings.gcs_signed_url_ttl_minutes)
        try:
            client = self._get_client()
            blob = client.bucket(bucket_name).blob(blob_path)

            credentials, _ = google.auth.default()
            # Keyless Cloud Run / GCE credentials require IAM SignBlob via email + refreshed token.
            if hasattr(credentials, "service_account_email") and not hasattr(
                credentials, "sign_bytes"
            ):
                credentials.refresh(google_auth_requests.Request())
                return blob.generate_signed_url(
                    version="v4",
                    expiration=expiration,
                    method="GET",
                    service_account_email=credentials.service_account_email,
                    access_token=credentials.token,
                )

            return blob.generate_signed_url(
                version="v4",
                expiration=expiration,
                method="GET",
            )
        except Exception as exc:
            logger.warning("Could not sign GCS URI %s: %s", gcs_uri, exc)
            return None
