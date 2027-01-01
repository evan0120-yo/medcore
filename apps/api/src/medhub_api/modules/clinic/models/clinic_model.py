from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class ClinicModel(Base):
    """單診所主檔與登入政策開關 ORM Entity（對齊 01_02 §資料模型 #1 與 01_03/D-01）。"""

    __tablename__ = "clinics"
    __table_args__ = (
        CheckConstraint(
            "default_locale IN ('en', 'zh-TW', 'zh-CN')",
            name="default_locale_valid",
        ),
        CheckConstraint(
            "outpatient_workflow_mode IN ('STRICT_SEPARATED', 'ALLOW_SKIP_CHECKIN')",
            name="outpatient_workflow_mode_valid",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False, server_default=text("''"))
    phone: Mapped[str] = mapped_column(String(50), nullable=False, server_default=text("''"))
    default_locale: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=text("'zh-TW'")
    )
    responsible_doctor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    institution_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    specialty: Mapped[str | None] = mapped_column(String(120), nullable=True)
    practice_license_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    allow_password_login: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    allow_badge_login: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    outpatient_workflow_mode: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="STRICT_SEPARATED",
        server_default=text("'STRICT_SEPARATED'"),
    )
    allow_doctor_edit_vital_signs: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
