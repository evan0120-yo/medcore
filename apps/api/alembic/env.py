from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from medhub_api.common.config import get_settings
from medhub_api.common.db.base import Base

# 匯入所有業務 ORM Models 供 Alembic autogenerate 完整掃描
from medhub_api.modules.audit.models.audit_log_model import AuditLogModel as _AuditLogModel
from medhub_api.modules.clinic.models.clinic_field_setting_model import (
    ClinicFieldSettingModel as _ClinicFieldSettingModel,
)
from medhub_api.modules.clinic.models.clinic_model import ClinicModel as _ClinicModel
from medhub_api.modules.patient.models.clinic_chart_sequence_model import (
    ClinicChartSequenceModel as _ClinicChartSequenceModel,
)
from medhub_api.modules.patient.models.patient_allergy_log_model import (
    PatientAllergyLogModel as _PatientAllergyLogModel,
)
from medhub_api.modules.patient.models.patient_allergy_model import (
    PatientAllergyModel as _PatientAllergyModel,
)
from medhub_api.modules.patient.models.patient_clinical_background_model import (
    PatientClinicalBackgroundModel as _PatientClinicalBackgroundModel,
)
from medhub_api.modules.patient.models.patient_external_medication_model import (
    PatientExternalMedicationModel as _PatientExternalMedicationModel,
)
from medhub_api.modules.patient.models.patient_model import PatientModel as _PatientModel
from medhub_api.modules.registration.models.registration_model import (
    RegistrationModel as _RegistrationModel,
)
from medhub_api.modules.registration.models.registration_reschedule_log_model import (
    RegistrationRescheduleLogModel as _RegistrationRescheduleLogModel,
)
from medhub_api.modules.schedule.models.clinic_room_model import (
    ClinicRoomModel as _ClinicRoomModel,
)
from medhub_api.modules.schedule.models.clinic_session_model import (
    ClinicSessionModel as _ClinicSessionModel,
)
from medhub_api.modules.schedule.models.shift_template_model import (
    ShiftTemplateModel as _ShiftTemplateModel,
)
from medhub_api.modules.schedule.models.weekly_schedule_template_model import (
    WeeklyScheduleTemplateModel as _WeeklyScheduleTemplateModel,
)
from medhub_api.modules.staff.models.user_credential_model import (
    UserCredentialModel as _UserCredentialModel,
)
from medhub_api.modules.staff.models.user_model import UserModel as _UserModel
from medhub_api.modules.staff.models.user_permission_override_model import (
    UserPermissionOverrideModel as _UserPermissionOverrideModel,
)
from medhub_api.modules.staff.models.user_role_model import UserRoleModel as _UserRoleModel

_ = (
    _AuditLogModel,
    _ClinicChartSequenceModel,
    _ClinicFieldSettingModel,
    _ClinicModel,
    _ClinicRoomModel,
    _ClinicSessionModel,
    _PatientAllergyLogModel,
    _PatientAllergyModel,
    _PatientClinicalBackgroundModel,
    _PatientExternalMedicationModel,
    _PatientModel,
    _RegistrationModel,
    _RegistrationRescheduleLogModel,
    _ShiftTemplateModel,
    _UserCredentialModel,
    _UserModel,
    _UserPermissionOverrideModel,
    _UserRoleModel,
    _WeeklyScheduleTemplateModel,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_database_url() -> str:
    return get_settings().database_url


def run_migrations_offline() -> None:
    """以離線模式產生 SQL Migration 腳本。"""
    context.configure(
        url=_get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """以連線模式（使用 psycopg v3 同步驅動）執行 Migration。"""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _get_database_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
