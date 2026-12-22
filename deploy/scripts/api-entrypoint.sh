#!/bin/sh
set -eu

# 1. 啟動前先跑 Alembic Migration 確保 Schema 為最新
alembic upgrade head

# 2. 僅在非 production 且明確開啟 AUTO_SEED_ENABLED=true 時執行示範 Seed（對齊 D-16、D-23）
APP_ENV_VALUE="${APP_ENV:-development}"
AUTO_SEED_VALUE="${AUTO_SEED_ENABLED:-false}"

if [ "$APP_ENV_VALUE" != "production" ] && [ "$AUTO_SEED_VALUE" = "true" ]; then
  python -m medhub_api.scripts.seed_dev
fi

# 3. 啟動 FastAPI Uvicorn 服務
exec uvicorn medhub_api.main:app --host 0.0.0.0 --port 8000
