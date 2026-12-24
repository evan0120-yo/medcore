import type {
  BadgeLoginRequestDto,
  ChangePasswordRequestDto,
  CurrentUserResponseDto,
  LoginOptionsResponseDto,
  LogoutAllResponseDto,
  MessageResponseDto,
  PasswordLoginRequestDto,
  UpdateLocaleRequestDto,
  UpdateLocaleResponseDto,
} from "@/lib/api/generated/types.gen";
import { ApiError, httpClient } from "@/lib/api/http-client";

export function fetchLoginOptions(): Promise<LoginOptionsResponseDto> {
  return httpClient<LoginOptionsResponseDto>("/api/v1/auth/login-options");
}

export async function fetchCurrentUser(): Promise<CurrentUserResponseDto | null> {
  try {
    return await httpClient<CurrentUserResponseDto>("/api/v1/auth/me");
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    throw error;
  }
}

export function loginWithPassword(
  payload: PasswordLoginRequestDto,
): Promise<CurrentUserResponseDto> {
  return httpClient<CurrentUserResponseDto>("/api/v1/auth/login/password", {
    method: "POST",
    body: payload,
  });
}

export function loginWithBadge(payload: BadgeLoginRequestDto): Promise<CurrentUserResponseDto> {
  return httpClient<CurrentUserResponseDto>("/api/v1/auth/login/badge", {
    method: "POST",
    body: payload,
  });
}

export function logoutCurrentDevice(): Promise<MessageResponseDto> {
  return httpClient<MessageResponseDto>("/api/v1/auth/logout", {
    method: "POST",
  });
}

export function logoutAllDevices(): Promise<LogoutAllResponseDto> {
  return httpClient<LogoutAllResponseDto>("/api/v1/auth/logout-all", {
    method: "POST",
  });
}

export function changeOwnPassword(
  payload: ChangePasswordRequestDto,
): Promise<CurrentUserResponseDto> {
  return httpClient<CurrentUserResponseDto>("/api/v1/me/change-password", {
    method: "POST",
    body: payload,
  });
}

export function updateOwnLocale(payload: UpdateLocaleRequestDto): Promise<UpdateLocaleResponseDto> {
  return httpClient<UpdateLocaleResponseDto>("/api/v1/me/locale", {
    method: "PATCH",
    body: payload,
  });
}
