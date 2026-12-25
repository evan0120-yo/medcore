from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class UserModel(Base):
    """平台層與診所層帳號主檔 ORM Entity（嚴禁硬刪除，對齊 01_02/D-07、01_03/D-01）。"""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "account_scope IN ('PLATFORM', 'CLINIC')",
            name="account_scope_valid",
        ),
        CheckConstraint(
            "(account_scope = 'PLATFORM' AND clinic_id IS NULL) "
            "OR (account_scope = 'CLINIC' AND clinic_id IS NOT NULL)",
            name="scope_clinic_consistency",
        ),
        CheckConstraint(
            "preferred_locale IS NULL OR preferred_locale IN ('en', 'zh-TW', 'zh-CN')",
            name="preferred_locale_valid",
        ),
        Index(
            "uq_users_platform_email",
            "email",
            unique=True,
            postgresql_where=text("account_scope = 'PLATFORM'"),
        ),
        Index(
            "uq_users_clinic_email",
            "clinic_id",
            "email",
            unique=True,
            postgresql_where=text("account_scope = 'CLINIC'"),
        ),
        Index("ix_users_clinic_active", "clinic_id", "is_active"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    account_scope: Mapped[str] = mapped_column(String(20), nullable=False)
    clinic_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    password_rescue_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    preferred_locale: Mapped[str | None] = mapped_column(String(10), nullable=True)
    medical_license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    controlled_drug_license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    employee_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
