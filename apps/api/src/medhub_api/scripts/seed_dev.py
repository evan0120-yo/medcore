import asyncio
import sys
from dataclasses import dataclass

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
    """開發／提測用示範員工規格（涵蓋 6 角色與一人多職，對齊 01_03 開發文件流程 5、D-15）。"""

    email: str
    display_name: str
    roles: tuple[ClinicRole, ...]
    badge_code: str
    job_title: str
    employee_code: str
    phone: str
    medical_license_number: str | None = None
    controlled_drug_license_number: str | None = None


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


@dataclass(frozen=True, slots=True)
class DevSeedSummary:
    """示範資料 Seed 執行結果摘要（供單元測試與 CLI 驗證冪等性）。"""

    created_users: int
    existing_users: int
    created_badges: int


async def run_dev_seed(
    settings: Settings | None = None,
    *,
    uow: UnitOfWork | None = None,
    clinic_repo: ClinicRepository | None = None,
    field_setting_repo: ClinicFieldSettingRepository | None = None,
    user_repo: UserRepository | None = None,
    role_repo: UserRoleRepository | None = None,
    credential_repo: UserCredentialRepository | None = None,
) -> DevSeedSummary:
    """開發／提測環境 6 角色示範資料冪等 Seed（嚴格阻擋 APP_ENV=production，對齊 01_03/D-15）。"""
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

    password_hasher = PasswordHasher()
    credential_hasher = CredentialHasher(secret=resolved_settings.credential_hash_secret)
    shared_password_hash = await password_hasher.hash_password(DEMO_STAFF_DEFAULT_PASSWORD)

    created_users = 0
    existing_users = 0
    created_badges = 0

    try:
        async with resolved_uow.transaction() as session:
            # 2. 冪等建立或補全預設示範診所資料與 10 列 clinic_field_settings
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

            # 3. 冪等建立 6 位涵蓋全角色與一人多職之示範帳號與示範員工卡（DEMO-BADGE-0001 ～ 0006）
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
    finally:
        if engine is not None:
            await engine.dispose()

    print(
        f"[seed_dev] APP_ENV={resolved_settings.app_env.value} 完成"
        f"（created_users={created_users}, existing_users={existing_users}, "
        f"created_badges={created_badges}）。"
    )
    return DevSeedSummary(
        created_users=created_users,
        existing_users=existing_users,
        created_badges=created_badges,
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
