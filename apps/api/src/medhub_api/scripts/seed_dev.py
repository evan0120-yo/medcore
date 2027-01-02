import asyncio
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from medhub_api.common.config import Settings, get_settings
from medhub_api.common.db.engine import create_db_engine, create_session_factory
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.common.utils.guardrails import ensure_non_production_env
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.patient.enums.patient_enums import (
    AllergyCategory,
    AllergyLogActionType,
    AllergySeverity,
    AllergyStatus,
    PatientGender,
    PatientIdType,
)
from medhub_api.modules.patient.models.patient_allergy_model import PatientAllergyModel
from medhub_api.modules.patient.repositories.clinic_chart_sequence_repository import (
    ClinicChartSequenceRepository,
)
from medhub_api.modules.patient.repositories.patient_allergy_repository import (
    PatientAllergyRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
from medhub_api.modules.patient.services.commands.patient_command_service import format_chart_no
from medhub_api.modules.registration.enums.registration_enums import (
    QUEUE_RANK_STEP,
    RegistrationStatus,
    RegistrationType,
    VisitType,
)
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)
from medhub_api.modules.schedule.enums.schedule_enums import TAIPEI_TZ
from medhub_api.modules.schedule.repositories.clinic_room_repository import ClinicRoomRepository
from medhub_api.modules.schedule.repositories.clinic_session_repository import (
    ClinicSessionRepository,
)
from medhub_api.modules.schedule.repositories.shift_template_repository import (
    ShiftTemplateRepository,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    build_taipei_timestamps,
    normalize_schedule_name,
)
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.repositories.user_role_repository import UserRoleRepository
from medhub_api.modules.staff.services.queries.staff_query_service import normalize_email

DEMO_STAFF_DEFAULT_PASSWORD = "MedHubDev123!"


@dataclass(frozen=True, slots=True)
class DemoStaffSeedSpec:
    """開發／提測用示範員工規格（涵蓋 6 角色、一人多職與純護理師，對齊 01_03/D-15、02_01/D-11）。"""

    email: str
    display_name: str
    roles: tuple[ClinicRole, ...]
    badge_code: str
    job_title: str
    employee_code: str
    phone: str
    medical_license_number: str | None = None
    controlled_drug_license_number: str | None = None


@dataclass(frozen=True, slots=True)
class DemoAllergyItemSeedSpec:
    """開發／提測用示範過敏原項目規格。"""

    substance: str
    category: AllergyCategory
    reaction: str
    severity: AllergySeverity


@dataclass(frozen=True, slots=True)
class DemoPatientSeedSpec:
    """開發／提測用示範病人規格（涵蓋身分證、無證件 E2、外籍護照與防窺過敏史，對齊 02_01/D-11）。"""

    name: str
    gender: PatientGender
    birth_date: date
    phone: str | None
    address: str | None
    id_type: PatientIdType
    id_number: str | None
    allergy_status: AllergyStatus = AllergyStatus.NOT_ASSESSED
    major_clinical_notes: str | None = None
    allergies: tuple[DemoAllergyItemSeedSpec, ...] = ()


