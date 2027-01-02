from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class RegistrationRescheduleLogModel(Base):
    """單筆改掛／停診改約歷史軌跡 ORM Entity（對齊 02_03/D-06、TC-039、TC-040）。"""

    __tablename__ = "registration_reschedule_logs"
    __table_args__ = (
        Index(
            "ix_reg_reschedule_logs_clinic_reg_created",
            "clinic_id",
            "registration_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    registration_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("registrations.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinic_sessions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    from_sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    from_status: Mapped[str] = mapped_column(String(36), nullable=False)
    from_session_summary_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    to_session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinic_sessions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    to_sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    to_status: Mapped[str] = mapped_column(String(36), nullable=False)
    to_session_summary_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    is_overbooked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    actor_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    actor_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
