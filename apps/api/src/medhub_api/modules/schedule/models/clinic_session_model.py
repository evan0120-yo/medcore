from datetime import date, datetime, time
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from medhub_api.common.db.base import Base


class ClinicSessionModel(Base):
    """門診診次主檔 ORM Entity（全歷史快照 ＋ PG16 Partial EXCLUDE USING gist 同診間排他約束，對齊 02_02/D-02、D-04、D-05、D-07）。

    重要架構不變式（嚴禁對 practitioner_id 加同類排他約束，對齊 02_02/D-05）：
    1. 真實醫療現場存在多元合法彈性做法（如問診室＋私密檢查／治療間分房、牙科雙椅等），
       故 (practitioner_id, time) 合法為 1 對 N 診間；同診間硬擋重疊由資料庫 Partial
       Exclusion Constraint `ex_clinic_sessions_room_time_no_overlap`（Migration 0005）保證。
    2. 未來報表與查詢必須嚴守：
       - 嚴禁假設 (practitioner_id, time) 只對應 1 間診間；
       - 「各診間報表」須依 room_id / session_id 聚合，不可誤以醫師歸帳混算；
       - 員工／醫師之人事工時係依出勤打卡或人事班表獨立計算，與開幾間／接幾間診間完全無關，
         嚴禁拿 clinic_sessions 診間時段加總混算人事工時！
    """

    __tablename__ = "clinic_sessions"
    __table_args__ = (
        CheckConstraint("end_time > start_time", name="time_order"),
        CheckConstraint("ends_at > starts_at", name="ts_order"),
        CheckConstraint("max_quota IS NULL OR max_quota >= 1", name="max_quota_positive"),
        CheckConstraint("next_sequence_no >= 0", name="next_seq_nonneg"),
        CheckConstraint(
            "status IN ('OPEN', 'SUSPENDING', 'CLOSED_FOR_NEW', 'SUSPENDED')",
            name="status_valid",
        ),
        Index(
            "ix_clinic_sessions_clinic_date_start",
            "clinic_id",
            "session_date",
            "start_time",
        ),
        Index(
            "ix_clinic_sessions_clinic_practitioner_ts",
            "clinic_id",
            "practitioner_id",
            "starts_at",
            "ends_at",
        ),
        Index("ix_clinic_sessions_clinic_updated", "clinic_id", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    room_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("clinic_rooms.id", ondelete="RESTRICT"),
        nullable=False,
    )
    room_name_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    shift_template_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("shift_templates.id", ondelete="RESTRICT"),
        nullable=True,
    )
    shift_name_snapshot: Mapped[str] = mapped_column(String(60), nullable=False)
    start_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    end_time: Mapped[time] = mapped_column(Time(timezone=False), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    practitioner_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    practitioner_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    practitioner_role_snapshot: Mapped[str] = mapped_column(String(40), nullable=False)
    max_quota: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_sequence_no: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="OPEN",
        server_default=text("'OPEN'"),
    )
    source_weekly_template_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("weekly_schedule_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspend_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