DEMO_STAFF_SPECS: tuple[DemoStaffSeedSpec, ...] = (
    DemoStaffSeedSpec(
        email="owner.dr@medhub.local",
        display_name="王明德",
        roles=(ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR),
        badge_code="DEMO-BADGE-0001",
        job_title="院長／主治醫師",
        employee_code="EMP-0001",
        phone="02-2700-1001",
        medical_license_number="北市衛醫執字第114001001號",
        controlled_drug_license_number="管藥字第A0001001號",
    ),
    DemoStaffSeedSpec(
        email="admin@medhub.local",
        display_name="林雅婷",
        roles=(ClinicRole.ADMIN,),
        badge_code="DEMO-BADGE-0002",
        job_title="行政主管",
        employee_code="EMP-0002",
        phone="02-2700-1002",
    ),
    DemoStaffSeedSpec(
        email="doctor@medhub.local",
        display_name="陳建宏",
        roles=(ClinicRole.DOCTOR,),
        badge_code="DEMO-BADGE-0003",
        job_title="主治醫師",
        employee_code="EMP-0003",
        phone="02-2700-1003",
        medical_license_number="北市衛醫執字第114001003號",
    ),
    DemoStaffSeedSpec(
        email="nurse.desk@medhub.local",
        display_name="張佩珊",
        roles=(ClinicRole.NURSE, ClinicRole.RECEPTIONIST),
        badge_code="DEMO-BADGE-0004",
        job_title="護理師兼櫃檯",
        employee_code="EMP-0004",
        phone="02-2700-1004",
        medical_license_number="北市衛護執字第114001004號",
    ),
    DemoStaffSeedSpec(
        email="nurse@medhub.local",
        display_name="李怡君",
        roles=(ClinicRole.NURSE,),
        badge_code="DEMO-BADGE-0007",
        job_title="專任護理師",
        employee_code="EMP-0007",
        phone="02-2700-1007",
        medical_license_number="北市衛護執字第114001007號",
    ),
    DemoStaffSeedSpec(
        email="pharmacist@medhub.local",
        display_name="黃志豪",
        roles=(ClinicRole.PHARMACIST,),
        badge_code="DEMO-BADGE-0005",
        job_title="藥師",
        employee_code="EMP-0005",
        phone="02-2700-1005",
        medical_license_number="北市衛藥執字第114001005號",
    ),
    DemoStaffSeedSpec(
        email="reception@medhub.local",
        display_name="吳佳穎",
        roles=(ClinicRole.RECEPTIONIST,),
        badge_code="DEMO-BADGE-0006",
        job_title="櫃檯人員",
        employee_code="EMP-0006",
        phone="02-2700-1006",
    ),
)

DEMO_PATIENT_SPECS: tuple[DemoPatientSeedSpec, ...] = (
    DemoPatientSeedSpec(
        name="林志明",
        gender=PatientGender.MALE,
        birth_date=date(1985, 3, 15),
        phone="0911-222-333",
        address="台北市大安區仁愛路四段 120 號",
        id_type=PatientIdType.NATIONAL_ID,
        id_number="A123456789",
    ),
    DemoPatientSeedSpec(
        name="王小明",
        gender=PatientGender.MALE,
        birth_date=date(1990, 5, 1),
        phone="0922-333-444",
        address="台北市信義區松仁路 88 號",
        id_type=PatientIdType.NONE,
        id_number=None,
    ),
    DemoPatientSeedSpec(
        name="Alexander Montgomery-Smith",
        gender=PatientGender.MALE,
        birth_date=date(1988, 11, 20),
        phone="+81-90-1234-5678",
        address="Grand Hyatt Taipei Room 1208",
        id_type=PatientIdType.PASSPORT,
        id_number="US987654321",
    ),
    DemoPatientSeedSpec(
        name="陳小美",
        gender=PatientGender.FEMALE,
        birth_date=date(1992, 8, 18),
        phone="0912345678",
        address="台北市中山區南京東路二段 50 號",
        id_type=PatientIdType.NONE,
        id_number=None,
        allergy_status=AllergyStatus.HAS_ALLERGY,
        major_clinical_notes="懷孕 12 週，用藥須避開妊娠禁忌",
        allergies=(
            DemoAllergyItemSeedSpec(
                substance="Penicillin",
                category=AllergyCategory.MEDICATION,
                reaction="全身蕁麻疹",
                severity=AllergySeverity.SEVERE,
            ),
            DemoAllergyItemSeedSpec(
                substance="NSAIDs",
                category=AllergyCategory.MEDICATION,
                reaction="眼皮水腫",
                severity=AllergySeverity.MODERATE,
            ),
        ),
    ),
)


@dataclass(frozen=True, slots=True)
class DemoRoomSeedSpec:
    """開發／提測用示範診間規格（供 TC-028、TC-034 驗證）。"""

    name: str
    room_code: str
    description: str
    sort_order: int


DEMO_ROOM_SPECS: tuple[DemoRoomSeedSpec, ...] = (
    DemoRoomSeedSpec(
        name="1 診",
        room_code="R01",
        description="一般門診問診室",
        sort_order=10,
    ),
    DemoRoomSeedSpec(
        name="2 診",
        room_code="R02",
        description="門診／檢查治療室",
        sort_order=20,
    ),
)


@dataclass(frozen=True, slots=True)
class DevSeedSummary:
    """示範資料 Seed 執行結果摘要（供單元測試與 CLI 驗證冪等性）。"""

    created_users: int
    existing_users: int
    created_badges: int
    created_patients: int
    existing_patients: int
    created_rooms: int = 0
    created_shift_templates: int = 0
    created_sessions: int = 0
    created_registrations: int = 0


