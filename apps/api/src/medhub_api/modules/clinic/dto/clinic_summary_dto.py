from datetime import datetime
from uuid import UUID

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.locale import Locale
from medhub_api.modules.clinic.enums.outpatient_workflow_mode import OutpatientWorkflowMode


class ClinicSummaryDto(BaseDto):
    """診所公開與登入政策摘要 DTO（供跨 Boundary 唯讀查詢使用）。"""

    id: UUID
    name: str
    default_locale: Locale
    allow_password_login: bool
    allow_badge_login: bool
    outpatient_workflow_mode: OutpatientWorkflowMode = OutpatientWorkflowMode.STRICT_SEPARATED
    allow_doctor_edit_vital_signs: bool = False


class ClinicPolicySnapshotDto(BaseDto):
    """診所高權限政策與最後更新時間快照 DTO（供本模組 UseCase 使用，避免暴露 ORM Model）。"""

    id: UUID
    allow_password_login: bool
    allow_badge_login: bool
    outpatient_workflow_mode: OutpatientWorkflowMode
    allow_doctor_edit_vital_signs: bool
    updated_at: datetime
