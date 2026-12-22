.PHONY: sync-contracts check-contracts api-check web-check check

sync-contracts:
	cd apps/api && uv run python -m medhub_api.scripts.export_openapi
	pnpm --dir apps/web gen:api-types

check-contracts:
	cd apps/api && uv run python -m medhub_api.scripts.export_openapi --check
	@set -e; \
	TMP_DIR=$$(mktemp -d); \
	trap 'rm -rf "$$TMP_DIR"' EXIT; \
	pnpm --dir apps/web exec openapi-ts -i ../../contracts/openapi.json -o "$$TMP_DIR" -p @hey-api/typescript >/dev/null; \
	diff -ru "$$TMP_DIR" apps/web/src/lib/api/generated || { \
		echo "契約漂移：apps/web/src/lib/api/generated 與 contracts/openapi.json 不一致，請執行 make sync-contracts" >&2; \
		exit 1; \
	}; \
	echo "前後端 OpenAPI 型別契約檢查通過。"

api-check:
	cd apps/api && uv run ruff check src tests
	cd apps/api && uv run ruff format --check src tests
	cd apps/api && uv run pyright
	cd apps/api && uv run lint-imports
	cd apps/api && uv run pytest

web-check:
	pnpm --dir apps/web lint
	pnpm --dir apps/web format:check
	pnpm --dir apps/web typecheck
	pnpm --dir apps/web test
	pnpm --dir apps/web build

check: check-contracts api-check web-check
