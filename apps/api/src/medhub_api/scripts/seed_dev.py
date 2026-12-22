import asyncio
import sys

from medhub_api.common.config import Settings, get_settings
from medhub_api.common.utils.guardrails import ensure_non_production_env


async def run_dev_seed(settings: Settings | None = None) -> None:
    """開發／提測環境示範資料 Seed 入口骨架（嚴格阻擋 APP_ENV=production，對齊 D-16）。"""
    resolved_settings = settings or get_settings()
    ensure_non_production_env(resolved_settings.app_env, "seed_dev 灌入示範資料")
    # 01_01 階段不建立業務資料表，4 角色示範資料內容將於 01_03 補齊
    print(
        f"[seed_dev] APP_ENV={resolved_settings.app_env.value}：01_01 骨架階段暫無業務 Seed 資料。"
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
