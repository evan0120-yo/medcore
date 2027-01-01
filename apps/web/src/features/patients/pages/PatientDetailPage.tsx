import { ArrowLeft, ShieldCheck, UserRound } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import { AllergyAlertBadge } from "@/features/patients/components/AllergyAlertBadge";
import { AllergyDrawer } from "@/features/patients/components/AllergyDrawer";
import { ClinicalBackgroundPanel } from "@/features/patients/components/ClinicalBackgroundPanel";
import { usePatientDetail, useUpdatePatient } from "@/features/patients/hooks/use-patients";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  FieldSettingItemDto,
  PatientGender,
  PatientIdType,
} from "@/lib/api/generated/types.gen";

const PATIENT_GENDERS: PatientGender[] = ["MALE", "FEMALE", "OTHER", "UNKNOWN"];
const PATIENT_ID_TYPES: PatientIdType[] = [
  "NATIONAL_ID",
  "RESIDENT_CERT",
  "PASSPORT",
  "ENTRY_PERMIT",
  "OTHER",
  "NONE",
];

function getAdminFieldRule(
  fieldSettings: FieldSettingItemDto[],
  fieldKey: string,
): { isVisible: boolean; isRequired: boolean } {
  const matched = fieldSettings.find((item) => item.fieldKey === fieldKey);
  if (!matched) {
    return {
      isVisible: true,
      isRequired: fieldKey === "phone" || fieldKey === "address",
    };
  }
  return {
    isVisible: matched.isVisible,
    isRequired: matched.isVisible && matched.isRequired,
  };
}

