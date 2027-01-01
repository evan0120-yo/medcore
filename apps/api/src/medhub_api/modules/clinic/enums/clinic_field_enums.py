from dataclasses import dataclass
from enum import StrEnum


class FieldSettingScope(StrEnum):
    """後台表單欄位顯示／必填規則歸屬範圍（對齊 01_03/D-01、02_01/D-08）。"""

    CLINIC = "CLINIC"
    STAFF = "STAFF"
    PATIENT = "PATIENT"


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


class PatientFieldKey(StrEnum):
    """病人主檔與初診健康背景 10 個受管預置欄位白名單（對齊 02_01/D-08）。"""

    # 行政建檔 5 欄（聯絡電話與住址預設必填，其餘預設選填）
    PHONE = "phone"
    ADDRESS = "address"
    IDENTITY_DOCUMENT = "identity_document"
    EMERGENCY_CONTACT = "emergency_contact"
    NOTES = "notes"

    # 初診健康背景 5 欄（預設顯示且選填，僅於填寫健康背景時依規則驗證）
    PAST_MEDICAL_HISTORY = "past_medical_history"
    SURGICAL_HISTORY = "surgical_history"
    CURRENT_MEDICATIONS = "current_medications"
    FAMILY_SOCIAL_HISTORY = "family_social_history"
    SPECIAL_NOTES = "special_notes"


PATIENT_ADMIN_FIELD_KEYS: frozenset[str] = frozenset(
    {
        PatientFieldKey.PHONE.value,
        PatientFieldKey.ADDRESS.value,
        PatientFieldKey.IDENTITY_DOCUMENT.value,
        PatientFieldKey.EMERGENCY_CONTACT.value,
        PatientFieldKey.NOTES.value,
    }
)

PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS: frozenset[str] = frozenset(
    {
        PatientFieldKey.PAST_MEDICAL_HISTORY.value,
        PatientFieldKey.SURGICAL_HISTORY.value,
        PatientFieldKey.CURRENT_MEDICATIONS.value,
        PatientFieldKey.FAMILY_SOCIAL_HISTORY.value,
        PatientFieldKey.SPECIAL_NOTES.value,
    }
)


class FieldRequiredMode(StrEnum):
    """預置擴充欄位之必填設定模式。"""

    BOOLEAN = "BOOLEAN"
    BY_ROLE = "BY_ROLE"
    ALWAYS_OPTIONAL = "ALWAYS_OPTIONAL"


@dataclass(frozen=True, slots=True)
class ManagedFieldDefinition:
    """受管預置擴充欄位定義（固定順序、必填模式與系統初始預設值白名單）。"""

    scope: FieldSettingScope
    field_key: str
    required_mode: FieldRequiredMode
    default_is_required: bool = False


LOCKED_CLINIC_FIELDS: tuple[str, ...] = ("name", "address", "phone", "defaultLocale")
LOCKED_STAFF_FIELDS: tuple[str, ...] = ("displayName", "email", "roles")
LOCKED_PATIENT_FIELDS: tuple[str, ...] = ("name", "gender", "birthDate")

MANAGED_FIELD_DEFINITIONS: tuple[ManagedFieldDefinition, ...] = (
    # CLINIC (4)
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
    # STAFF (6)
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
    # PATIENT (10：聯絡電話與住址預設必填，其餘 8 欄預設選填)
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.PHONE.value,
        required_mode=FieldRequiredMode.BOOLEAN,
        default_is_required=True,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.ADDRESS.value,
        required_mode=FieldRequiredMode.BOOLEAN,
        default_is_required=True,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.IDENTITY_DOCUMENT.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.EMERGENCY_CONTACT.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.NOTES.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.PAST_MEDICAL_HISTORY.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.SURGICAL_HISTORY.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.CURRENT_MEDICATIONS.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.FAMILY_SOCIAL_HISTORY.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
    ManagedFieldDefinition(
        scope=FieldSettingScope.PATIENT,
        field_key=PatientFieldKey.SPECIAL_NOTES.value,
        required_mode=FieldRequiredMode.BOOLEAN,
    ),
)

MANAGED_FIELD_DEFINITION_MAP: dict[tuple[FieldSettingScope, str], ManagedFieldDefinition] = {
    (defn.scope, defn.field_key): defn for defn in MANAGED_FIELD_DEFINITIONS
}
