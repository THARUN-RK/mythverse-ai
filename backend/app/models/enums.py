"""Domain enumerations for MYTHVERSE AI entities and workflow states."""

from enum import StrEnum


class UserRole(StrEnum):
    CREATOR = "creator"
    REVIEWER = "reviewer"
    ADMIN = "admin"


class TopicCategory(StrEnum):
    MAHABHARATA = "mahabharata"
    RAMAYANA = "ramayana"
    LORD_SHIVA = "lord_shiva"
    LORD_VISHNU = "lord_vishnu"
    BHAGAVAD_GITA = "bhagavad_gita"
    INDIAN_MYTHOLOGY = "indian_mythology"
    FORGOTTEN_INDIAN_LEGENDS = "forgotten_indian_legends"
    MYTHOLOGICAL_MORAL_STORIES = "mythological_moral_stories"


class SupportedLanguage(StrEnum):
    ENGLISH = "en"
    HINDI = "hi"
    KANNADA = "kn"


class VideoFormat(StrEnum):
    YOUTUBE_SHORTS_9_16 = "youtube_shorts_9_16"
    YOUTUBE_LONG_16_9 = "youtube_long_16_9"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    RESEARCHING = "researching"
    SCRIPTING = "scripting"
    VISUAL_PREP = "visual_prep"
    GENERATING_VIDEO = "generating_video"
    EDITING = "editing"
    QA_REVIEW = "qa_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    FAILED = "failed"


class SourceClassification(StrEnum):
    """Distinguishes verified scripture from interpretation or creative writing."""

    PRIMARY_SCRIPTURE = "primary_scripture"
    TRADITIONAL_INTERPRETATION = "traditional_interpretation"
    REGIONAL_RETELLING = "regional_retelling"
    SCHOLARLY_INTERPRETATION = "scholarly_interpretation"
    CREATIVE_FICTIONAL_ADDITION = "creative_fictional_addition"


class StoryApprovalStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    NEEDS_REVISION = "needs_revision"


class VideoJobStatus(StrEnum):
    QUEUED = "queued"
    DISPATCHED = "dispatched"
    RUNNING = "running"
    POLLING = "polling"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class GeneratedVideoType(StrEnum):
    SCENE_CLIP = "scene_clip"
    FINAL_RENDER = "final_render"


class QAStatus(StrEnum):
    PENDING = "pending"
    PASSED = "passed"
    FLAGGED = "flagged"


class PublishingStatus(StrEnum):
    QUEUED = "queued"
    UPLOADING = "uploading"
    PUBLISHED = "published"
    FAILED = "failed"