/** 病人詳情頁（/patients/:patientId；唯讀病歷號、動態行政編輯、初診健康背景＋他院用藥、防窺 ⚠️ 抽屜，絕無刪除按鈕）。 */
export function PatientDetailPage() {
  const { patientId } = useParams<{ patientId: string }>();
  const { t } = useTranslation("patients");
  const { t: tCommon } = useTranslation("common");

  const { data: user } = useCurrentUser();
  const canManagePatients = Boolean(user?.permissions.includes("PATIENT_MANAGE"));

  const { data: patient, isLoading, isError, error } = usePatientDetail(patientId);
  const updatePatientMutation = useUpdatePatient(patientId ?? "");

  const [name, setName] = useState("");
  const [gender, setGender] = useState<PatientGender>("FEMALE");
  const [birthDate, setBirthDate] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [idType, setIdType] = useState<PatientIdType>("NONE");
  const [idNumber, setIdNumber] = useState("");
  const [emergencyContactName, setEmergencyContactName] = useState("");
  const [emergencyContactRelation, setEmergencyContactRelation] = useState("");
  const [emergencyContactPhone, setEmergencyContactPhone] = useState("");
  const [notes, setNotes] = useState("");

  const [clientError, setClientError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);
  const [allergyDrawerOpen, setAllergyDrawerOpen] = useState(false);

  useEffect(() => {
    if (!patient) {
      return;
    }
    setName(patient.name);
    setGender(patient.gender);
    setBirthDate(patient.birthDate);
    setPhone(patient.phone ?? "");
    setAddress(patient.address ?? "");
    setIdType(patient.idType);
    setIdNumber(patient.idNumber ?? "");
    setEmergencyContactName(patient.emergencyContactName ?? "");
    setEmergencyContactRelation(patient.emergencyContactRelation ?? "");
    setEmergencyContactPhone(patient.emergencyContactPhone ?? "");
    setNotes(patient.notes ?? "");
  }, [patient]);

  const rules = useMemo(() => {
    const settings = patient?.fieldSettings ?? [];
    return {
      phone: getAdminFieldRule(settings, "phone"),
      address: getAdminFieldRule(settings, "address"),
      identityDocument: getAdminFieldRule(settings, "identity_document"),
      emergencyContact: getAdminFieldRule(settings, "emergency_contact"),
      notes: getAdminFieldRule(settings, "notes"),
    };
  }, [patient?.fieldSettings]);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canManagePatients || !patient) {
      return;
    }
    setSavedNotice(false);
    setClientError(null);

    const missing: string[] = [];
    if (!name.trim()) {
      missing.push(t("form.name"));
    }
    if (!birthDate) {
      missing.push(t("form.birthDate"));
    }
    if (rules.phone.isRequired && !phone.trim()) {
      missing.push(t("form.phone"));
    }
    if (rules.address.isRequired && !address.trim()) {
      missing.push(t("form.address"));
    }
    if (rules.identityDocument.isRequired && (idType === "NONE" || !idNumber.trim())) {
      missing.push(t("form.idNumber"));
    }
    if (
      rules.emergencyContact.isRequired &&
      (!emergencyContactName.trim() || !emergencyContactPhone.trim())
    ) {
      missing.push(t("form.emergencyContactSection"));
    }
    if (rules.notes.isRequired && !notes.trim()) {
      missing.push(t("form.notes"));
    }

    if (missing.length > 0) {
      setClientError(t("form.clientRequiredMissing", { fields: missing.join("、") }));
      return;
    }

    const effectiveIdType: PatientIdType =
      !rules.identityDocument.isVisible || idType === "NONE" || !idNumber.trim() ? "NONE" : idType;

    updatePatientMutation.mutate(
      {
        name: name.trim(),
        gender,
        birthDate,
        phone: rules.phone.isVisible ? phone.trim() || null : patient.phone,
        address: rules.address.isVisible ? address.trim() || null : patient.address,
        idType: rules.identityDocument.isVisible ? effectiveIdType : patient.idType,
        idNumber: rules.identityDocument.isVisible
          ? effectiveIdType === "NONE"
            ? null
            : idNumber.trim()
          : patient.idNumber,
        emergencyContactName: rules.emergencyContact.isVisible
          ? emergencyContactName.trim() || null
          : patient.emergencyContactName,
        emergencyContactRelation: rules.emergencyContact.isVisible
          ? emergencyContactRelation.trim() || null
          : patient.emergencyContactRelation,
        emergencyContactPhone: rules.emergencyContact.isVisible
          ? emergencyContactPhone.trim() || null
          : patient.emergencyContactPhone,
        notes: rules.notes.isVisible ? notes.trim() || null : patient.notes,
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
        <CardContent className="py-10 text-center text-sm text-muted-foreground">
          {tCommon("common.loading")}
        </CardContent>
      </Card>
    );
  }

  if (isError || !patient) {
    return (
      <div className="space-y-4">
        <Link to="/patients">
          <Button type="button" variant="outline" size="sm">
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            {t("page.backToList")}
          </Button>
        </Link>
        <Card>
          <CardContent className="py-6">
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(error, tCommon)}
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/patients">
          <Button type="button" variant="outline" size="sm">
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            {t("page.backToList")}
          </Button>
        </Link>
        <span className="text-xs text-muted-foreground">
          {t("detail.updatedAt")}：{new Date(patient.updatedAt).toLocaleString()}
        </span>
      </div>

      {/* 病人抬頭列（唯讀病歷號 ＋ 防窺 ⚠️ 警示按鈕；嚴禁任何刪除按鈕） */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-4 pt-6">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <UserRound className="h-5 w-5 text-primary" aria-hidden="true" />
              <h1 className="text-2xl font-semibold tracking-tight">{patient.name}</h1>
              <Badge
                variant="default"
                data-testid="patient-detail-chart-no"
                className="font-mono text-xs"
              >
                {patient.chartNo}
              </Badge>
              <Badge variant="secondary" className="text-xs">
                {t(`gender.${patient.gender}`)}
              </Badge>
              <span className="font-mono text-xs text-muted-foreground">{patient.birthDate}</span>
            </div>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
              <span>{t("detail.retentionNotice")}</span>
            </p>
          </div>

          <AllergyAlertBadge
            patientId={patient.id}
            hasClinicalAlert={patient.hasClinicalAlert}
            allergyStatus={patient.allergyStatus}
            canViewAllergies={patient.canViewAllergies}
            onOpenDrawer={() => setAllergyDrawerOpen(true)}
            size="md"
          />
        </CardContent>
      </Card>

      {/* 區塊一：病人行政基本資料（唯讀 chartNo ＋ 動態欄位規則） */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle>{t("form.editSectionTitle")}</CardTitle>
            {!canManagePatients && <Badge variant="secondary">{tCommon("common.readOnly")}</Badge>}
          </div>
          <CardDescription>{t("form.editSectionDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!canManagePatients && (
            <div className="rounded-md border border-border bg-secondary/40 px-3 py-2 text-xs text-muted-foreground">
              {t("form.readOnlyNotice")}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="detail-patient-chart-no">{t("form.chartNo")}</Label>
                <Input
                  id="detail-patient-chart-no"
                  value={patient.chartNo}
                  readOnly
                  disabled
                  className="font-mono bg-secondary/60"
                />
              </div>

              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="detail-patient-name">
                  {t("form.name")} <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="detail-patient-name"
                  value={name}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setName(e.target.value);
                  }}
                  disabled={!canManagePatients || updatePatientMutation.isPending}
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="detail-patient-gender">
                  {t("form.gender")} <span className="text-destructive">*</span>
                </Label>
                <Select
                  id="detail-patient-gender"
                  value={gender}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setGender(e.target.value as PatientGender);
                  }}
                  disabled={!canManagePatients || updatePatientMutation.isPending}
                >
                  {PATIENT_GENDERS.map((g) => (
                    <option key={g} value={g}>
                      {t(`gender.${g}`)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="detail-patient-birth-date">
                  {t("form.birthDate")} <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="detail-patient-birth-date"
                  type="date"
                  value={birthDate}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setBirthDate(e.target.value);
                  }}
                  disabled={!canManagePatients || updatePatientMutation.isPending}
                />
              </div>

              {rules.phone.isVisible && (
                <div className="space-y-1.5">
                  <Label htmlFor="detail-patient-phone">
                    {t("form.phone")}{" "}
                    {rules.phone.isRequired && <span className="text-destructive">*</span>}
                  </Label>
                  <Input
                    id="detail-patient-phone"
                    value={phone}
                    onChange={(e) => {
                      setSavedNotice(false);
                      setPhone(e.target.value);
                    }}
                    disabled={!canManagePatients || updatePatientMutation.isPending}
                  />
                </div>
              )}
            </div>

            {rules.address.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="detail-patient-address">
                  {t("form.address")}{" "}
                  {rules.address.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <Input
                  id="detail-patient-address"
                  value={address}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setAddress(e.target.value);
                  }}
                  disabled={!canManagePatients || updatePatientMutation.isPending}
                />
              </div>
            )}

            {rules.identityDocument.isVisible && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="detail-patient-id-type">
                    {t("form.idType")}{" "}
                    {rules.identityDocument.isRequired && (
                      <span className="text-destructive">*</span>
                    )}
                  </Label>
                  <Select
                    id="detail-patient-id-type"
                    value={idType}
                    onChange={(e) => {
                      setSavedNotice(false);
                      const nextType = e.target.value as PatientIdType;
                      setIdType(nextType);
                      if (nextType === "NONE") {
                        setIdNumber("");
                      }
                    }}
                    disabled={!canManagePatients || updatePatientMutation.isPending}
                  >
                    {PATIENT_ID_TYPES.map((typeOption) => (
                      <option key={typeOption} value={typeOption}>
                        {t(`idType.${typeOption}`)}
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="detail-patient-id-number">
                    {t("form.idNumber")}{" "}
                    {rules.identityDocument.isRequired && idType !== "NONE" && (
                      <span className="text-destructive">*</span>
                    )}
                  </Label>
                  <Input
                    id="detail-patient-id-number"
                    value={idNumber}
                    onChange={(e) => {
                      setSavedNotice(false);
                      setIdNumber(e.target.value);
                    }}
                    disabled={
                      !canManagePatients || idType === "NONE" || updatePatientMutation.isPending
                    }
                  />
                </div>
              </div>
            )}

            {rules.emergencyContact.isVisible && (
              <fieldset className="space-y-3 rounded-lg border border-border p-3.5">
                <legend className="px-1 text-xs font-semibold text-foreground">
                  {t("form.emergencyContactSection")}{" "}
                  {rules.emergencyContact.isRequired && <span className="text-destructive">*</span>}
                </legend>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="space-y-1">
                    <Label htmlFor="detail-patient-ec-name">{t("form.emergencyContactName")}</Label>
                    <Input
                      id="detail-patient-ec-name"
                      value={emergencyContactName}
                      onChange={(e) => {
                        setSavedNotice(false);
                        setEmergencyContactName(e.target.value);
                      }}
                      disabled={!canManagePatients || updatePatientMutation.isPending}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="detail-patient-ec-relation">
                      {t("form.emergencyContactRelation")}
                    </Label>
                    <Input
                      id="detail-patient-ec-relation"
                      value={emergencyContactRelation}
                      onChange={(e) => {
                        setSavedNotice(false);
                        setEmergencyContactRelation(e.target.value);
                      }}
                      disabled={!canManagePatients || updatePatientMutation.isPending}
                    />
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="detail-patient-ec-phone">
                      {t("form.emergencyContactPhone")}
                    </Label>
                    <Input
                      id="detail-patient-ec-phone"
                      value={emergencyContactPhone}
                      onChange={(e) => {
                        setSavedNotice(false);
                        setEmergencyContactPhone(e.target.value);
                      }}
                      disabled={!canManagePatients || updatePatientMutation.isPending}
                    />
                  </div>
                </div>
              </fieldset>
            )}

            {rules.notes.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="detail-patient-notes">
                  {t("form.notes")}{" "}
                  {rules.notes.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <textarea
                  id="detail-patient-notes"
                  rows={2}
                  value={notes}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setNotes(e.target.value);
                  }}
                  disabled={!canManagePatients || updatePatientMutation.isPending}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                />
              </div>
            )}

            {clientError && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {clientError}
              </div>
            )}

            {updatePatientMutation.isError && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {resolveApiErrorMessage(updatePatientMutation.error, tCommon)}
              </div>
            )}

            {savedNotice && (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                {t("form.updateSuccess")}
              </div>
            )}

            {canManagePatients && (
              <div className="flex justify-end">
                <Button type="submit" disabled={updatePatientMutation.isPending}>
                  {updatePatientMutation.isPending ? t("form.submitting") : t("form.submitUpdate")}
                </Button>
              </div>
            )}
          </form>
        </CardContent>
      </Card>

      {/* 區塊二：初診健康背景與多筆他院用藥（依臨床能力顯示） */}
      {patient.canViewClinicalBackground ? (
        <ClinicalBackgroundPanel
          patientId={patient.id}
          canEdit={patient.canEditClinicalBackground}
        />
      ) : (
        <Card>
          <CardContent className="py-5 text-sm text-muted-foreground">
            {t("detail.clinicalNoAccess")}
          </CardContent>
        </Card>
      )}

      <AllergyDrawer
        patientId={patient.id}
        open={allergyDrawerOpen}
        onClose={() => setAllergyDrawerOpen(false)}
      />
    </div>
  );
}
