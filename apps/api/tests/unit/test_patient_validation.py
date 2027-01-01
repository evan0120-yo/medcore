import pytest

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.patient.enums.patient_enums import PatientIdType
from medhub_api.modules.patient.services.commands.patient_command_service import (
    format_chart_no,
    normalize_and_validate_document,
    normalize_and_validate_phone,
    validate_taiwan_national_id,
    validate_taiwan_resident_cert,
)


# 測試原因／保護點：驗證 P 前綴病歷號 6 碼起跳補零（P000001～P999999）且破百萬自動無縫延伸為 7 碼／8 碼（P1000000），避免大型醫療院所病歷號溢位（對齊 02_01/D-03、TC-008）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §資料模型 #3、§測試與驗收條件 #3
def test_chart_no_formatting_six_digits_and_million_overflow() -> None:
    assert format_chart_no(1) == "P000001"
    assert format_chart_no(42) == "P000042"
    assert format_chart_no(999_999) == "P999999"
    assert format_chart_no(1_000_000) == "P1000000"
    assert format_chart_no(12_345_678) == "P12345678"

    with pytest.raises(ValueError):
        format_chart_no(0)


# 測試原因／保護點：驗證台灣身分證 10 碼＋標準檢查碼（含 A123456789 合法、檢查碼錯誤必擋），以及新舊制居留證（8/9 與 A-D）同時相容、護照／入台證／其他證件寬容放行與 NONE 強制清空號碼（對齊 02_01/D-04、TC-009、TC-010）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §關鍵流程 #1、§測試與驗收條件 #3
def test_patient_document_validation_and_normalization() -> None:
    # 1. 台灣身分證：去空白轉大寫並驗檢查碼
    assert validate_taiwan_national_id("A123456789") is True
    assert validate_taiwan_national_id("A123456788") is False
    assert (
        normalize_and_validate_document(PatientIdType.NATIONAL_ID, " a12345 6789 ") == "A123456789"
    )
    for bad_id in ("A123456788", "A312345678", "1234567890", "A12345"):
        with pytest.raises(BusinessException) as exc_info:
            normalize_and_validate_document(PatientIdType.NATIONAL_ID, bad_id)
        assert exc_info.value.code == ErrorCode.PATIENT_INVALID_DOCUMENT
        assert exc_info.value.status_code == 400

    # 2. 居留證：同時相容新式（8/9）與舊式（A-D）至 2031 年
    assert validate_taiwan_resident_cert("A800000014") is True
    assert validate_taiwan_resident_cert("A912345678") is True
    assert validate_taiwan_resident_cert("AC12345678") is True
    assert validate_taiwan_resident_cert("A512345678") is False
    assert (
        normalize_and_validate_document(PatientIdType.RESIDENT_CERT, " ac12345678 ") == "AC12345678"
    )

    # 3. 護照、入出境許可證（入台證）與其他證件：寬容放行不誤擋非本國籍旅客
    assert (
        normalize_and_validate_document(PatientIdType.PASSPORT, " us 9876-54321 ") == "US9876-54321"
    )
    assert (
        normalize_and_validate_document(PatientIdType.ENTRY_PERMIT, " TW-EP-2027001 ")
        == "TW-EP-2027001"
    )
    assert normalize_and_validate_document(PatientIdType.OTHER, " HK-ID-99881 ") == "HK-ID-99881"

    # 4. NONE（暫無／新生兒）：強制回傳 None
    assert normalize_and_validate_document(PatientIdType.NONE, None) is None
    assert normalize_and_validate_document(PatientIdType.NONE, "   ") is None


# 測試原因／保護點：確保聯絡電話接受國內手機／市話與各國國際號碼（如 +81-90-1234-5678），僅阻擋明顯非電話亂碼（對齊 02_01/D-04、TC-009）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §關鍵流程 #1、§測試與驗收條件 #3
def test_patient_international_phone_validation() -> None:
    assert normalize_and_validate_phone(" 0912-345-678 ") == "0912-345-678"
    assert normalize_and_validate_phone("+81-90-1234-5678") == "+81-90-1234-5678"
    assert normalize_and_validate_phone("+1 (415) 555-0199") == "+1 (415) 555-0199"
    assert normalize_and_validate_phone("   ") is None
    assert normalize_and_validate_phone(None) is None

    for bad_phone in ("abcde", "123", "phone#999"):
        with pytest.raises(BusinessException) as exc_info:
            normalize_and_validate_phone(bad_phone)
        assert exc_info.value.code == ErrorCode.PATIENT_INVALID_PHONE
        assert exc_info.value.status_code == 400
