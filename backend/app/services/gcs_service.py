"""Google Cloud Storage media upload and short-lived V4 signed URL service."""

from __future__ import annotations

import logging
import os
import shutil
import time
from datetime import timedelta
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import google.auth
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_auth_requests
from google.cloud import storage
from google.cloud.exceptions import GoogleCloudError

from app.core.config import Settings, get_settings
from app.core.security import sign_local_media_token

logger = logging.getLogger(__name__)
_GCS_SERVICE_PATH = Path(__file__).resolve()
DEFAULT_LOCAL_MEDIA_DIR = (
    (_GCS_SERVICE_PATH.parents[2] if len(_GCS_SERVICE_PATH.parents) > 2 else _GCS_SERVICE_PATH.parent)
    / "media_local"
)


class GCSStorageError(Exception):
    """Raised when uploading to or reading from Google Cloud Storage or local fallback storage fails."""


class GCSStorageService:
    """Private GCS bucket integration with signed local-disk fallback when GCS_MEDIA_BUCKET is unset."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: storage.Client | None = None

    @property
    def local_root(self) -> Path:
        configured = self.settings.local_media_dir.strip()
        if configured:
            return Path(configured).resolve()
        if os.environ.get("VERCEL"):
            return Path("/tmp/mythverse_media").resolve()
        return DEFAULT_LOCAL_MEDIA_DIR.resolve()

    @staticmethod
    def normalize_object_path(object_path: str) -> str:
        raw = object_path.replace("\\", "/").lstrip("/")
        posix = PurePosixPath(raw)
        if not raw or posix.is_absolute() or ".." in posix.parts or "." in posix.parts:
            raise ValueError(f"Unsafe media object path: {object_path}")
        return posix.as_posix()

    @classmethod
    def parse_local_uri(cls, uri: str) -> str:
        """Parse a local://object_path URI and validate against traversal."""
        if not uri.startswith("local://"):
            raise ValueError(f"Invalid local storage URI: {uri}")
        return cls.normalize_object_path(uri[len("local://") :])

    def resolve_local_path(self, uri: str) -> Path:
        """Resolve a local:// URI safely beneath local_root."""
        rel_path = self.parse_local_uri(uri)
        root = self.local_root
        candidate = (root / rel_path).resolve()
        if not candidate.is_relative_to(root):
            raise ValueError(f"Media URI escapes local storage root: {uri}")
        return candidate

    def local_file_exists(self, uri: str) -> bool:
        try:
            return self.resolve_local_path(uri).is_file()
        except ValueError:
            return False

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

    def store_local_bytes(self, *, object_path: str, data: bytes) -> str:
        """Persist media bytes under local_root and return a canonical local:// URI."""
        try:
            rel_path = self.normalize_object_path(object_path)
            target = self.resolve_local_path(f"local://{rel_path}")
        except ValueError as exc:
            raise GCSStorageError(str(exc)) from exc
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"local://{rel_path}"

    def upload_or_store_bytes(
        self,
        *,
        object_path: str,
        data: bytes,
        content_type: str = "video/mp4",
    ) -> str:
        """Upload to private GCS when GCS_MEDIA_BUCKET is configured, otherwise save locally."""
        if self.settings.gcs_configured:
            return self.upload_bytes(
                object_path=object_path,
                data=data,
                content_type=content_type,
            )
        return self.store_local_bytes(object_path=object_path, data=data)

    def download_to_file(self, *, gcs_uri: str, destination_path: str) -> str:
        """Copy a local:// fallback object or download a private gs:// object to destination_path."""
        if gcs_uri.startswith("local://"):
            try:
                src = self.resolve_local_path(gcs_uri)
            except ValueError as exc:
                raise GCSStorageError(str(exc)) from exc
            if not src.is_file():
                raise GCSStorageError(f"Local media asset missing on disk: {gcs_uri}")
            Path(destination_path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, destination_path)
            return destination_path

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
        """Generate a short-lived signed URL for a gs:// object or local:// fallback asset.

        Returns None cleanly when running locally without signing-capable IAM/ADC credentials,
        or when a local:// asset is missing on disk.
        """
        ttl = ttl_minutes or self.settings.gcs_signed_url_ttl_minutes
        if gcs_uri.startswith("local://"):
            if not self.local_file_exists(gcs_uri):
                return None
            rel_path = self.parse_local_uri(gcs_uri)
            expires = int(time.time()) + (ttl * 60)
            sig = sign_local_media_token(
                rel_path,
                expires,
                secret_key=self.settings.jwt_secret_key,
            )
            return f"/api/media/local/{quote(rel_path, safe='/')}?expires={expires}&sig={sig}"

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
