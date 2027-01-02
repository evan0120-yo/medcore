from datetime import datetime, time
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class RegistrationModel(Base):
    """掛號主檔 ORM Entity（一次鋪齊 02_03＋02_04 八態與排序鍵，對齊 02_03/D-02、D-05、D-07、D-08）。

    架構不變式：
    - 掛號歸屬 `session_id`，未進看診前 `actual_practitioner_id` 維持 NULL，查詢自動跟隨診次當班主診，
      使整診代診零改寫掛號表即可自然連動；進入看診（`IN_CONSULTATION`）／完成（`COMPLETED`）後鎖死
      `actual_practitioner_*` 快照（守死 PRD 02 §7 #2、E8 `TC-030`）。
    - 同病人同診次有效掛號由 Partial Unique Index `uq_registrations_active_patient_per_session`
      （`WHERE status NOT IN ('CANCELLED', 'NO_SHOW')`）於資料庫層硬性守死（E4 `TC-036`）。
    - 同診次流水號序由 `uq_registrations_clinic_session_seq` 保障唯一，單調遞增永不回填（E10 `TC-042`）。
    """

    __tablename__ = "registrations"
    __table_args__ = (
        CheckConstraint("sequence_no >= 1", name="sequence_no_positive"),
        CheckConstraint("queue_rank >= 1", name="queue_rank_positive"),
        CheckConstraint(
            "registration_type IN ('APPOINTMENT', 'WALK_IN')",
            name="type_valid",
        ),
        CheckConstraint(
            "status IN ('BOOKED', 'SUSPENDED_PENDING_RESCHEDULE', 'CHECKED_IN', "
            "'SKIPPED', 'IN_CONSULTATION', 'COMPLETED', 'CANCELLED', 'NO_SHOW')",
            name="status_valid",
        ),
        CheckConstraint(
            "registration_type = 'APPOINTMENT' OR appointment_time IS NULL",
            name="walk_in_no_appt_time",
        ),
        CheckConstraint(
            "visit_type_snapshot IS NULL OR visit_type_snapshot IN ('FIRST_VISIT', 'RETURN_VISIT')",
            name="visit_type_snapshot_valid",
        ),
        Index(
            "uq_registrations_active_patient_per_session",
            "clinic_id",
            "session_id",
            "patient_id",
            unique=True,
            postgresql_where=text("status NOT IN ('CANCELLED', 'NO_SHOW')"),
        ),
        Index(
            "uq_registrations_clinic_session_seq",
            "clinic_id",
            "session_id",
            "sequence_no",
            unique=True,
        ),
        Index(
            "ix_registrations_clinic_session_status_rank",
            "clinic_id",
            "session_id",
            "status",
            "queue_rank",
        ),
        Index(
            "ix_registrations_clinic_patient_status",
            "clinic_id",
            "patient_id",
            "status",
        ),
        Index(
            "ix_registrations_clinic_status_created",
            "clinic_id",
            "status",
            "created_at",
        ),
        Index("ix_registrations_clinic_updated", "clinic_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinic_sessions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    patient_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sequence_no: Mapped[int] = mapped_column(Integer, nullable=False)
    queue_rank: Mapped[int] = mapped_column(BigInteger, nullable=False)
    registration_type: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(36), nullable=False)
    appointment_time: Mapped[time | None] = mapped_column(Time(timezone=False), nullable=True)
    is_overbooked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    actual_practitioner_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    actual_practitioner_name_snapshot: Mapped[str | None] = mapped_column(
        String(120), nullable=True
    )
    actual_practitioner_role_snapshot: Mapped[str | None] = mapped_column(String(40), nullable=True)
    visit_type_snapshot: Mapped[str | None] = mapped_column(String(24), nullable=True)
    coverage_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SELF_PAY", server_default=text("'SELF_PAY'")
    )
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_by_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consultation_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by_user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    cancelled_by_name_snapshot: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    external_source_system: Mapped[str | None] = mapped_column(String(60), nullable=True)
    external_source_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
