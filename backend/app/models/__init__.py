"""ORM model registry ensuring Alembic discovers all 13 tables automatically."""

from app.models.character import Character, CharacterReference
from app.models.media import Narration, Subtitle
from app.models.project import Project
from app.models.publishing import PublishingJob, YouTubeConnection
from app.models.scene import Scene
from app.models.story import Story, StorySource
from app.models.usage import UsageRecord
from app.models.user import User
from app.models.video import GeneratedVideo, VideoJob

__all__ = [
    "User",
    "Project",
    "Story",
    "StorySource",
    "Scene",
    "Character",
    "CharacterReference",
    "VideoJob",
    "GeneratedVideo",
    "Narration",
    "Subtitle",
    "PublishingJob",
    "YouTubeConnection",
    "UsageRecord",
]
