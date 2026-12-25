from dataclasses import dataclass
from enum import StrEnum


class FieldSettingScope(StrEnum):
    """後台表單欄位顯示／必填規則歸屬範圍（對齊 01_03/D-01）。"""

    CLINIC = "CLINIC"
    STAFF = "STAFF"


class ClinicFieldKey(StrEnum):
    """診所主檔 4 個受管預置擴充欄位白名單。"""

    RESPONSIBLE_DOCTOR_NAME = "responsible_doctor_name"
    INSTITUTION_CODE = "institution_code"
    SPECIALTY = "specialty"
    PRACTICE_LICENSE_NUMBER = "practice_license_number"


class StaffFieldKey(StrEnum):
    """員工主檔 6 個受管預置擴充欄位白名單。"""

    MEDICAL_LICENSE_NUMBER = "medical_license_number"
    CONTROLLED_DRUG_LICENSE_NUMBER = "controlled_drug_license_number"
    JOB_TITLE = "job_title"
    EMPLOYEE_CODE = "employee_code"
    PHONE = "phone"
    NOTES = "notes"


class FieldRequiredMode(StrEnum):
    """預置擴充欄位之必填設定模式。"""

    BOOLEAN = "BOOLEAN"
    BY_ROLE = "BY_ROLE"
    ALWAYS_OPTIONAL = "ALWAYS_OPTIONAL"


@dataclass(frozen=True, slots=True)
class ManagedFieldDefinition:
    """受管預置擴充欄位定義（固定順序與必填模式白名單）。"""

    scope: FieldSettingScope
    field_key: str
    required_mode: FieldRequiredMode


LOCKED_CLINIC_FIELDS: tuple[str, ...] = ("name", "address", "phone", "defaultLocale")
LOCKED_STAFF_FIELDS: tuple[str, ...] = ("displayName", "email", "roles")

MANAGED_FIELD_DEFINITIONS: tuple[ManagedFieldDefinition, ...] = (
    ManagedFieldDefinition(
        scope=FieldSettingScope.CLINIC,
        field_key=ClinicFieldKey.RESPONSIBLE_DOCTOR_NAME.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.CLINIC,
        field_key=ClinicFieldKey.INSTITUTION_CODE.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.CLINIC,
        field_key=ClinicFieldKey.SPECIALTY.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.CLINIC,
        field_key=ClinicFieldKey.PRACTICE_LICENSE_NUMBER.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.MEDICAL_LICENSE_NUMBER.value,
        required_mode=FieldRequiredMode.BY_ROLE,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.CONTROLLED_DRUG_LICENSE_NUMBER.value,
        required_mode=FieldRequiredMode.ALWAYS_OPTIONAL,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.JOB_TITLE.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.EMPLOYEE_CODE.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.PHONE.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.STAFF,
        field_key=StaffFieldKey.NOTES.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
)

MANAGED_FIELD_DEFINITION_MAP: dict[tuple[FieldSettingScope, str], ManagedFieldDefinition] = {
    (defn.scope, defn.field_key): defn for defn in MANAGED_FIELD_DEFINITIONS
}
