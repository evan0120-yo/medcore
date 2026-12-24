import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import {
  changeOwnPassword,
  fetchCurrentUser,
  fetchLoginOptions,
  loginWithBadge,
  loginWithPassword,
  logoutAllDevices,
  logoutCurrentDevice,
  updateOwnLocale,
} from "@/features/auth/api/auth-api";
import type {
  BadgeLoginRequestDto,
  ChangePasswordRequestDto,
  CurrentUserResponseDto,
  PasswordLoginRequestDto,
  UpdateLocaleRequestDto,
} from "@/lib/api/generated/types.gen";
import { isSupportedLocale } from "@/lib/i18n/i18n";
import { useLocaleStore } from "@/stores/locale-store";

export const AUTH_CURRENT_USER_QUERY_KEY = ["auth", "me"] as const;
export const AUTH_LOGIN_OPTIONS_QUERY_KEY = ["auth", "login-options"] as const;

/** 查詢目前登入者上下文，並於登入成功時依 effectiveLocale 自動覆寫介面語系（對齊 01_02/D-18）。 */
export function useCurrentUser() {
  const setLocale = useLocaleStore((state) => state.setLocale);
  const currentLocale = useLocaleStore((state) => state.locale);

  const query = useQuery<CurrentUserResponseDto | null>({
    queryKey: AUTH_CURRENT_USER_QUERY_KEY,
    queryFn: fetchCurrentUser,
    retry: false,
    staleTime: 30_000,
  });

  const effectiveLocale = query.data?.effectiveLocale;
  useEffect(() => {
    if (
      effectiveLocale &&
      isSupportedLocale(effectiveLocale) &&
      effectiveLocale !== currentLocale
    ) {
      setLocale(effectiveLocale);
    }
  }, [effectiveLocale, currentLocale, setLocale]);

  return query;
}

export function useLoginOptions() {
  return useQuery({
    queryKey: AUTH_LOGIN_OPTIONS_QUERY_KEY,
    queryFn: fetchLoginOptions,
    staleTime: 60_000,
  });
}

export function usePasswordLogin() {
  const queryClient = useQueryClient();
  const setLocale = useLocaleStore((state) => state.setLocale);

  return useMutation({
    mutationFn: (payload: PasswordLoginRequestDto) => loginWithPassword(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, user);
      if (isSupportedLocale(user.effectiveLocale)) {
        setLocale(user.effectiveLocale);
      }
    },
  });
}

export function useBadgeLogin() {
  const queryClient = useQueryClient();
  const setLocale = useLocaleStore((state) => state.setLocale);

  return useMutation({
    mutationFn: (payload: BadgeLoginRequestDto) => loginWithBadge(payload),
    onSuccess: (user) => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, user);
      if (isSupportedLocale(user.effectiveLocale)) {
        setLocale(user.effectiveLocale);
      }
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logoutCurrentDevice,
    onSuccess: () => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, null);
      queryClient.removeQueries({ queryKey: ["audit"] });
      queryClient.removeQueries({ queryKey: ["platform"] });
    },
  });
}

export function useLogoutAll() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: logoutAllDevices,
    onSuccess: () => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, null);
      queryClient.removeQueries({ queryKey: ["audit"] });
      queryClient.removeQueries({ queryKey: ["platform"] });
    },
  });
}

export function useChangePassword() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: ChangePasswordRequestDto) => changeOwnPassword(payload),
    onSuccess: (updatedUser) => {
      queryClient.setQueryData(AUTH_CURRENT_USER_QUERY_KEY, updatedUser);
    },
  });
}

export function useUpdateLocale() {
  const queryClient = useQueryClient();
  const setLocale = useLocaleStore((state) => state.setLocale);

  return useMutation({
    mutationFn: (payload: UpdateLocaleRequestDto) => updateOwnLocale(payload),
    onSuccess: (res) => {
      if (isSupportedLocale(res.effectiveLocale)) {
        setLocale(res.effectiveLocale);
      }
      queryClient.setQueryData<CurrentUserResponseDto | null>(
        AUTH_CURRENT_USER_QUERY_KEY,
        (prev) =>
          prev
            ? {
                ...prev,
                preferredLocale: res.preferredLocale,
                effectiveLocale: res.effectiveLocale,
              }
            : prev,
      );
    },
  });
}
