from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class UserCredentialModel(Base):
    """正規化員工憑證表 ORM Entity（僅存雜湊與末 4 碼提示，不反正規化角色／狀態，對齊 D-05）。"""

    __tablename__ = "user_credentials"
    __table_args__ = (
        CheckConstraint(
            "credential_type IN ('STAFF_BADGE')",
            name="credential_type_valid",
        ),
        UniqueConstraint(
            "clinic_id",
            "credential_type",
            "credential_hash",
            name="uq_user_credentials_clinic_type_hash",
        ),
        Index("ix_user_credentials_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    credential_type: Mapped[str] = mapped_column(String(30), nullable=False)
    credential_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    display_hint: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
