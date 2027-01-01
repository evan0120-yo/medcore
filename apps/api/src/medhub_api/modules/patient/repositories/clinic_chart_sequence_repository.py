from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class ClinicChartSequenceRepository:
    """clinic_chart_sequences 表純存取層（原子遞增病歷號計數器，不含業務邏輯、不自行 commit）。"""

    async def ensure_for_clinic(self, session: AsyncSession, *, clinic_id: UUID) -> None:
        """冪等確保指定診所具備初始病歷號計數列（next_number = 1）。"""
        stmt = text(
            "INSERT INTO clinic_chart_sequences (clinic_id, next_number, updated_at) "
            "VALUES (:clinic_id, 1, :now) "
            "ON CONFLICT (clinic_id) DO NOTHING"
        )
        await session.execute(stmt, {"clinic_id": clinic_id, "now": datetime.now(UTC)})

    async def allocate_next_number(self, session: AsyncSession, *, clinic_id: UUID) -> int:
        """於目前交易內以 PostgreSQL 原子 UPSERT 遞增並回傳本次配發之病歷流水號（1 起跳）。

        若該診所尚未建立序列列則建立 next_number=2 並回傳 1；既有列則原子遞增並回傳舊值。
        """
        stmt = text(
            "INSERT INTO clinic_chart_sequences (clinic_id, next_number, updated_at) "
            "VALUES (:clinic_id, 2, :now) "
            "ON CONFLICT (clinic_id) DO UPDATE "
            "SET next_number = clinic_chart_sequences.next_number + 1, updated_at = :now "
            "RETURNING clinic_chart_sequences.next_number - 1"
        )
        result = await session.execute(stmt, {"clinic_id": clinic_id, "now": datetime.now(UTC)})
        allocated = result.scalar_one()
        return int(allocated)
