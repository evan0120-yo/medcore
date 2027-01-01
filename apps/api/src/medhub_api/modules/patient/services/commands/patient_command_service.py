import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.dto.clinic_settings_dto import FieldSettingItemDto
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    PATIENT_ADMIN_FIELD_KEYS,
    PatientFieldKey,
)
from medhub_api.modules.patient.dto.patient_dto import (
    CreatePatientRequestDto,
    PatientDetailResponseDto,
    PatientDuplicateCandidateDto,
    UpdatePatientRequestDto,
)
from medhub_api.modules.patient.enums.patient_enums import PatientGender, PatientIdType
from medhub_api.modules.patient.models.patient_model import PatientModel
from medhub_api.modules.patient.repositories.clinic_chart_sequence_repository import (
    ClinicChartSequenceRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
from medhub_api.modules.patient.services.queries.patient_query_service import to_patient_detail_dto

_TAIPEI_TZ = ZoneInfo("Asia/Taipei")

# 台灣身分證字號首碼對應數值表（依內政部國民身分證統一編號檢查規則）
_TW_ID_LETTER_MAP: dict[str, int] = {
    "A": 10,
    "B": 11,
    "C": 12,
    "D": 13,
    "E": 14,
    "F": 15,
    "G": 16,
    "H": 17,
    "I": 34,
    "J": 18,
    "K": 19,
    "L": 20,
    "M": 21,
    "N": 22,
    "O": 35,
    "P": 23,
    "Q": 24,
    "R": 25,
    "S": 26,
    "T": 27,
    "U": 28,
    "V": 29,
    "W": 32,
    "X": 30,
    "Y": 31,
    "Z": 33,
}
_TW_ID_WEIGHTS: tuple[int, ...] = (1, 9, 8, 7, 6, 5, 4, 3, 2, 1, 1)
_NATIONAL_ID_PATTERN = re.compile(r"^[A-Z][12][0-9]{8}$")
# 新式外來人口統一證號（[A-Z][89]\d{8}）與舊式居留證（[A-Z][A-D]\d{8}，並存至 2031-01-01，對齊 02_01/D-04）
_RESIDENT_CERT_PATTERN = re.compile(r"^[A-Z](?:[89]|[A-D])[0-9]{8}$")
_PHONE_ALLOWED_PATTERN = re.compile(r"^[+\d\s\-()]{3,50}$")


def format_chart_no(allocated_number: int) -> str:
    """格式化終身唯一病歷號：P 前綴＋6 碼起跳補零，滿百萬自動無縫延伸 7 碼／8 碼（對齊 02_01/D-03）。"""
    if allocated_number < 1:
        raise ValueError("allocated_number 必須 >= 1")
    return f"P{allocated_number:06d}"


def validate_taiwan_national_id(normalized: str) -> bool:
    """驗證台灣國民身分證字號 10 碼格式與標準加權檢查碼（對齊 02_01/D-04）。"""
    if not _NATIONAL_ID_PATTERN.match(normalized):
        return False
    letter_code = _TW_ID_LETTER_MAP.get(normalized[0])
    if letter_code is None:
        return False
    digits = [letter_code // 10, letter_code % 10, *(int(ch) for ch in normalized[1:])]
    checksum = sum(d * w for d, w in zip(digits, _TW_ID_WEIGHTS, strict=True))
    return checksum % 10 == 0


def validate_taiwan_resident_cert(normalized: str) -> bool:
    """驗證台灣居留證格式：同時相容新式統一證號（8/9）與舊式統一證號（A-D，對齊 02_01/D-04）。"""
    return bool(_RESIDENT_CERT_PATTERN.match(normalized))


def normalize_and_validate_phone(raw_phone: str | None) -> str | None:
    """驗證聯絡電話格式（寬容支援國內市話、手機與國際號碼 +81-90-xxxx-xxxx，對齊 02_01/D-04）。"""
    if raw_phone is None:
        return None
    cleaned = raw_phone.strip()
    if not cleaned:
        return None
    digit_count = sum(1 for ch in cleaned if ch.isdigit())
    if not _PHONE_ALLOWED_PATTERN.match(cleaned) or digit_count < 5:
        raise BusinessException(
            code=ErrorCode.PATIENT_INVALID_PHONE,
            message_key="errors.patient.invalidPhone",
            status_code=400,
        )
    return cleaned


def normalize_and_validate_document(
    id_type: PatientIdType,
    raw_number: str | None,
) -> str | None:
    """依證件類型正規化（去空白轉大寫）並驗證證件號碼（對齊 02_01/D-04）。"""
    if id_type == PatientIdType.NONE:
        return None

    if raw_number is None:
        raise BusinessException(
            code=ErrorCode.PATIENT_INVALID_DOCUMENT,
            message_key="errors.patient.invalidDocument",
            status_code=400,
            details={"idType": id_type.value},
        )
    normalized = re.sub(r"\s+", "", raw_number).upper()
    if not normalized or len(normalized) > 64:
        raise BusinessException(
            code=ErrorCode.PATIENT_INVALID_DOCUMENT,
            message_key="errors.patient.invalidDocument",
            status_code=400,
            details={"idType": id_type.value},
        )

    if id_type == PatientIdType.NATIONAL_ID:
        if not validate_taiwan_national_id(normalized):
            raise BusinessException(
                code=ErrorCode.PATIENT_INVALID_DOCUMENT,
                message_key="errors.patient.invalidNationalId",
                status_code=400,
                details={"idType": id_type.value},
            )
    elif id_type == PatientIdType.RESIDENT_CERT:
        if not validate_taiwan_resident_cert(normalized):
            raise BusinessException(
                code=ErrorCode.PATIENT_INVALID_DOCUMENT,
                message_key="errors.patient.invalidResidentCert",
                status_code=400,
                details={"idType": id_type.value},
            )
    else:
        # PASSPORT / ENTRY_PERMIT / OTHER：去空白後寬容驗長度（>= 4 碼），不誤擋各國護照或入台證
        if len(normalized) < 4:
            raise BusinessException(
                code=ErrorCode.PATIENT_INVALID_DOCUMENT,
                message_key="errors.patient.invalidDocument",
                status_code=400,
                details={"idType": id_type.value},
            )

    return normalized


def _clean_optional_text(raw: str | None, *, max_length: int | None = None) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    if max_length is not None and len(trimmed) > max_length:
        raise BusinessException(
            code=ErrorCode.VALIDATION_ERROR,
            message_key="errors.common.validationFailed",
            status_code=400,
        )
    return trimmed


def _to_duplicate_candidate_dict(patient: PatientModel) -> dict[str, object]:
    dto = PatientDuplicateCandidateDto(
        id=patient.id,
        chart_no=patient.chart_no,
        name=patient.name,
        birth_date=patient.birth_date,
        phone=patient.phone,
    )
    return dto.model_dump(mode="json", by_alias=True)


def _admin_audit_snapshot(patient: PatientModel) -> dict[str, object]:
    """行政基本資料安全稽核快照（嚴格不含過敏史或重大臨床註記明文）。"""
    return {
        "chartNo": patient.chart_no,
        "name": patient.name,
        "gender": patient.gender,
        "birthDate": patient.birth_date.isoformat(),
        "phone": patient.phone,
        "address": patient.address,
        "idType": patient.id_type,
        "idNumber": patient.id_number,
        "emergencyContactName": patient.emergency_contact_name,
        "emergencyContactRelation": patient.emergency_contact_relation,
        "emergencyContactPhone": patient.emergency_contact_phone,
        "notes": patient.notes,
    }


@dataclass(frozen=True, slots=True)
class NormalizedPatientInput:
    """經正規化與動態欄位／格式驗證後之病人寫入結構。"""

    name: str
    gender: PatientGender
    birth_date: date
    phone: str | None
    address: str | None
    id_type: PatientIdType
    id_number: str | None
    emergency_contact_name: str | None
    emergency_contact_relation: str | None
    emergency_contact_phone: str | None
    notes: str | None


class PatientCommandService:
    """patient Boundary 病人建檔、編輯與三層防重檔領域服務（僅供本模組 CommandUseCase 呼叫）。"""

    def __init__(
        self,
        patient_repository: PatientRepository,
        chart_sequence_repository: ClinicChartSequenceRepository,
    ) -> None:
        self._patient_repository = patient_repository
        self._chart_sequence_repository = chart_sequence_repository

    def normalize_and_validate_input(
        self,
        payload: CreatePatientRequestDto | UpdatePatientRequestDto,
        patient_field_rules: Sequence[FieldSettingItemDto],
    ) -> NormalizedPatientInput:
        """驗證法定核心 3 欄、國際電話與證件格式，並依現行 PATIENT 行政 5 欄規則檢核必填。"""
        name = payload.name.strip()
        if not name or len(name) > 200:
            raise BusinessException(
                code=ErrorCode.VALIDATION_ERROR,
                message_key="errors.common.validationFailed",
                status_code=400,
            )

        today_taipei = datetime.now(_TAIPEI_TZ).date()
        if payload.birth_date > today_taipei:
            raise BusinessException(
                code=ErrorCode.PATIENT_INVALID_BIRTH_DATE,
                message_key="errors.patient.invalidBirthDate",
                status_code=400,
            )

        phone = normalize_and_validate_phone(payload.phone)
        address = _clean_optional_text(payload.address, max_length=500)
        id_number = normalize_and_validate_document(payload.id_type, payload.id_number)
        emergency_contact_name = _clean_optional_text(
            payload.emergency_contact_name, max_length=120
        )
        emergency_contact_relation = _clean_optional_text(
            payload.emergency_contact_relation, max_length=60
        )
        emergency_contact_phone = normalize_and_validate_phone(payload.emergency_contact_phone)
        notes = _clean_optional_text(payload.notes)

        # 僅依行政相關 5 欄檢核動態必填（初診健康背景 5 欄不阻擋行政建檔，對齊 02_01/D-08）
        missing_fields: list[str] = []
        for rule in patient_field_rules:
            if rule.field_key not in PATIENT_ADMIN_FIELD_KEYS:
                continue
            if not rule.is_visible or not rule.is_required:
                continue

            if (
                (rule.field_key == PatientFieldKey.PHONE.value and phone is None)
                or (rule.field_key == PatientFieldKey.ADDRESS.value and address is None)
                or (
                    rule.field_key == PatientFieldKey.IDENTITY_DOCUMENT.value
                    and (payload.id_type == PatientIdType.NONE or id_number is None)
                )
                or (
                    rule.field_key == PatientFieldKey.EMERGENCY_CONTACT.value
                    and (emergency_contact_name is None or emergency_contact_phone is None)
                )
                or (rule.field_key == PatientFieldKey.NOTES.value and notes is None)
            ):
                missing_fields.append(rule.field_key)

        if missing_fields:
            raise BusinessException(
                code=ErrorCode.REQUIRED_FIELD_MISSING,
                message_key="errors.clinic.requiredFieldMissing",
                status_code=400,
                details={"missingFields": missing_fields},
            )

        return NormalizedPatientInput(
            name=name,
            gender=payload.gender,
            birth_date=payload.birth_date,
            phone=phone,
            address=address,
            id_type=payload.id_type,
            id_number=id_number,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_relation=emergency_contact_relation,
            emergency_contact_phone=emergency_contact_phone,
            notes=notes,
        )

    async def check_duplicates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized: NormalizedPatientInput,
        confirm_duplicate: bool,
        exclude_patient_id: UUID | None = None,
    ) -> None:
        """執行第二層證件唯一硬阻擋（E1）與第三層無證件疑似重複軟警示（E2，對齊 02_01/D-05）。"""
        # E1：有證件者於同診所嚴格不可撞號（建檔與編輯皆適用）
        if normalized.id_type != PatientIdType.NONE and normalized.id_number is not None:
            existing = await self._patient_repository.find_by_document(
                session,
                clinic_id=clinic_id,
                id_type=normalized.id_type.value,
                id_number=normalized.id_number,
                exclude_patient_id=exclude_patient_id,
            )
            if existing is not None:
                raise BusinessException(
                    code=ErrorCode.PATIENT_DUPLICATE_DOCUMENT,
                    message_key="errors.patient.duplicateDocument",
                    status_code=409,
                    details={"existingPatient": _to_duplicate_candidate_dict(existing)},
                )
            return

        # E2：僅於初診建檔且為無證件＋尚未二次確認時觸發軟警示
        if exclude_patient_id is None and not confirm_duplicate:
            candidates = await self._patient_repository.find_potential_duplicates(
                session,
                clinic_id=clinic_id,
                name=normalized.name,
                birth_date=normalized.birth_date,
                phone=normalized.phone,
            )
            if candidates:
                match_reasons: list[str] = []
                if any(c.birth_date == normalized.birth_date for c in candidates):
                    match_reasons.append("NAME_AND_BIRTH_DATE")
                if normalized.phone is not None and any(
                    c.phone == normalized.phone for c in candidates
                ):
                    match_reasons.append("NAME_AND_PHONE")
                raise BusinessException(
                    code=ErrorCode.PATIENT_POTENTIAL_DUPLICATE,
                    message_key="errors.patient.potentialDuplicate",
                    status_code=409,
                    details={
                        "matchReasons": match_reasons,
                        "candidates": [_to_duplicate_candidate_dict(c) for c in candidates],
                    },
                )

    async def create_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized: NormalizedPatientInput,
        auth_context: AuthContext,
        field_settings: list[FieldSettingItemDto],
    ) -> tuple[PatientDetailResponseDto, dict[str, object]]:
        """於單一交易內原子配發 P 病歷號並建立病人主檔（併發撞證件索引兜底轉 409）。"""
        next_number = await self._chart_sequence_repository.allocate_next_number(
            session, clinic_id=clinic_id
        )
        chart_no = format_chart_no(next_number)

        try:
            patient = await self._patient_repository.create(
                session,
                clinic_id=clinic_id,
                chart_no=chart_no,
                name=normalized.name,
                gender=normalized.gender.value,
                birth_date=normalized.birth_date,
                phone=normalized.phone,
                address=normalized.address,
                id_type=normalized.id_type.value,
                id_number=normalized.id_number,
                emergency_contact_name=normalized.emergency_contact_name,
                emergency_contact_relation=normalized.emergency_contact_relation,
                emergency_contact_phone=normalized.emergency_contact_phone,
                notes=normalized.notes,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.PATIENT_DUPLICATE_DOCUMENT,
                message_key="errors.patient.duplicateDocument",
                status_code=409,
            ) from exc

        after_data = _admin_audit_snapshot(patient)
        dto = to_patient_detail_dto(
            patient, auth_context=auth_context, field_settings=field_settings
        )
        return dto, after_data

    async def update_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        normalized: NormalizedPatientInput,
        auth_context: AuthContext,
        field_settings: list[FieldSettingItemDto],
    ) -> tuple[PatientDetailResponseDto, dict[str, object], dict[str, object]]:
        """更新既有病人行政基本資料（終身不改病歷號，改證件前重驗 E1 唯一性）。"""
        patient = await self._patient_repository.get_by_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        await self.check_duplicates(
            session,
            clinic_id=clinic_id,
            normalized=normalized,
            confirm_duplicate=True,
            exclude_patient_id=patient_id,
        )

        before_data = _admin_audit_snapshot(patient)
        try:
            updated = await self._patient_repository.update_admin_profile(
                session,
                patient=patient,
                name=normalized.name,
                gender=normalized.gender.value,
                birth_date=normalized.birth_date,
                phone=normalized.phone,
                address=normalized.address,
                id_type=normalized.id_type.value,
                id_number=normalized.id_number,
                emergency_contact_name=normalized.emergency_contact_name,
                emergency_contact_relation=normalized.emergency_contact_relation,
                emergency_contact_phone=normalized.emergency_contact_phone,
                notes=normalized.notes,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.PATIENT_DUPLICATE_DOCUMENT,
                message_key="errors.patient.duplicateDocument",
                status_code=409,
            ) from exc

        after_data = _admin_audit_snapshot(updated)
        dto = to_patient_detail_dto(
            updated, auth_context=auth_context, field_settings=field_settings
        )
        return dto, before_data, after_data
