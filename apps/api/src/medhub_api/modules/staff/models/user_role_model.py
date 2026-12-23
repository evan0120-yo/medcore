from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class UserRoleModel(Base):
    """一人多角色關聯表 ORM Entity（對齊 01_02 開發文件 §資料模型 #3）。"""

    __tablename__ = "user_roles"
    __table_args__ = (
        CheckConstraint(
            "role IN ('CLINIC_OWNER', 'ADMIN', 'DOCTOR', 'NURSE', 'PHARMACIST', 'RECEPTIONIST')",
            name="role_valid",
        ),
        UniqueConstraint("user_id", "role", name="uq_user_roles_user_id_role"),
        Index("ix_user_roles_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
