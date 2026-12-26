"""YouTube OAuth2 & Data API v3 client using async httpx resumable uploads."""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import urlencode

import httpx

from app.agents.base import (
    BaseYouTubePublisher,
    YouTubeChannelInfo,
    YouTubeTokenBundle,
    YouTubeUploadResult,
    YouTubeVideoStats,
)
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

YOUTUBE_OAUTH_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
YOUTUBE_OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
YOUTUBE_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"

YOUTUBE_SCOPES: tuple[str, ...] = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
)


class YouTubeAPIError(Exception):
    """Raised when YouTube OAuth2 or Data API v3 requests fail or lack credentials."""

    def __init__(self, message: str, *, not_configured: bool = False) -> None:
        super().__init__(message)
        self.message = message
        self.not_configured = not_configured


def build_youtube_authorization_url(
    settings: Settings,
    *,
    state_token: str,
    redirect_uri: str | None = None,
) -> str:
    """Build the official Google OAuth2 consent URL for YouTube upload + channel read."""
    if not settings.youtube_configured:
        raise YouTubeAPIError(
            "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET must be configured before connecting YouTube.",
            not_configured=True,
        )
    params = {
        "client_id": settings.youtube_client_id,
        "redirect_uri": redirect_uri or settings.youtube_redirect_uri,
        "response_type": "code",
        "scope": " ".join(YOUTUBE_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state_token,
    }
    return f"{YOUTUBE_OAUTH_AUTH_URL}?{urlencode(params)}"


class GoogleYouTubePublisher(BaseYouTubePublisher):
    """Production YouTube OAuth2 and Data API v3 integration over httpx."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _require_oauth_client(self) -> None:
        if not self.settings.youtube_configured:
            raise YouTubeAPIError(
                "YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are not configured on this server.",
                not_configured=True,
            )

    async def exchange_code(self, *, code: str, redirect_uri: str) -> YouTubeTokenBundle:
        self._require_oauth_client()
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                YOUTUBE_OAUTH_TOKEN_URL,
                data={
                    "client_id": self.settings.youtube_client_id,
                    "client_secret": self.settings.youtube_client_secret,
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
        if resp.status_code >= 400:
            raise YouTubeAPIError(f"YouTube OAuth token exchange failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        return YouTubeTokenBundle(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_in=data.get("expires_in"),
            scope=data.get("scope", " ".join(YOUTUBE_SCOPES)),
        )

    async def refresh_access_token(self, *, refresh_token: str) -> YouTubeTokenBundle:
        self._require_oauth_client()
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                YOUTUBE_OAUTH_TOKEN_URL,
                data={
                    "client_id": self.settings.youtube_client_id,
                    "client_secret": self.settings.youtube_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
        if resp.status_code >= 400:
            raise YouTubeAPIError(f"YouTube OAuth refresh failed ({resp.status_code}): {resp.text[:300]}")
        data = resp.json()
        return YouTubeTokenBundle(
            access_token=data["access_token"],
            refresh_token=refresh_token,
            expires_in=data.get("expires_in"),
            scope=data.get("scope", ""),
        )

    async def fetch_channel_info(self, *, access_token: str) -> YouTubeChannelInfo:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                YOUTUBE_CHANNELS_URL,
                params={"part": "snippet", "mine": "true"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
        if resp.status_code >= 400:
            raise YouTubeAPIError(f"Failed to fetch YouTube channel profile ({resp.status_code}): {resp.text[:300]}")
        items = resp.json().get("items") or []
        if not items:
            raise YouTubeAPIError("No YouTube channel found on the authorized Google account.")
        item = items[0]
        snippet = item.get("snippet", {})
        return YouTubeChannelInfo(
            channel_id=item["id"],
            channel_title=snippet.get("title", "YouTube Channel"),
            channel_handle=snippet.get("customUrl"),
        )

    async def upload_video(
        self,
        *,
        access_token: str,
        video_file_path: str,
        title: str,
        description: str,
        tags: list[str],
        privacy_status: str,
        category_id: str = "27",
    ) -> YouTubeUploadResult:
        file_path = Path(video_file_path)
        if not file_path.exists():
            raise YouTubeAPIError(f"Rendered video file not found for upload: {video_file_path}")
        video_bytes = file_path.read_bytes()

        metadata = {
            "snippet": {
                "title": title[:100],
                "description": description[:5000],
                "tags": tags[:25],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": privacy_status,
                "selfDeclaredMadeForKids": False,
            },
        }

        async with httpx.AsyncClient(timeout=180.0) as client:
            init_resp = await client.post(
                YOUTUBE_UPLOAD_URL,
                params={"uploadType": "resumable", "part": "snippet,status"},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Length": str(len(video_bytes)),
                    "X-Upload-Content-Type": "video/mp4",
                },
                json=metadata,
            )
            if init_resp.status_code >= 400:
                raise YouTubeAPIError(
                    f"YouTube upload session initiation failed ({init_resp.status_code}): {init_resp.text[:300]}"
                )
            upload_session_url = init_resp.headers.get("Location")
            if not upload_session_url:
                raise YouTubeAPIError("YouTube upload response missing resumable Location URI.")

            put_resp = await client.put(
                upload_session_url,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Length": str(len(video_bytes)),
                    "Content-Type": "video/mp4",
                },
                content=video_bytes,
            )

        if put_resp.status_code >= 400:
            raise YouTubeAPIError(f"YouTube video upload failed ({put_resp.status_code}): {put_resp.text[:300]}")

        uploaded = put_resp.json()
        video_id = uploaded.get("id")
        if not video_id:
            raise YouTubeAPIError("YouTube upload succeeded without returning a video ID.")

        return YouTubeUploadResult(
            external_video_id=video_id,
            external_url=f"https://www.youtube.com/watch?v={video_id}",
            privacy_status=uploaded.get("status", {}).get("privacyStatus", privacy_status),
        )

    async def fetch_video_statistics(
        self,
        *,
        access_token: str,
        video_id: str,
    ) -> YouTubeVideoStats:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(
                YOUTUBE_VIDEOS_URL,
                params={"part": "statistics", "id": video_id},
                headers={"Authorization": f"Bearer {access_token}"},
            )
        if resp.status_code >= 400:
            raise YouTubeAPIError(f"Failed to fetch YouTube video stats ({resp.status_code}): {resp.text[:250]}")
        items = resp.json().get("items") or []
        if not items:
            return YouTubeVideoStats(external_video_id=video_id)
        stats = items[0].get("statistics", {})
        return YouTubeVideoStats(
            external_video_id=video_id,
            views=int(stats.get("viewCount") or 0),
            likes=int(stats.get("likeCount") or 0),
            comments=int(stats.get("commentCount") or 0),
        )
