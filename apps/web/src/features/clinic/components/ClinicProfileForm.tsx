import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  useClinicProfile,
  useUpdateClinicProfile,
} from "@/features/clinic/hooks/use-clinic-settings";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { FieldSettingItemDto, Locale } from "@/lib/api/generated/types.gen";
import { SUPPORTED_LOCALES } from "@/lib/i18n/i18n";

export interface ClinicProfileFormProps {
  canManage: boolean;
}

export function ClinicProfileForm({ canManage }: ClinicProfileFormProps) {
  const { t } = useTranslation("clinic");
  const { t: tCommon } = useTranslation("common");

  const { data, isLoading, isError, error } = useClinicProfile();
  const updateProfile = useUpdateClinicProfile();

  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");
  const [defaultLocale, setDefaultLocale] = useState<Locale>("zh-TW");
  const [responsibleDoctorName, setResponsibleDoctorName] = useState("");
  const [institutionCode, setInstitutionCode] = useState("");
  const [specialty, setSpecialty] = useState("");
  const [practiceLicenseNumber, setPracticeLicenseNumber] = useState("");
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (!data) {
      return;
    }
    setName(data.name);
    setAddress(data.address);
    setPhone(data.phone);
    setDefaultLocale(data.defaultLocale);
    setResponsibleDoctorName(data.responsibleDoctorName ?? "");
    setInstitutionCode(data.institutionCode ?? "");
    setSpecialty(data.specialty ?? "");
    setPracticeLicenseNumber(data.practiceLicenseNumber ?? "");
  }, [data]);

  const ruleMap = new Map<string, FieldSettingItemDto>();
  if (data) {
    for (const rule of data.fieldSettings) {
      ruleMap.set(rule.fieldKey, rule);
    }
  }

  const isFieldVisible = (fieldKey: string) => ruleMap.get(fieldKey)?.isVisible ?? true;
  const isFieldRequired = (fieldKey: string) => {
    const rule = ruleMap.get(fieldKey);
    return Boolean(rule?.isVisible && rule.isRequired);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canManage) {
      return;
    }
    setSavedNotice(false);
    updateProfile.mutate(
      {
        name: name.trim(),
        address: address.trim(),
        phone: phone.trim(),
        defaultLocale,
        responsibleDoctorName: responsibleDoctorName.trim() || null,
        institutionCode: institutionCode.trim() || null,
        specialty: specialty.trim() || null,
        practiceLicenseNumber: practiceLicenseNumber.trim() || null,
      },
      {
        onSuccess: () => {
          setSavedNotice(true);
        },
      },
    );
  };

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          {tCommon("common.loading")}
        </CardContent>
      </Card>
    );
  }

  if (isError) {
    return (
      <Card>
        <CardContent className="py-6">
          <p role="alert" className="text-sm text-destructive">
            {resolveApiErrorMessage(error, tCommon)}
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>{t("profile.title")}</CardTitle>
            <CardDescription>{t("profile.description")}</CardDescription>
          </div>
          {!canManage && <Badge variant="secondary">{tCommon("common.readOnly")}</Badge>}
        </div>
      </CardHeader>
      <CardContent>
        {!canManage && (
          <div className="mb-4 rounded-md border border-border bg-secondary/50 px-3 py-2 text-xs text-muted-foreground">
            {t("profile.readOnlyNotice")}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="clinic-name">
                {t("profile.name")} <span className="text-destructive">*</span>
              </Label>
              <Input
                id="clinic-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                disabled={!canManage || updateProfile.isPending}
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="clinic-phone">
                {t("profile.phone")} <span className="text-destructive">*</span>
              </Label>
              <Input
                id="clinic-phone"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                disabled={!canManage || updateProfile.isPending}
                required
              />
            </div>

            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="clinic-address">
                {t("profile.address")} <span className="text-destructive">*</span>
              </Label>
              <Input
                id="clinic-address"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                disabled={!canManage || updateProfile.isPending}
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="clinic-default-locale">
                {t("profile.defaultLocale")} <span className="text-destructive">*</span>
              </Label>
              <Select
                id="clinic-default-locale"
                value={defaultLocale}
                onChange={(e) => setDefaultLocale(e.target.value as Locale)}
                disabled={!canManage || updateProfile.isPending}
              >
                {SUPPORTED_LOCALES.map((loc) => (
                  <option key={loc} value={loc}>
                    {tCommon(`locale.options.${loc}`)}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid gap-4 border-t border-border pt-4 sm:grid-cols-2">
            {isFieldVisible("responsible_doctor_name") && (
              <div className="space-y-1.5">
                <Label htmlFor="clinic-responsible-doctor">
                  {t("profile.responsible_doctor_name")}
                  {isFieldRequired("responsible_doctor_name") && (
                    <span className="ml-1 text-destructive">*</span>
                  )}
                </Label>
                <Input
                  id="clinic-responsible-doctor"
                  value={responsibleDoctorName}
                  onChange={(e) => setResponsibleDoctorName(e.target.value)}
                  disabled={!canManage || updateProfile.isPending}
                  required={isFieldRequired("responsible_doctor_name")}
                />
              </div>
            )}

            {isFieldVisible("institution_code") && (
              <div className="space-y-1.5">
                <Label htmlFor="clinic-institution-code">
                  {t("profile.institution_code")}
                  {isFieldRequired("institution_code") && (
                    <span className="ml-1 text-destructive">*</span>
                  )}
                </Label>
                <Input
                  id="clinic-institution-code"
                  value={institutionCode}
                  onChange={(e) => setInstitutionCode(e.target.value)}
                  placeholder="3501010001"
                  maxLength={10}
                  disabled={!canManage || updateProfile.isPending}
                  required={isFieldRequired("institution_code")}
                />
                <p className="text-xs text-muted-foreground">{t("profile.institutionCodeHint")}</p>
              </div>
            )}

            {isFieldVisible("specialty") && (
              <div className="space-y-1.5">
                <Label htmlFor="clinic-specialty">
                  {t("profile.specialty")}
                  {isFieldRequired("specialty") && <span className="ml-1 text-destructive">*</span>}
                </Label>
                <Input
                  id="clinic-specialty"
                  value={specialty}
                  onChange={(e) => setSpecialty(e.target.value)}
                  disabled={!canManage || updateProfile.isPending}
                  required={isFieldRequired("specialty")}
                />
              </div>
            )}

            {isFieldVisible("practice_license_number") && (
              <div className="space-y-1.5">
                <Label htmlFor="clinic-practice-license">
                  {t("profile.practice_license_number")}
                  {isFieldRequired("practice_license_number") && (
                    <span className="ml-1 text-destructive">*</span>
                  )}
                </Label>
                <Input
                  id="clinic-practice-license"
                  value={practiceLicenseNumber}
                  onChange={(e) => setPracticeLicenseNumber(e.target.value)}
                  disabled={!canManage || updateProfile.isPending}
                  required={isFieldRequired("practice_license_number")}
                />
              </div>
            )}
          </div>

          {savedNotice && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              {t("profile.saveSuccess")}
            </div>
          )}

          {updateProfile.isError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(updateProfile.error, tCommon)}
            </div>
          )}

          {canManage && (
            <div className="flex justify-end">
              <Button type="submit" disabled={updateProfile.isPending}>
                {updateProfile.isPending ? tCommon("common.saving") : tCommon("common.save")}
              </Button>
            </div>
          )}
        </form>
      </CardContent>
    </Card>
  );
}
