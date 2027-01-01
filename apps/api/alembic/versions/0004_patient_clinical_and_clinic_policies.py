"""擴充診所高權限政策與 PATIENT 欄位規則，並建立病人主檔、健康背景、他院用藥與過敏史留痕表（02_01）

Revision ID: 0004_patient_clinical_and_clinic_policies
Revises: 0003_clinic_settings_staff_rbac
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_patient_clinical_policies"
down_revision: str | Sequence[str] | None = "0003_clinic_settings_staff_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# PATIENT 10 項受管欄位預設值：(field_key, default_is_required)
_DEFAULT_PATIENT_FIELD_SETTINGS: tuple[tuple[str, bool], ...] = (
    ("phone", True),
    ("address", True),
    ("identity_document", False),
    ("emergency_contact", False),
    ("notes", False),
    ("past_medical_history", False),
    ("surgical_history", False),
    ("current_medications", False),
    ("family_social_history", False),
    ("special_notes", False),
)


def upgrade() -> None:
    """擴充 clinics 與 clinic_field_settings，並建立 patient 模組 6 張核心正規化資料表。"""
    # 1. 擴充 clinics 高權限政策欄位（對齊 02_01/D-09）
    op.add_column(
        "clinics",
        sa.Column(
            "outpatient_workflow_mode",
            sa.String(length=32),
            server_default=sa.text("'STRICT_SEPARATED'"),
            nullable=False,
        ),
    )
    op.add_column(
        "clinics",
        sa.Column(
            "allow_doctor_edit_vital_signs",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        op.f("ck_clinics_outpatient_workflow_mode_valid"),
        "clinics",
        "outpatient_workflow_mode IN ('STRICT_SEPARATED', 'ALLOW_SKIP_CHECKIN')",
    )

    # 2. 擴充 clinic_field_settings.scope CHECK 納入 PATIENT，並為既有診所補齊 10 列預設規則（對齊 02_01/D-08）
    op.drop_constraint(
        op.f("ck_clinic_field_settings_scope_valid"),
        "clinic_field_settings",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_clinic_field_settings_scope_valid"),
        "clinic_field_settings",
        "scope IN ('CLINIC', 'STAFF', 'PATIENT')",
    )

    # 3. 新增 clinic_chart_sequences（單診所原子病歷號計數表，對齊 02_01/D-03）
    op.create_table(
        "clinic_chart_sequences",
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "next_number",
            sa.BigInteger(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "next_number >= 1",
            name=op.f("ck_clinic_chart_sequences_next_number_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_clinic_chart_sequences_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("clinic_id", name=op.f("pk_clinic_chart_sequences")),
    )

    # 冪等為既有診所補齊 PATIENT 10 列欄位規則與 clinic_chart_sequences 初始列
    connection = op.get_bind()
    clinic_ids = connection.execute(sa.text("SELECT id FROM clinics")).scalars().all()
    if clinic_ids:
        insert_field_stmt = sa.text(
            "INSERT INTO clinic_field_settings "
            "(id, clinic_id, scope, field_key, is_visible, is_required, required_roles) "
            "VALUES (:id, :clinic_id, 'PATIENT', :field_key, true, :is_required, '[]'::jsonb) "
            "ON CONFLICT (clinic_id, scope, field_key) DO NOTHING"
        )
        field_rows = [
            {
                "id": uuid4(),
                "clinic_id": cid,
                "field_key": field_key,
                "is_required": default_is_required,
            }
            for cid in clinic_ids
            for field_key, default_is_required in _DEFAULT_PATIENT_FIELD_SETTINGS
        ]
        connection.execute(insert_field_stmt, field_rows)

        insert_seq_stmt = sa.text(
            "INSERT INTO clinic_chart_sequences (clinic_id, next_number) "
            "VALUES (:clinic_id, 1) "
            "ON CONFLICT (clinic_id) DO NOTHING"
        )
        connection.execute(insert_seq_stmt, [{"clinic_id": cid} for cid in clinic_ids])

    # 4. 新增 patients（病人終身主檔，嚴禁硬刪除，對齊 02_01/D-01、D-03、D-04、D-05、D-06）
    op.create_table(
        "patients",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chart_no", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("gender", sa.String(length=20), nullable=False),
        sa.Column("birth_date", sa.Date(), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column(
            "id_type",
            sa.String(length=30),
            server_default=sa.text("'NONE'"),
            nullable=False,
        ),
        sa.Column("id_number", sa.String(length=64), nullable=True),
        sa.Column("emergency_contact_name", sa.String(length=120), nullable=True),
        sa.Column("emergency_contact_relation", sa.String(length=60), nullable=True),
        sa.Column("emergency_contact_phone", sa.String(length=50), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "allergy_status",
            sa.String(length=20),
            server_default=sa.text("'NOT_ASSESSED'"),
            nullable=False,
        ),
        sa.Column("major_clinical_notes", sa.Text(), nullable=True),
        sa.Column("allergy_updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("allergy_updated_by_name", sa.String(length=120), nullable=True),
        sa.Column("allergy_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_source_system", sa.String(length=64), nullable=True),
        sa.Column("external_source_id", sa.String(length=128), nullable=True),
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
            "gender IN ('MALE', 'FEMALE', 'OTHER', 'UNKNOWN')",
            name=op.f("ck_patients_gender_valid"),
        ),
        sa.CheckConstraint(
            "id_type IN ('NATIONAL_ID', 'RESIDENT_CERT', 'PASSPORT', 'ENTRY_PERMIT', 'OTHER', 'NONE')",
            name=op.f("ck_patients_id_type_valid"),
        ),
        sa.CheckConstraint(
            "(id_type = 'NONE' AND id_number IS NULL) OR "
            "(id_type <> 'NONE' AND id_number IS NOT NULL AND length(btrim(id_number)) > 0)",
            name=op.f("ck_patients_document_consistency"),
        ),
        sa.CheckConstraint(
            "allergy_status IN ('NOT_ASSESSED', 'NKDA', 'HAS_ALLERGY')",
            name=op.f("ck_patients_allergy_status_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patients_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["allergy_updated_by_id"],
            ["users.id"],
            name=op.f("fk_patients_allergy_updated_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patients")),
        sa.UniqueConstraint("clinic_id", "chart_no", name="uq_patients_clinic_chart_no"),
    )
    op.create_index(
        "uq_patients_clinic_document",
        "patients",
        ["clinic_id", "id_type", "id_number"],
        unique=True,
        postgresql_where=sa.text("id_type <> 'NONE' AND id_number IS NOT NULL"),
    )
    op.create_index(
        "ix_patients_clinic_name_birth",
        "patients",
        ["clinic_id", "name", "birth_date"],
        unique=False,
    )
    op.create_index(
        "ix_patients_clinic_phone",
        "patients",
        ["clinic_id", "phone"],
        unique=False,
    )
    op.create_index(
        "ix_patients_clinic_updated_at",
        "patients",
        ["clinic_id", "updated_at"],
        unique=False,
    )

    # 5. 新增 patient_clinical_backgrounds（1:1 初診健康背景，對齊 02_01/D-01）
    op.create_table(
        "patient_clinical_backgrounds",
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("past_medical_history", sa.Text(), nullable=True),
        sa.Column("surgical_history", sa.Text(), nullable=True),
        sa.Column("family_social_history", sa.Text(), nullable=True),
        sa.Column("special_notes", sa.Text(), nullable=True),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_name", sa.String(length=120), nullable=True),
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
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_clinical_backgrounds_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_clinical_backgrounds_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name=op.f("fk_patient_clinical_backgrounds_updated_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("patient_id", name=op.f("pk_patient_clinical_backgrounds")),
    )
    op.create_index(
        "ix_patient_clinical_backgrounds_clinic_updated",
        "patient_clinical_backgrounds",
        ["clinic_id", "updated_at"],
        unique=False,
    )

    # 6. 新增 patient_external_medications（1:N 他院用藥正規化子表，刻意不設 source_clinic_id FK，對齊 02_01/D-02）
    op.create_table(
        "patient_external_medications",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_institution_name", sa.String(length=160), nullable=True),
        sa.Column("medication_text", sa.String(length=255), nullable=False),
        sa.Column("dosage_note", sa.String(length=255), nullable=True),
        sa.Column(
            "source_type",
            sa.String(length=40),
            server_default=sa.text("'PATIENT_REPORTED'"),
            nullable=False,
        ),
        sa.Column("source_clinic_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("updated_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("updated_by_name", sa.String(length=120), nullable=True),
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
            "source_type IN ('PATIENT_REPORTED', 'CONSENTED_PLATFORM_IMPORT', 'FHIR_IMPORT')",
            name=op.f("ck_patient_external_medications_source_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_external_medications_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_external_medications_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_id"],
            ["users.id"],
            name=op.f("fk_patient_external_medications_updated_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_external_medications")),
    )
    op.create_index(
        "ix_patient_external_medications_patient_active",
        "patient_external_medications",
        ["clinic_id", "patient_id", "is_active"],
        unique=False,
    )

    # 7. 新增 patient_allergies（1:N 過敏項目明細表，軟解除 REMOVED 禁硬刪，對齊 02_01/D-06）
    op.create_table(
        "patient_allergies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("substance", sa.String(length=200), nullable=False),
        sa.Column(
            "category",
            sa.String(length=30),
            server_default=sa.text("'MEDICATION'"),
            nullable=False,
        ),
        sa.Column("reaction", sa.String(length=300), nullable=True),
        sa.Column(
            "severity",
            sa.String(length=20),
            server_default=sa.text("'UNKNOWN'"),
            nullable=False,
        ),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'ACTIVE'"),
            nullable=False,
        ),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_by_name", sa.String(length=120), nullable=False),
        sa.Column("removed_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("removed_by_name", sa.String(length=120), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("removal_reason", sa.String(length=300), nullable=True),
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
            "category IN ('MEDICATION', 'FOOD', 'ENVIRONMENT', 'BIOLOGIC', 'OTHER')",
            name=op.f("ck_patient_allergies_category_valid"),
        ),
        sa.CheckConstraint(
            "severity IN ('MILD', 'MODERATE', 'SEVERE', 'UNKNOWN')",
            name=op.f("ck_patient_allergies_severity_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'REMOVED')",
            name=op.f("ck_patient_allergies_status_valid"),
        ),
        sa.CheckConstraint(
            "(status = 'ACTIVE' AND removed_at IS NULL) OR "
            "(status = 'REMOVED' AND removed_at IS NOT NULL)",
            name=op.f("ck_patient_allergies_removed_audit"),
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_allergies_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_allergies_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_patient_allergies_created_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["removed_by_id"],
            ["users.id"],
            name=op.f("fk_patient_allergies_removed_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_allergies")),
    )
    op.create_index(
        "ix_patient_allergies_patient_status",
        "patient_allergies",
        ["clinic_id", "patient_id", "status"],
        unique=False,
    )

    # 8. 新增 patient_allergy_logs（1:N 過敏史與重大臨床註記專屬留痕表，對齊 02_01/D-06）
    op.create_table(
        "patient_allergy_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("clinic_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_display_name", sa.String(length=120), nullable=False),
        sa.Column("action_type", sa.String(length=40), nullable=False),
        sa.Column("before_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("after_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["clinic_id"],
            ["clinics.id"],
            name=op.f("fk_patient_allergy_logs_clinic_id_clinics"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["patient_id"],
            ["patients.id"],
            name=op.f("fk_patient_allergy_logs_patient_id_patients"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_patient_allergy_logs_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient_allergy_logs")),
    )
    op.create_index(
        "ix_patient_allergy_logs_patient_created",
        "patient_allergy_logs",
        ["clinic_id", "patient_id", sa.text("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    """依外鍵相依逆序回退 02_01 新資料表與擴充欄位。"""
    op.drop_index("ix_patient_allergy_logs_patient_created", table_name="patient_allergy_logs")
    op.drop_table("patient_allergy_logs")

    op.drop_index("ix_patient_allergies_patient_status", table_name="patient_allergies")
    op.drop_table("patient_allergies")

    op.drop_index(
        "ix_patient_external_medications_patient_active",
        table_name="patient_external_medications",
    )
    op.drop_table("patient_external_medications")

    op.drop_index(
        "ix_patient_clinical_backgrounds_clinic_updated",
        table_name="patient_clinical_backgrounds",
    )
    op.drop_table("patient_clinical_backgrounds")

    op.drop_index("ix_patients_clinic_updated_at", table_name="patients")
    op.drop_index("ix_patients_clinic_phone", table_name="patients")
    op.drop_index("ix_patients_clinic_name_birth", table_name="patients")
    op.drop_index("uq_patients_clinic_document", table_name="patients")
    op.drop_table("patients")

    op.drop_table("clinic_chart_sequences")

    op.execute(sa.text("DELETE FROM clinic_field_settings WHERE scope = 'PATIENT'"))
    op.drop_constraint(
        op.f("ck_clinic_field_settings_scope_valid"),
        "clinic_field_settings",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_clinic_field_settings_scope_valid"),
        "clinic_field_settings",
        "scope IN ('CLINIC', 'STAFF')",
    )

    op.drop_constraint(
        op.f("ck_clinics_outpatient_workflow_mode_valid"),
        "clinics",
        type_="check",
    )
    op.drop_column("clinics", "allow_doctor_edit_vital_signs")
    op.drop_column("clinics", "outpatient_workflow_mode")
