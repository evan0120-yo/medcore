import argparse
import json
import sys
from pathlib import Path

from medhub_api.common.config import Settings
from medhub_api.main import create_app


def build_openapi_json() -> str:
    """免啟動伺服器且不連線 DB/Redis，靜態匯出確定性排序之 OpenAPI 3.1 JSON 字串（對齊 D-17）。"""
    # 使用固定預設 Settings，避免受到本機環境變數影響而導致匯出結果漂移
    app = create_app(Settings())
    schema = app.openapi()
    return json.dumps(schema, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def export_openapi(output_path: Path) -> Path:
    """將確定性 OpenAPI 3.1 規格寫入指定路徑。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_openapi_json(), encoding="utf-8")
    return output_path


def _default_output_path() -> Path:
    # apps/api/src/medhub_api/scripts/export_openapi.py -> 往上 5 層即為專案根目錄
    repo_root = Path(__file__).resolve().parents[5]
    return repo_root / "contracts" / "openapi.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="匯出 MedHub FastAPI OpenAPI 3.1 契約快照")
    parser.add_argument(
        "--output",
        type=Path,
        default=_default_output_path(),
        help="輸出路徑（預設為 <repo>/contracts/openapi.json）",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="僅比對既有契約是否最新，有漂移時回傳非零結束碼",
    )
    args = parser.parse_args(argv)
    output_path: Path = args.output

    expected_content = build_openapi_json()
    if args.check:
        if not output_path.exists():
            print(f"契約漂移：找不到 {output_path}", file=sys.stderr)
            return 1
        actual_content = output_path.read_text(encoding="utf-8")
        if actual_content != expected_content:
            print(
                f"契約漂移：{output_path} 與現行 FastAPI 定義不一致，請執行 make sync-contracts",
                file=sys.stderr,
            )
            return 1
        print(f"OpenAPI 契約檢查通過：{output_path}")
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(expected_content, encoding="utf-8")
    print(f"已匯出 OpenAPI 規格至：{output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
