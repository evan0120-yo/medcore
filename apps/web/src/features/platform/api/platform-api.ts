import type {
  CreateClinicOwnerRequestDto,
  CreateClinicOwnerResponseDto,
  CurrentUserResponseDto,
  PlatformClinicOwnerListResponseDto,
  PlatformLoginRequestDto,
  RescueClinicOwnerRequestDto,
  RescueClinicOwnerResponseDto,
} from "@/lib/api/generated/types.gen";
import { httpClient } from "@/lib/api/http-client";

export function platformLogin(payload: PlatformLoginRequestDto): Promise<CurrentUserResponseDto> {
  return httpClient<CurrentUserResponseDto>("/api/v1/platform/auth/login", {
    method: "POST",
    body: payload,
  });
}

export function fetchPlatformClinicOwners(): Promise<PlatformClinicOwnerListResponseDto> {
  return httpClient<PlatformClinicOwnerListResponseDto>("/api/v1/platform/clinic-owners");
}

export function createClinicOwner(
  payload: CreateClinicOwnerRequestDto,
): Promise<CreateClinicOwnerResponseDto> {
  return httpClient<CreateClinicOwnerResponseDto>("/api/v1/platform/clinic-owners", {
    method: "POST",
    body: payload,
  });
}

export function rescueClinicOwner(
  userId: string,
  payload: RescueClinicOwnerRequestDto,
): Promise<RescueClinicOwnerResponseDto> {
  return httpClient<RescueClinicOwnerResponseDto>(
    `/api/v1/platform/clinic-owners/${encodeURIComponent(userId)}/rescue`,
    {
      method: "POST",
      body: payload,
    },
  );
}
