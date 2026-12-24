from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class AuditLogModel(Base):
    """不可竄改安全稽核紀錄 ORM Entity（刻意不設 updated_at，僅新增不修改刪除，對齊 D-16）。"""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_scope IN ('PLATFORM', 'CLINIC', 'ANONYMOUS')",
            name="actor_scope_valid",
        ),
        Index("ix_audit_logs_clinic_created_at", "clinic_id", text("created_at DESC")),
        Index(
            "ix_audit_logs_clinic_event_created",
            "clinic_id",
            "event_type",
            text("created_at DESC"),
        ),
        Index(
            "ix_audit_logs_clinic_actor_created",
            "clinic_id",
            "actor_user_id",
            text("created_at DESC"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    actor_scope: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_name_snapshot: Mapped[str | None] = mapped_column(String(120), nullable=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    target_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    target_is_clinic_owner: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    before_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    after_data: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    trace_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
