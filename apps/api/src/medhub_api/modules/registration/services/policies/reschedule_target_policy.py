"""單筆改掛／停診改約目標診次與醫師資格檢核策略邊界（Strategy Boundary，對齊 02_03/D-04）。

架構導讀與跨期擴充理由（供後續工程師與 AI 掃碼快速掌握邊界意圖）：
1. 為什麼要把「改掛目標資格驗證」抽離成獨立策略 `RescheduleTargetPolicy`？
   - Phase 1（台灣一般基層診所）重視櫃檯靈活調度：只要目標診次狀態為 `OPEN`，預設允許改掛給同院任一
     當日其他醫師或他日門診，最快幫停診或臨時換診的病患安插看診。
   - 進入 Phase 2（多診所上雲／醫美與專科自費診所）後，許多醫美診所或指定名醫門診嚴格不願隨意幫病患
     換醫師（可能引發醫療糾紛或療程主責斷鏈），需要在診所後台提供政策開關，例如：
     - `ALLOW_ANY_OPEN_SESSION`（預設：允許改掛同院任一 OPEN 診次，含他醫）
     - `SAME_PRACTITIONER_ONLY`（僅限改約同一主診人員之其他 OPEN 診次）
     - `REQUIRE_CONFIRM_CROSS_PRACTITIONER`（跨主診改掛時強制回 409 要求櫃檯二次確認）
   - 預先切出 `RescheduleTargetPolicy` 並傳入完整 `source_session` 與 `target_session`，讓 Phase 2
     只需抽換策略類別即可生效，核心 `RescheduleRegistrationUseCase` 與資料庫結構零改寫。
"""

from dataclasses import dataclass
from typing import Protocol

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionDto
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus


@dataclass(frozen=True, slots=True)
class RescheduleTargetContext:
    """改掛目標驗證脈絡（預留來源與目標主診資訊供 Phase 2 醫美指定醫師策略比對）。"""

    source_session: ClinicSessionDto
    target_session: ClinicSessionDto


class RescheduleTargetPolicy(Protocol):
    """單筆改掛目標診次／醫師資格檢核策略介面（Phase 2 可依院方後台設定抽換，對齊 02_03/D-04）。"""

    def validate_target(self, context: RescheduleTargetContext) -> None: ...


class AllowAnyOpenSessionReschedulePolicy:
    """Phase 1 預設改掛策略：只要目標診次狀態為 OPEN 即可改掛（允許同院當日／他日跨醫師轉掛，對齊 02_03/D-04）。

    Phase 2 擴充點：
    - 醫美／指定名醫診所可新增 `SamePractitionerOnlyReschedulePolicy` 比對
      `context.source_session.practitioner_id == context.target_session.practitioner_id`。
    """

    def validate_target(self, context: RescheduleTargetContext) -> None:
        if context.target_session.status != SessionStatus.OPEN:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_SESSION_NOT_OPEN,
                message_key="errors.registration.sessionNotOpen",
                status_code=409,
            )
