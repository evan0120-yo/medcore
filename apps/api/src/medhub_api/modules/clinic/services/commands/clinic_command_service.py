import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.clinic.dto.clinic_settings_dto import (
    ClinicFieldSettingsResponseDto,
    ClinicProfileResponseDto,
    UpdateClinicProfileRequestDto,
    UpdateFieldSettingItemDto,
)
from medhub_api.modules.clinic.dto.clinic_summary_dto import (
    ClinicPolicySnapshotDto,
    ClinicSummaryDto,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    MANAGED_FIELD_DEFINITION_MAP,
    ClinicFieldKey,
    FieldRequiredMode,
    FieldSettingScope,
)
from medhub_api.modules.clinic.enums.outpatient_workflow_mode import OutpatientWorkflowMode
from medhub_api.modules.clinic.models.clinic_model import ClinicModel
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
    FieldSettingUpsertRow,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.clinic.services.queries.clinic_query_service import (
    build_field_settings_dto,
    evaluate_missing_required_fields,
    to_clinic_profile_dto,
)

# 政府資料標準平臺〈特約醫事機構類別資料標準〉＆衛福部 TW Core IG：10 碼英數字（對齊 01_03/D-02）
_INSTITUTION_CODE_PATTERN = re.compile(r"^[A-Z0-9]{10}$")


@dataclass(frozen=True, slots=True)
class NormalizedClinicProfile:
    """經 trim 與法規格式驗證後之診所基本資料寫入結構。"""

    name: str
    address: str
    phone: str
    default_locale: Locale
    responsible_doctor_name: str | None
    institution_code: str | None
    specialty: str | None
    practice_license_number: str | None

    def extension_values_map(self) -> dict[str, str | None]:
        return {
            ClinicFieldKey.RESPONSIBLE_DOCTOR_NAME.value: self.responsible_doctor_name,
            ClinicFieldKey.INSTITUTION_CODE.value: self.institution_code,
            ClinicFieldKey.SPECIALTY.value: self.specialty,
            ClinicFieldKey.PRACTICE_LICENSE_NUMBER.value: self.practice_license_number,
        }


def _clean_optional_text(raw: str | None, *, max_length: int) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    if len(trimmed) > max_length:
        raise BusinessException(
            code=ErrorCode.VALIDATION_ERROR,
            message_key="errors.common.validationFailed",
            status_code=400,
        )
    return trimmed


def normalize_and_validate_institution_code(raw: str | None) -> str | None:
    """台灣醫事機構代碼去空白轉大寫後驗 10 碼英數字 ^[A-Z0-9]{10}$（對齊 01_03/D-02）。"""
    if raw is None:
        return None
    normalized = raw.strip().upper()
    if not normalized:
        return None
    if not _INSTITUTION_CODE_PATTERN.match(normalized):
        raise BusinessException(
            code=ErrorCode.INVALID_INSTITUTION_CODE,
            message_key="errors.clinic.invalidInstitutionCode",
            status_code=400,
        )
    return normalized


def normalize_and_validate_field_settings_items(
    items: Sequence[UpdateFieldSettingItemDto],
) -> list[FieldSettingUpsertRow]:
    """驗證 20 欄白名單、管藥永選填與「隱藏不可設必填」嚴格防呆（對齊 01_03/D-01、02_01/D-08、TC-007）。"""
    seen: set[tuple[FieldSettingScope, str]] = set()
    normalized_rows: list[FieldSettingUpsertRow] = []

    for item in items:
        key = (item.scope, item.field_key)
        defn = MANAGED_FIELD_DEFINITION_MAP.get(key)
        if defn is None or key in seen:
            raise BusinessException(
                code=ErrorCode.FIELD_SETTING_RULE_VIOLATION,
                message_key="errors.clinic.fieldSettingRuleViolation",
                status_code=400,
                details={"fieldKey": item.field_key, "scope": item.scope.value},
            )
        seen.add(key)

        # 管制藥品使用執照永遠選填（不可設必填或必填角色，對齊 01_03/D-01、D-05）
        if defn.required_mode == FieldRequiredMode.ALWAYS_OPTIONAL and (
            item.is_required or len(item.required_roles) > 0
        ):
            raise BusinessException(
                code=ErrorCode.FIELD_SETTING_RULE_VIOLATION,
                message_key="errors.clinic.controlledDrugAlwaysOptional",
                status_code=400,
                details={"fieldKey": item.field_key},
            )

        # 一般 BOOLEAN 欄位不可傳入非空 required_roles
        if defn.required_mode == FieldRequiredMode.BOOLEAN and len(item.required_roles) > 0:
            raise BusinessException(
                code=ErrorCode.FIELD_SETTING_RULE_VIOLATION,
                message_key="errors.clinic.fieldSettingRuleViolation",
                status_code=400,
                details={"fieldKey": item.field_key},
            )

        # 嚴格防呆（對齊 02_01/D-08、TC-007）：隱藏欄位不可同時設必填或必填角色（前端切隱藏已自動關閉必填，直打 API 矛盾組合嚴格回 400）
        if not item.is_visible:
            if item.is_required or len(item.required_roles) > 0:
                raise BusinessException(
                    code=ErrorCode.FIELD_SETTING_RULE_VIOLATION,
                    message_key="errors.clinic.hiddenFieldCannotBeRequired",
                    status_code=400,
                    details={"fieldKey": item.field_key, "scope": item.scope.value},
                )
            normalized_rows.append(
                FieldSettingUpsertRow(
                    scope=item.scope,
                    field_key=item.field_key,
                    is_visible=False,
                    is_required=False,
                    required_roles=[],
                )
            )
            continue

        if defn.required_mode == FieldRequiredMode.BY_ROLE:
            # 醫事人員執業執照字號僅透過 required_roles 控制必填，is_required 固定 False
            unique_roles = sorted(
                {ClinicRole(role).value for role in item.required_roles},
            )
            normalized_rows.append(
                FieldSettingUpsertRow(
                    scope=item.scope,
                    field_key=item.field_key,
                    is_visible=True,
                    is_required=False,
                    required_roles=unique_roles,
                )
            )
        elif defn.required_mode == FieldRequiredMode.ALWAYS_OPTIONAL:
            normalized_rows.append(
                FieldSettingUpsertRow(
                    scope=item.scope,
                    field_key=item.field_key,
                    is_visible=True,
                    is_required=False,
                    required_roles=[],
                )
            )
        else:
            normalized_rows.append(
                FieldSettingUpsertRow(
                    scope=item.scope,
                    field_key=item.field_key,
                    is_visible=True,
                    is_required=item.is_required,
                    required_roles=[],
                )
            )

    return normalized_rows


