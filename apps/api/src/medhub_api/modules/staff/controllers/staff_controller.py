from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.staff.controller_dependencies import (
    get_bind_or_replace_staff_badge_use_case,
    get_create_staff_use_case,
    get_deactivate_staff_use_case,
    get_list_staff_query_use_case,
    get_permission_catalog_query_use_case,
    get_reactivate_staff_use_case,
    get_reset_staff_password_use_case,
    get_staff_detail_query_use_case,
    get_unbind_staff_badge_use_case,
    get_update_staff_use_case,
)
from medhub_api.modules.staff.dto.staff_management_dto import (
    BindStaffBadgeRequestDto,
    CreateStaffRequestDto,
    CreateStaffResponseDto,
    PermissionCatalogResponseDto,
    ResetStaffPasswordResponseDto,
    StaffDetailResponseDto,
    StaffListResponseDto,
    UpdateStaffRequestDto,
)
from medhub_api.modules.staff.use_cases.commands.bind_or_replace_staff_badge_use_case import (
    BindOrReplaceStaffBadgeUseCase,
)
from medhub_api.modules.staff.use_cases.commands.create_staff_use_case import CreateStaffUseCase
from medhub_api.modules.staff.use_cases.commands.deactivate_staff_use_case import (
    DeactivateStaffUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reactivate_staff_use_case import (
    ReactivateStaffUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reset_staff_password_use_case import (
    ResetStaffPasswordUseCase,
)
from medhub_api.modules.staff.use_cases.commands.unbind_staff_badge_use_case import (
    UnbindStaffBadgeUseCase,
)
from medhub_api.modules.staff.use_cases.commands.update_staff_use_case import UpdateStaffUseCase
from medhub_api.modules.staff.use_cases.queries.get_permission_catalog_query_use_case import (
    GetPermissionCatalogQueryUseCase,
)
from medhub_api.modules.staff.use_cases.queries.get_staff_detail_query_use_case import (
    GetStaffDetailQueryUseCase,
)
from medhub_api.modules.staff.use_cases.queries.list_staff_query_use_case import (
    ListStaffQueryUseCase,
)

router = APIRouter(prefix="/staff", tags=["staff"])

_STAFF_MANAGE_GUARD = require_permissions(
    Permission.STAFF_MANAGE_GENERAL,
    Permission.STAFF_MANAGE_ALL,
    expected_scope=AccountScope.CLINIC,
    require_all=False,
)


# 靜態路徑必須註冊於 /{user_id} 之前，避免 FastAPI 將 permission-catalog 誤解析為 UUID
@router.get(
    "/permission-catalog",
    response_model=PermissionCatalogResponseDto,
    summary="取得 Hybrid RBAC 24 項權限目錄與角色預設映射",
)
async def get_permission_catalog(
    _auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[
        GetPermissionCatalogQueryUseCase, Depends(get_permission_catalog_query_use_case)
    ],
) -> PermissionCatalogResponseDto:
    return await use_case.execute()


@router.get(
    "",
    response_model=StaffListResponseDto,
    summary="分頁搜尋本診所員工清單",
)
async def list_staff(
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[ListStaffQueryUseCase, Depends(get_list_staff_query_use_case)],
    keyword: Annotated[str | None, Query()] = None,
    role: Annotated[ClinicRole | None, Query()] = None,
    is_active: Annotated[bool | None, Query(alias="isActive")] = None,
    has_bound_badge: Annotated[bool | None, Query(alias="hasBoundBadge")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> StaffListResponseDto:
    return await use_case.execute(
        auth_context,
        keyword=keyword,
        role=role,
        is_active=is_active,
        has_bound_badge=has_bound_badge,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{user_id}",
    response_model=StaffDetailResponseDto,
    summary="取得單一員工完整詳情（含覆寫與生效權限）",
)
async def get_staff_detail(
    user_id: UUID,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[GetStaffDetailQueryUseCase, Depends(get_staff_detail_query_use_case)],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id)


@router.post(
    "",
    response_model=CreateStaffResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="建立員工帳號（含動態欄位、選配現場刷卡綁卡與 Hybrid RBAC 覆寫）",
)
async def create_staff(
    payload: CreateStaffRequestDto,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[CreateStaffUseCase, Depends(get_create_staff_use_case)],
) -> CreateStaffResponseDto:
    return await use_case.execute(auth_context, payload)


@router.patch(
    "/{user_id}",
    response_model=StaffDetailResponseDto,
    summary="編輯員工資料、角色與個人權限覆寫",
)
async def update_staff(
    user_id: UUID,
    payload: UpdateStaffRequestDto,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[UpdateStaffUseCase, Depends(get_update_staff_use_case)],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id, payload=payload)


@router.post(
    "/{user_id}/deactivate",
    response_model=StaffDetailResponseDto,
    summary="停用員工帳號（禁硬刪＋清空綁卡＋0 秒撤銷全裝置 Session）",
)
async def deactivate_staff(
    user_id: UUID,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[DeactivateStaffUseCase, Depends(get_deactivate_staff_use_case)],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id)


@router.post(
    "/{user_id}/reactivate",
    response_model=StaffDetailResponseDto,
    summary="重新啟用已停用員工帳號（維持未綁卡須重綁）",
)
async def reactivate_staff(
    user_id: UUID,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[ReactivateStaffUseCase, Depends(get_reactivate_staff_use_case)],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id)


@router.post(
    "/{user_id}/reset-password",
    response_model=ResetStaffPasswordResponseDto,
    summary="重設員工一次性臨時密碼（不限登入模式＋同步撤銷舊 Session）",
)
async def reset_staff_password(
    user_id: UUID,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[ResetStaffPasswordUseCase, Depends(get_reset_staff_password_use_case)],
) -> ResetStaffPasswordResponseDto:
    return await use_case.execute(auth_context, user_id=user_id)


@router.put(
    "/{user_id}/badge",
    response_model=StaffDetailResponseDto,
    summary="綁定或換綁員工卡（單一交易原子覆蓋，滿足 E5/E7/E8）",
)
async def bind_or_replace_staff_badge(
    user_id: UUID,
    payload: BindStaffBadgeRequestDto,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[
        BindOrReplaceStaffBadgeUseCase, Depends(get_bind_or_replace_staff_badge_use_case)
    ],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id, payload=payload)


@router.delete(
    "/{user_id}/badge",
    response_model=StaffDetailResponseDto,
    summary="掛失／解除員工卡綁定（立即清空可回收＋E5 防鎖死）",
)
async def unbind_staff_badge(
    user_id: UUID,
    auth_context: Annotated[AuthContext, Depends(_STAFF_MANAGE_GUARD)],
    use_case: Annotated[UnbindStaffBadgeUseCase, Depends(get_unbind_staff_badge_use_case)],
) -> StaffDetailResponseDto:
    return await use_case.execute(auth_context, user_id=user_id)
