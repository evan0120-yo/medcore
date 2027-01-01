from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class PatientAllergyModel(Base):
    """1:N 過敏項目明細表 ORM Entity（解除一律軟標 REMOVED 留痕、嚴禁物理刪除，對齊 02_01/D-06）。"""

    __tablename__ = "patient_allergies"
    __table_args__ = (
        CheckConstraint(
            "category IN ('MEDICATION', 'FOOD', 'ENVIRONMENT', 'BIOLOGIC', 'OTHER')",
            name="category_valid",
        ),
        CheckConstraint(
            "severity IN ('MILD', 'MODERATE', 'SEVERE', 'UNKNOWN')",
            name="severity_valid",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'REMOVED')",
            name="status_valid",
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND removed_at IS NULL) OR "
            "(status = 'REMOVED' AND removed_at IS NOT NULL)",
            name="removed_audit",
        ),
        Index("ix_patient_allergies_patient_status", "clinic_id", "patient_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    patient_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
    )
    substance: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="MEDICATION",
        server_default=text("'MEDICATION'"),
    )
    reaction: Mapped[str | None] = mapped_column(String(300), nullable=True)
    severity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="UNKNOWN",
        server_default=text("'UNKNOWN'"),
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'"),
    )
    created_by_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_by_name: Mapped[str] = mapped_column(String(120), nullable=False)
    removed_by_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    removed_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removal_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
