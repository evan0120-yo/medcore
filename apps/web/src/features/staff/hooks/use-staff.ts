import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { AUTH_CURRENT_USER_QUERY_KEY } from "@/features/auth/hooks/use-auth";
import { CLINIC_QUERY_KEYS } from "@/features/clinic/hooks/use-clinic-settings";
import {
  bindOrReplaceStaffBadge,
  createStaff,
  deactivateStaff,
  fetchPermissionCatalog,
  fetchStaffDetail,
  fetchStaffList,
  reactivateStaff,
  resetStaffPassword,
  type StaffListFilterParams,
  unbindStaffBadge,
  updateStaff,
} from "@/features/staff/api/staff-api";
import type {
  BindStaffBadgeRequestDto,
  CreateStaffRequestDto,
  UpdateStaffRequestDto,
} from "@/lib/api/generated/types.gen";

export const STAFF_QUERY_KEYS = {
  catalog: ["staff", "permission-catalog"] as const,
  list: (filters: StaffListFilterParams) => ["staff", "list", filters] as const,
  allLists: ["staff", "list"] as const,
  detail: (userId: string) => ["staff", "detail", userId] as const,
};

export function usePermissionCatalog(enabled = true) {
  return useQuery({
    queryKey: STAFF_QUERY_KEYS.catalog,
    queryFn: fetchPermissionCatalog,
    enabled,
    staleTime: 10 * 60 * 1000,
  });
}

export function useStaffList(filters: StaffListFilterParams) {
  return useQuery({
    queryKey: STAFF_QUERY_KEYS.list(filters),
    queryFn: () => fetchStaffList(filters),
  });
}

export function useStaffDetail(userId: string | null) {
  return useQuery({
    queryKey: STAFF_QUERY_KEYS.detail(userId ?? ""),
    queryFn: () => fetchStaffDetail(userId ?? ""),
    enabled: Boolean(userId),
  });
}

export function useCreateStaff() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateStaffRequestDto) => createStaff(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
    },
  });
}

export function useUpdateStaff() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, payload }: { userId: string; payload: UpdateStaffRequestDto }) =>
      updateStaff(userId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(STAFF_QUERY_KEYS.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
      void queryClient.invalidateQueries({ queryKey: AUTH_CURRENT_USER_QUERY_KEY });
    },
  });
}

export function useDeactivateStaff() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => deactivateStaff(userId),
    onSuccess: (updated) => {
      queryClient.setQueryData(STAFF_QUERY_KEYS.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
    },
  });
}

export function useReactivateStaff() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => reactivateStaff(userId),
    onSuccess: (updated) => {
      queryClient.setQueryData(STAFF_QUERY_KEYS.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
    },
  });
}

export function useResetStaffPassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => resetStaffPassword(userId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
    },
  });
}

export function useBindOrReplaceStaffBadge() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, payload }: { userId: string; payload: BindStaffBadgeRequestDto }) =>
      bindOrReplaceStaffBadge(userId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(STAFF_QUERY_KEYS.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
      void queryClient.invalidateQueries({ queryKey: AUTH_CURRENT_USER_QUERY_KEY });
    },
  });
}

export function useUnbindStaffBadge() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) => unbindStaffBadge(userId),
    onSuccess: (updated) => {
      queryClient.setQueryData(STAFF_QUERY_KEYS.detail(updated.id), updated);
      void queryClient.invalidateQueries({ queryKey: STAFF_QUERY_KEYS.allLists });
      void queryClient.invalidateQueries({ queryKey: CLINIC_QUERY_KEYS.policies });
      void queryClient.invalidateQueries({ queryKey: AUTH_CURRENT_USER_QUERY_KEY });
    },
  });
}
