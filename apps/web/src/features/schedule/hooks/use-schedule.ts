import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  applyWeeklyTemplates,
  createRoom,
  createSession,
  createShiftTemplate,
  createWeeklyTemplate,
  deleteWeeklyTemplate,
  fetchRooms,
  fetchSchedulablePractitioners,
  fetchSessions,
  fetchShiftTemplates,
  fetchWeeklyTemplates,
  type SessionListFilterParams,
  substituteSessionPractitioner,
  suspendSession,
  updateRoom,
  updateSession,
  updateShiftOverlapPriorities,
  updateShiftTemplate,
  updateWeeklyTemplate,
} from "@/features/schedule/api/schedule-api";
import type {
  ApplyWeeklyTemplatesRequestDto,
  CreateRoomRequestDto,
  CreateSessionRequestDto,
  CreateShiftTemplateRequestDto,
  CreateWeeklyTemplateRequestDto,
  SubstituteSessionPractitionerRequestDto,
  SuspendSessionRequestDto,
  UpdateRoomRequestDto,
  UpdateSessionRequestDto,
  UpdateShiftOverlapPrioritiesRequestDto,
  UpdateShiftTemplateRequestDto,
  UpdateWeeklyTemplateRequestDto,
} from "@/lib/api/generated/types.gen";

export const SCHEDULE_QUERY_KEYS = {
  all: ["schedule"] as const,
  roomsAll: ["schedule", "rooms"] as const,
  rooms: (includeInactive: boolean) => ["schedule", "rooms", includeInactive] as const,
  shiftsAll: ["schedule", "shift-templates"] as const,
  shifts: (includeInactive: boolean) => ["schedule", "shift-templates", includeInactive] as const,
  practitioners: ["schedule", "practitioners"] as const,
  weeklyTemplates: ["schedule", "weekly-templates"] as const,
  sessionsAll: ["schedule", "sessions"] as const,
  sessions: (params: SessionListFilterParams) => ["schedule", "sessions", params] as const,
};

export function useRooms(includeInactive = true, enabled = true) {
  return useQuery({
    queryKey: SCHEDULE_QUERY_KEYS.rooms(includeInactive),
    queryFn: () => fetchRooms(includeInactive),
    enabled,
  });
}

export function useCreateRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateRoomRequestDto) => createRoom(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.roomsAll });
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useUpdateRoom() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ roomId, payload }: { roomId: string; payload: UpdateRoomRequestDto }) =>
      updateRoom(roomId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.roomsAll });
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useShiftTemplates(includeInactive = true, enabled = true) {
  return useQuery({
    queryKey: SCHEDULE_QUERY_KEYS.shifts(includeInactive),
    queryFn: () => fetchShiftTemplates(includeInactive),
    enabled,
  });
}

export function useCreateShiftTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateShiftTemplateRequestDto) => createShiftTemplate(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.shiftsAll });
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useUpdateShiftTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      shiftTemplateId,
      payload,
    }: {
      shiftTemplateId: string;
      payload: UpdateShiftTemplateRequestDto;
    }) => updateShiftTemplate(shiftTemplateId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.shiftsAll });
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useUpdateShiftOverlapPriorities() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdateShiftOverlapPrioritiesRequestDto) =>
      updateShiftOverlapPriorities(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.shiftsAll });
    },
  });
}

export function useSchedulablePractitioners(enabled = true) {
  return useQuery({
    queryKey: SCHEDULE_QUERY_KEYS.practitioners,
    queryFn: () => fetchSchedulablePractitioners(),
    enabled,
  });
}

export function useWeeklyTemplates(enabled = true) {
  return useQuery({
    queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates,
    queryFn: () => fetchWeeklyTemplates(),
    enabled,
  });
}

export function useCreateWeeklyTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateWeeklyTemplateRequestDto) => createWeeklyTemplate(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useUpdateWeeklyTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      templateId,
      payload,
    }: {
      templateId: string;
      payload: UpdateWeeklyTemplateRequestDto;
    }) => updateWeeklyTemplate(templateId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useDeleteWeeklyTemplate() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (templateId: string) => deleteWeeklyTemplate(templateId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.weeklyTemplates });
    },
  });
}

export function useApplyWeeklyTemplates() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ApplyWeeklyTemplatesRequestDto) => applyWeeklyTemplates(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.sessionsAll });
      void queryClient.invalidateQueries({ queryKey: ["registrations"] });
    },
  });
}

export function useSessions(params: SessionListFilterParams, enabled = true) {
  return useQuery({
    queryKey: SCHEDULE_QUERY_KEYS.sessions(params),
    queryFn: () => fetchSessions(params),
    placeholderData: keepPreviousData,
    enabled: Boolean(params.startDate && params.endDate) && enabled,
  });
}

export function useCreateSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateSessionRequestDto) => createSession(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.sessionsAll });
      void queryClient.invalidateQueries({ queryKey: ["registrations"] });
    },
  });
}

export function useUpdateSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ sessionId, payload }: { sessionId: string; payload: UpdateSessionRequestDto }) =>
      updateSession(sessionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.sessionsAll });
      void queryClient.invalidateQueries({ queryKey: ["registrations"] });
    },
  });
}

export function useSubstituteSessionPractitioner() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      payload,
    }: {
      sessionId: string;
      payload: SubstituteSessionPractitionerRequestDto;
    }) => substituteSessionPractitioner(sessionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.sessionsAll });
      void queryClient.invalidateQueries({ queryKey: ["registrations"] });
    },
  });
}

export function useSuspendSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      sessionId,
      payload,
    }: {
      sessionId: string;
      payload: SuspendSessionRequestDto;
    }) => suspendSession(sessionId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: SCHEDULE_QUERY_KEYS.sessionsAll });
      void queryClient.invalidateQueries({ queryKey: ["registrations"] });
    },
  });
}
