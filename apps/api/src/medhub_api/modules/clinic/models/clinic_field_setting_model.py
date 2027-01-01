from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class ClinicFieldSettingModel(Base):
    """獨立正規化診所表單欄位顯示／必填規則表 ORM Entity（對齊 01_03/D-01、D-05）。"""

    __tablename__ = "clinic_field_settings"
    __table_args__ = (
        CheckConstraint(
            "scope IN ('CLINIC', 'STAFF', 'PATIENT')",
            name="scope_valid",
        ),
        CheckConstraint(
            "field_key <> 'controlled_drug_license_number' "
            "OR (is_required = false AND required_roles = '[]'::jsonb)",
            name="controlled_drug_optional",
        ),
        CheckConstraint(
            "is_visible = true OR (is_required = false AND required_roles = '[]'::jsonb)",
            name="hidden_not_required",
        ),
        UniqueConstraint(
            "clinic_id",
            "scope",
            "field_key",
            name="uq_clinic_field_settings_clinic_scope_key",
        ),
        Index("ix_clinic_field_settings_clinic_scope", "clinic_id", "scope"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    required_roles: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
