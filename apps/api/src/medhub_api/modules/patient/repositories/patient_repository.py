from collections.abc import Sequence
from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.patient.models.patient_model import PatientModel


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class PatientRepository:
    """patients 表純存取層（不含業務邏輯、不自行 commit；依醫療法第 70 條嚴禁提供任何 delete 方法）。"""

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> PatientModel | None:
        stmt = select(PatientModel).where(
            PatientModel.clinic_id == clinic_id,
            PatientModel.id == patient_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_ids: Sequence[UUID],
    ) -> dict[UUID, PatientModel]:
        """依多筆病人 ID 批次查詢本診所病人（供掛號／候診模組防窺組裝使用）。"""
        unique_ids = list(set(patient_ids))
        if not unique_ids:
            return {}
        stmt = select(PatientModel).where(
            PatientModel.clinic_id == clinic_id,
            PatientModel.id.in_(unique_ids),
        )
        rows = list((await session.execute(stmt)).scalars().all())
        return {row.id: row for row in rows}

    async def find_ids_matching_keyword(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        keyword: str,
    ) -> list[UUID]:
        """依姓名、病歷號或聯絡電話模糊搜尋符合病人 ID 清單（供掛號清單 keyword 篩選跨 Boundary 呼叫）。"""
        cleaned = keyword.strip()
        if not cleaned:
            return []
        escaped = _escape_like(cleaned)
        pattern = f"%{escaped}%"
        stmt = select(PatientModel.id).where(
            PatientModel.clinic_id == clinic_id,
            or_(
                PatientModel.name.ilike(pattern, escape="\\"),
                PatientModel.chart_no.ilike(pattern, escape="\\"),
                PatientModel.phone.ilike(pattern, escape="\\"),
            ),
        )
        return list((await session.execute(stmt)).scalars().all())

    async def find_by_document(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        id_type: str,
        id_number: str,
        exclude_patient_id: UUID | None = None,
    ) -> PatientModel | None:
        """依診所＋證件類型＋正規化證件號碼查詢既有病人（第二層防重檔 E1）。"""
        stmt = select(PatientModel).where(
            PatientModel.clinic_id == clinic_id,
            PatientModel.id_type == id_type,
            PatientModel.id_number == id_number,
        )
        if exclude_patient_id is not None:
            stmt = stmt.where(PatientModel.id != exclude_patient_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_potential_duplicates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        birth_date: date,
        phone: str | None,
    ) -> list[PatientModel]:
        """查詢同診所內同姓名＋同生日，或同姓名＋同電話之疑似重複候選病人（第三層防重檔 E2）。"""
        match_conditions = [PatientModel.birth_date == birth_date]
        if phone is not None and phone.strip():
            match_conditions.append(PatientModel.phone == phone)

        stmt = (
            select(PatientModel)
            .where(
                PatientModel.clinic_id == clinic_id,
                func.lower(PatientModel.name) == name.lower(),
                or_(*match_conditions),
            )
            .order_by(PatientModel.created_at.asc())
            .limit(10)
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_paginated(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PatientModel], int]:
        """五條件模糊快查（姓名、電話、證件號、YYYY-MM-DD 生日、病歷號）與分頁列表。"""
        base_filter = [PatientModel.clinic_id == clinic_id]
        if keyword is not None and keyword.strip():
            escaped = _escape_like(keyword.strip())
            pattern = f"%{escaped}%"
            base_filter.append(
                or_(
                    PatientModel.name.ilike(pattern, escape="\\"),
                    PatientModel.phone.ilike(pattern, escape="\\"),
                    PatientModel.id_number.ilike(pattern, escape="\\"),
                    func.to_char(PatientModel.birth_date, "YYYY-MM-DD").ilike(pattern, escape="\\"),
                    PatientModel.chart_no.ilike(pattern, escape="\\"),
                )
            )

        where_clause = and_(*base_filter)
        count_stmt = select(func.count()).select_from(PatientModel).where(where_clause)
        total = int((await session.execute(count_stmt)).scalar_one())

        offset = (page - 1) * page_size
        items_stmt = (
            select(PatientModel)
            .where(where_clause)
            .order_by(PatientModel.created_at.desc(), PatientModel.chart_no.desc())
            .offset(offset)
            .limit(page_size)
        )
        items = list((await session.execute(items_stmt)).scalars().all())
        return items, total

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        chart_no: str,
        name: str,
        gender: str,
        birth_date: date,
        phone: str | None,
        address: str | None,
        id_type: str,
        id_number: str | None,
        emergency_contact_name: str | None,
        emergency_contact_relation: str | None,
        emergency_contact_phone: str | None,
        notes: str | None,
        allergy_status: str = "NOT_ASSESSED",
        major_clinical_notes: str | None = None,
        allergy_updated_by_id: UUID | None = None,
        allergy_updated_by_name: str | None = None,
        allergy_updated_at: datetime | None = None,
    ) -> PatientModel:
        """新建病人主檔（配發之 chart_no 寫入後終身唯讀）。"""
        patient = PatientModel(
            clinic_id=clinic_id,
            chart_no=chart_no,
            name=name,
            gender=gender,
            birth_date=birth_date,
            phone=phone,
            address=address,
            id_type=id_type,
            id_number=id_number,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_relation=emergency_contact_relation,
            emergency_contact_phone=emergency_contact_phone,
            notes=notes,
            allergy_status=allergy_status,
            major_clinical_notes=major_clinical_notes,
            allergy_updated_by_id=allergy_updated_by_id,
            allergy_updated_by_name=allergy_updated_by_name,
            allergy_updated_at=allergy_updated_at,
        )
        session.add(patient)
        await session.flush()
        return patient

    async def update_admin_profile(
        self,
        session: AsyncSession,
        *,
        patient: PatientModel,
        name: str,
        gender: str,
        birth_date: date,
        phone: str | None,
        address: str | None,
        id_type: str,
        id_number: str | None,
        emergency_contact_name: str | None,
        emergency_contact_relation: str | None,
        emergency_contact_phone: str | None,
        notes: str | None,
    ) -> PatientModel:
        """更新病人行政基本資料（嚴格不異動 chart_no）。"""
        patient.name = name
        patient.gender = gender
        patient.birth_date = birth_date
        patient.phone = phone
        patient.address = address
        patient.id_type = id_type
        patient.id_number = id_number
        patient.emergency_contact_name = emergency_contact_name
        patient.emergency_contact_relation = emergency_contact_relation
        patient.emergency_contact_phone = emergency_contact_phone
        patient.notes = notes
        patient.updated_at = datetime.now(UTC)
        await session.flush()
        return patient

    async def update_allergy_header(
        self,
        session: AsyncSession,
        *,
        patient: PatientModel,
        allergy_status: str,
        major_clinical_notes: str | None,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientModel:
        """更新病人主檔過敏三態、重大臨床註記與最後維護者快照。"""
        now = datetime.now(UTC)
        patient.allergy_status = allergy_status
        patient.major_clinical_notes = major_clinical_notes
        patient.allergy_updated_by_id = updated_by_id
        patient.allergy_updated_by_name = updated_by_name
        patient.allergy_updated_at = now
        patient.updated_at = now
        await session.flush()
        return patient
