from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.clinic.enums.clinic_field_enums import (
    MANAGED_FIELD_DEFINITIONS,
    FieldSettingScope,
)
from medhub_api.modules.clinic.models.clinic_field_setting_model import ClinicFieldSettingModel


@dataclass(frozen=True, slots=True)
class FieldSettingUpsertRow:
    """Repository 寫入用之單筆正規化欄位規則。"""

    scope: FieldSettingScope
    field_key: str
    is_visible: bool
    is_required: bool
    required_roles: list[str]


class ClinicFieldSettingRepository:
    """clinic_field_settings 表純存取層（不含業務邏輯、不自行 commit）。"""

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        scope: FieldSettingScope | None = None,
    ) -> list[ClinicFieldSettingModel]:
        stmt = select(ClinicFieldSettingModel).where(ClinicFieldSettingModel.clinic_id == clinic_id)
        if scope is not None:
            stmt = stmt.where(ClinicFieldSettingModel.scope == scope.value)
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def ensure_defaults_for_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[ClinicFieldSettingModel]:
        """冪等補齊指定診所缺漏之預設 20 列欄位規則（CLINIC 4 + STAFF 6 + PATIENT 10，phone/address 預設必填）。"""
        existing_rows = await self.list_by_clinic(session, clinic_id=clinic_id)
        existing_keys = {(row.scope, row.field_key) for row in existing_rows}
        created: list[ClinicFieldSettingModel] = []
        for defn in MANAGED_FIELD_DEFINITIONS:
            key = (defn.scope.value, defn.field_key)
            if key not in existing_keys:
                model = ClinicFieldSettingModel(
                    clinic_id=clinic_id,
                    scope=defn.scope.value,
                    field_key=defn.field_key,
                    is_visible=True,
                    is_required=defn.default_is_required,
                    required_roles=[],
                )
                session.add(model)
                created.append(model)
        if created:
            await session.flush()
        return [*existing_rows, *created]

    async def upsert_many(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        rows: Sequence[FieldSettingUpsertRow],
    ) -> list[ClinicFieldSettingModel]:
        """整批更新或新增指定診所之欄位規則列。"""
        existing_rows = await self.list_by_clinic(session, clinic_id=clinic_id)
        existing_map = {(row.scope, row.field_key): row for row in existing_rows}
        now = datetime.now(UTC)

        for item in rows:
            key = (item.scope.value, item.field_key)
            existing = existing_map.get(key)
            if existing is not None:
                existing.is_visible = item.is_visible
                existing.is_required = item.is_required
                existing.required_roles = list(item.required_roles)
                existing.updated_at = now
            else:
                model = ClinicFieldSettingModel(
                    clinic_id=clinic_id,
                    scope=item.scope.value,
                    field_key=item.field_key,
                    is_visible=item.is_visible,
                    is_required=item.is_required,
                    required_roles=list(item.required_roles),
                )
                session.add(model)
                existing_map[key] = model

        await session.flush()
        return list(existing_map.values())
