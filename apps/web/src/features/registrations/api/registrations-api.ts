import type {
  CancelRegistrationRequestDto,
  CreateRegistrationRequestDto,
  RegistrationDetailResponseDto,
  RegistrationItemDto,
  RegistrationListResponseDto,
  RegistrationSessionListResponseDto,
  RegistrationStatus,
  RescheduleRegistrationRequestDto,
  SessionStatus,
} from "@/lib/api/generated/types.gen";
import { ApiError, httpClient } from "@/lib/api/http-client";

export interface RegistrationSessionFilterParams {
  startDate: string;
  endDate: string;
  roomId?: string;
  practitionerId?: string;
  status?: SessionStatus;
}

export interface RegistrationListFilterParams {
  sessionId?: string;
  status?: RegistrationStatus;
  patientId?: string;
  q?: string;
}

export interface SessionFullErrorDetails {
  activeCount: number;
  maxQuota: number;
}

/** 解析 409 REGISTRATION_SESSION_FULL 明細供前端跳出超額加號二次確認（對齊 02_03/D-08、TC-037）。 */
export function parseSessionFullError(error: unknown): SessionFullErrorDetails | null {
  if (
    !(error instanceof ApiError) ||
    error.code !== "REGISTRATION_SESSION_FULL" ||
    !error.details ||
    Array.isArray(error.details)
  ) {
    return null;
  }
  const details = error.details;
  if (typeof details.activeCount !== "number" || typeof details.maxQuota !== "number") {
    return null;
  }
  return {
    activeCount: details.activeCount,
    maxQuota: details.maxQuota,
  };
}

// ---------------------------------------------------------------------------
// 1. 掛號用診次即時名額摘要（API #3）
// ---------------------------------------------------------------------------

export function fetchRegistrationSessions(
  params: RegistrationSessionFilterParams,
): Promise<RegistrationSessionListResponseDto> {
  const search = new URLSearchParams();
  search.set("startDate", params.startDate);
  search.set("endDate", params.endDate);
  if (params.roomId) {
    search.set("roomId", params.roomId);
  }
  if (params.practitionerId) {
    search.set("practitionerId", params.practitionerId);
  }
  if (params.status) {
    search.set("status", params.status);
  }
  return httpClient<RegistrationSessionListResponseDto>(
    `/api/v1/registrations/sessions?${search.toString()}`,
  );
}

// ---------------------------------------------------------------------------
// 2. 掛號名單與停診待改約聯絡清單（API #4）
// ---------------------------------------------------------------------------

export function fetchRegistrations(
  params: RegistrationListFilterParams,
): Promise<RegistrationListResponseDto> {
  const search = new URLSearchParams();
  if (params.sessionId) {
    search.set("sessionId", params.sessionId);
  }
  if (params.status) {
    search.set("status", params.status);
  }
  if (params.patientId) {
    search.set("patientId", params.patientId);
  }
  if (params.q && params.q.trim().length > 0) {
    search.set("q", params.q.trim());
  }
  const qs = search.toString();
  return httpClient<RegistrationListResponseDto>(
    qs ? `/api/v1/registrations?${qs}` : "/api/v1/registrations",
  );
}

// ---------------------------------------------------------------------------
// 3. 單筆掛號詳情（含改掛軌跡與臨床顯隱能力旗標，API #5）
// ---------------------------------------------------------------------------

export function fetchRegistrationDetail(
  registrationId: string,
): Promise<RegistrationDetailResponseDto> {
  return httpClient<RegistrationDetailResponseDto>(`/api/v1/registrations/${registrationId}`);
}

// ---------------------------------------------------------------------------
// 4. 雙軌建立掛號（預約／現場、額滿加號確認，API #6）
// ---------------------------------------------------------------------------

export function createRegistration(
  payload: CreateRegistrationRequestDto,
): Promise<RegistrationItemDto> {
  return httpClient<RegistrationItemDto>("/api/v1/registrations", {
    method: "POST",
    body: payload,
  });
}

// ---------------------------------------------------------------------------
// 5. 併發原子跨診次改掛／停診改約（API #7）
// ---------------------------------------------------------------------------

export function rescheduleRegistration(
  registrationId: string,
  payload: RescheduleRegistrationRequestDto,
): Promise<RegistrationDetailResponseDto> {
  return httpClient<RegistrationDetailResponseDto>(
    `/api/v1/registrations/${registrationId}/reschedule`,
    {
      method: "POST",
      body: payload,
    },
  );
}

// ---------------------------------------------------------------------------
// 6. 安全退掛（API #8）
// ---------------------------------------------------------------------------

export function cancelRegistration(
  registrationId: string,
  payload: CancelRegistrationRequestDto,
): Promise<RegistrationItemDto> {
  return httpClient<RegistrationItemDto>(`/api/v1/registrations/${registrationId}/cancel`, {
    method: "POST",
    body: payload,
  });
}
