from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class PatientExternalMedicationModel(Base):
    """1:N 目前他院用藥正規化子表 ORM Entity（支援多家他院分列、軟停用與個資跨院隔離，對齊 02_01/D-02）。"""

    __tablename__ = "patient_external_medications"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('PATIENT_REPORTED', 'CONSENTED_PLATFORM_IMPORT', 'FHIR_IMPORT')",
            name="source_type_valid",
        ),
        Index(
            "ix_patient_external_medications_patient_active",
            "clinic_id",
            "patient_id",
            "is_active",
        ),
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
    source_institution_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    medication_text: Mapped[str] = mapped_column(String(255), nullable=False)
    dosage_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="PATIENT_REPORTED",
        server_default=text("'PATIENT_REPORTED'"),
    )
    # 刻意不設外鍵直連 clinics.id：嚴守個資法第 6 條與醫療法第 72 條，僅作未來病人授權收編之純來源識別碼
    source_clinic_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    updated_by_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    updated_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
