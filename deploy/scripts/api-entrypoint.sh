#!/bin/sh
set -eu

# 1. 啟動前先跑 Alembic Migration 確保 Schema 為最新
alembic upgrade head

# 2. 執行獨立冪等部署初始化腳本（建立預設單診所與首位平台管理員，正式與 dev/test 皆安全冪等，對齊 01_02/D-08）
python -m medhub_api.scripts.bootstrap_platform

# 3. 僅在非 production 且明確開啟 AUTO_SEED_ENABLED=true 時執行示範 Seed（對齊 01_01/D-16、D-23）
APP_ENV_VALUE="${APP_ENV:-development}"
AUTO_SEED_VALUE="${AUTO_SEED_ENABLED:-false}"

if [ "$APP_ENV_VALUE" != "production" ] && [ "$AUTO_SEED_VALUE" = "true" ]; then
  python -m medhub_api.scripts.seed_dev
fi

# 4. 啟動 FastAPI Uvicorn 服務
exec uvicorn medhub_api.main:app --host 0.0.0.0 --port 8000