def _profile_audit_snapshot(clinic: ClinicModel) -> dict[str, object]:
    return {
        "name": clinic.name,
        "address": clinic.address,
        "phone": clinic.phone,
        "defaultLocale": clinic.default_locale,
        "responsibleDoctorName": clinic.responsible_doctor_name,
        "institutionCode": clinic.institution_code,
        "specialty": clinic.specialty,
        "practiceLicenseNumber": clinic.practice_license_number,
    }


def _field_settings_audit_snapshot(
    dto: ClinicFieldSettingsResponseDto,
) -> dict[str, object]:
    return {
        "clinicFields": [item.model_dump(mode="json", by_alias=True) for item in dto.clinic_fields],
        "staffFields": [item.model_dump(mode="json", by_alias=True) for item in dto.staff_fields],
        "patientFields": [
            item.model_dump(mode="json", by_alias=True) for item in dto.patient_fields
        ],
    }


class ClinicCommandService:
    """clinic Boundary 內部寫入規則與狀態操作服務（僅供本模組 CommandUseCase 呼叫）。"""

    def __init__(
        self,
        clinic_repository: ClinicRepository,
        clinic_field_setting_repository: ClinicFieldSettingRepository,
    ) -> None:
        self._clinic_repository = clinic_repository
        self._field_setting_repository = clinic_field_setting_repository

    async def lock_clinic_for_update(
        self,
        session: AsyncSession,
        clinic_id: UUID,
    ) -> ClinicSummaryDto:
        """執行 SELECT ... FROM clinics WHERE id = :clinic_id FOR UPDATE 取得診所排他行鎖（對齊 D-06）。"""
        clinic = await self._clinic_repository.get_by_id_for_update(session, clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return ClinicSummaryDto(
            id=clinic.id,
            name=clinic.name,
            default_locale=Locale(clinic.default_locale),
            allow_password_login=clinic.allow_password_login,
            allow_badge_login=clinic.allow_badge_login,
            outpatient_workflow_mode=OutpatientWorkflowMode(clinic.outpatient_workflow_mode),
            allow_doctor_edit_vital_signs=clinic.allow_doctor_edit_vital_signs,
        )

    def normalize_and_validate_profile(
        self, payload: UpdateClinicProfileRequestDto
    ) -> NormalizedClinicProfile:
        """驗證核心 4 欄非空、醫事機構代碼 10 碼英數字與其餘擴充欄長度上限（對齊 D-02、D-04）。"""
        name = payload.name.strip()
        address = payload.address.strip()
        phone = payload.phone.strip()
        if not name or not address or not phone:
            raise BusinessException(
                code=ErrorCode.VALIDATION_ERROR,
                message_key="errors.common.validationFailed",
                status_code=400,
            )

        return NormalizedClinicProfile(
            name=name,
            address=address,
            phone=phone,
            default_locale=payload.default_locale,
            responsible_doctor_name=_clean_optional_text(
                payload.responsible_doctor_name, max_length=120
            ),
            institution_code=normalize_and_validate_institution_code(payload.institution_code),
            specialty=_clean_optional_text(payload.specialty, max_length=120),
            practice_license_number=_clean_optional_text(
                payload.practice_license_number, max_length=100
            ),
        )

    async def update_clinic_profile(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized: NormalizedClinicProfile,
    ) -> tuple[ClinicProfileResponseDto, dict[str, object], dict[str, object]]:
        """依現行診所端欄位規則檢核擴充欄後更新 clinics 主檔，回傳 (dto, before_data, after_data)。"""
        clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        setting_rows = await self._field_setting_repository.list_by_clinic(
            session, clinic_id=clinic_id, scope=FieldSettingScope.CLINIC
        )
        field_settings_dto = build_field_settings_dto(setting_rows)
        missing = evaluate_missing_required_fields(
            field_settings_dto.clinic_fields,
            normalized.extension_values_map(),
        )
        if missing:
            raise BusinessException(
                code=ErrorCode.REQUIRED_FIELD_MISSING,
                message_key="errors.clinic.requiredFieldMissing",
                status_code=400,
                details={"missingFields": missing},
            )

        before_data = _profile_audit_snapshot(clinic)
        updated = await self._clinic_repository.update_profile(
            session,
            clinic=clinic,
            name=normalized.name,
            address=normalized.address,
            phone=normalized.phone,
            default_locale=normalized.default_locale.value,
            responsible_doctor_name=normalized.responsible_doctor_name,
            institution_code=normalized.institution_code,
            specialty=normalized.specialty,
            practice_license_number=normalized.practice_license_number,
        )
        after_data = _profile_audit_snapshot(updated)
        return (
            to_clinic_profile_dto(updated, field_settings_dto.clinic_fields),
            before_data,
            after_data,
        )

    async def update_field_settings(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        rows: Sequence[FieldSettingUpsertRow],
    ) -> tuple[ClinicFieldSettingsResponseDto, dict[str, object], dict[str, object]]:
        """整批更新預置擴充欄位規則，回傳 (dto, before_data, after_data)。"""
        existing_rows = await self._field_setting_repository.list_by_clinic(
            session, clinic_id=clinic_id
        )
        before_dto = build_field_settings_dto(existing_rows)
        before_data = _field_settings_audit_snapshot(before_dto)

        updated_rows = await self._field_setting_repository.upsert_many(
            session, clinic_id=clinic_id, rows=rows
        )
        after_dto = build_field_settings_dto(updated_rows)
        after_data = _field_settings_audit_snapshot(after_dto)
        return after_dto, before_data, after_data

    async def validate_and_update_policies(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        allow_password_login: bool,
        allow_badge_login: bool,
        active_badged_owner_count: int,
        outpatient_workflow_mode: OutpatientWorkflowMode | None = None,
        allow_doctor_edit_vital_signs: bool | None = None,
    ) -> tuple[ClinicPolicySnapshotDto, dict[str, object], dict[str, object]]:
        """驗證 E3 / E4 並更新診所高權限政策開關（呼叫前須已由 LockClinicUseCase 取得行鎖）。"""
        # E3：兩種登入方式不可同時關閉
        if not allow_password_login and not allow_badge_login:
            raise BusinessException(
                code=ErrorCode.AT_LEAST_ONE_LOGIN_METHOD_REQUIRED,
                message_key="errors.clinic.atLeastOneLoginMethodRequired",
                status_code=400,
            )

        # E4：關閉帳密登入前，全診所必須至少 1 位有效且已綁員工卡之診所負責人
        if not allow_password_login and active_badged_owner_count < 1:
            raise BusinessException(
                code=ErrorCode.OWNER_BADGE_REQUIRED_BEFORE_DISABLE_PASSWORD,
                message_key="errors.clinic.ownerBadgeRequiredBeforeDisablePassword",
                status_code=400,
            )

        clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        before_data: dict[str, object] = {
            "allowPasswordLogin": clinic.allow_password_login,
            "allowBadgeLogin": clinic.allow_badge_login,
            "outpatientWorkflowMode": clinic.outpatient_workflow_mode,
            "allowDoctorEditVitalSigns": clinic.allow_doctor_edit_vital_signs,
        }
        next_workflow_mode = (
            outpatient_workflow_mode.value
            if outpatient_workflow_mode is not None
            else clinic.outpatient_workflow_mode
        )
        next_allow_doctor_edit_vitals = (
            allow_doctor_edit_vital_signs
            if allow_doctor_edit_vital_signs is not None
            else clinic.allow_doctor_edit_vital_signs
        )
        updated = await self._clinic_repository.update_policies(
            session,
            clinic=clinic,
            allow_password_login=allow_password_login,
            allow_badge_login=allow_badge_login,
            outpatient_workflow_mode=next_workflow_mode,
            allow_doctor_edit_vital_signs=next_allow_doctor_edit_vitals,
        )
        after_data: dict[str, object] = {
            "allowPasswordLogin": updated.allow_password_login,
            "allowBadgeLogin": updated.allow_badge_login,
            "outpatientWorkflowMode": updated.outpatient_workflow_mode,
            "allowDoctorEditVitalSigns": updated.allow_doctor_edit_vital_signs,
        }
        snapshot = ClinicPolicySnapshotDto(
            id=updated.id,
            allow_password_login=updated.allow_password_login,
            allow_badge_login=updated.allow_badge_login,
            outpatient_workflow_mode=OutpatientWorkflowMode(updated.outpatient_workflow_mode),
            allow_doctor_edit_vital_signs=updated.allow_doctor_edit_vital_signs,
            updated_at=updated.updated_at,
        )
        return snapshot, before_data, after_data
