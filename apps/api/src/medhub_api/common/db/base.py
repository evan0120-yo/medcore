from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# 統一 PostgreSQL 索引與約束命名規則，避免匿名約束造成後續 Alembic 遷移困難（對齊 D-13）
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """全專案 SQLAlchemy 2.x ORM Entity 基底類（嚴格與 Pydantic DTO 分離）。"""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
