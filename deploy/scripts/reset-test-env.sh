#!/usr/bin/env bash
set -euo pipefail

# 第一道防線：Shell 腳本層硬阻擋 APP_ENV 未設定或等於 production（對齊 D-16）
APP_ENV_VALUE="${APP_ENV:-}"

if [[ -z "$APP_ENV_VALUE" || "$APP_ENV_VALUE" == "production" ]]; then
  echo "安全硬阻擋：APP_ENV 未設定或為 production，嚴禁執行提測環境清空重置！" >&2
  exit 1
fi

if [[ "$APP_ENV_VALUE" != "development" && "$APP_ENV_VALUE" != "test" ]]; then
  echo "安全硬阻擋：僅允許 APP_ENV=development 或 test 執行重置（目前為：$APP_ENV_VALUE）。" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "[reset-test-env] APP_ENV=$APP_ENV_VALUE：開始清空 PostgreSQL 與 Redis 並重建基線..."

if [[ "${RESET_VIA_DOCKER:-false}" == "true" ]]; then
  COMPOSE_FILE="${COMPOSE_FILE:-$REPO_ROOT/deploy/docker-compose.test.yml}"
  docker compose -f "$COMPOSE_FILE" exec -T api python -m medhub_api.scripts.reset_db
  docker compose -f "$COMPOSE_FILE" exec -T api alembic upgrade head
  docker compose -f "$COMPOSE_FILE" exec -T api python -m medhub_api.scripts.bootstrap_platform
  docker compose -f "$COMPOSE_FILE" exec -T api python -m medhub_api.scripts.seed_dev
else
  (
    cd "$REPO_ROOT/apps/api"
    uv run python -m medhub_api.scripts.reset_db
    uv run alembic upgrade head
    uv run python -m medhub_api.scripts.bootstrap_platform
    uv run python -m medhub_api.scripts.seed_dev
  )
fi

echo "[reset-test-env] 提測環境重置完成。"
