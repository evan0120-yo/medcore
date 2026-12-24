"""建立診所主檔、帳號、角色、正規化憑證與不可竄改安全稽核資料表（01_02）

Revision ID: 0002_auth_staff_clinic_audit
Revises: 0001_init_baseline
Create Date: 2026-12-23 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_auth_staff_clinic_audit"
down_revision: str | Sequence[str] | None = "0001_init_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """建立 clinics、users、user_roles、user_credentials、audit_logs 五張核心資料表與索引約束。"""
    # 1. clinics（單診所主檔與登入政策開關）
    op.create_table(
        "clinics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.String(length=500), server_default=sa.text("''"), nullable=False),
        sa.Column("phone", sa.String(length=50), server_default=sa.text("''"), nullable=False),
        sa.Column(
            "default_locale",
            sa.String(length=10),
            server_default=sa.text("'zh-TW'"),
            nullable=False,
        ),
        sa.Column(
            "allow_password_login",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "allow_badge_login",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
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
            "default_locale IN ('en', 'zh-TW', 'zh-CN')",
            name=op.f("ck_clinics_default_locale_valid"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinics")),
    )

    # 2. users（平台層與診所層帳號主檔，嚴禁硬刪除）
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("account_scope", sa.String(length=20), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("password_rescue_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferred_locale", sa.String(length=10), nullable=True),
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
            "account_scope IN ('PLATFORM', 'CLINIC')",
            name=op.f("ck_users_account_scope_valid"),
        ),
        sa.CheckConstraint(
            "(account_scope = 'PLATFORM' AND clinic_id IS NULL) "
            "OR (account_scope = 'CLINIC' AND clinic_id IS NOT NULL)",
            name=op.f("ck_users_scope_clinic_consistency"),
        ),
        sa.CheckConstraint(
            "preferred_locale IS NULL OR preferred_locale IN ('en', 'zh-TW', 'zh-CN')",
            name=op.f("ck_users_preferred_locale_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_users_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(
        "uq_users_platform_email",
        "users",
        ["email"],
        unique=True,
        postgresql_where=sa.text("account_scope = 'PLATFORM'"),
    )
    op.create_index(
        "uq_users_clinic_email",
        "users",
        ["clinic_id", "email"],
        unique=True,
        postgresql_where=sa.text("account_scope = 'CLINIC'"),
    )
    op.create_index("ix_users_clinic_active", "users", ["clinic_id", "is_active"], unique=False)

    # 3. user_roles（一人多角色關聯表）
    op.create_table(
        "user_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('CLINIC_OWNER', 'ADMIN', 'DOCTOR', 'NURSE', 'PHARMACIST', 'RECEPTIONIST')",
            name=op.f("ck_user_roles_role_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_roles_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_roles")),
        sa.UniqueConstraint("user_id", "role", name="uq_user_roles_user_id_role"),
    )
    op.create_index("ix_user_roles_user_id", "user_roles", ["user_id"], unique=False)

    # 4. user_credentials（正規化憑證表，僅存雜湊與末 4 碼提示）
    op.create_table(
        "user_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("credential_type", sa.String(length=30), nullable=False),
        sa.Column("credential_hash", sa.String(length=64), nullable=False),
        sa.Column("display_hint", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "credential_type IN ('STAFF_BADGE')",
            name=op.f("ck_user_credentials_credential_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_user_credentials_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_credentials_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_credentials")),
        sa.UniqueConstraint(
            "clinic_id",
            "credential_type",
            "credential_hash",
            name="uq_user_credentials_clinic_type_hash",
        ),
    )
    op.create_index(
        "ix_user_credentials_user_id",
        "user_credentials",
        ["user_id"],
        unique=False,
    )

    # 5. audit_logs（不可竄改安全稽核表，刻意不設 updated_at）
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_scope", sa.String(length=20), nullable=False),
        sa.Column("actor_name_snapshot", sa.String(length=120), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=True),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "target_is_clinic_owner",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("before_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("trace_id", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "actor_scope IN ('PLATFORM', 'CLINIC', 'ANONYMOUS')",
            name=op.f("ck_audit_logs_actor_scope_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_audit_logs_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        "ix_audit_logs_clinic_created_at",
        "audit_logs",
        ["clinic_id", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_clinic_event_created",
        "audit_logs",
        ["clinic_id", "event_type", sa.text("created_at DESC")],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_clinic_actor_created",
        "audit_logs",
        ["clinic_id", "actor_user_id", sa.text("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    """依外鍵相依逆序移除 01_02 建立之資料表與索引。"""
    op.drop_index("ix_audit_logs_clinic_actor_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_clinic_event_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_clinic_created_at", table_name="audit_logs")
    op.drop_table("audit_logs")

    op.drop_index("ix_user_credentials_user_id", table_name="user_credentials")
    op.drop_table("user_credentials")

    op.drop_index("ix_user_roles_user_id", table_name="user_roles")
    op.drop_table("user_roles")

    op.drop_index("ix_users_clinic_active", table_name="users")
    op.drop_index("uq_users_clinic_email", table_name="users")
    op.drop_index("uq_users_platform_email", table_name="users")
    op.drop_table("users")

    op.drop_table("clinics")
