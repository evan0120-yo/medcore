from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class ClinicChartSequenceModel(Base):
    """單診所病歷號原子計數表 ORM Entity（P 前綴 6 碼起跳、BIGINT 滿百萬自動延伸，對齊 02_01/D-03）。"""

    __tablename__ = "clinic_chart_sequences"
    __table_args__ = (
        CheckConstraint(
            "next_number >= 1",
            name="next_number_positive",
        ),
    )

    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    next_number: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
