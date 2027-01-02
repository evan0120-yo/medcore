import type {
  ApplyWeeklyTemplatesRequestDto,
  ApplyWeeklyTemplatesResponseDto,
  ClinicRoomDto,
  ClinicRoomListResponseDto,
  ClinicSessionDto,
  ClinicSessionListResponseDto,
  ClinicSessionMutationResponseDto,
  CreateRoomRequestDto,
  CreateSessionRequestDto,
  CreateShiftTemplateRequestDto,
  CreateWeeklyTemplateRequestDto,
  SchedulablePractitionerListResponseDto,
  SessionStatus,
  ShiftTemplateListResponseDto,
  ShiftTemplateMutationResponseDto,
  SubstituteSessionPractitionerRequestDto,
  SuspendSessionRequestDto,
  SuspendSessionResponseDto,
  UpdateRoomRequestDto,
  UpdateSessionRequestDto,
  UpdateShiftOverlapPrioritiesRequestDto,
  UpdateShiftTemplateRequestDto,
  UpdateWeeklyTemplateRequestDto,
  WeeklyScheduleTemplateListResponseDto,
  WeeklyScheduleTemplateMutationResponseDto,
} from "@/lib/api/generated/types.gen";
import { ApiError, httpClient } from "@/lib/api/http-client";

export interface ActiveConsultationSuspendDetails {
  inConsultationCount: number;
  pendingRegistrationCount: number;
  completedCount: number;
}

/** 解析停診 API 回傳之 409 SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION 明細供前端跳窗確認（對齊 02_03/D-03）。 */
export function parseActiveConsultationSuspendError(
  error: unknown,
): ActiveConsultationSuspendDetails | null {
  if (
    !(error instanceof ApiError) ||
    error.code !== "SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION" ||
    !error.details ||
    Array.isArray(error.details)
  ) {
    return null;
  }
  const details = error.details;
  return {
    inConsultationCount:
      typeof details.inConsultationCount === "number" ? details.inConsultationCount : 0,
    pendingRegistrationCount:
      typeof details.pendingRegistrationCount === "number" ? details.pendingRegistrationCount : 0,
    completedCount: typeof details.completedCount === "number" ? details.completedCount : 0,
  };
}

export interface SessionListFilterParams {
  startDate: string;
  endDate: string;
  roomId?: string;
  practitionerId?: string;
  status?: SessionStatus;
}

// ---------------------------------------------------------------------------
// 群組 1：診間維護
// ---------------------------------------------------------------------------

export function fetchRooms(includeInactive = true): Promise<ClinicRoomListResponseDto> {
  return httpClient<ClinicRoomListResponseDto>(
    `/api/v1/schedule/rooms?includeInactive=${String(includeInactive)}`,
  );
}

export function createRoom(payload: CreateRoomRequestDto): Promise<ClinicRoomDto> {
  return httpClient<ClinicRoomDto>("/api/v1/schedule/rooms", {
    method: "POST",
    body: payload,
  });
}

export function updateRoom(roomId: string, payload: UpdateRoomRequestDto): Promise<ClinicRoomDto> {
  return httpClient<ClinicRoomDto>(`/api/v1/schedule/rooms/${roomId}`, {
    method: "PATCH",
    body: payload,
  });
}

// ---------------------------------------------------------------------------
// 群組 2：動態班別時段與交錯派單優先序
// ---------------------------------------------------------------------------

export function fetchShiftTemplates(includeInactive = true): Promise<ShiftTemplateListResponseDto> {
  return httpClient<ShiftTemplateListResponseDto>(
    `/api/v1/schedule/shift-templates?includeInactive=${String(includeInactive)}`,
  );
}

export function createShiftTemplate(
  payload: CreateShiftTemplateRequestDto,
): Promise<ShiftTemplateMutationResponseDto> {
  return httpClient<ShiftTemplateMutationResponseDto>("/api/v1/schedule/shift-templates", {
    method: "POST",
    body: payload,
  });
}

