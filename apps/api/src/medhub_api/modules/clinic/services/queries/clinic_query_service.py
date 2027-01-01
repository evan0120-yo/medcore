from collections.abc import Iterable, Mapping
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.clinic.dto.clinic_settings_dto import (
    ClinicFieldSettingsResponseDto,
    ClinicProfileResponseDto,
    FieldSettingItemDto,
)
from medhub_api.modules.clinic.dto.clinic_summary_dto import (
    ClinicPolicySnapshotDto,
    ClinicSummaryDto,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    LOCKED_CLINIC_FIELDS,
    LOCKED_PATIENT_FIELDS,
    LOCKED_STAFF_FIELDS,
    MANAGED_FIELD_DEFINITIONS,
    FieldRequiredMode,
    FieldSettingScope,
)
from medhub_api.modules.clinic.enums.outpatient_workflow_mode import OutpatientWorkflowMode
from medhub_api.modules.clinic.models.clinic_field_setting_model import ClinicFieldSettingModel
from medhub_api.modules.clinic.models.clinic_model import ClinicModel
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository


def _to_summary_dto(model: ClinicModel) -> ClinicSummaryDto:
    return ClinicSummaryDto(
        id=model.id,
        name=model.name,
        default_locale=Locale(model.default_locale),
        allow_password_login=model.allow_password_login,
        allow_badge_login=model.allow_badge_login,
        outpatient_workflow_mode=OutpatientWorkflowMode(model.outpatient_workflow_mode),
        allow_doctor_edit_vital_signs=model.allow_doctor_edit_vital_signs,
    )


def build_field_settings_dto(
    rows: Iterable[ClinicFieldSettingModel],
) -> ClinicFieldSettingsResponseDto:
    """依固定 20 欄白名單組裝欄位規則回應（資料庫缺列時自動依定義補齊預設值，對齊 01_03/D-01、02_01/D-08）。"""
    row_map: dict[tuple[str, str], ClinicFieldSettingModel] = {
        (row.scope, row.field_key): row for row in rows
    }
    clinic_fields: list[FieldSettingItemDto] = []
    staff_fields: list[FieldSettingItemDto] = []
    patient_fields: list[FieldSettingItemDto] = []

    for defn in MANAGED_FIELD_DEFINITIONS:
        stored = row_map.get((defn.scope.value, defn.field_key))
        if stored is not None:
            is_visible = stored.is_visible
            is_required = stored.is_required if is_visible else False
            parsed_roles = (
                [ClinicRole(role) for role in stored.required_roles] if is_visible else []
            )
        else:
            is_visible = True
            is_required = defn.default_is_required
            parsed_roles = []

        # 防呆收斂：永遠選填與依角色必填模式維持明確語意
        if defn.required_mode == FieldRequiredMode.ALWAYS_OPTIONAL:
            is_required = False
            parsed_roles = []
        elif defn.required_mode == FieldRequiredMode.BY_ROLE:
            is_required = False
        else:
            parsed_roles = []

        item = FieldSettingItemDto(
            scope=defn.scope,
            field_key=defn.field_key,
            is_visible=is_visible,
            is_required=is_required,
            required_roles=parsed_roles,
            required_mode=defn.required_mode,
        )
        if defn.scope == FieldSettingScope.CLINIC:
            clinic_fields.append(item)
        elif defn.scope == FieldSettingScope.STAFF:
            staff_fields.append(item)
        else:
            patient_fields.append(item)

    return ClinicFieldSettingsResponseDto(
        locked_clinic_fields=list(LOCKED_CLINIC_FIELDS),
        locked_staff_fields=list(LOCKED_STAFF_FIELDS),
        locked_patient_fields=list(LOCKED_PATIENT_FIELDS),
        clinic_fields=clinic_fields,
        staff_fields=staff_fields,
        patient_fields=patient_fields,
    )


def evaluate_missing_required_fields(
    rules: Iterable[FieldSettingItemDto],
    values: Mapping[str, str | None],
    *,
    roles: Iterable[ClinicRole] | None = None,
) -> list[str]:
    """依據現行欄位規則引擎檢核必填擴充欄位，回傳缺漏之 field_key 清單（對齊 01_03/D-05）。"""
    role_set: set[ClinicRole] = set(roles) if roles is not None else set()
    missing: list[str] = []

    for rule in rules:
        if not rule.is_visible:
            continue
        if rule.required_mode == FieldRequiredMode.ALWAYS_OPTIONAL:
            continue

        must_fill = False
        if rule.required_mode == FieldRequiredMode.BY_ROLE:
            must_fill = bool(role_set.intersection(rule.required_roles))
        else:
            must_fill = rule.is_required

        if not must_fill:
            continue

        raw_value = values.get(rule.field_key)
        if raw_value is None or not raw_value.strip():
            missing.append(rule.field_key)

    return missing


