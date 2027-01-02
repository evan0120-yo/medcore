"""建立診間維護、動態班別時段、每週固定門診表範本與門診診次排班資料表（02_02）

Revision ID: 0005_clinic_schedule_management
Revises: 0004_patient_clinical_policies
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence
from datetime import time
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_clinic_schedule_management"
down_revision: str | Sequence[str] | None = "0004_patient_clinical_policies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DEFAULT_SHIFT_TEMPLATES: tuple[tuple[str, str, time, time, int, int], ...] = (
    ("MORNING", "早診", time(8, 30), time(12, 0), 1, 10),
    ("AFTERNOON", "午診", time(14, 0), time(17, 30), 1, 20),
    ("EVENING", "晚診", time(18, 30), time(21, 30), 1, 30),
)


def upgrade() -> None:
    """啟用 btree_gist、建立 4 張排班表與 PG16 Partial EXCLUDE USING gist，並補建既有診所預設三段班別。"""
    # 1. 啟用 PostgreSQL 內建受信任擴充 btree_gist（供同診間半開區間排他約束使用，對齊 02_02/D-05）
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist;")

    # 2. 建立 clinic_rooms（診間主檔，嚴格軟停用禁物理硬刪，對齊 02_02/D-02）
    op.create_table(
        "clinic_rooms",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("room_code", sa.String(length=32), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinic_rooms_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinic_rooms")),
    )
    op.create_index(
        "uq_clinic_rooms_clinic_active_name",
        "clinic_rooms",
        ["clinic_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "ix_clinic_rooms_clinic_active_sort",
        "clinic_rooms",
        ["clinic_id", "is_active", "sort_order", "created_at"],
        unique=False,
    )

    # 3. 建立 shift_templates（完全自訂動態班別時段＋交錯派單優先序，對齊 02_02/D-03、D-09）
    op.create_table(
        "shift_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=True),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("start_time", sa.Time(timezone=False), nullable=False),
        sa.Column("end_time", sa.Time(timezone=False), nullable=False),
        sa.Column("overlap_priority", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("end_time > start_time", name=op.f("ck_shift_templates_time_order")),
        sa.CheckConstraint(
            "overlap_priority >= 1",
            name=op.f("ck_shift_templates_overlap_priority_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_shift_templates_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_shift_templates")),
    )
    op.create_index(
        "uq_shift_templates_clinic_active_name",
        "shift_templates",
        ["clinic_id", sa.text("lower(btrim(name))")],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "uq_shift_templates_clinic_code",
        "shift_templates",
        ["clinic_id", "code"],
        unique=True,
        postgresql_where=sa.text("code IS NOT NULL"),
    )
    op.create_index(
        "ix_shift_templates_clinic_active_start",
        "shift_templates",
        ["clinic_id", "is_active", "start_time", "sort_order"],
        unique=False,
    )

    # 4. 建立 weekly_schedule_templates（每週固定門診表範本，對齊 02_02/D-04、D-06）
    op.create_table(
        "weekly_schedule_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("day_of_week", sa.SmallInteger(), nullable=False),
        sa.Column("shift_template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("practitioner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("default_max_quota", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(length=200), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "day_of_week BETWEEN 1 AND 7",
            name=op.f("ck_weekly_schedule_templates_day_of_week"),
        ),
        sa.CheckConstraint(
            "default_max_quota IS NULL OR default_max_quota >= 1",
            name=op.f("ck_weekly_schedule_templates_default_max_quota"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_weekly_schedule_templates_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shift_template_id"],
            ["shift_templates.id"],
            name=op.f("fk_weekly_schedule_templates_shift_template_id_shift_templates"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["clinic_rooms.id"],
            name=op.f("fk_weekly_schedule_templates_room_id_clinic_rooms"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["practitioner_id"],
            ["users.id"],
            name=op.f("fk_weekly_schedule_templates_practitioner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_weekly_schedule_templates")),
    )
    op.create_index(
        "uq_weekly_templates_clinic_day_shift_room_active",
        "weekly_schedule_templates",
        ["clinic_id", "day_of_week", "shift_template_id", "room_id"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "ix_weekly_templates_clinic_day",
        "weekly_schedule_templates",
        ["clinic_id", "is_active", "day_of_week"],
        unique=False,
    )

    # 5. 建立 clinic_sessions（門診診次主表＋全快照＋PG16 同診間半開區間排他約束，對齊 02_02/D-02、D-05、D-07）
    op.create_table(
        "clinic_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("room_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("room_name_snapshot", sa.String(length=60), nullable=False),
        sa.Column("shift_template_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("shift_name_snapshot", sa.String(length=60), nullable=False),
        sa.Column("start_time", sa.Time(timezone=False), nullable=False),
        sa.Column("end_time", sa.Time(timezone=False), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("practitioner_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("practitioner_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column("practitioner_role_snapshot", sa.String(length=40), nullable=False),
        sa.Column("max_quota", sa.Integer(), nullable=True),
        sa.Column("next_sequence_no", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            server_default=sa.text("'OPEN'"),
            nullable=False,
        ),
        sa.Column("source_weekly_template_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.String(length=200), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspend_reason", sa.String(length=200), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("end_time > start_time", name=op.f("ck_clinic_sessions_time_order")),
        sa.CheckConstraint("ends_at > starts_at", name=op.f("ck_clinic_sessions_ts_order")),
        sa.CheckConstraint(
            "max_quota IS NULL OR max_quota >= 1",
            name=op.f("ck_clinic_sessions_max_quota_positive"),
        ),
        sa.CheckConstraint(
            "next_sequence_no >= 0",
            name=op.f("ck_clinic_sessions_next_seq_nonneg"),
        ),
        sa.CheckConstraint(
            "status IN ('OPEN', 'CLOSED_FOR_NEW', 'SUSPENDED')",
            name=op.f("ck_clinic_sessions_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinic_sessions_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["room_id"],
            ["clinic_rooms.id"],
            name=op.f("fk_clinic_sessions_room_id_clinic_rooms"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["shift_template_id"],
            ["shift_templates.id"],
            name=op.f("fk_clinic_sessions_shift_template_id_shift_templates"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["practitioner_id"],
            ["users.id"],
            name=op.f("fk_clinic_sessions_practitioner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_weekly_template_id"],
            ["weekly_schedule_templates.id"],
            name=op.f("fk_clinic_sessions_source_weekly_template_id_weekly_schedule_templates"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinic_sessions")),
    )
    # 僅鎖定同診所同一實體診間不可重疊（排除已停診 SUSPENDED、採半開區間 '[)' 允許緊鄰交接）；
    # 刻意不對 practitioner_id 加排他約束以支援多診間彈性（02_02/D-05）
    op.execute(
        """
        ALTER TABLE clinic_sessions
        ADD CONSTRAINT ex_clinic_sessions_room_time_no_overlap
        EXCLUDE USING gist (
            clinic_id WITH =,
            room_id WITH =,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
        WHERE (status <> 'SUSPENDED');
        """
    )
    op.create_index(
        "ix_clinic_sessions_clinic_date_start",
        "clinic_sessions",
        ["clinic_id", "session_date", "start_time"],
        unique=False,
    )
    op.create_index(
        "ix_clinic_sessions_clinic_practitioner_ts",
        "clinic_sessions",
        ["clinic_id", "practitioner_id", "starts_at", "ends_at"],
        unique=False,
    )
    op.create_index(
        "ix_clinic_sessions_clinic_updated",
        "clinic_sessions",
        ["clinic_id", "updated_at"],
        unique=False,
    )

    # 6. 為既有診所冪等補建早／午／晚三段預設班別範本（對齊 02_02/D-03）
    bind = op.get_bind()
    clinic_ids = [row[0] for row in bind.execute(sa.text("SELECT id FROM clinics")).fetchall()]
    for clinic_id in clinic_ids:
        existing_count = bind.execute(
            sa.text("SELECT count(*) FROM shift_templates WHERE clinic_id = :clinic_id"),
            {"clinic_id": clinic_id},
        ).scalar_one()
        if existing_count > 0:
            continue
        for code, name, start_t, end_t, priority, sort_order in _DEFAULT_SHIFT_TEMPLATES:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO shift_templates
                        (id, clinic_id, code, name, start_time, end_time, overlap_priority, sort_order, is_active)
                    VALUES
                        (:id, :clinic_id, :code, :name, :start_time, :end_time, :overlap_priority, :sort_order, true)
                    ON CONFLICT DO NOTHING
                    """
                ),
                {
                    "id": uuid4(),
                    "clinic_id": clinic_id,
                    "code": code,
                    "name": name,
                    "start_time": start_t,
                    "end_time": end_t,
                    "overlap_priority": priority,
                    "sort_order": sort_order,
                },
            )


