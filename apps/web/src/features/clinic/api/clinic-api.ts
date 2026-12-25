import type {
  ClinicFieldSettingsResponseDto,
  ClinicPoliciesResponseDto,
  ClinicProfileResponseDto,
  UpdateClinicFieldSettingsRequestDto,
  UpdateClinicPoliciesRequestDto,
  UpdateClinicProfileRequestDto,
} from "@/lib/api/generated/types.gen";
import { httpClient } from "@/lib/api/http-client";

export function fetchClinicProfile(): Promise<ClinicProfileResponseDto> {
  return httpClient<ClinicProfileResponseDto>("/api/v1/clinic/profile");
}

export function updateClinicProfile(
  payload: UpdateClinicProfileRequestDto,
): Promise<ClinicProfileResponseDto> {
  return httpClient<ClinicProfileResponseDto>("/api/v1/clinic/profile", {
    method: "PATCH",
    body: payload,
  });
}

export function fetchClinicFieldSettings(): Promise<ClinicFieldSettingsResponseDto> {
  return httpClient<ClinicFieldSettingsResponseDto>("/api/v1/clinic/field-settings");
}

export function updateClinicFieldSettings(
  payload: UpdateClinicFieldSettingsRequestDto,
): Promise<ClinicFieldSettingsResponseDto> {
  return httpClient<ClinicFieldSettingsResponseDto>("/api/v1/clinic/field-settings", {
    method: "PUT",
    body: payload,
  });
}

export function fetchClinicPolicies(): Promise<ClinicPoliciesResponseDto> {
  return httpClient<ClinicPoliciesResponseDto>("/api/v1/clinic/policies");
}

export function updateClinicPolicies(
  payload: UpdateClinicPoliciesRequestDto,
): Promise<ClinicPoliciesResponseDto> {
  return httpClient<ClinicPoliciesResponseDto>("/api/v1/clinic/policies", {
    method: "PATCH",
    body: payload,
  });
}