def to_clinic_profile_dto(
    clinic: ClinicModel,
    clinic_field_settings: list[FieldSettingItemDto],
) -> ClinicProfileResponseDto:
    return ClinicProfileResponseDto(
        id=clinic.id,
        name=clinic.name,
        address=clinic.address,
        phone=clinic.phone,
        default_locale=Locale(clinic.default_locale),
        responsible_doctor_name=clinic.responsible_doctor_name,
        institution_code=clinic.institution_code,
        specialty=clinic.specialty,
        practice_license_number=clinic.practice_license_number,
        field_settings=clinic_field_settings,
        updated_at=clinic.updated_at,
    )


class ClinicQueryService:
    """診所唯讀查詢服務：供本模組與 auth、platform、staff 跨 Boundary 安全查詢（對齊 01_02/D-19、01_03/D-01）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_repository: ClinicRepository,
        clinic_field_setting_repository: ClinicFieldSettingRepository | None = None,
    ) -> None:
        self._uow = uow
        self._clinic_repository = clinic_repository
        self._field_setting_repository = (
            clinic_field_setting_repository or ClinicFieldSettingRepository()
        )

    async def get_default_clinic(
        self,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicSummaryDto:
        """取得 Phase 1 預設單診所摘要；若尚未完成部署初始化則拋出 404。"""
        if session is not None:
            clinic = await self._clinic_repository.get_default_clinic(session)
        else:
            async with self._uow.read_session() as read_session:
                clinic = await self._clinic_repository.get_default_clinic(read_session)

        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return _to_summary_dto(clinic)

    async def get_by_id(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicSummaryDto | None:
        """依診所主鍵唯讀查詢摘要。"""
        if session is not None:
            clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        else:
            async with self._uow.read_session() as read_session:
                clinic = await self._clinic_repository.get_by_id(read_session, clinic_id)

        if clinic is None:
            return None
        return _to_summary_dto(clinic)

    async def get_clinic_profile(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicProfileResponseDto:
        """取得診所完整基本資料與診所端 4 欄規則（API #1）。"""
        if session is not None:
            return await self._load_clinic_profile(session, clinic_id)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_clinic_profile(read_session, clinic_id)

    async def _load_clinic_profile(
        self,
        session: AsyncSession,
        clinic_id: UUID,
    ) -> ClinicProfileResponseDto:
        clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        rows = await self._field_setting_repository.list_by_clinic(
            session, clinic_id=clinic_id, scope=FieldSettingScope.CLINIC
        )
        field_settings = build_field_settings_dto(rows)
        return to_clinic_profile_dto(clinic, field_settings.clinic_fields)

    async def get_field_settings(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicFieldSettingsResponseDto:
        """取得全診所 10 個預置擴充欄位規則與核心鎖定 7 欄清單（API #3、跨模組共用）。"""
        if session is not None:
            rows = await self._field_setting_repository.list_by_clinic(session, clinic_id=clinic_id)
        else:
            async with self._uow.read_session(clinic_id=clinic_id) as read_session:
                rows = await self._field_setting_repository.list_by_clinic(
                    read_session, clinic_id=clinic_id
                )
        return build_field_settings_dto(rows)

    async def get_policy_snapshot(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicPolicySnapshotDto:
        """供本模組政策查詢讀取診所登入政策與 updated_at（找不到拋 404）。"""
        if session is not None:
            clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        else:
            async with self._uow.read_session(clinic_id=clinic_id) as read_session:
                clinic = await self._clinic_repository.get_by_id(read_session, clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return ClinicPolicySnapshotDto(
            id=clinic.id,
            allow_password_login=clinic.allow_password_login,
            allow_badge_login=clinic.allow_badge_login,
            outpatient_workflow_mode=OutpatientWorkflowMode(clinic.outpatient_workflow_mode),
            allow_doctor_edit_vital_signs=clinic.allow_doctor_edit_vital_signs,
            updated_at=clinic.updated_at,
        )

    async def validate_values_against_rules(
        self,
        clinic_id: UUID,
        *,
        scope: FieldSettingScope,
        values: Mapping[str, str | None],
        roles: Iterable[ClinicRole] | None = None,
        session: AsyncSession | None = None,
    ) -> None:
        """跨 Boundary 共用驗證：依現行欄位規則檢核擴充欄位值，缺漏必填時拋 400 REQUIRED_FIELD_MISSING。"""
        settings_dto = await self.get_field_settings(clinic_id, session=session)
        if scope == FieldSettingScope.CLINIC:
            rules = settings_dto.clinic_fields
        elif scope == FieldSettingScope.STAFF:
            rules = settings_dto.staff_fields
        else:
            rules = settings_dto.patient_fields
        missing = evaluate_missing_required_fields(rules, values, roles=roles)
        if missing:
            raise BusinessException(
                code=ErrorCode.REQUIRED_FIELD_MISSING,
                message_key="errors.clinic.requiredFieldMissing",
                status_code=400,
                details={"missingFields": missing},
            )
