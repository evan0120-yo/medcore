import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  AUTH_CURRENT_USER_QUERY_KEY,
  AUTH_LOGIN_OPTIONS_QUERY_KEY,
} from "@/features/auth/hooks/use-auth";
import {
  fetchClinicFieldSettings,
  fetchClinicPolicies,
  fetchClinicProfile,
  updateClinicFieldSettings,
  updateClinicPolicies,
  updateClinicProfile,
} from "@/features/clinic/api/clinic-api";
import type {
  UpdateClinicFieldSettingsRequestDto,
  UpdateClinicPoliciesRequestDto,
  UpdateClinicProfileRequestDto,
} from "@/lib/api/generated/types.gen";

export const CLINIC_QUERY_KEYS = {
  profile: ["clinic", "profile"] as const,
  fieldSettings: ["clinic", "field-settings"] as const,
  policies: ["clinic", "policies"] as const,
};

export function useClinicProfile(enabled = true) {
  return useQuery({
    queryKey: CLINIC_QUERY_KEYS.profile,
    queryFn: fetchClinicProfile,
    enabled,
  });
}

export function useUpdateClinicProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdateClinicProfileRequestDto) => updateClinicProfile(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(CLINIC_QUERY_KEYS.profile, updated);
      void queryClient.invalidateQueries({ queryKey: AUTH_CURRENT_USER_QUERY_KEY });
      void queryClient.invalidateQueries({ queryKey: AUTH_LOGIN_OPTIONS_QUERY_KEY });
    },
  });
}

export function useClinicFieldSettings(enabled = true) {
  return useQuery({
    queryKey: CLINIC_QUERY_KEYS.fieldSettings,
    queryFn: fetchClinicFieldSettings,
    enabled,
  });
}

export function useUpdateClinicFieldSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdateClinicFieldSettingsRequestDto) =>
      updateClinicFieldSettings(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(CLINIC_QUERY_KEYS.fieldSettings, updated);
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.profile });
      void queryClient.invalidateQueries({ queryKey: ["patients"] });
    },
  });
}

export function useClinicPolicies(enabled = true) {
  return useQuery({
    queryKey: CLINIC_QUERY_KEYS.policies,
    queryFn: fetchClinicPolicies,
    enabled,
  });
}

export function useUpdateClinicPolicies() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdateClinicPoliciesRequestDto) => updateClinicPolicies(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(CLINIC_QUERY_KEYS.policies, updated);
      void queryClient.invalidateQueries({ queryKey: AUTH_LOGIN_OPTIONS_QUERY_KEY });
    },
  });
}
