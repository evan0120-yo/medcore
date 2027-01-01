from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class PatientModel(Base):
    """病人終身主檔 ORM Entity（嚴禁硬刪除、對齊 02_01/D-01、D-03、D-04、D-05、D-06）。"""

    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint(
            "gender IN ('MALE', 'FEMALE', 'OTHER', 'UNKNOWN')",
            name="gender_valid",
        ),
        CheckConstraint(
            "id_type IN ('NATIONAL_ID', 'RESIDENT_CERT', 'PASSPORT', 'ENTRY_PERMIT', 'OTHER', 'NONE')",
            name="id_type_valid",
        ),
        CheckConstraint(
            "(id_type = 'NONE' AND id_number IS NULL) OR "
            "(id_type <> 'NONE' AND id_number IS NOT NULL AND length(btrim(id_number)) > 0)",
            name="document_consistency",
        ),
        CheckConstraint(
            "allergy_status IN ('NOT_ASSESSED', 'NKDA', 'HAS_ALLERGY')",
            name="allergy_status_valid",
        ),
        UniqueConstraint(
            "clinic_id",
            "chart_no",
            name="uq_patients_clinic_chart_no",
        ),
        Index(
            "uq_patients_clinic_document",
            "clinic_id",
            "id_type",
            "id_number",
            unique=True,
            postgresql_where=text("id_type <> 'NONE' AND id_number IS NOT NULL"),
        ),
        Index("ix_patients_clinic_name_birth", "clinic_id", "name", "birth_date"),
        Index("ix_patients_clinic_phone", "clinic_id", "phone"),
        Index("ix_patients_clinic_updated_at", "clinic_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    chart_no: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    id_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="NONE",
        server_default=text("'NONE'"),
    )
    id_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact_relation: Mapped[str | None] = mapped_column(String(60), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    allergy_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="NOT_ASSESSED",
        server_default=text("'NOT_ASSESSED'"),
    )
    major_clinical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    allergy_updated_by_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    allergy_updated_by_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    allergy_updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    external_source_system: Mapped[str | None] = mapped_column(String(64), nullable=True)
    external_source_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
