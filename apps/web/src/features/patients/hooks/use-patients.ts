import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  createPatient,
  fetchPatientAllergies,
  fetchPatientClinicalBackground,
  fetchPatientDetail,
  fetchPatients,
  type PatientListFilterParams,
  updatePatient,
  updatePatientAllergies,
  updatePatientClinicalBackground,
} from "@/features/patients/api/patients-api";
import type {
  CreatePatientRequestDto,
  UpdatePatientAllergiesRequestDto,
  UpdatePatientClinicalBackgroundRequestDto,
  UpdatePatientRequestDto,
} from "@/lib/api/generated/types.gen";

export const PATIENTS_QUERY_KEYS = {
  all: ["patients"] as const,
  lists: ["patients", "list"] as const,
  list: (params: PatientListFilterParams) => ["patients", "list", params] as const,
  detail: (patientId: string) => ["patients", "detail", patientId] as const,
  clinicalBackground: (patientId: string) =>
    ["patients", "clinical-background", patientId] as const,
  allergies: (patientId: string) => ["patients", "allergies", patientId] as const,
};

export function usePatients(params: PatientListFilterParams, enabled = true) {
  return useQuery({
    queryKey: PATIENTS_QUERY_KEYS.list(params),
    queryFn: () => fetchPatients(params),
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function usePatientDetail(patientId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: PATIENTS_QUERY_KEYS.detail(patientId ?? ""),
    queryFn: () => fetchPatientDetail(patientId ?? ""),
    enabled: Boolean(patientId) && enabled,
  });
}

export function useCreatePatient() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreatePatientRequestDto) => createPatient(payload),
    onSuccess: (created) => {
      queryClient.setQueryData(PATIENTS_QUERY_KEYS.detail(created.id), created);
      void queryClient.invalidateQueries({ queryKey: PATIENTS_QUERY_KEYS.lists });
    },
  });
}

export function useUpdatePatient(patientId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdatePatientRequestDto) => updatePatient(patientId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(PATIENTS_QUERY_KEYS.detail(patientId), updated);
      void queryClient.invalidateQueries({ queryKey: PATIENTS_QUERY_KEYS.lists });
    },
  });
}

export function usePatientClinicalBackground(patientId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: PATIENTS_QUERY_KEYS.clinicalBackground(patientId ?? ""),
    queryFn: () => fetchPatientClinicalBackground(patientId ?? ""),
    enabled: Boolean(patientId) && enabled,
  });
}

export function useUpdatePatientClinicalBackground(patientId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdatePatientClinicalBackgroundRequestDto) =>
      updatePatientClinicalBackground(patientId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(PATIENTS_QUERY_KEYS.clinicalBackground(patientId), updated);
      void queryClient.invalidateQueries({ queryKey: PATIENTS_QUERY_KEYS.detail(patientId) });
    },
  });
}

export function usePatientAllergies(patientId: string | undefined, enabled = false) {
  return useQuery({
    queryKey: PATIENTS_QUERY_KEYS.allergies(patientId ?? ""),
    queryFn: () => fetchPatientAllergies(patientId ?? ""),
    enabled: Boolean(patientId) && enabled,
  });
}

export function useUpdatePatientAllergies(patientId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: UpdatePatientAllergiesRequestDto) =>
      updatePatientAllergies(patientId, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(PATIENTS_QUERY_KEYS.allergies(patientId), updated);
      void queryClient.invalidateQueries({ queryKey: PATIENTS_QUERY_KEYS.detail(patientId) });
      void queryClient.invalidateQueries({ queryKey: PATIENTS_QUERY_KEYS.lists });
    },
  });
}
