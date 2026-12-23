from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel

from medhub_api.common.dto.base_dto import BaseDto


class PlatformLoginRequestDto(BaseDto):
    """平台管理員獨立登入請求 DTO（保留密碼原始字元，對齊 D-09）。"""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
        str_strip_whitespace=False,
    )

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class PlatformClinicOwnerItemDto(BaseDto):
    """平台專區顯示之診所負責人項目 DTO（不含原卡號、絕不含一般員工與臨床資料，對齊 D-29）。"""

    id: UUID
    email: str
    display_name: str
    is_active: bool
    must_change_password: bool
    has_bound_badge: bool
    badge_display_hint: str | None
    password_rescue_expires_at: datetime | None
    created_at: datetime


class PlatformClinicOwnerListResponseDto(BaseDto):
    """診所登入模式摘要與 CLINIC_OWNER 清單回應 DTO。"""

    clinic_id: UUID
    clinic_name: str
    allow_password_login: bool
    allow_badge_login: bool
    owners: list[PlatformClinicOwnerItemDto]


class CreateClinicOwnerRequestDto(BaseDto):
    """平台管理員建立診所負責人請求 DTO。"""

    email: str = Field(min_length=5, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    display_name: str = Field(min_length=1, max_length=120)


class CreateClinicOwnerResponseDto(BaseDto):
    """平台建立診所負責人回應 DTO（temporaryPassword 僅本次顯示一次，對齊 D-17）。"""

    owner: PlatformClinicOwnerItemDto
    temporary_password: str


class RescueClinicOwnerRequestDto(BaseDto):
    """平台 E6 緊急救援診所負責人請求 DTO（強制填寫救援原因，對齊 D-20）。"""

    reason: str = Field(min_length=1, max_length=500)


class RescueClinicOwnerResponseDto(BaseDto):
    """平台 E6 緊急救援診所負責人回應 DTO（temporaryPassword 僅本次顯示一次）。"""

    owner: PlatformClinicOwnerItemDto
    temporary_password: str
    rescue_expires_at: datetime
