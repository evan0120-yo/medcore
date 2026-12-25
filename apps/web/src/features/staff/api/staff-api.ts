import type {
  BindStaffBadgeRequestDto,
  ClinicRole,
  CreateStaffRequestDto,
  CreateStaffResponseDto,
  PermissionCatalogResponseDto,
  ResetStaffPasswordResponseDto,
  StaffDetailResponseDto,
  StaffListResponseDto,
  UpdateStaffRequestDto,
} from "@/lib/api/generated/types.gen";
import { httpClient } from "@/lib/api/http-client";

export interface StaffListFilterParams {
  keyword?: string;
  role?: ClinicRole;
  isActive?: boolean;
  hasBoundBadge?: boolean;
  page?: number;
  pageSize?: number;
}

export function fetchPermissionCatalog(): Promise<PermissionCatalogResponseDto> {
  return httpClient<PermissionCatalogResponseDto>("/api/v1/staff/permission-catalog");
}

export function fetchStaffList(params: StaffListFilterParams): Promise<StaffListResponseDto> {
  const search = new URLSearchParams();
  if (params.keyword) {
    search.set("keyword", params.keyword);
  }
  if (params.role) {
    search.set("role", params.role);
  }
  if (params.isActive !== undefined) {
    search.set("isActive", String(params.isActive));
  }
  if (params.hasBoundBadge !== undefined) {
    search.set("hasBoundBadge", String(params.hasBoundBadge));
  }
  if (params.page !== undefined) {
    search.set("page", String(params.page));
  }
  if (params.pageSize !== undefined) {
    search.set("pageSize", String(params.pageSize));
  }
  const query = search.toString();
  return httpClient<StaffListResponseDto>(query ? `/api/v1/staff?${query}` : "/api/v1/staff");
}

export function fetchStaffDetail(userId: string): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}`);
}

export function createStaff(payload: CreateStaffRequestDto): Promise<CreateStaffResponseDto> {
  return httpClient<CreateStaffResponseDto>("/api/v1/staff", {
    method: "POST",
    body: payload,
  });
}

export function updateStaff(
  userId: string,
  payload: UpdateStaffRequestDto,
): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function deactivateStaff(userId: string): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}/deactivate`, {
    method: "POST",
  });
}

export function reactivateStaff(userId: string): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}/reactivate`, {
    method: "POST",
  });
}

export function resetStaffPassword(userId: string): Promise<ResetStaffPasswordResponseDto> {
  return httpClient<ResetStaffPasswordResponseDto>(`/api/v1/staff/${userId}/reset-password`, {
    method: "POST",
  });
}

export function bindOrReplaceStaffBadge(
  userId: string,
  payload: BindStaffBadgeRequestDto,
): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}/badge`, {
    method: "PUT",
    body: payload,
  });
}

export function unbindStaffBadge(userId: string): Promise<StaffDetailResponseDto> {
  return httpClient<StaffDetailResponseDto>(`/api/v1/staff/${userId}/badge`, {
    method: "DELETE",
  });
}
