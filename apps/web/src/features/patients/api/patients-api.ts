import type {
  CreatePatientRequestDto,
  PatientAllergyDetailResponseDto,
  PatientClinicalBackgroundResponseDto,
  PatientDetailResponseDto,
  PatientListResponseDto,
  UpdatePatientAllergiesRequestDto,
  UpdatePatientClinicalBackgroundRequestDto,
  UpdatePatientRequestDto,
} from "@/lib/api/generated/types.gen";
import { ApiError, httpClient } from "@/lib/api/http-client";

export interface PatientListFilterParams {
  q?: string;
  page?: number;
  pageSize?: number;
}

export interface DuplicateCandidateSummary {
  id: string;
  chartNo: string;
  name: string;
  birthDate: string;
  phone: string | null;
}

export interface PotentialDuplicateErrorInfo {
  matchReasons: string[];
  candidates: DuplicateCandidateSummary[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toDuplicateCandidate(raw: unknown): DuplicateCandidateSummary | null {
  if (!isRecord(raw)) {
    return null;
  }
  if (
    typeof raw.id !== "string" ||
    typeof raw.chartNo !== "string" ||
    typeof raw.name !== "string" ||
    typeof raw.birthDate !== "string"
  ) {
    return null;
  }
  return {
    id: raw.id,
    chartNo: raw.chartNo,
    name: raw.name,
    birthDate: raw.birthDate,
    phone: typeof raw.phone === "string" ? raw.phone : null,
  };
}

/** 解析 E1 重複證件硬阻擋錯誤詳情（回傳本診所既有病人摘要供一鍵選取，對齊 02_01/D-05）。 */
export function parseDuplicateDocumentError(error: unknown): DuplicateCandidateSummary | null {
  if (
    !(error instanceof ApiError) ||
    error.code !== "PATIENT_DUPLICATE_DOCUMENT" ||
    !isRecord(error.details)
  ) {
    return null;
  }
  return toDuplicateCandidate(error.details.existingPatient);
}

/** 解析 E2 無證件疑似重複軟警示詳情（回傳命中原因與候選病人清單，對齊 02_01/D-05）。 */
export function parsePotentialDuplicateError(error: unknown): PotentialDuplicateErrorInfo | null {
  if (
    !(error instanceof ApiError) ||
    error.code !== "PATIENT_POTENTIAL_DUPLICATE" ||
    !isRecord(error.details)
  ) {
    return null;
  }
  const rawReasons = Array.isArray(error.details.matchReasons) ? error.details.matchReasons : [];
  const rawCandidates = Array.isArray(error.details.candidates) ? error.details.candidates : [];
  const matchReasons = rawReasons.filter((item): item is string => typeof item === "string");
  const candidates = rawCandidates
    .map(toDuplicateCandidate)
    .filter((item): item is DuplicateCandidateSummary => item !== null);
  return { matchReasons, candidates };
}

export function fetchPatients(params: PatientListFilterParams): Promise<PatientListResponseDto> {
  const search = new URLSearchParams();
  if (params.q && params.q.trim()) {
    search.set("q", params.q.trim());
  }
  if (params.page !== undefined) {
    search.set("page", String(params.page));
  }
  if (params.pageSize !== undefined) {
    search.set("pageSize", String(params.pageSize));
  }
  const query = search.toString();
  return httpClient<PatientListResponseDto>(
    query ? `/api/v1/patients?${query}` : "/api/v1/patients",
  );
}

export function fetchPatientDetail(patientId: string): Promise<PatientDetailResponseDto> {
  return httpClient<PatientDetailResponseDto>(`/api/v1/patients/${patientId}`);
}

export function createPatient(payload: CreatePatientRequestDto): Promise<PatientDetailResponseDto> {
  return httpClient<PatientDetailResponseDto>("/api/v1/patients", {
    method: "POST",
    body: payload,
  });
}

export function updatePatient(
  patientId: string,
  payload: UpdatePatientRequestDto,
): Promise<PatientDetailResponseDto> {
  return httpClient<PatientDetailResponseDto>(`/api/v1/patients/${patientId}`, {
    method: "PATCH",
    body: payload,
  });
}

export function fetchPatientClinicalBackground(
  patientId: string,
): Promise<PatientClinicalBackgroundResponseDto> {
  return httpClient<PatientClinicalBackgroundResponseDto>(
    `/api/v1/patients/${patientId}/clinical-background`,
  );
}

export function updatePatientClinicalBackground(
  patientId: string,
  payload: UpdatePatientClinicalBackgroundRequestDto,
): Promise<PatientClinicalBackgroundResponseDto> {
  return httpClient<PatientClinicalBackgroundResponseDto>(
    `/api/v1/patients/${patientId}/clinical-background`,
    {
      method: "PUT",
      body: payload,
    },
  );
}

export function fetchPatientAllergies(patientId: string): Promise<PatientAllergyDetailResponseDto> {
  return httpClient<PatientAllergyDetailResponseDto>(`/api/v1/patients/${patientId}/allergies`);
}

export function updatePatientAllergies(
  patientId: string,
  payload: UpdatePatientAllergiesRequestDto,
): Promise<PatientAllergyDetailResponseDto> {
  return httpClient<PatientAllergyDetailResponseDto>(`/api/v1/patients/${patientId}/allergies`, {
    method: "PUT",
    body: payload,
  });
}
