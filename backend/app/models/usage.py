"""Usage and cloud cost accounting ORM model."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import JSON_VARIANT, Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.user import User


class UsageRecord(TimestampMixin, Base):
    """Per-operation cloud & AI usage ledger enabling strict cost limits and monitoring."""

    __tablename__ = "usage_records"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    service_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    operation_type: Mapped[str] = mapped_column(String(80), nullable=False)
    model_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    units: Mapped[Decimal] = mapped_column(Numeric(12, 4), default=Decimal("0"), nullable=False)
    unit_label: Mapped[str] = mapped_column(String(40), default="tokens", nullable=False)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(
        Numeric(10, 4),
        default=Decimal("0.0000"),
        nullable=False,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_VARIANT, nullable=True)

    user: Mapped[User] = relationship(back_populates="usage_records")
    project: Mapped[Project] = relationship(back_populates="usage_records")
