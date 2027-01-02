from collections.abc import Sequence
from datetime import date
from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.registration.dto.registration_dto import RegistrationListResponseDto
from medhub_api.modules.registration.enums.registration_enums import RegistrationStatus
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
    validate_registration_date_range,
)


class ListRegistrationsQueryUseCase:
    """掛號清單／停診待改約聯絡清單查詢流程（對齊 02_03 API #4、D-02、D-05、D-10、D-11）。"""

    def __init__(self, registration_query_service: RegistrationQueryService) -> None:
        self._registration_query_service = registration_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        session_id: UUID | None = None,
        patient_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        raw_statuses: Sequence[str] | None = None,
        keyword: str | None = None,
    ) -> RegistrationListResponseDto:
        # 1. 防衛性檢查診所歸屬；若同時傳 startDate/endDate 驗證不超過 90 天防呆；解析多選狀態與正規化 keyword
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        if start_date is not None and end_date is not None:
            validate_registration_date_range(start_date, end_date)

        parsed_statuses: list[RegistrationStatus] = []
        if raw_statuses:
            for entry in raw_statuses:
                for token in entry.split(","):
                    cleaned_token = token.strip()
                    if not cleaned_token:
                        continue
                    try:
                        parsed_statuses.append(RegistrationStatus(cleaned_token))
                    except ValueError as exc:
                        raise BusinessException(
                            code=ErrorCode.VALIDATION_ERROR,
                            message_key="errors.common.validationFailed",
                            status_code=400,
                            details={"field": "status", "value": cleaned_token},
                        ) from exc

        clean_keyword = keyword.strip() if keyword is not None else None
        if clean_keyword == "":
            clean_keyword = None

        # 2. 委由 RegistrationQueryService 完成防窺摘要、初／複診批次策略、動態／鎖定主診與固定排序組裝
        return await self._registration_query_service.list_registrations(
            clinic_id=auth_context.clinic_id,
            session_id=session_id,
            patient_id=patient_id,
            start_date=start_date,
            end_date=end_date,
            statuses=parsed_statuses or None,
            keyword=clean_keyword,
        )
