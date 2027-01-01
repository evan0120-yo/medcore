import asyncio
import sys

from medhub_api.common.config import Settings, get_settings
from medhub_api.common.db.engine import create_db_engine, create_session_factory
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.password_hasher import MIN_PASSWORD_LENGTH, PasswordHasher
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.patient.repositories.clinic_chart_sequence_repository import (
    ClinicChartSequenceRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.services.queries.staff_query_service import normalize_email


async def run_bootstrap_platform(settings: Settings | None = None) -> tuple[bool, bool]:
    """部署初始化冪等腳本（對齊 01_02/D-08、01_03/D-15、02_01/D-11）：建立預設單診所、20 列欄位規則、病歷號計數列與首位平台管理員。

    與開發專用 seed_dev.py 明確區隔：正式環境與開發／提測環境皆可於 alembic upgrade head 後安全重複執行，
    絕不覆寫既有診所資料或已修改之平台管理員密碼。
    回傳 (created_clinic, created_platform_admin)。
    """
    resolved_settings = settings or get_settings()
    engine = create_db_engine(resolved_settings.database_url)
    session_factory = create_session_factory(engine)
    uow = UnitOfWork(session_factory)
    clinic_repo = ClinicRepository()
    field_setting_repo = ClinicFieldSettingRepository()
    chart_seq_repo = ClinicChartSequenceRepository()
    user_repo = UserRepository()
    password_hasher = PasswordHasher()

    created_clinic = False
    created_platform_admin = False

    try:
        async with uow.transaction() as session:
            # 1. 若尚無預設單診所紀錄則建立一筆初始主檔，並冪等補齊預設 20 列欄位規則與病歷號計數列
            existing_clinic = await clinic_repo.get_default_clinic(session)
            if existing_clinic is None:
                clinic = await clinic_repo.create(
                    session,
                    name=resolved_settings.bootstrap_default_clinic_name.strip()
                    or "MedHub Demo Clinic",
                    default_locale=resolved_settings.bootstrap_default_clinic_locale.value,
                )
                created_clinic = True
            else:
                clinic = existing_clinic

            await field_setting_repo.ensure_defaults_for_clinic(session, clinic_id=clinic.id)
            await chart_seq_repo.ensure_for_clinic(session, clinic_id=clinic.id)

            # 2. 若尚無任何平台管理員帳號且部署環境有注入初始密碼，則建立首位平台管理員
            has_admin = await user_repo.has_any_platform_admin(session)
            if not has_admin:
                admin_email = normalize_email(resolved_settings.bootstrap_platform_admin_email)
                admin_password = resolved_settings.bootstrap_platform_admin_password
                if admin_email and admin_password:
                    if len(admin_password) < MIN_PASSWORD_LENGTH:
                        raise ValueError(
                            f"BOOTSTRAP_PLATFORM_ADMIN_PASSWORD 長度不可少於 {MIN_PASSWORD_LENGTH} 碼。"
                        )
                    password_hash = await password_hasher.hash_password(admin_password)
                    await user_repo.create(
                        session,
                        account_scope=AccountScope.PLATFORM,
                        clinic_id=None,
                        normalized_email=admin_email,
                        display_name=resolved_settings.bootstrap_platform_admin_name.strip()
                        or "Platform Admin",
                        password_hash=password_hash,
                        must_change_password=False,
                        is_active=True,
                    )
                    created_platform_admin = True
    finally:
        await engine.dispose()

    return created_clinic, created_platform_admin


def main() -> int:
    try:
        created_clinic, created_admin = asyncio.run(run_bootstrap_platform())
    except Exception as exc:
        print(f"[bootstrap_platform] 初始化失敗：{exc}", file=sys.stderr)
        return 1
    print(
        f"[bootstrap_platform] 完成（created_clinic={created_clinic}, created_platform_admin={created_admin}）。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
