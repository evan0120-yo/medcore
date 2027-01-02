"""初診／複診判定策略邊界（Strategy Boundary，對齊 02_03/D-05、TC-038）。

架構導讀與跨期擴充理由（供後續工程師與 AI 掃碼快速掌握邊界意圖）：
1. 為什麼要將初診／複診判定切出為獨立的 `VisitTypeClassifierPolicy`？
   - Phase 1（單一診所）採「全院口徑」：只要病人在本診所曾有任一筆 `status = 'COMPLETED'` 的已完成看診紀錄，
     未結案的新掛號即自動判為 `複診（RETURN_VISIT）`，否則為 `初診（FIRST_VISIT）`；曾退掛（`CANCELLED`）或
     未到（`NO_SHOW`）因未實際完診，一律仍判初診（TC-038）。
   - 為防止歷史統計漂移，掛號於未來 PRD 03/05 結案轉為 `COMPLETED` 當下會把結果鎖存於 `visit_type_snapshot`；
     凡已鎖存快照之紀錄一律直接讀取快照（確保病人第一次就診歷史回查永遠維持「初診」），未結案者則動態重算
     （確保同時預約週一與週五，週一看完後週五自動轉亮「複診」）。
   - 進入 Phase 3（小醫院外圍系統／大型醫院）後，醫院實務存在「分科初診（依 `department_id` 分別計算）」、
     「逾 N 年未回診重算初診」與「健檢／自費特診獨立口徑」等差異，因此 `VisitTypeContext` 已預先保留
     `department_id`、`room_id`、`practitioner_id` 插槽，未來僅須替換本策略類別即可零重寫擴充。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.registration.enums.registration_enums import VisitType
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)


@dataclass(frozen=True, slots=True)
class VisitTypeContext:
    """初／複診判定脈絡（預留 department_id 供 Phase 3 大醫院分科初診策略使用，對齊 02_03/D-05）。"""

    clinic_id: UUID
    patient_id: UUID
    session_id: UUID
    room_id: UUID
    practitioner_id: UUID
    existing_snapshot: VisitType | None = None
    department_id: UUID | None = None
    exclude_registration_id: UUID | None = None


class VisitTypeClassifierPolicy(Protocol):
    """初診／複診判定策略介面（Phase 3 可替換為分科初診或逾 N 年重算策略，對齊 02_03/D-05）。"""

    async def classify(
        self,
        session: AsyncSession,
        context: VisitTypeContext,
    ) -> VisitType: ...

    async def classify_batch(
        self,
        session: AsyncSession,
        contexts: Sequence[VisitTypeContext],
    ) -> list[VisitType]: ...


class ClinicWideCompletedVisitPolicy:
    """Phase 1 預設初／複診判定策略：已鎖存快照直讀快照，未結案者依本診所有無 COMPLETED 紀錄動態判定（TC-038）。"""

    def __init__(self, registration_repository: RegistrationRepository) -> None:
        self._registration_repository = registration_repository

    async def classify(
        self,
        session: AsyncSession,
        context: VisitTypeContext,
    ) -> VisitType:
        if context.existing_snapshot is not None:
            return context.existing_snapshot
        completed_ids = await self._registration_repository.get_completed_patient_ids(
            session,
            clinic_id=context.clinic_id,
            patient_ids=[context.patient_id],
            exclude_registration_id=context.exclude_registration_id,
        )
        return (
            VisitType.RETURN_VISIT if context.patient_id in completed_ids else VisitType.FIRST_VISIT
        )

    async def classify_batch(
        self,
        session: AsyncSession,
        contexts: Sequence[VisitTypeContext],
    ) -> list[VisitType]:
        if not contexts:
            return []

        # 僅針對尚未鎖存 visit_type_snapshot 之紀錄批次查詢本診所 COMPLETED 歷史，避免 N+1 查詢
        pending_patient_ids_by_clinic: dict[UUID, set[UUID]] = {}
        for ctx in contexts:
            if ctx.existing_snapshot is None and ctx.exclude_registration_id is None:
                pending_patient_ids_by_clinic.setdefault(ctx.clinic_id, set()).add(ctx.patient_id)

        completed_by_clinic: dict[UUID, set[UUID]] = {}
        for clinic_id, patient_ids in pending_patient_ids_by_clinic.items():
            completed_by_clinic[
                clinic_id
            ] = await self._registration_repository.get_completed_patient_ids(
                session,
                clinic_id=clinic_id,
                patient_ids=list(patient_ids),
            )

        results: list[VisitType] = []
        for ctx in contexts:
            if ctx.existing_snapshot is not None:
                results.append(ctx.existing_snapshot)
            elif ctx.exclude_registration_id is not None:
                results.append(await self.classify(session, ctx))
            else:
                completed_set = completed_by_clinic.get(ctx.clinic_id, set())
                results.append(
                    VisitType.RETURN_VISIT
                    if ctx.patient_id in completed_set
                    else VisitType.FIRST_VISIT
                )
        return results
