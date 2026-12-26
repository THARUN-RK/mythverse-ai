"""Cloud Run Job CLI entrypoint for asynchronous FFmpeg video rendering."""

from __future__ import annotations

import argparse
import sys
from uuid import UUID

from sqlalchemy import select

from app.core.logging import configure_logging
from app.database.session import SessionLocal
from app.models.enums import SupportedLanguage
from app.models.user import User
from app.schemas.phase4 import RenderRequest
from app.services.render_service import render_final_project_video


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    parser = argparse.ArgumentParser(description="MYTHVERSE AI FFmpeg Cloud Run Render Job")
    parser.add_argument("--project-id", required=True, help="Target project UUID")
    parser.add_argument("--user-id", required=True, help="Owner user UUID")
    parser.add_argument(
        "--language",
        default="en",
        choices=["en", "hi", "kn"],
        help="Target narration & subtitle language",
    )
    parser.add_argument("--no-subtitles", action="store_true", help="Disable SRT subtitle burn-in")
    parser.add_argument("--bgm-volume", type=float, default=0.18, help="Background music volume")

    args = parser.parse_args(argv)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.id == UUID(args.user_id)))
        if user is None:
            print(f"User {args.user_id} not found", file=sys.stderr)
            return 1

        result = render_final_project_video(
            db,
            UUID(args.project_id),
            user,
            RenderRequest(
                language=SupportedLanguage(args.language),
                include_subtitles=not args.no_subtitles,
                bgm_volume=args.bgm_volume,
            ),
        )
        print(f"Rendered final video {result.id}: {result.gcs_uri} ({result.resolution}, {result.duration_seconds}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
