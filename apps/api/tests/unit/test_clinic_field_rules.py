import pytest

from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.clinic.dto.clinic_settings_dto import (
    FieldSettingItemDto,
    UpdateFieldSettingItemDto,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    ClinicFieldKey,
    FieldRequiredMode,
    FieldSettingScope,
    StaffFieldKey,
)
from medhub_api.modules.clinic.services.commands.clinic_command_service import (
    normalize_and_validate_field_settings_items,
    normalize_and_validate_institution_code,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import (
    evaluate_missing_required_fields,
)
from medhub_api.modules.staff.services.commands.staff_command_service import (
    normalize_staff_extension_fields,
)


# 測試原因／保護點：驗證台灣醫事機構代碼採去空白轉大寫 ^[A-Z0-9]{10}$ 規則（含英文＋數字合法，9 碼或符號非法）且不寫死純數字；各縣市中文執照字號放行不卡過嚴 Regex。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §資料模型 #1、§測試與驗收條件 #3（對齊 01_03/D-02）
def test_institution_code_and_license_number_validation() -> None:
    assert normalize_and_validate_institution_code("  3501010001 ") == "3501010001"
    assert normalize_and_validate_institution_code(" ab12345678 ") == "AB12345678"
    assert normalize_and_validate_institution_code("   ") is None
    assert normalize_and_validate_institution_code(None) is None

    for invalid_code in ("123456789", "12345678901", "35010-0001", "北市35010100"):
        with pytest.raises(BusinessException) as exc_info:
            normalize_and_validate_institution_code(invalid_code)
        assert exc_info.value.code == ErrorCode.INVALID_INSTITUTION_CODE
        assert exc_info.value.status_code == 400

    # 各縣市中文前綴執照字號僅 trim 與長度上限 100，不可因中文或符號被誤擋
    normalized = normalize_staff_extension_fields(
        medical_license_number="  北市衛醫執字第1140012345號  ",
        controlled_drug_license_number=" 管藥字第(114)A-0088號 ",
        job_title="主治醫師",
        employee_code="EMP-01",
        phone="02-2700-1000",
        notes="  週一三五門診  ",
    )
    assert normalized.medical_license_number == "北市衛醫執字第1140012345號"
    assert normalized.controlled_drug_license_number == "管藥字第(114)A-0088號"
    assert normalized.notes == "週一三五門診"


# 測試原因／保護點：確保欄位規則引擎對齊 TC-007（隱藏＋必填矛盾組合嚴格拋 400 FIELD_SETTING_RULE_VIOLATION）、管制藥品使用執照永遠選填，且支援 PATIENT 10 欄並拒絕更動核心鎖定 3 欄（name/gender/birthDate）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §API #2、§測試與驗收條件 #3（對齊 02_01/D-08、TC-001、TC-007）
def test_field_settings_strict_hidden_guard_and_patient_whitelist() -> None:
    # 1. 合法隱藏（is_visible=False 且 is_required=False / required_roles=[]）與 PATIENT 欄位可正常通過
    rows = normalize_and_validate_field_settings_items(
        [
            UpdateFieldSettingItemDto(
                scope=FieldSettingScope.CLINIC,
                field_key=ClinicFieldKey.SPECIALTY.value,
                is_visible=False,
                is_required=False,
                required_roles=[],
            ),
            UpdateFieldSettingItemDto(
                scope=FieldSettingScope.STAFF,
                field_key=StaffFieldKey.MEDICAL_LICENSE_NUMBER.value,
                is_visible=False,
                is_required=False,
                required_roles=[],
            ),
            UpdateFieldSettingItemDto(
                scope=FieldSettingScope.PATIENT,
                field_key="notes",
                is_visible=False,
                is_required=False,
                required_roles=[],
            ),
            UpdateFieldSettingItemDto(
                scope=FieldSettingScope.PATIENT,
                field_key="emergency_contact",
                is_visible=True,
                is_required=True,
                required_roles=[],
            ),
        ]
    )
    row_by_key = {(row.scope, row.field_key): row for row in rows}
    assert (
        row_by_key[(FieldSettingScope.CLINIC, ClinicFieldKey.SPECIALTY.value)].is_visible is False
    )
    assert row_by_key[(FieldSettingScope.PATIENT, "notes")].is_visible is False
    assert row_by_key[(FieldSettingScope.PATIENT, "emergency_contact")].is_required is True

    # 2. TC-007：直打 API 送出 is_visible=False 且 is_required=True 或 required_roles 非空必拋 400 FIELD_SETTING_RULE_VIOLATION
    with pytest.raises(BusinessException) as exc_hidden_bool:
        normalize_and_validate_field_settings_items(
            [
                UpdateFieldSettingItemDto(
                    scope=FieldSettingScope.PATIENT,
                    field_key="notes",
                    is_visible=False,
                    is_required=True,
                    required_roles=[],
                )
            ]
        )
    assert exc_hidden_bool.value.code == ErrorCode.FIELD_SETTING_RULE_VIOLATION
    assert exc_hidden_bool.value.message_key == "errors.clinic.hiddenFieldCannotBeRequired"
    assert exc_hidden_bool.value.status_code == 400

    with pytest.raises(BusinessException) as exc_hidden_role:
        normalize_and_validate_field_settings_items(
            [
                UpdateFieldSettingItemDto(
                    scope=FieldSettingScope.STAFF,
                    field_key=StaffFieldKey.MEDICAL_LICENSE_NUMBER.value,
                    is_visible=False,
                    is_required=False,
                    required_roles=[ClinicRole.DOCTOR],
                )
            ]
        )
    assert exc_hidden_role.value.code == ErrorCode.FIELD_SETTING_RULE_VIOLATION
    assert exc_hidden_role.value.message_key == "errors.clinic.hiddenFieldCannotBeRequired"

    # 3. 管制藥品使用執照號碼試圖設 is_required=True 必擋
    with pytest.raises(BusinessException) as exc_info:
        normalize_and_validate_field_settings_items(
            [
                UpdateFieldSettingItemDto(
                    scope=FieldSettingScope.STAFF,
                    field_key=StaffFieldKey.CONTROLLED_DRUG_LICENSE_NUMBER.value,
                    is_visible=True,
                    is_required=True,
                    required_roles=[],
                )
            ]
        )
    assert exc_info.value.code == ErrorCode.FIELD_SETTING_RULE_VIOLATION

    # 4. 非白名單核心鎖定欄位（含病人法定必填 name/gender/birthDate）不可透過規則 API 異動（TC-001）
    for scope, locked_key in (
        (FieldSettingScope.CLINIC, "name"),
        (FieldSettingScope.PATIENT, "name"),
        (FieldSettingScope.PATIENT, "gender"),
        (FieldSettingScope.PATIENT, "birthDate"),
    ):
        with pytest.raises(BusinessException) as exc_locked:
            normalize_and_validate_field_settings_items(
                [
                    UpdateFieldSettingItemDto(
                        scope=scope,
                        field_key=locked_key,
                        is_visible=False,
                        is_required=False,
                        required_roles=[],
                    )
                ]
            )
        assert exc_locked.value.code == ErrorCode.FIELD_SETTING_RULE_VIOLATION


# 測試原因／保護點：驗證 medical_license_number 採「角色交集（roles ∩ required_roles）」動態判斷必填，且隱藏欄位與永遠選填欄位絕不觸發缺漏錯誤。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §資料模型 #3、§API #10、§測試與驗收條件 #3
def test_medical_license_by_role_required_evaluation() -> None:
    rules = [
        FieldSettingItemDto(
            scope=FieldSettingScope.STAFF,
            field_key=StaffFieldKey.MEDICAL_LICENSE_NUMBER.value,
            is_visible=True,
            is_required=False,
            required_roles=[ClinicRole.DOCTOR, ClinicRole.PHARMACIST],
            required_mode=FieldRequiredMode.BY_ROLE,
        ),
        FieldSettingItemDto(
            scope=FieldSettingScope.STAFF,
            field_key=StaffFieldKey.CONTROLLED_DRUG_LICENSE_NUMBER.value,
            is_visible=True,
            is_required=True,
            required_roles=[],
            required_mode=FieldRequiredMode.ALWAYS_OPTIONAL,
        ),
        FieldSettingItemDto(
            scope=FieldSettingScope.STAFF,
            field_key=StaffFieldKey.PHONE.value,
            is_visible=True,
            is_required=True,
            required_roles=[],
            required_mode=FieldRequiredMode.BOOLEAN,
        ),
        FieldSettingItemDto(
            scope=FieldSettingScope.STAFF,
            field_key=StaffFieldKey.NOTES.value,
            is_visible=False,
            is_required=True,
            required_roles=[],
            required_mode=FieldRequiredMode.BOOLEAN,
        ),
    ]

    # 醫師角色未填執業執照與電話 → 兩欄皆須回報缺漏（管藥執照與隱藏 notes 不得誤報）
    missing_for_doctor = evaluate_missing_required_fields(
        rules,
        {"medical_license_number": None, "phone": "  ", "notes": None},
        roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
    )
    assert missing_for_doctor == [
        StaffFieldKey.MEDICAL_LICENSE_NUMBER.value,
        StaffFieldKey.PHONE.value,
    ]

    # 櫃檯人員未填執業執照但已填電話 → 通過（無缺漏）
    missing_for_reception = evaluate_missing_required_fields(
        rules,
        {"medical_license_number": None, "phone": "0912-345-678"},
        roles=[ClinicRole.RECEPTIONIST],
    )
    assert missing_for_reception == []
