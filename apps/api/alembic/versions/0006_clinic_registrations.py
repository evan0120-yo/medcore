"""擴充診次 SUSPENDING 狀態約束，並建立雙軌掛號主檔 registrations 與改掛軌跡表 registration_reschedule_logs（02_03）

Revision ID: 0006_clinic_registrations
Revises: 0005_clinic_schedule_management
Create Date: 2027-01-02 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_clinic_registrations"
down_revision: str | Sequence[str] | None = "0005_clinic_schedule_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """擴充 clinic_sessions 狀態約束納入 SUSPENDING，並建立 registrations 與 registration_reschedule_logs 資料表與約束索引。"""
    # 1. 重建 clinic_sessions 狀態 CHECK 約束納入 SUSPENDING（既有 PG16 Partial EXCLUDE WHERE status <> 'SUSPENDED' 自動續保實體診間鎖）
    op.drop_constraint(op.f("ck_clinic_sessions_status_valid"), "clinic_sessions", type_="check")
    op.create_check_constraint(
        op.f("ck_clinic_sessions_status_valid"),
        "clinic_sessions",
        "status IN ('OPEN', 'SUSPENDING', 'CLOSED_FOR_NEW', 'SUSPENDED')",
    )

    # 2. 建立 registrations（一次建齊 02_03＋02_04 八態、候診排序鍵、主診快照與 FHIR／健保預留欄，對齊 02_03/D-02、D-08）
    op.create_table(
        "registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sequence_no", sa.Integer(), nullable=False),
        sa.Column("queue_rank", sa.BigInteger(), nullable=False),
        sa.Column("registration_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=36), nullable=False),
        sa.Column("appointment_time", sa.Time(timezone=False), nullable=True),
        sa.Column("is_overbooked", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("notes", sa.String(length=300), nullable=True),
        sa.Column("actual_practitioner_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actual_practitioner_name_snapshot", sa.String(length=120), nullable=True),
        sa.Column("actual_practitioner_role_snapshot", sa.String(length=40), nullable=True),
        sa.Column("visit_type_snapshot", sa.String(length=24), nullable=True),
        sa.Column(
            "coverage_type",
            sa.String(length=32),
            server_default=sa.text("'SELF_PAY'"),
            nullable=False,
        ),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_by_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("cancelled_by_name_snapshot", sa.String(length=120), nullable=True),
        sa.Column("cancel_reason", sa.String(length=200), nullable=True),
        sa.Column("no_show_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_source_system", sa.String(length=60), nullable=True),
        sa.Column("external_source_id", sa.String(length=120), nullable=True),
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
        sa.CheckConstraint("sequence_no >= 1", name=op.f("ck_registrations_sequence_no_positive")),
        sa.CheckConstraint("queue_rank >= 1", name=op.f("ck_registrations_queue_rank_positive")),
        sa.CheckConstraint(
            "registration_type IN ('APPOINTMENT', 'WALK_IN')",
            name=op.f("ck_registrations_type_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('BOOKED', 'SUSPENDED_PENDING_RESCHEDULE', 'CHECKED_IN', "
            "'SKIPPED', 'IN_CONSULTATION', 'COMPLETED', 'CANCELLED', 'NO_SHOW')",
            name=op.f("ck_registrations_status_valid"),
        ),
        sa.CheckConstraint(
            "registration_type = 'APPOINTMENT' OR appointment_time IS NULL",
            name=op.f("ck_registrations_walk_in_no_appt_time"),
        ),
        sa.CheckConstraint(
            "visit_type_snapshot IS NULL OR visit_type_snapshot IN ('FIRST_VISIT', 'RETURN_VISIT')",
            name=op.f("ck_registrations_visit_type_snapshot_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_registrations_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["clinic_sessions.id"],
            name=op.f("fk_registrations_session_id_clinic_sessions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_registrations_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actual_practitioner_id"],
            ["users.id"],
            name=op.f("fk_registrations_actual_practitioner_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_registrations_created_by_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["cancelled_by_user_id"],
            ["users.id"],
            name=op.f("fk_registrations_cancelled_by_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_registrations")),
    )
    # DB 級 Partial Unique Index 守死同病人同診次重複有效掛號（E4 TC-036）
    op.create_index(
        "uq_registrations_active_patient_per_session",
        "registrations",
        ["clinic_id", "session_id", "patient_id"],
        unique=True,
        postgresql_where=sa.text("status NOT IN ('CANCELLED', 'NO_SHOW')"),
    )
    # 同診次流水號序唯一（E10 TC-042）
    op.create_index(
        "uq_registrations_clinic_session_seq",
        "registrations",
        ["clinic_id", "session_id", "sequence_no"],
        unique=True,
    )
    op.create_index(
        "ix_registrations_clinic_session_status_rank",
        "registrations",
        ["clinic_id", "session_id", "status", "queue_rank"],
        unique=False,
    )
    op.create_index(
        "ix_registrations_clinic_patient_status",
        "registrations",
        ["clinic_id", "patient_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_registrations_clinic_status_created",
        "registrations",
        ["clinic_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_registrations_clinic_updated",
        "registrations",
        ["clinic_id", "updated_at"],
        unique=False,
    )

    # 3. 建立 registration_reschedule_logs（單筆原子改掛／停診改約歷史留痕表，對齊 02_03/D-06）
    op.create_table(
        "registration_reschedule_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registration_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_sequence_no", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=36), nullable=False),
        sa.Column("from_session_summary_snapshot", sa.String(length=200), nullable=False),
        sa.Column("to_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("to_sequence_no", sa.Integer(), nullable=False),
        sa.Column("to_status", sa.String(length=36), nullable=False),
        sa.Column("to_session_summary_snapshot", sa.String(length=200), nullable=False),
        sa.Column("is_overbooked", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_name_snapshot", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_registration_reschedule_logs_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["registration_id"],
            ["registrations.id"],
            name=op.f("fk_registration_reschedule_logs_registration_id_registrations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["from_session_id"],
            ["clinic_sessions.id"],
            name=op.f("fk_registration_reschedule_logs_from_session_id_clinic_sessions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_session_id"],
            ["clinic_sessions.id"],
            name=op.f("fk_registration_reschedule_logs_to_session_id_clinic_sessions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_registration_reschedule_logs_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_registration_reschedule_logs")),
    )
    op.create_index(
        "ix_reg_reschedule_logs_clinic_reg_created",
        "registration_reschedule_logs",
        ["clinic_id", "registration_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    """移除掛號兩表並還原 clinic_sessions 三態約束。"""
    op.drop_index(
        "ix_reg_reschedule_logs_clinic_reg_created", table_name="registration_reschedule_logs"
    )
    op.drop_table("registration_reschedule_logs")

    op.drop_index("ix_registrations_clinic_updated", table_name="registrations")
    op.drop_index("ix_registrations_clinic_status_created", table_name="registrations")
    op.drop_index("ix_registrations_clinic_patient_status", table_name="registrations")
    op.drop_index("ix_registrations_clinic_session_status_rank", table_name="registrations")
    op.drop_index("uq_registrations_clinic_session_seq", table_name="registrations")
    op.drop_index("uq_registrations_active_patient_per_session", table_name="registrations")
    op.drop_table("registrations")

    op.drop_constraint(op.f("ck_clinic_sessions_status_valid"), "clinic_sessions", type_="check")
    op.create_check_constraint(
        op.f("ck_clinic_sessions_status_valid"),
        "clinic_sessions",
        "status IN ('OPEN', 'CLOSED_FOR_NEW', 'SUSPENDED')",
    )
