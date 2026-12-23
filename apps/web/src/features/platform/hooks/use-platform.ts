import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { AUTH_CURRENT_USER_QUERY_KEY } from "@/features/auth/hooks/use-auth";
import {
  createClinicOwner,
  fetchPlatformClinicOwners,
  platformLogin,
  rescueClinicOwner,
} from "@/features/platform/api/platform-api";
import type {
  CreateClinicOwnerRequestDto,
  PlatformLoginRequestDto,
  RescueClinicOwnerRequestDto,
} from "@/lib/api/generated/types.gen";
import { isSupportedLocale } from "@/lib/i18n/i18n";
import { useLocaleStore } from "@/stores/locale-store";

export const PLATFORM_CLINIC_OWNERS_QUERY_KEY = ["platform", "clinic-owners"] as const;

export function usePlatformLogin() {
  const queryClient = useQueryClient();
  const setLocale = useLocaleStore((state) => state.setLocale);

  return useMutation({
    mutationFn: (payload: PlatformLoginRequestDto) => platformLogin(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, user);
      if (isSupportedLocale(user.effectiveLocale)) {
        setLocale(user.effectiveLocale);
      }
    },
  });
}

export function usePlatformClinicOwners() {
  return useQuery({
    queryKey: PLATFORM_CLINIC_OWNERS_QUERY_KEY,
    queryFn: fetchPlatformClinicOwners,
  });
}

export function useCreateClinicOwner() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: CreateClinicOwnerRequestDto) => createClinicOwner(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: PLATFORM_CLINIC_OWNERS_QUERY_KEY });
    },
  });
}

export function useRescueClinicOwner() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ userId, payload }: { userId: string; payload: RescueClinicOwnerRequestDto }) =>
      rescueClinicOwner(userId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: PLATFORM_CLINIC_OWNERS_QUERY_KEY });
    },
  });
}