export function updateShiftTemplate(
  shiftTemplateId: string,
  payload: UpdateShiftTemplateRequestDto,
): Promise<ShiftTemplateMutationResponseDto> {
  return httpClient<ShiftTemplateMutationResponseDto>(
    `/api/v1/schedule/shift-templates/${shiftTemplateId}`,
    {
      method: "PATCH",
      body: payload,
    },
  );
}

export function updateShiftOverlapPriorities(
  payload: UpdateShiftOverlapPrioritiesRequestDto,
): Promise<ShiftTemplateListResponseDto> {
  return httpClient<ShiftTemplateListResponseDto>(
    "/api/v1/schedule/shift-templates/overlap-priorities",
    {
      method: "PUT",
      body: payload,
    },
  );
}

// ---------------------------------------------------------------------------
// 群組 3：主診人員選單、每週固定門診範本與一鍵冪等套用
// ---------------------------------------------------------------------------

export function fetchSchedulablePractitioners(): Promise<SchedulablePractitionerListResponseDto> {
  return httpClient<SchedulablePractitionerListResponseDto>("/api/v1/schedule/practitioners");
}

export function fetchWeeklyTemplates(): Promise<WeeklyScheduleTemplateListResponseDto> {
  return httpClient<WeeklyScheduleTemplateListResponseDto>("/api/v1/schedule/weekly-templates");
}

export function createWeeklyTemplate(
  payload: CreateWeeklyTemplateRequestDto,
): Promise<WeeklyScheduleTemplateMutationResponseDto> {
  return httpClient<WeeklyScheduleTemplateMutationResponseDto>(
    "/api/v1/schedule/weekly-templates",
    {
      method: "POST",
      body: payload,
    },
  );
}

export function updateWeeklyTemplate(
  templateId: string,
  payload: UpdateWeeklyTemplateRequestDto,
): Promise<WeeklyScheduleTemplateMutationResponseDto> {
  return httpClient<WeeklyScheduleTemplateMutationResponseDto>(
    `/api/v1/schedule/weekly-templates/${templateId}`,
    {
      method: "PATCH",
      body: payload,
    },
  );
}

export async function deleteWeeklyTemplate(templateId: string): Promise<void> {
  await httpClient<undefined>(`/api/v1/schedule/weekly-templates/${templateId}`, {
    method: "DELETE",
  });
}

export function applyWeeklyTemplates(
  payload: ApplyWeeklyTemplatesRequestDto,
): Promise<ApplyWeeklyTemplatesResponseDto> {
  return httpClient<ApplyWeeklyTemplatesResponseDto>("/api/v1/schedule/weekly-templates/apply", {
    method: "POST",
    body: payload,
  });
}

// ---------------------------------------------------------------------------
// 群組 4：門診診次管理、整診代診與停診骨架
// ---------------------------------------------------------------------------

export function fetchSessions(
  params: SessionListFilterParams,
): Promise<ClinicSessionListResponseDto> {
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
  return httpClient<ClinicSessionListResponseDto>(`/api/v1/schedule/sessions?${search.toString()}`);
}

export function createSession(
  payload: CreateSessionRequestDto,
): Promise<ClinicSessionMutationResponseDto> {
  return httpClient<ClinicSessionMutationResponseDto>("/api/v1/schedule/sessions", {
    method: "POST",
    body: payload,
  });
}

export function updateSession(
  sessionId: string,
  payload: UpdateSessionRequestDto,
): Promise<ClinicSessionDto> {
  return httpClient<ClinicSessionDto>(`/api/v1/schedule/sessions/${sessionId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function substituteSessionPractitioner(
  sessionId: string,
  payload: SubstituteSessionPractitionerRequestDto,
): Promise<ClinicSessionMutationResponseDto> {
  return httpClient<ClinicSessionMutationResponseDto>(
    `/api/v1/schedule/sessions/${sessionId}/substitute`,
    {
      method: "POST",
      body: payload,
    },
  );
}

export function suspendSession(
  sessionId: string,
  payload: SuspendSessionRequestDto,
): Promise<SuspendSessionResponseDto> {
  return httpClient<SuspendSessionResponseDto>(`/api/v1/schedule/sessions/${sessionId}/suspend`, {
    method: "POST",
    body: payload,
  });
}
