import { AlertCircle, AlertTriangle, X } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  type DuplicateCandidateSummary,
  parseDuplicateDocumentError,
  parsePotentialDuplicateError,
  type PotentialDuplicateErrorInfo,
} from "@/features/patients/api/patients-api";
import { useCreatePatient } from "@/features/patients/hooks/use-patients";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  CreatePatientRequestDto,
  FieldSettingItemDto,
  PatientDetailResponseDto,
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

function getFieldRule(
  fieldSettings: FieldSettingItemDto[],
  fieldKey: string,
): { isVisible: boolean; isRequired: boolean } {
  const matched = fieldSettings.find((item) => item.fieldKey === fieldKey);
  if (!matched) {
    // 預設未載入前維持可見；phone/address 預設必填以對齊後端預設值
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

export interface PatientFormDialogProps {
  open: boolean;
  fieldSettings: FieldSettingItemDto[];
  onClose: () => void;
  onCreated: (patient: PatientDetailResponseDto) => void;
  onSelectExistingPatient: (patientId: string) => void;
}

/** 共用初診病人動態建檔彈窗（含 E1 重複證件硬阻擋原病人引導與 E2 無證件二次確認，預留供 02_03 掛號頁複用）。 */
export function PatientFormDialog({
  open,
  fieldSettings,
  onClose,
  onCreated,
  onSelectExistingPatient,
}: PatientFormDialogProps) {
  const { t } = useTranslation("patients");
  const { t: tCommon } = useTranslation("common");

  const createPatientMutation = useCreatePatient();

  const [name, setName] = useState("");
  const [gender, setGender] = useState<PatientGender>("FEMALE");
  const [birthDate, setBirthDate] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [idType, setIdType] = useState<PatientIdType>("NATIONAL_ID");
  const [idNumber, setIdNumber] = useState("");
  const [emergencyContactName, setEmergencyContactName] = useState("");
  const [emergencyContactRelation, setEmergencyContactRelation] = useState("");
  const [emergencyContactPhone, setEmergencyContactPhone] = useState("");
  const [notes, setNotes] = useState("");

  const [clientError, setClientError] = useState<string | null>(null);
  const [e1Existing, setE1Existing] = useState<DuplicateCandidateSummary | null>(null);
  const [e2Warning, setE2Warning] = useState<PotentialDuplicateErrorInfo | null>(null);

  const rules = useMemo(
    () => ({
      phone: getFieldRule(fieldSettings, "phone"),
      address: getFieldRule(fieldSettings, "address"),
      identityDocument: getFieldRule(fieldSettings, "identity_document"),
      emergencyContact: getFieldRule(fieldSettings, "emergency_contact"),
      notes: getFieldRule(fieldSettings, "notes"),
    }),
    [fieldSettings],
  );

  useEffect(() => {
    if (!open) {
      return;
    }
    setName("");
    setGender("FEMALE");
    setBirthDate("");
    setPhone("");
    setAddress("");
    setIdType("NATIONAL_ID");
    setIdNumber("");
    setEmergencyContactName("");
    setEmergencyContactRelation("");
    setEmergencyContactPhone("");
    setNotes("");
    setClientError(null);
    setE1Existing(null);
    setE2Warning(null);
    createPatientMutation.reset();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  if (!open) {
    return null;
  }

  const buildPayload = (confirmDuplicate: boolean): CreatePatientRequestDto => ({
    name: name.trim(),
    gender,
    birthDate,
    phone: rules.phone.isVisible && phone.trim() ? phone.trim() : null,
    address: rules.address.isVisible && address.trim() ? address.trim() : null,
    idType: rules.identityDocument.isVisible ? idType : "NONE",
    idNumber:
      rules.identityDocument.isVisible && idType !== "NONE" && idNumber.trim()
        ? idNumber.trim()
        : null,
    emergencyContactName:
      rules.emergencyContact.isVisible && emergencyContactName.trim()
        ? emergencyContactName.trim()
        : null,
    emergencyContactRelation:
      rules.emergencyContact.isVisible && emergencyContactRelation.trim()
        ? emergencyContactRelation.trim()
        : null,
    emergencyContactPhone:
      rules.emergencyContact.isVisible && emergencyContactPhone.trim()
        ? emergencyContactPhone.trim()
        : null,
    notes: rules.notes.isVisible && notes.trim() ? notes.trim() : null,
    confirmDuplicate,
  });

  const validateRequiredFields = (): string[] => {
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
    return missing;
  };

  const submitCreate = (confirmDuplicate: boolean) => {
    setClientError(null);
    setE1Existing(null);
    if (!confirmDuplicate) {
      setE2Warning(null);
    }

    const missing = validateRequiredFields();
    if (missing.length > 0) {
      setClientError(t("form.clientRequiredMissing", { fields: missing.join("、") }));
      return;
    }

    const effectiveIdType: PatientIdType =
      !rules.identityDocument.isVisible || idType === "NONE" || !idNumber.trim() ? "NONE" : idType;

    const payload: CreatePatientRequestDto = {
      ...buildPayload(confirmDuplicate),
      idType: effectiveIdType,
      idNumber: effectiveIdType === "NONE" ? null : idNumber.trim(),
    };

    createPatientMutation.mutate(payload, {
      onSuccess: (created) => {
        setE1Existing(null);
        setE2Warning(null);
        onCreated(created);
      },
      onError: (err) => {
        const dupDoc = parseDuplicateDocumentError(err);
        if (dupDoc) {
          setE1Existing(dupDoc);
          return;
        }
        const potentialDup = parsePotentialDuplicateError(err);
        if (potentialDup) {
          setE2Warning(potentialDup);
          return;
        }
      },
    });
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    submitCreate(false);
  };

  const renderMatchReasonLabel = (reason: string) => {
    if (reason === "NAME_AND_BIRTH_DATE") {
      return t("duplicate.e2MatchReasonNameBirth");
    }
    if (reason === "NAME_AND_PHONE") {
      return t("duplicate.e2MatchReasonNamePhone");
    }
    return reason;
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="patient-create-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-900/50 p-4"
    >
      <div className="my-8 w-full max-w-2xl rounded-xl border border-border bg-card shadow-xl">
        <div className="flex items-center justify-between border-b border-border px-6 py-4">
          <div>
            <h2 id="patient-create-dialog-title" className="text-lg font-semibold">
              {t("form.createTitle")}
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">{t("form.chartNoAutoHint")}</p>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onClose}
            aria-label={tCommon("common.close")}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <form onSubmit={handleSubmit} noValidate className="space-y-4 px-6 py-5">
          {/* 法定核心 3 欄（永遠顯示且必填） */}
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="create-patient-name">
                {t("form.name")} <span className="text-destructive">*</span>
              </Label>
              <Input
                id="create-patient-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder={t("form.namePlaceholder")}
                disabled={createPatientMutation.isPending}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="create-patient-gender">
                {t("form.gender")} <span className="text-destructive">*</span>
              </Label>
              <Select
                id="create-patient-gender"
                value={gender}
                onChange={(e) => setGender(e.target.value as PatientGender)}
                disabled={createPatientMutation.isPending}
              >
                {PATIENT_GENDERS.map((g) => (
                  <option key={g} value={g}>
                    {t(`gender.${g}`)}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="create-patient-birth-date">
                {t("form.birthDate")} <span className="text-destructive">*</span>
              </Label>
              <Input
                id="create-patient-birth-date"
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
                disabled={createPatientMutation.isPending}
              />
            </div>

            {rules.phone.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="create-patient-phone">
                  {t("form.phone")}{" "}
                  {rules.phone.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <Input
                  id="create-patient-phone"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder={t("form.phonePlaceholder")}
                  disabled={createPatientMutation.isPending}
                />
              </div>
            )}
          </div>

          {rules.address.isVisible && (
            <div className="space-y-1.5">
              <Label htmlFor="create-patient-address">
                {t("form.address")}{" "}
                {rules.address.isRequired && <span className="text-destructive">*</span>}
              </Label>
              <Input
                id="create-patient-address"
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder={t("form.addressPlaceholder")}
                disabled={createPatientMutation.isPending}
              />
            </div>
          )}

          {rules.identityDocument.isVisible && (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="create-patient-id-type">
                  {t("form.idType")}{" "}
                  {rules.identityDocument.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <Select
                  id="create-patient-id-type"
                  value={idType}
                  onChange={(e) => {
                    const nextType = e.target.value as PatientIdType;
                    setIdType(nextType);
                    if (nextType === "NONE") {
                      setIdNumber("");
                    }
                  }}
                  disabled={createPatientMutation.isPending}
                >
                  {PATIENT_ID_TYPES.map((typeOption) => (
                    <option key={typeOption} value={typeOption}>
                      {t(`idType.${typeOption}`)}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="create-patient-id-number">
                  {t("form.idNumber")}{" "}
                  {rules.identityDocument.isRequired && idType !== "NONE" && (
                    <span className="text-destructive">*</span>
                  )}
                </Label>
                <Input
                  id="create-patient-id-number"
                  value={idNumber}
                  onChange={(e) => setIdNumber(e.target.value)}
                  placeholder={t("form.idNumberPlaceholder")}
                  disabled={idType === "NONE" || createPatientMutation.isPending}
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
                  <Label htmlFor="create-patient-ec-name">{t("form.emergencyContactName")}</Label>
                  <Input
                    id="create-patient-ec-name"
                    value={emergencyContactName}
                    onChange={(e) => setEmergencyContactName(e.target.value)}
                    disabled={createPatientMutation.isPending}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="create-patient-ec-relation">
                    {t("form.emergencyContactRelation")}
                  </Label>
                  <Input
                    id="create-patient-ec-relation"
                    value={emergencyContactRelation}
                    onChange={(e) => setEmergencyContactRelation(e.target.value)}
                    disabled={createPatientMutation.isPending}
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="create-patient-ec-phone">{t("form.emergencyContactPhone")}</Label>
                  <Input
                    id="create-patient-ec-phone"
                    value={emergencyContactPhone}
                    onChange={(e) => setEmergencyContactPhone(e.target.value)}
                    disabled={createPatientMutation.isPending}
                  />
                </div>
              </div>
            </fieldset>
          )}

          {rules.notes.isVisible && (
            <div className="space-y-1.5">
              <Label htmlFor="create-patient-notes">
                {t("form.notes")}{" "}
                {rules.notes.isRequired && <span className="text-destructive">*</span>}
              </Label>
              <textarea
                id="create-patient-notes"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder={t("form.notesPlaceholder")}
                disabled={createPatientMutation.isPending}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
              />
            </div>
          )}

          {/* E1 重複證件硬阻擋引導卡（TC-011） */}
          {e1Existing && (
            <div
              role="alert"
              data-testid="duplicate-e1-banner"
              className="space-y-3 rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm"
            >
              <div className="flex items-start gap-2 text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-semibold">{t("duplicate.e1Title")}</p>
                  <p className="mt-1 text-xs">{t("duplicate.e1Description")}</p>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-card px-3 py-2.5">
                <div className="space-y-0.5 text-xs">
                  <div className="flex items-center gap-2">
                    <Badge variant="default" className="font-mono">
                      {e1Existing.chartNo}
                    </Badge>
                    <span className="font-semibold text-foreground">{e1Existing.name}</span>
                  </div>
                  <p className="text-muted-foreground">
                    {e1Existing.birthDate}
                    {e1Existing.phone ? ` ｜ ${e1Existing.phone}` : ""}
                  </p>
                </div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => onSelectExistingPatient(e1Existing.id)}
                >
                  {t("duplicate.e1SelectExistingBtn")}
                </Button>
              </div>
            </div>
          )}

          {/* E2 無證件疑似重複軟警示與二次確認（TC-012 / TC-013） */}
          {e2Warning && (
            <div
              role="alert"
              data-testid="duplicate-e2-banner"
              className="space-y-3 rounded-lg border border-amber-400 bg-amber-50 p-4 text-sm text-amber-950"
            >
              <div className="flex items-start gap-2">
                <AlertTriangle
                  className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
                  aria-hidden="true"
                />
                <div className="space-y-1">
                  <p className="font-semibold">{t("duplicate.e2Title")}</p>
                  <p className="text-xs">{t("duplicate.e2Description")}</p>
                  {e2Warning.matchReasons.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <span className="text-xs font-medium">
                        {t("duplicate.e2MatchReasonsLabel")}
                      </span>
                      {e2Warning.matchReasons.map((reason) => (
                        <Badge key={reason} variant="secondary" className="text-[11px]">
                          {renderMatchReasonLabel(reason)}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              <div className="space-y-2">
                {e2Warning.candidates.map((candidate) => (
                  <div
                    key={candidate.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-200 bg-card px-3 py-2 text-xs text-foreground"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="secondary" className="font-mono">
                        {candidate.chartNo}
                      </Badge>
                      <span className="font-semibold">{candidate.name}</span>
                      <span className="text-muted-foreground">{candidate.birthDate}</span>
                      {candidate.phone && (
                        <span className="text-muted-foreground">{candidate.phone}</span>
                      )}
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => onSelectExistingPatient(candidate.id)}
                    >
                      {t("duplicate.e2SelectCandidateBtn")}
                    </Button>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap justify-end gap-2 pt-1">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setE2Warning(null);
                    createPatientMutation.reset();
                  }}
                >
                  {t("duplicate.e2CancelBtn")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  disabled={createPatientMutation.isPending}
                  onClick={() => submitCreate(true)}
                >
                  {t("duplicate.e2ConfirmCreateBtn")}
                </Button>
              </div>
            </div>
          )}

          {/* 一般前端或後端驗證錯誤訊息 */}
          {clientError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {clientError}
            </div>
          )}

          {createPatientMutation.isError && !e1Existing && !e2Warning && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(createPatientMutation.error, tCommon)}
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-border pt-4">
            <Button type="button" variant="outline" onClick={onClose}>
              {tCommon("common.cancel")}
            </Button>
            <Button type="submit" disabled={createPatientMutation.isPending}>
              {createPatientMutation.isPending ? t("form.submitting") : t("form.submitCreate")}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
