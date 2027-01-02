import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  cancelRegistration,
  createRegistration,
  fetchRegistrationDetail,
  fetchRegistrations,
  fetchRegistrationSessions,
  type RegistrationListFilterParams,
  type RegistrationSessionFilterParams,
  rescheduleRegistration,
} from "@/features/registrations/api/registrations-api";
import type {
  CancelRegistrationRequestDto,
  CreateRegistrationRequestDto,
  RescheduleRegistrationRequestDto,
} from "@/lib/api/generated/types.gen";

export const REGISTRATIONS_QUERY_KEYS = {
  all: ["registrations"] as const,
  sessionsAll: ["registrations", "sessions"] as const,
  sessions: (params: RegistrationSessionFilterParams) =>
    ["registrations", "sessions", params] as const,
  listsAll: ["registrations", "list"] as const,
  list: (params: RegistrationListFilterParams) => ["registrations", "list", params] as const,
  detail: (registrationId: string) => ["registrations", "detail", registrationId] as const,
};

export function useRegistrationSessions(params: RegistrationSessionFilterParams, enabled = true) {
  return useQuery({
    queryKey: REGISTRATIONS_QUERY_KEYS.sessions(params),
    queryFn: () => fetchRegistrationSessions(params),
    placeholderData: keepPreviousData,
    enabled: Boolean(params.startDate && params.endDate) && enabled,
  });
}

export function useRegistrations(params: RegistrationListFilterParams, enabled = true) {
  return useQuery({
    queryKey: REGISTRATIONS_QUERY_KEYS.list(params),
    queryFn: () => fetchRegistrations(params),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useRegistrationDetail(registrationId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: REGISTRATIONS_QUERY_KEYS.detail(registrationId ?? ""),
    queryFn: () => fetchRegistrationDetail(registrationId ?? ""),
    enabled: Boolean(registrationId) && enabled,
  });
}

export function useCreateRegistration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateRegistrationRequestDto) => createRegistration(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: REGISTRATIONS_QUERY_KEYS.all });
      void queryClient.invalidateQueries({ queryKey: ["schedule", "sessions"] });
    },
  });
}

export function useRescheduleRegistration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      registrationId,
      payload,
    }: {
      registrationId: string;
      payload: RescheduleRegistrationRequestDto;
    }) => rescheduleRegistration(registrationId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(REGISTRATIONS_QUERY_KEYS.detail(updated.item.id), updated);
      void queryClient.invalidateQueries({ queryKey: REGISTRATIONS_QUERY_KEYS.all });
      void queryClient.invalidateQueries({ queryKey: ["schedule", "sessions"] });
    },
  });
}

export function useCancelRegistration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      registrationId,
      payload,
    }: {
      registrationId: string;
      payload: CancelRegistrationRequestDto;
    }) => cancelRegistration(registrationId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: REGISTRATIONS_QUERY_KEYS.all });
      void queryClient.invalidateQueries({ queryKey: ["schedule", "sessions"] });
    },
  });
}
