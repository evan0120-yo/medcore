"""擴充診所與員工預置欄位並建立欄位規則表與 Hybrid RBAC 覆寫表（01_03）

Revision ID: 0003_clinic_settings_staff_rbac
Revises: 0002_auth_staff_clinic_audit
Create Date: 2026-12-25 00:00:00.000000
"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_clinic_settings_staff_rbac"
down_revision: str | Sequence[str] | None = "0002_auth_staff_clinic_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DEFAULT_FIELD_SETTINGS: tuple[tuple[str, str], ...] = (
    ("CLINIC", "responsible_doctor_name"),
    ("CLINIC", "institution_code"),
    ("CLINIC", "specialty"),
    ("CLINIC", "practice_license_number"),
    ("STAFF", "medical_license_number"),
    ("STAFF", "controlled_drug_license_number"),
    ("STAFF", "job_title"),
    ("STAFF", "employee_code"),
    ("STAFF", "phone"),
    ("STAFF", "notes"),
)


def upgrade() -> None:
    """擴充 clinics/users 預置擴充欄位，新增 clinic_field_settings 與 user_permission_overrides。"""
    # 1. 擴充 clinics 表（4 個預置擴充欄位，對齊 01_03/D-01、D-02）
    op.add_column("clinics", sa.Column("responsible_doctor_name", sa.String(length=120), nullable=True))
    op.add_column("clinics", sa.Column("institution_code", sa.String(length=10), nullable=True))
    op.add_column("clinics", sa.Column("specialty", sa.String(length=120), nullable=True))
    op.add_column("clinics", sa.Column("practice_license_number", sa.String(length=100), nullable=True))

    # 2. 擴充 users 表（6 個預置擴充欄位，對齊 01_03/D-01、D-02）
    op.add_column("users", sa.Column("medical_license_number", sa.String(length=100), nullable=True))
    op.add_column(
        "users",
        sa.Column("controlled_drug_license_number", sa.String(length=100), nullable=True),
    )
    op.add_column("users", sa.Column("job_title", sa.String(length=100), nullable=True))
    op.add_column("users", sa.Column("employee_code", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(length=50), nullable=True))
    op.add_column("users", sa.Column("notes", sa.Text(), nullable=True))

    # 3. 新增 clinic_field_settings（獨立正規化欄位顯示／必填規則表，對齊 01_03/D-01、D-05）
    op.create_table(
        "clinic_field_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("field_key", sa.String(length=64), nullable=False),
        sa.Column("is_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "required_roles",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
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
            "scope IN ('CLINIC', 'STAFF')",
            name=op.f("ck_clinic_field_settings_scope_valid"),
        ),
        sa.CheckConstraint(
            "field_key <> 'controlled_drug_license_number' "
            "OR (is_required = false AND required_roles = '[]'::jsonb)",
            name=op.f("ck_clinic_field_settings_controlled_drug_optional"),
        ),
        sa.CheckConstraint(
            "is_visible = true OR (is_required = false AND required_roles = '[]'::jsonb)",
            name=op.f("ck_clinic_field_settings_hidden_not_required"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinic_field_settings_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_clinic_field_settings")),
        sa.UniqueConstraint(
            "clinic_id",
            "scope",
            "field_key",
            name="uq_clinic_field_settings_clinic_scope_key",
        ),
    )
    op.create_index(
        "ix_clinic_field_settings_clinic_scope",
        "clinic_field_settings",
        ["clinic_id", "scope"],
        unique=False,
    )

    # 4. 為既有診所資料冪等補齊預設 10 列欄位規則（全顯示、選填）
    connection = op.get_bind()
    clinic_ids = connection.execute(sa.text("SELECT id FROM clinics")).scalars().all()
    if clinic_ids:
        insert_stmt = sa.text(
            "INSERT INTO clinic_field_settings "
            "(id, clinic_id, scope, field_key, is_visible, is_required, required_roles) "
            "VALUES (:id, :clinic_id, :scope, :field_key, true, false, '[]'::jsonb) "
            "ON CONFLICT (clinic_id, scope, field_key) DO NOTHING"
        )
        rows = [
            {
                "id": uuid4(),
                "clinic_id": cid,
                "scope": scope,
                "field_key": field_key,
            }
            for cid in clinic_ids
            for scope, field_key in _DEFAULT_FIELD_SETTINGS
        ]
        connection.execute(insert_stmt, rows)

    # 5. 新增 user_permission_overrides（Hybrid RBAC 個人權限差異覆寫表，對齊 01_03/D-07）
    op.create_table(
        "user_permission_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("permission", sa.String(length=64), nullable=False),
        sa.Column("effect", sa.String(length=10), nullable=False),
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
            "effect IN ('GRANT', 'DENY')",
            name=op.f("ck_user_permission_overrides_effect_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_user_permission_overrides_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_permission_overrides_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_permission_overrides")),
        sa.UniqueConstraint(
            "user_id",
            "permission",
            name="uq_user_permission_overrides_user_perm",
        ),
    )
    op.create_index(
        "ix_user_permission_overrides_clinic_user",
        "user_permission_overrides",
        ["clinic_id", "user_id"],
        unique=False,
    )


def downgrade() -> None:
    """依外鍵相依逆序回退 01_03 之新資料表與擴充欄位。"""
    op.drop_index("ix_user_permission_overrides_clinic_user", table_name="user_permission_overrides")
    op.drop_table("user_permission_overrides")

    op.drop_index("ix_clinic_field_settings_clinic_scope", table_name="clinic_field_settings")
    op.drop_table("clinic_field_settings")

    op.drop_column("users", "notes")
    op.drop_column("users", "phone")
    op.drop_column("users", "employee_code")
    op.drop_column("users", "job_title")
    op.drop_column("users", "controlled_drug_license_number")
    op.drop_column("users", "medical_license_number")

    op.drop_column("clinics", "practice_license_number")
    op.drop_column("clinics", "specialty")
    op.drop_column("clinics", "institution_code")
    op.drop_column("clinics", "responsible_doctor_name")