async def run_dev_seed(
    settings: Settings | None = None,
    *,
    uow: UnitOfWork | None = None,
    clinic_repo: ClinicRepository | None = None,
    field_setting_repo: ClinicFieldSettingRepository | None = None,
    user_repo: UserRepository | None = None,
    role_repo: UserRoleRepository | None = None,
    credential_repo: UserCredentialRepository | None = None,
    chart_sequence_repo: ClinicChartSequenceRepository | None = None,
    patient_repo: PatientRepository | None = None,
    allergy_repo: PatientAllergyRepository | None = None,
    room_repo: ClinicRoomRepository | None = None,
    shift_template_repo: ShiftTemplateRepository | None = None,
    session_repo: ClinicSessionRepository | None = None,
    registration_repo: RegistrationRepository | None = None,
) -> DevSeedSummary:
    """開發／提測環境示範資料冪等 Seed（嚴格阻擋 APP_ENV=production，對齊 01_03/D-15、02_01/D-11、02_02 T-08、02_03/D-11）。"""
    resolved_settings = settings or get_settings()

    # 1. 強制阻擋正式環境（APP_ENV=production 立即拋出 RuntimeError）
    ensure_non_production_env(resolved_settings.app_env, "seed_dev 灌入示範資料")

    owns_engine = uow is None
    engine = create_db_engine(resolved_settings.database_url) if owns_engine else None
    resolved_uow = uow or UnitOfWork(create_session_factory(engine))  # type: ignore[arg-type]
    resolved_clinic_repo = clinic_repo or ClinicRepository()
    resolved_field_repo = field_setting_repo or ClinicFieldSettingRepository()
    resolved_user_repo = user_repo or UserRepository()
    resolved_role_repo = role_repo or UserRoleRepository()
    resolved_cred_repo = credential_repo or UserCredentialRepository()
    resolved_chart_seq_repo = chart_sequence_repo or ClinicChartSequenceRepository()
    resolved_patient_repo = patient_repo or PatientRepository()
    resolved_allergy_repo = allergy_repo or PatientAllergyRepository()
    resolved_room_repo = room_repo or ClinicRoomRepository()
    resolved_shift_repo = shift_template_repo or ShiftTemplateRepository()
    resolved_session_repo = session_repo or ClinicSessionRepository()
    resolved_registration_repo = registration_repo or RegistrationRepository()

    password_hasher = PasswordHasher()
    credential_hasher = CredentialHasher(secret=resolved_settings.credential_hash_secret)
    shared_password_hash = await password_hasher.hash_password(DEMO_STAFF_DEFAULT_PASSWORD)

    created_users = 0
    existing_users = 0
    created_badges = 0
    created_patients = 0
    existing_patients = 0
    created_rooms = 0
    created_shift_templates = 0
    created_sessions = 0
    created_registrations = 0

    try:
        async with resolved_uow.transaction() as session:
            # 2. 冪等建立或補全預設示範診所資料、20 列 clinic_field_settings 與病歷號計數列
            clinic = await resolved_clinic_repo.get_default_clinic(session)
            if clinic is None:
                clinic = await resolved_clinic_repo.create(
                    session,
                    name=resolved_settings.bootstrap_default_clinic_name.strip()
                    or "MedHub 示範診所",
                    address="台北市大安區仁愛路四段 100 號 1 樓",
                    phone="02-2700-1000",
                    default_locale=Locale.ZH_TW.value,
                    responsible_doctor_name="王明德",
                    institution_code="3501010001",
                    specialty="家醫科／一般內科",
                    practice_license_number="北市衛醫字第1140001000號",
                    allow_password_login=True,
                    allow_badge_login=True,
                )
            else:
                await resolved_clinic_repo.update_profile(
                    session,
                    clinic=clinic,
                    name=clinic.name or "MedHub 示範診所",
                    address=clinic.address or "台北市大安區仁愛路四段 100 號 1 樓",
                    phone=clinic.phone or "02-2700-1000",
                    default_locale=clinic.default_locale or Locale.ZH_TW.value,
                    responsible_doctor_name=clinic.responsible_doctor_name or "王明德",
                    institution_code=clinic.institution_code or "3501010001",
                    specialty=clinic.specialty or "家醫科／一般內科",
                    practice_license_number=clinic.practice_license_number
                    or "北市衛醫字第1140001000號",
                )

            await resolved_field_repo.ensure_defaults_for_clinic(session, clinic_id=clinic.id)
            await resolved_chart_seq_repo.ensure_for_clinic(session, clinic_id=clinic.id)

            # 3. 冪等建立 7 位示範帳號（含純 NURSE 帳號與一人多職）與員工卡（DEMO-BADGE-0001 ～ 0007）
            seed_actor_id = None
            seed_actor_name = "王明德"
            doctor_users: dict[str, tuple[UUID, str]] = {}
            for spec in DEMO_STAFF_SPECS:
                normalized_email = normalize_email(spec.email)
                user = await resolved_user_repo.get_by_clinic_and_email(
                    session,
                    clinic_id=clinic.id,
                    normalized_email=normalized_email,
                )
                if user is None:
                    user = await resolved_user_repo.create(
                        session,
                        account_scope=AccountScope.CLINIC,
                        clinic_id=clinic.id,
                        normalized_email=normalized_email,
                        display_name=spec.display_name,
                        password_hash=shared_password_hash,
                        must_change_password=False,
                        medical_license_number=spec.medical_license_number,
                        controlled_drug_license_number=spec.controlled_drug_license_number,
                        job_title=spec.job_title,
                        employee_code=spec.employee_code,
                        phone=spec.phone,
                        is_active=True,
                    )
                    await resolved_role_repo.add_roles(
                        session,
                        user_id=user.id,
                        roles=spec.roles,
                    )
                    created_users += 1
                else:
                    existing_users += 1
                    existing_roles = await resolved_role_repo.list_roles_by_user_id(
                        session, user.id
                    )
                    missing_roles = [r for r in spec.roles if r not in existing_roles]
                    if missing_roles:
                        await resolved_role_repo.add_roles(
                            session,
                            user_id=user.id,
                            roles=missing_roles,
                        )

                if ClinicRole.DOCTOR in spec.roles:
                    doctor_users[normalized_email] = (user.id, user.display_name)

                if seed_actor_id is None:
                    seed_actor_id = user.id
                    seed_actor_name = user.display_name

                existing_user_badge = await resolved_cred_repo.find_latest_badge_for_user(
                    session, user_id=user.id
                )
                if existing_user_badge is None:
                    badge_hash = credential_hasher.hash_code(spec.badge_code)
                    badge_in_use = await resolved_cred_repo.find_by_clinic_type_and_hash(
                        session,
                        clinic_id=clinic.id,
                        credential_type=CredentialType.STAFF_BADGE,
                        credential_hash=badge_hash,
                    )
                    if badge_in_use is None:
                        await resolved_cred_repo.create(
                            session,
                            clinic_id=clinic.id,
                            user_id=user.id,
                            credential_type=CredentialType.STAFF_BADGE,
                            credential_hash=badge_hash,
                            display_hint=credential_hasher.build_display_hint(spec.badge_code),
                        )
                        created_badges += 1

            # 4. 冪等建立 4 筆示範病人（涵蓋身分證、無證件 E2、外籍護照與防窺過敏史，不重耗病歷號）
            patients_by_name: dict[str, UUID] = {}
            for p_spec in DEMO_PATIENT_SPECS:
                existing_patient = None
                if p_spec.id_type != PatientIdType.NONE and p_spec.id_number is not None:
                    existing_patient = await resolved_patient_repo.find_by_document(
                        session,
                        clinic_id=clinic.id,
                        id_type=p_spec.id_type.value,
                        id_number=p_spec.id_number,
                    )
                else:
                    matches = await resolved_patient_repo.find_potential_duplicates(
                        session,
                        clinic_id=clinic.id,
                        name=p_spec.name,
                        birth_date=p_spec.birth_date,
                        phone=p_spec.phone,
                    )
                    existing_patient = next(
                        (
                            candidate
                            for candidate in matches
                            if candidate.id_type == PatientIdType.NONE.value
                            and candidate.birth_date == p_spec.birth_date
                        ),
                        None,
                    )

                if existing_patient is not None:
                    existing_patients += 1
                    patients_by_name[existing_patient.name] = existing_patient.id
                    continue

                next_no = await resolved_chart_seq_repo.allocate_next_number(
                    session, clinic_id=clinic.id
                )
                now_utc = datetime.now(UTC)
                has_allergy_seed = (
                    p_spec.allergy_status != AllergyStatus.NOT_ASSESSED
                    or p_spec.major_clinical_notes is not None
                )
                patient = await resolved_patient_repo.create(
                    session,
                    clinic_id=clinic.id,
                    chart_no=format_chart_no(next_no),
                    name=p_spec.name,
                    gender=p_spec.gender.value,
                    birth_date=p_spec.birth_date,
                    phone=p_spec.phone,
                    address=p_spec.address,
                    id_type=p_spec.id_type.value,
                    id_number=p_spec.id_number,
                    emergency_contact_name=None,
                    emergency_contact_relation=None,
                    emergency_contact_phone=None,
                    notes=None,
                    allergy_status=p_spec.allergy_status.value,
                    major_clinical_notes=p_spec.major_clinical_notes,
                    allergy_updated_by_id=seed_actor_id if has_allergy_seed else None,
                    allergy_updated_by_name=seed_actor_name if has_allergy_seed else None,
                    allergy_updated_at=now_utc if has_allergy_seed else None,
                )
                patients_by_name[patient.name] = patient.id
                if p_spec.allergies and seed_actor_id is not None:
                    created_items: list[PatientAllergyModel] = []
                    for allergy_spec in p_spec.allergies:
                        item = await resolved_allergy_repo.create_item(
                            session,
                            clinic_id=clinic.id,
                            patient_id=patient.id,
                            substance=allergy_spec.substance,
                            category=allergy_spec.category.value,
                            reaction=allergy_spec.reaction,
                            severity=allergy_spec.severity.value,
                            note=None,
                            created_by_id=seed_actor_id,
                            created_by_name=seed_actor_name,
                        )
                        created_items.append(item)
                    await resolved_allergy_repo.create_log(
                        session,
                        clinic_id=clinic.id,
                        patient_id=patient.id,
                        actor_user_id=seed_actor_id,
                        actor_display_name=seed_actor_name,
                        action_type=AllergyLogActionType.ALLERGY_UPDATED.value,
                        before_snapshot={
                            "allergyStatus": AllergyStatus.NOT_ASSESSED.value,
                            "majorClinicalNotes": None,
                            "activeItems": [],
                            "removedItems": [],
                        },
                        after_snapshot={
                            "allergyStatus": p_spec.allergy_status.value,
                            "majorClinicalNotes": p_spec.major_clinical_notes,
                            "activeItems": [
                                {
                                    "id": str(it.id),
                                    "substance": it.substance,
                                    "category": it.category,
                                    "reaction": it.reaction,
                                    "severity": it.severity,
                                    "note": it.note,
                                    "status": it.status,
                                }
                                for it in created_items
                            ],
                            "removedItems": [],
                        },
                    )
                created_patients += 1

            # 5. 冪等建立預設早／午／晚三段班別、示範診間（1 診／2 診）與昨日早診歷史診次（供 TC-027、TC-034 驗證）
            new_shifts = await resolved_shift_repo.ensure_defaults_for_clinic(
                session, clinic_id=clinic.id
            )
            created_shift_templates += len(new_shifts)
            all_shifts = await resolved_shift_repo.list_by_clinic(
                session, clinic_id=clinic.id, include_inactive=True
            )
            morning_shift = next(
                (item for item in all_shifts if item.code == "MORNING"),
                all_shifts[0] if all_shifts else None,
            )
            evening_shift = next(
                (item for item in all_shifts if item.code == "EVENING"),
                all_shifts[-1] if all_shifts else None,
            )

            existing_rooms = await resolved_room_repo.list_by_clinic(
                session, clinic_id=clinic.id, include_inactive=True
            )
            rooms_by_norm = {normalize_schedule_name(room.name): room for room in existing_rooms}
            room_objs = list(existing_rooms[:0])
            for room_spec in DEMO_ROOM_SPECS:
                norm_name = normalize_schedule_name(room_spec.name)
                room = rooms_by_norm.get(norm_name)
                if room is None:
                    room = await resolved_room_repo.create(
                        session,
                        clinic_id=clinic.id,
                        name=room_spec.name,
                        room_code=room_spec.room_code,
                        description=room_spec.description,
                        sort_order=room_spec.sort_order,
                    )
                    rooms_by_norm[norm_name] = room
                    created_rooms += 1
                room_objs.append(room)

            today_taipei = datetime.now(TAIPEI_TZ).date()
            yesterday_taipei = today_taipei - timedelta(days=1)
            day_after_tomorrow_taipei = today_taipei + timedelta(days=2)
            owner_dr = doctor_users.get("owner.dr@medhub.local")
            second_dr = doctor_users.get("doctor@medhub.local") or owner_dr

            # 昨日早診歷史診次（1 診 王明德、2 診 陳建宏，固定 08:30-12:00 快照，供 E11 TC-027 與 TC-034 驗證）
            yesterday_room1_session = None
            if morning_shift is not None and len(room_objs) >= 2:
                history_pairs = [
                    (room_objs[0], owner_dr),
                    (room_objs[1], second_dr),
                ]
                for idx, (room_obj, prac_pair) in enumerate(history_pairs):
                    if prac_pair is None:
                        continue
                    prac_id_obj, prac_name = prac_pair
                    starts_at, ends_at = build_taipei_timestamps(
                        yesterday_taipei, morning_shift.start_time, morning_shift.end_time
                    )
                    existing_overlap = await resolved_session_repo.find_overlapping_in_room(
                        session,
                        clinic_id=clinic.id,
                        room_id=room_obj.id,
                        starts_at=starts_at,
                        ends_at=ends_at,
                    )
                    if existing_overlap:
                        if idx == 0:
                            yesterday_room1_session = existing_overlap[0]
                        continue
                    created_hist = await resolved_session_repo.create(
                        session,
                        clinic_id=clinic.id,
                        session_date=yesterday_taipei,
                        room_id=room_obj.id,
                        room_name_snapshot=room_obj.name,
                        shift_template_id=morning_shift.id,
                        shift_name_snapshot=morning_shift.name,
                        start_time=morning_shift.start_time,
                        end_time=morning_shift.end_time,
                        starts_at=starts_at,
                        ends_at=ends_at,
                        practitioner_id=prac_id_obj,
                        practitioner_name_snapshot=prac_name,
                        practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                        max_quota=30,
                        source_weekly_template_id=None,
                        notes="示範昨日歷史門診（供 E11 與軟停用快照驗證）",
                    )
                    created_sessions += 1
                    if idx == 0:
                        yesterday_room1_session = created_hist

            # 6. 冪等補齊 02_03 示範掛號與後天晚診診次（刻意置於 today+2 晚診，與 02_02 所有 E2E 零衝突，對齊 02_03/D-11）
            lin_id = patients_by_name.get("林志明")
            wang_id = patients_by_name.get("王小明")
            chen_mei_id = patients_by_name.get("陳小美")
            alex_id = patients_by_name.get("Alexander Montgomery-Smith")
            now_utc = datetime.now(UTC)

            # 6a. 昨日 1 診早診：林志明 1 筆已完成歷史就診（供 TC-038 自動判定複診）
            if yesterday_room1_session is not None and lin_id is not None and owner_dr is not None:
                existing_lin = await resolved_registration_repo.find_active_by_session_and_patient(
                    session,
                    clinic_id=clinic.id,
                    session_id=yesterday_room1_session.id,
                    patient_id=lin_id,
                )
                if existing_lin is None:
                    seq_no = await resolved_session_repo.increment_sequence_no(
                        session, clinic_session=yesterday_room1_session
                    )
                    await resolved_registration_repo.create(
                        session,
                        clinic_id=clinic.id,
                        session_id=yesterday_room1_session.id,
                        patient_id=lin_id,
                        sequence_no=seq_no,
                        queue_rank=seq_no * QUEUE_RANK_STEP,
                        registration_type=RegistrationType.APPOINTMENT.value,
                        status=RegistrationStatus.COMPLETED.value,
                        appointment_time=None,
                        is_overbooked=False,
                        notes="示範昨日已完診紀錄（供 TC-038 複診判定）",
                        created_by_user_id=seed_actor_id,
                        created_by_name_snapshot=seed_actor_name,
                        checked_in_at=yesterday_room1_session.starts_at,
                        actual_practitioner_id=owner_dr[0],
                        actual_practitioner_name_snapshot=owner_dr[1],
                        actual_practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                        visit_type_snapshot=VisitType.FIRST_VISIT.value,
                        consultation_started_at=yesterday_room1_session.starts_at,
                        completed_at=yesterday_room1_session.ends_at,
                    )
                    created_registrations += 1

            # 6b. 後天晚診（1 診代診示範：1 已完成＋1 已預約，供 TC-030；2 診看診中停診收尾示範：1 看診中＋1 已預約，供 SUSPENDING）
            if (
                evening_shift is not None
                and len(room_objs) >= 2
                and owner_dr is not None
                and second_dr is not None
            ):
                ev_starts, ev_ends = build_taipei_timestamps(
                    day_after_tomorrow_taipei, evening_shift.start_time, evening_shift.end_time
                )

                # 後天 1 診晚診（王明德）
                r1_existing = await resolved_session_repo.find_overlapping_in_room(
                    session,
                    clinic_id=clinic.id,
                    room_id=room_objs[0].id,
                    starts_at=ev_starts,
                    ends_at=ev_ends,
                )
                if r1_existing:
                    demo_sub_session = r1_existing[0]
                else:
                    demo_sub_session = await resolved_session_repo.create(
                        session,
                        clinic_id=clinic.id,
                        session_date=day_after_tomorrow_taipei,
                        room_id=room_objs[0].id,
                        room_name_snapshot=room_objs[0].name,
                        shift_template_id=evening_shift.id,
                        shift_name_snapshot=evening_shift.name,
                        start_time=evening_shift.start_time,
                        end_time=evening_shift.end_time,
                        starts_at=ev_starts,
                        ends_at=ev_ends,
                        practitioner_id=owner_dr[0],
                        practitioner_name_snapshot=owner_dr[1],
                        practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                        max_quota=30,
                        source_weekly_template_id=None,
                        notes="示範後天晚診（含已完診＋未看診，供 TC-030 代診驗證）",
                    )
                    created_sessions += 1

                if lin_id is not None:
                    ex_lin_sub = (
                        await resolved_registration_repo.find_active_by_session_and_patient(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_sub_session.id,
                            patient_id=lin_id,
                        )
                    )
                    if ex_lin_sub is None:
                        seq_no = await resolved_session_repo.increment_sequence_no(
                            session, clinic_session=demo_sub_session
                        )
                        await resolved_registration_repo.create(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_sub_session.id,
                            patient_id=lin_id,
                            sequence_no=seq_no,
                            queue_rank=seq_no * QUEUE_RANK_STEP,
                            registration_type=RegistrationType.APPOINTMENT.value,
                            status=RegistrationStatus.COMPLETED.value,
                            appointment_time=None,
                            is_overbooked=False,
                            notes="示範已完成歷史（代診不覆寫主診）",
                            created_by_user_id=seed_actor_id,
                            created_by_name_snapshot=seed_actor_name,
                            checked_in_at=now_utc,
                            actual_practitioner_id=owner_dr[0],
                            actual_practitioner_name_snapshot=owner_dr[1],
                            actual_practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                            visit_type_snapshot=VisitType.RETURN_VISIT.value,
                            consultation_started_at=now_utc,
                            completed_at=now_utc,
                        )
                        created_registrations += 1

                if wang_id is not None:
                    ex_wang_sub = (
                        await resolved_registration_repo.find_active_by_session_and_patient(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_sub_session.id,
                            patient_id=wang_id,
                        )
                    )
                    if ex_wang_sub is None:
                        seq_no = await resolved_session_repo.increment_sequence_no(
                            session, clinic_session=demo_sub_session
                        )
                        await resolved_registration_repo.create(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_sub_session.id,
                            patient_id=wang_id,
                            sequence_no=seq_no,
                            queue_rank=seq_no * QUEUE_RANK_STEP,
                            registration_type=RegistrationType.APPOINTMENT.value,
                            status=RegistrationStatus.BOOKED.value,
                            appointment_time=None,
                            is_overbooked=False,
                            notes="示範未看診掛號（代診自動跟隨新醫師）",
                            created_by_user_id=seed_actor_id,
                            created_by_name_snapshot=seed_actor_name,
                            checked_in_at=None,
                        )
                        created_registrations += 1

                # 後天 2 診晚診（陳建宏，含 1 筆 IN_CONSULTATION＋1 筆 BOOKED，供 SUSPENDING 優雅停診驗證）
                r2_existing = await resolved_session_repo.find_overlapping_in_room(
                    session,
                    clinic_id=clinic.id,
                    room_id=room_objs[1].id,
                    starts_at=ev_starts,
                    ends_at=ev_ends,
                )
                if r2_existing:
                    demo_drain_session = r2_existing[0]
                else:
                    demo_drain_session = await resolved_session_repo.create(
                        session,
                        clinic_id=clinic.id,
                        session_date=day_after_tomorrow_taipei,
                        room_id=room_objs[1].id,
                        room_name_snapshot=room_objs[1].name,
                        shift_template_id=evening_shift.id,
                        shift_name_snapshot=evening_shift.name,
                        start_time=evening_shift.start_time,
                        end_time=evening_shift.end_time,
                        starts_at=ev_starts,
                        ends_at=ev_ends,
                        practitioner_id=second_dr[0],
                        practitioner_name_snapshot=second_dr[1],
                        practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                        max_quota=30,
                        source_weekly_template_id=None,
                        notes="示範後天晚診（含看診中病患，供 SUSPENDING 優雅停診收尾驗證）",
                    )
                    created_sessions += 1

                if chen_mei_id is not None:
                    ex_chen = await resolved_registration_repo.find_active_by_session_and_patient(
                        session,
                        clinic_id=clinic.id,
                        session_id=demo_drain_session.id,
                        patient_id=chen_mei_id,
                    )
                    if ex_chen is None:
                        seq_no = await resolved_session_repo.increment_sequence_no(
                            session, clinic_session=demo_drain_session
                        )
                        await resolved_registration_repo.create(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_drain_session.id,
                            patient_id=chen_mei_id,
                            sequence_no=seq_no,
                            queue_rank=seq_no * QUEUE_RANK_STEP,
                            registration_type=RegistrationType.WALK_IN.value,
                            status=RegistrationStatus.IN_CONSULTATION.value,
                            appointment_time=None,
                            is_overbooked=False,
                            notes="示範看診中病患（供停診跳窗二次確認與 SUSPENDING 驗證）",
                            created_by_user_id=seed_actor_id,
                            created_by_name_snapshot=seed_actor_name,
                            checked_in_at=now_utc,
                            actual_practitioner_id=second_dr[0],
                            actual_practitioner_name_snapshot=second_dr[1],
                            actual_practitioner_role_snapshot=ClinicRole.DOCTOR.value,
                            consultation_started_at=now_utc,
                        )
                        created_registrations += 1

                if alex_id is not None:
                    ex_alex = await resolved_registration_repo.find_active_by_session_and_patient(
                        session,
                        clinic_id=clinic.id,
                        session_id=demo_drain_session.id,
                        patient_id=alex_id,
                    )
                    if ex_alex is None:
                        seq_no = await resolved_session_repo.increment_sequence_no(
                            session, clinic_session=demo_drain_session
                        )
                        await resolved_registration_repo.create(
                            session,
                            clinic_id=clinic.id,
                            session_id=demo_drain_session.id,
                            patient_id=alex_id,
                            sequence_no=seq_no,
                            queue_rank=seq_no * QUEUE_RANK_STEP,
                            registration_type=RegistrationType.APPOINTMENT.value,
                            status=RegistrationStatus.BOOKED.value,
                            appointment_time=None,
                            is_overbooked=False,
                            notes="示範待診預約（停診時自動轉 SUSPENDED_PENDING_RESCHEDULE）",
                            created_by_user_id=seed_actor_id,
                            created_by_name_snapshot=seed_actor_name,
                            checked_in_at=None,
                        )
                        created_registrations += 1
    finally:
        if engine is not None:
            await engine.dispose()

    print(
        f"[seed_dev] APP_ENV={resolved_settings.app_env.value} 完成"
        f"（created_users={created_users}, existing_users={existing_users}, "
        f"created_badges={created_badges}, created_patients={created_patients}, "
        f"existing_patients={existing_patients}, created_rooms={created_rooms}, "
        f"created_shift_templates={created_shift_templates}, created_sessions={created_sessions}, "
        f"created_registrations={created_registrations}）。"
    )
    return DevSeedSummary(
        created_users=created_users,
        existing_users=existing_users,
        created_badges=created_badges,
        created_patients=created_patients,
        existing_patients=existing_patients,
        created_rooms=created_rooms,
        created_shift_templates=created_shift_templates,
        created_sessions=created_sessions,
        created_registrations=created_registrations,
    )


def main() -> int:
    try:
        asyncio.run(run_dev_seed())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