def downgrade() -> None:
    """移除 02_02 排班模組 4 張資料表（保留 btree_gist 擴充避免影響他處）。"""
    op.drop_index("ix_clinic_sessions_clinic_updated", table_name="clinic_sessions")
    op.drop_index("ix_clinic_sessions_clinic_practitioner_ts", table_name="clinic_sessions")
    op.drop_index("ix_clinic_sessions_clinic_date_start", table_name="clinic_sessions")
    op.drop_table("clinic_sessions")

    op.drop_index("ix_weekly_templates_clinic_day", table_name="weekly_schedule_templates")
    op.drop_index(
        "uq_weekly_templates_clinic_day_shift_room_active",
        table_name="weekly_schedule_templates",
    )
    op.drop_table("weekly_schedule_templates")

    op.drop_index("ix_shift_templates_clinic_active_start", table_name="shift_templates")
    op.drop_index("uq_shift_templates_clinic_code", table_name="shift_templates")
    op.drop_index("uq_shift_templates_clinic_active_name", table_name="shift_templates")
    op.drop_table("shift_templates")

    op.drop_index("ix_clinic_rooms_clinic_active_sort", table_name="clinic_rooms")
    op.drop_index("uq_clinic_rooms_clinic_active_name", table_name="clinic_rooms")
    op.drop_table("clinic_rooms")
