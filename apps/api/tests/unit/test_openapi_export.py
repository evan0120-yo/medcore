import json
from pathlib import Path
from typing import cast

from medhub_api.scripts.export_openapi import build_openapi_json, export_openapi


# 測試原因／保護點：確保免啟動伺服器且不連 DB/Redis 時可匯出確定性排序之 OpenAPI 3.1 JSON，含 /api/v1/health 且欄位為 camelCase，且不含任何測試假路由污染契約。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #6、§測試與驗收條件 #2.8
def test_static_openapi_export_integrity(tmp_path: Path) -> None:
    output_file = tmp_path / "openapi.json"
    export_openapi(output_file)

    raw_text = output_file.read_text(encoding="utf-8")
    assert raw_text == build_openapi_json()

    schema = cast(dict[str, object], json.loads(raw_text))
    openapi_version = cast(str, schema["openapi"])
    assert openapi_version.startswith("3.1")

    paths = cast(dict[str, object], schema["paths"])
    assert "/api/v1/health" in paths
    # 確認無任何測試假路由污染正式 OpenAPI 規格（對齊 D-10）
    assert all("test" not in path_key for path_key in paths)

    components = cast(dict[str, object], schema["components"])
    schemas = cast(dict[str, object], components["schemas"])
    health_dto = cast(dict[str, object], schemas["HealthResponseDto"])
    properties = cast(dict[str, object], health_dto["properties"])
    assert "traceId" in properties
    assert "trace_id" not in properties
