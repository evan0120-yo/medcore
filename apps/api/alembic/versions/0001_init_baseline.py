"""初始化 Alembic 空白基線（01_01 專案骨架驗證用，不建立業務資料表）

Revision ID: 0001_init_baseline
Revises:
Create Date: 2026-12-22 00:00:00.000000
"""

from collections.abc import Sequence

revision: str = "0001_init_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """01_01 僅驗證 Alembic 升級流程並建立 alembic_version，暫無業務表。"""


def downgrade() -> None:
    """基線版本無須回退任何業務表。"""
