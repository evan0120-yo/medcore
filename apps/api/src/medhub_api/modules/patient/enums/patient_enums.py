from enum import StrEnum


class PatientGender(StrEnum):
    """病人性別（1:1 對齊衛福部 TW Core IG Patient.gender 四值，對齊 02_01/D-04）。"""

    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class PatientIdType(StrEnum):
    """病人身分證件類型（完整支援無健保、外籍旅客、港澳陸客入台證與未報戶口新生兒，對齊 02_01/D-04）。"""

    NATIONAL_ID = "NATIONAL_ID"
    RESIDENT_CERT = "RESIDENT_CERT"
    PASSPORT = "PASSPORT"
    ENTRY_PERMIT = "ENTRY_PERMIT"
    OTHER = "OTHER"
    NONE = "NONE"


class AllergyStatus(StrEnum):
    """過敏史三態（跨就診跟隨，不以留空假冒無過敏，對齊 02_01/D-06）。"""

    NOT_ASSESSED = "NOT_ASSESSED"
    NKDA = "NKDA"
    HAS_ALLERGY = "HAS_ALLERGY"


class AllergyCategory(StrEnum):
    """過敏原類別（對齊衛福部 TW Core AllergyIntolerance.category）。"""

    MEDICATION = "MEDICATION"
    FOOD = "FOOD"
    ENVIRONMENT = "ENVIRONMENT"
    BIOLOGIC = "BIOLOGIC"
    OTHER = "OTHER"


class AllergySeverity(StrEnum):
    """過敏反應嚴重程度。"""

    MILD = "MILD"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    UNKNOWN = "UNKNOWN"


class AllergyItemStatus(StrEnum):
    """單筆過敏項目狀態（解除採軟解除 REMOVED 留痕，嚴禁物理 DELETE，對齊 02_01/D-06）。"""

    ACTIVE = "ACTIVE"
    REMOVED = "REMOVED"


class AllergyLogActionType(StrEnum):
    """過敏史與重大臨床註記專屬留痕動作類型。"""

    ALLERGY_UPDATED = "ALLERGY_UPDATED"
    ALLERGY_ITEM_REMOVED = "ALLERGY_ITEM_REMOVED"
    ALLERGY_STATUS_CHANGED = "ALLERGY_STATUS_CHANGED"


class ExternalMedicationSourceType(StrEnum):
    """他院用藥資料來源標記（Phase 1 均為病人自述；預留未來經病人授權收編快照，對齊 02_01/D-02）。"""

    PATIENT_REPORTED = "PATIENT_REPORTED"
    CONSENTED_PLATFORM_IMPORT = "CONSENTED_PLATFORM_IMPORT"
    FHIR_IMPORT = "FHIR_IMPORT"
