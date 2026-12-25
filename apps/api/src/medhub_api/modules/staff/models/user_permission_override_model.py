from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class UserPermissionOverrideModel(Base):
    """Hybrid RBAC 個人權限差異覆寫表 ORM Entity（只存差集 GRANT/DENY，對齊 01_03/D-07）。"""

    __tablename__ = "user_permission_overrides"
    __table_args__ = (
        CheckConstraint(
            "effect IN ('GRANT', 'DENY')",
            name="effect_valid",
        ),
        UniqueConstraint(
            "user_id",
            "permission",
            name="uq_user_permission_overrides_user_perm",
        ),
        Index("ix_user_permission_overrides_clinic_user", "clinic_id", "user_id"),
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
    permission: Mapped[str] = mapped_column(String(64), nullable=False)
    effect: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
