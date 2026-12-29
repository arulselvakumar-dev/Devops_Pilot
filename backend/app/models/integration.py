from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.user import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


SUPPORTED_INTEGRATION_TYPES = (
    "jenkins",
    "docker",
    "aws",
    "github",
    "prometheus",
    "grafana",
)

INTEGRATION_CONNECTION_STATUSES = (
    "not_connected",
    "connected",
    "error",
)


class Integration(Base):
    """Non-secret integration metadata and credential reference pointer."""

    __tablename__ = "integrations"
    __table_args__ = (
        CheckConstraint(
            "integration_type IN ('jenkins', 'docker', 'aws', 'github', 'prometheus', 'grafana')",
            name="valid_integration_type",
        ),
        CheckConstraint(
            "connection_status IN ('not_connected', 'connected', 'error')",
            name="valid_connection_status",
        ),
        Index("ix_integrations_user_type", "user_id", "integration_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    integration_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    connection_name: Mapped[str] = mapped_column(String(120), nullable=False)
    endpoint_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    credential_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    connection_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="not_connected",
        server_default="not_connected",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="integrations")
