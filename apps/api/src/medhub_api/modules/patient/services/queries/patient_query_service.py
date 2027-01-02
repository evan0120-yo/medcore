from collections.abc import Iterable
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.clinic.dto.clinic_settings_dto import FieldSettingItemDto
from medhub_api.modules.patient.dto.patient_allergy_dto import (
    PatientAllergyDetailResponseDto,
    PatientAllergyItemDto,
    PatientAllergyLogDto,
)
from medhub_api.modules.patient.dto.patient_clinical_background_dto import (
    ExternalMedicationItemDto,
    PatientClinicalBackgroundResponseDto,
)
from medhub_api.modules.patient.dto.patient_dto import (
    PatientDetailResponseDto,
    PatientListResponseDto,
    PatientSummaryDto,
)
from medhub_api.modules.patient.enums.patient_enums import (
    AllergyCategory,
    AllergyItemStatus,
    AllergyLogActionType,
    AllergySeverity,
    AllergyStatus,
    ExternalMedicationSourceType,
    PatientGender,
    PatientIdType,
)
from medhub_api.modules.patient.models.patient_allergy_log_model import PatientAllergyLogModel
from medhub_api.modules.patient.models.patient_allergy_model import PatientAllergyModel
from medhub_api.modules.patient.models.patient_clinical_background_model import (
    PatientClinicalBackgroundModel,
)
from medhub_api.modules.patient.models.patient_external_medication_model import (
    PatientExternalMedicationModel,
)
from medhub_api.modules.patient.models.patient_model import PatientModel
from medhub_api.modules.patient.repositories.patient_allergy_repository import (
    PatientAllergyRepository,
)
from medhub_api.modules.patient.repositories.patient_clinical_background_repository import (
    PatientClinicalBackgroundRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository


def compute_has_clinical_alert(
    allergy_status: str,
    major_clinical_notes: str | None,
) -> bool:
    """計算防窺 ⚠️ 臨床警示布林（有過敏史或有重大臨床註記即為 True，絕不曝光明文，對齊 02_01/D-06）。"""
    if allergy_status == AllergyStatus.HAS_ALLERGY.value:
        return True
    return bool(major_clinical_notes and major_clinical_notes.strip())


def to_patient_summary_dto(model: PatientModel) -> PatientSummaryDto:
    """轉換病人清單摘要 DTO（嚴守防窺：不帶出任何過敏原或重大臨床註記明文）。"""
    return PatientSummaryDto(
        id=model.id,
        chart_no=model.chart_no,
        name=model.name,
        gender=PatientGender(model.gender),
        birth_date=model.birth_date,
        phone=model.phone,
        id_type=PatientIdType(model.id_type),
        id_number=model.id_number,
        has_clinical_alert=compute_has_clinical_alert(
            model.allergy_status, model.major_clinical_notes
        ),
        allergy_status=AllergyStatus(model.allergy_status),
        updated_at=model.updated_at,
    )


def to_patient_detail_dto(
    model: PatientModel,
    *,
    auth_context: AuthContext,
    field_settings: list[FieldSettingItemDto],
) -> PatientDetailResponseDto:
    """轉換單一病人行政詳情與能力顯隱旗標 DTO（嚴守防窺：絕不帶出過敏或重大註記明文）。"""
    perms = auth_context.permissions
    can_edit_allergies = Permission.ALLERGY_EDIT in perms
    can_view_allergies = Permission.ALLERGY_READ in perms or can_edit_allergies
    can_edit_clinical_background = Permission.CLINICAL_BACKGROUND_EDIT in perms
    can_view_clinical_background = (
        can_edit_clinical_background or Permission.ENCOUNTER_READ in perms
    )

    return PatientDetailResponseDto(
        id=model.id,
        chart_no=model.chart_no,
        name=model.name,
        gender=PatientGender(model.gender),
        birth_date=model.birth_date,
        phone=model.phone,
        address=model.address,
        id_type=PatientIdType(model.id_type),
        id_number=model.id_number,
        emergency_contact_name=model.emergency_contact_name,
        emergency_contact_relation=model.emergency_contact_relation,
        emergency_contact_phone=model.emergency_contact_phone,
        notes=model.notes,
        has_clinical_alert=compute_has_clinical_alert(
            model.allergy_status, model.major_clinical_notes
        ),
        allergy_status=AllergyStatus(model.allergy_status),
        can_view_allergies=can_view_allergies,
        can_edit_allergies=can_edit_allergies,
        can_view_clinical_background=can_view_clinical_background,
        can_edit_clinical_background=can_edit_clinical_background,
        field_settings=field_settings,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def to_external_medication_dto(model: PatientExternalMedicationModel) -> ExternalMedicationItemDto:
    return ExternalMedicationItemDto(
        id=model.id,
        source_institution_name=model.source_institution_name,
        medication_text=model.medication_text,
        dosage_note=model.dosage_note,
        source_type=ExternalMedicationSourceType(model.source_type),
        is_active=model.is_active,
        updated_by_name=model.updated_by_name,
        updated_at=model.updated_at,
    )


def to_clinical_background_dto(
    *,
    patient_id: UUID,
    background: PatientClinicalBackgroundModel | None,
    medications: Iterable[PatientExternalMedicationModel],
    field_settings: list[FieldSettingItemDto],
) -> PatientClinicalBackgroundResponseDto:
    return PatientClinicalBackgroundResponseDto(
        patient_id=patient_id,
        past_medical_history=background.past_medical_history if background else None,
        surgical_history=background.surgical_history if background else None,
        family_social_history=background.family_social_history if background else None,
        special_notes=background.special_notes if background else None,
        external_medications=[to_external_medication_dto(item) for item in medications],
        updated_by_name=background.updated_by_name if background else None,
        updated_at=background.updated_at if background else None,
        field_settings=field_settings,
    )


def to_allergy_item_dto(model: PatientAllergyModel) -> PatientAllergyItemDto:
    return PatientAllergyItemDto(
        id=model.id,
        substance=model.substance,
        category=AllergyCategory(model.category),
        reaction=model.reaction,
        severity=AllergySeverity(model.severity),
        note=model.note,
        status=AllergyItemStatus(model.status),
        created_by_name=model.created_by_name,
        removed_by_name=model.removed_by_name,
        removed_at=model.removed_at,
        removal_reason=model.removal_reason,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def to_allergy_log_dto(model: PatientAllergyLogModel) -> PatientAllergyLogDto:
    return PatientAllergyLogDto(
        id=model.id,
        actor_user_id=model.actor_user_id,
        actor_display_name=model.actor_display_name,
        action_type=AllergyLogActionType(model.action_type),
        before_snapshot=model.before_snapshot,
        after_snapshot=model.after_snapshot,
        created_at=model.created_at,
    )


def to_allergy_detail_dto(
    *,
    patient: PatientModel,
    items: Iterable[PatientAllergyModel],
    logs: Iterable[PatientAllergyLogModel],
    can_edit: bool,
) -> PatientAllergyDetailResponseDto:
    active_items: list[PatientAllergyItemDto] = []
    removed_items: list[PatientAllergyItemDto] = []
    for item in items:
        dto = to_allergy_item_dto(item)
        if dto.status == AllergyItemStatus.ACTIVE:
            active_items.append(dto)
        else:
            removed_items.append(dto)

    return PatientAllergyDetailResponseDto(
        patient_id=patient.id,
        allergy_status=AllergyStatus(patient.allergy_status),
        major_clinical_notes=patient.major_clinical_notes,
        has_clinical_alert=compute_has_clinical_alert(
            patient.allergy_status, patient.major_clinical_notes
        ),
        active_items=active_items,
        removed_items=removed_items,
        logs=[to_allergy_log_dto(log) for log in logs],
        updated_by_name=patient.allergy_updated_by_name,
        updated_at=patient.allergy_updated_at,
        can_edit=can_edit,
    )


class PatientQueryService:
    """病人唯讀查詢服務：供本模組與未來掛號／看診／醫囑／藥局／FHIR 跨 Boundary 安全查詢（對齊 02_01/D-01）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        patient_repository: PatientRepository,
        clinical_background_repository: PatientClinicalBackgroundRepository,
        allergy_repository: PatientAllergyRepository,
    ) -> None:
        self._uow = uow
        self._patient_repository = patient_repository
        self._clinical_background_repository = clinical_background_repository
        self._allergy_repository = allergy_repository

    async def list_patients(
        self,
        *,
        clinic_id: UUID,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
        session: AsyncSession | None = None,
    ) -> PatientListResponseDto:
        """五條件模糊快查與分頁列表（姓名、電話、證件號、生日、病歷號，對齊 02_01/D-10）。"""
        safe_page = max(1, page)
        safe_page_size = max(1, min(100, page_size))
        cleaned_keyword = keyword.strip() if keyword is not None else None
        if cleaned_keyword == "":
            cleaned_keyword = None

        if session is not None:
            rows, total = await self._patient_repository.list_paginated(
                session,
                clinic_id=clinic_id,
                keyword=cleaned_keyword,
                page=safe_page,
                page_size=safe_page_size,
            )
        else:
            async with self._uow.read_session(clinic_id=clinic_id) as read_session:
                rows, total = await self._patient_repository.list_paginated(
                    read_session,
                    clinic_id=clinic_id,
                    keyword=cleaned_keyword,
                    page=safe_page,
                    page_size=safe_page_size,
                )

        return PatientListResponseDto(
            items=[to_patient_summary_dto(row) for row in rows],
            total=total,
            page=safe_page,
            page_size=safe_page_size,
        )

    async def get_patient_by_id(
        self,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        auth_context: AuthContext,
        field_settings: list[FieldSettingItemDto],
        session: AsyncSession | None = None,
    ) -> PatientDetailResponseDto:
        """查詢單一病人行政詳情與防窺摘要（跨診所或查無一律拋 404 RESOURCE_NOT_FOUND）。"""
        if session is not None:
            patient = await self._patient_repository.get_by_id(
                session, clinic_id=clinic_id, patient_id=patient_id
            )
        else:
            async with self._uow.read_session(clinic_id=clinic_id) as read_session:
                patient = await self._patient_repository.get_by_id(
                    read_session, clinic_id=clinic_id, patient_id=patient_id
                )

        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return to_patient_detail_dto(
            patient, auth_context=auth_context, field_settings=field_settings
        )

    async def get_patient_summary_by_id(
        self,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        session: AsyncSession | None = None,
    ) -> PatientSummaryDto:
        """供跨 Boundary（02_03 掛號／02_04 候診）查詢單一病人行政摘要與防窺布林（查無拋 404）。"""
        if session is not None:
            patient = await self._patient_repository.get_by_id(
                session, clinic_id=clinic_id, patient_id=patient_id
            )
        else:
            async with self._uow.read_session(clinic_id=clinic_id) as read_session:
                patient = await self._patient_repository.get_by_id(
                    read_session, clinic_id=clinic_id, patient_id=patient_id
                )

        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return to_patient_summary_dto(patient)

    async def list_patient_summaries_by_ids(
        self,
        *,
        clinic_id: UUID,
        patient_ids: Iterable[UUID],
        session: AsyncSession | None = None,
    ) -> dict[UUID, PatientSummaryDto]:
        """批次查詢本診所多筆病人防窺行政摘要（嚴禁回傳任何過敏原或重大註記明文，對齊 02_03/D-10）。"""
        id_list = list(set(patient_ids))
        if not id_list:
            return {}
        if session is not None:
            models = await self._patient_repository.list_by_ids(
                session, clinic_id=clinic_id, patient_ids=id_list
            )
            return {pid: to_patient_summary_dto(model) for pid, model in models.items()}
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            models = await self._patient_repository.list_by_ids(
                read_session, clinic_id=clinic_id, patient_ids=id_list
            )
            return {pid: to_patient_summary_dto(model) for pid, model in models.items()}

    async def search_patient_ids_by_keyword(
        self,
        *,
        clinic_id: UUID,
        keyword: str,
        session: AsyncSession | None = None,
    ) -> list[UUID]:
        """跨 Boundary 依姓名／病歷號／電話模糊搜尋病人 ID 清單（供 02_03 掛號清單篩選）。"""
        if session is not None:
            return await self._patient_repository.find_ids_matching_keyword(
                session, clinic_id=clinic_id, keyword=keyword
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._patient_repository.find_ids_matching_keyword(
                read_session, clinic_id=clinic_id, keyword=keyword
            )

    async def get_clinical_background(
        self,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        field_settings: list[FieldSettingItemDto],
        session: AsyncSession | None = None,
    ) -> PatientClinicalBackgroundResponseDto:
        """查詢單一病人之初診健康背景 4 文本欄與本院正規化他院用藥清單（查無病人拋 404）。"""
        if session is not None:
            return await self._load_clinical_background(
                session,
                clinic_id=clinic_id,
                patient_id=patient_id,
                field_settings=field_settings,
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_clinical_background(
                read_session,
                clinic_id=clinic_id,
                patient_id=patient_id,
                field_settings=field_settings,
            )

    async def _load_clinical_background(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        field_settings: list[FieldSettingItemDto],
    ) -> PatientClinicalBackgroundResponseDto:
        patient = await self._patient_repository.get_by_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        background = await self._clinical_background_repository.get_background_by_patient_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        medications = await self._clinical_background_repository.list_external_medications(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        return to_clinical_background_dto(
            patient_id=patient.id,
            background=background,
            medications=medications,
            field_settings=field_settings,
        )

    async def get_allergy_detail(
        self,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        can_edit: bool,
        session: AsyncSession | None = None,
    ) -> PatientAllergyDetailResponseDto:
        """點擊防窺 ⚠️ 展開過敏史三態、有效／軟解除過敏項目與專屬留痕時間軸（查無病人拋 404）。"""
        if session is not None:
            return await self._load_allergy_detail(
                session, clinic_id=clinic_id, patient_id=patient_id, can_edit=can_edit
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_allergy_detail(
                read_session, clinic_id=clinic_id, patient_id=patient_id, can_edit=can_edit
            )

    async def _load_allergy_detail(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        can_edit: bool,
    ) -> PatientAllergyDetailResponseDto:
        patient = await self._patient_repository.get_by_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        items = await self._allergy_repository.list_items_by_patient(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        logs = await self._allergy_repository.list_logs_by_patient(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        return to_allergy_detail_dto(
            patient=patient,
            items=items,
            logs=logs,
            can_edit=can_edit,
        )
