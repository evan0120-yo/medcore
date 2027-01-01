import { Pill, Plus, RotateCcw, Stethoscope, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  usePatientClinicalBackground,
  useUpdatePatientClinicalBackground,
} from "@/features/patients/hooks/use-patients";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  ExternalMedicationSourceType,
  FieldSettingItemDto,
} from "@/lib/api/generated/types.gen";

interface DraftExternalMedication {
  localKey: string;
  id: string | null;
  sourceInstitutionName: string;
  medicationText: string;
  dosageNote: string;
  sourceType: ExternalMedicationSourceType;
  isActive: boolean;
}

function getClinicalRule(
  fieldSettings: FieldSettingItemDto[],
  fieldKey: string,
): { isVisible: boolean; isRequired: boolean } {
  const matched = fieldSettings.find((item) => item.fieldKey === fieldKey);
  if (!matched) {
    return { isVisible: true, isRequired: false };
  }
  return {
    isVisible: matched.isVisible,
    isRequired: matched.isVisible && matched.isRequired,
  };
}

export interface ClinicalBackgroundPanelProps {
  patientId: string;
  canEdit: boolean;
}

/** 共用初診健康背景（4 文本欄）＋多筆他院用藥（正規化分列＋軟停用留痕）面板，供病人詳情頁與 02_03/02_04 掛號報到側欄複用。 */
export function ClinicalBackgroundPanel({ patientId, canEdit }: ClinicalBackgroundPanelProps) {
  const { t } = useTranslation("patients");
  const { t: tCommon } = useTranslation("common");

  const { data, isLoading, isError, error } = usePatientClinicalBackground(patientId, true);
  const updateBackground = useUpdatePatientClinicalBackground(patientId);

  const [pastMedicalHistory, setPastMedicalHistory] = useState("");
  const [surgicalHistory, setSurgicalHistory] = useState("");
  const [familySocialHistory, setFamilySocialHistory] = useState("");
  const [specialNotes, setSpecialNotes] = useState("");
  const [medications, setMedications] = useState<DraftExternalMedication[]>([]);
  const [clientError, setClientError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (!data) {
      return;
    }
    setPastMedicalHistory(data.pastMedicalHistory ?? "");
    setSurgicalHistory(data.surgicalHistory ?? "");
    setFamilySocialHistory(data.familySocialHistory ?? "");
    setSpecialNotes(data.specialNotes ?? "");
    setMedications(
      data.externalMedications.map((med) => ({
        localKey: med.id,
        id: med.id,
        sourceInstitutionName: med.sourceInstitutionName ?? "",
        medicationText: med.medicationText,
        dosageNote: med.dosageNote ?? "",
        sourceType: med.sourceType,
        isActive: med.isActive,
      })),
    );
  }, [data]);

  const rules = useMemo(() => {
    const settings = data?.fieldSettings ?? [];
    return {
      pastMedicalHistory: getClinicalRule(settings, "past_medical_history"),
      surgicalHistory: getClinicalRule(settings, "surgical_history"),
      familySocialHistory: getClinicalRule(settings, "family_social_history"),
      currentMedications: getClinicalRule(settings, "current_medications"),
      specialNotes: getClinicalRule(settings, "special_notes"),
    };
  }, [data?.fieldSettings]);

  const activeMeds = useMemo(() => medications.filter((m) => m.isActive), [medications]);
  const inactiveMeds = useMemo(() => medications.filter((m) => !m.isActive), [medications]);

  const handleAddMedication = () => {
    setSavedNotice(false);
    setClientError(null);
    const localKey = `draft-med-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setMedications((prev) => [
      ...prev,
      {
        localKey,
        id: null,
        sourceInstitutionName: "",
        medicationText: "",
        dosageNote: "",
        sourceType: "PATIENT_REPORTED",
        isActive: true,
      },
    ]);
  };

  const handleMedChange = (
    localKey: string,
    field: "sourceInstitutionName" | "medicationText" | "dosageNote",
    value: string,
  ) => {
    setSavedNotice(false);
    setClientError(null);
    setMedications((prev) =>
      prev.map((med) => (med.localKey === localKey ? { ...med, [field]: value } : med)),
    );
  };

  const handleToggleMedActive = (localKey: string, nextActive: boolean) => {
    setSavedNotice(false);
    setClientError(null);
    setMedications((prev) =>
      prev
        .map((med) => {
          if (med.localKey !== localKey) {
            return med;
          }
          // 尚未存過資料庫的新增空白列直接移除；既有紀錄改標 isActive=false 軟停用留痕
          if (!nextActive && med.id === null) {
            return null;
          }
          return { ...med, isActive: nextActive };
        })
        .filter((item): item is DraftExternalMedication => item !== null),
    );
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canEdit) {
      return;
    }
    setSavedNotice(false);
    setClientError(null);

    const hasBlankMedText = medications.some((med) => med.isActive && !med.medicationText.trim());
    if (hasBlankMedText) {
      setClientError(t("clinicalBackground.medTextRequiredError"));
      return;
    }

    if (
      rules.currentMedications.isRequired &&
      medications.filter((med) => med.isActive && med.medicationText.trim()).length === 0
    ) {
      setClientError(t("clinicalBackground.medRequiredMissing"));
      return;
    }

    updateBackground.mutate(
      {
        pastMedicalHistory: pastMedicalHistory.trim() || null,
        surgicalHistory: surgicalHistory.trim() || null,
        familySocialHistory: familySocialHistory.trim() || null,
        specialNotes: specialNotes.trim() || null,
        externalMedications: medications
          .filter((med) => med.id !== null || med.medicationText.trim().length > 0)
          .map((med) => ({
            id: med.id,
            sourceInstitutionName: med.sourceInstitutionName.trim() || null,
            medicationText: med.medicationText.trim(),
            dosageNote: med.dosageNote.trim() || null,
            isActive: med.isActive,
          })),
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

  if (isError || !data) {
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
    <Card data-testid="clinical-background-panel">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Stethoscope className="h-5 w-5 text-primary" aria-hidden="true" />
            <CardTitle>{t("clinicalBackground.title")}</CardTitle>
          </div>
          {!canEdit && <Badge variant="secondary">{tCommon("common.readOnly")}</Badge>}
        </div>
        <CardDescription>{t("clinicalBackground.description")}</CardDescription>
        {data.updatedAt && data.updatedByName ? (
          <p className="text-xs text-muted-foreground">
            {t("clinicalBackground.lastUpdated", {
              name: data.updatedByName,
              time: new Date(data.updatedAt).toLocaleString(),
            })}
          </p>
        ) : (
          <p className="text-xs text-muted-foreground">{t("clinicalBackground.notFilledYet")}</p>
        )}
      </CardHeader>

      <CardContent className="space-y-5">
        {!canEdit && (
          <div className="rounded-md border border-border bg-secondary/40 px-3 py-2 text-xs text-muted-foreground">
            {t("clinicalBackground.readOnlyNotice")}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            {rules.pastMedicalHistory.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="clinical-past-medical">
                  {t("clinicalBackground.past_medical_history")}{" "}
                  {rules.pastMedicalHistory.isRequired && (
                    <span className="text-destructive">*</span>
                  )}
                </Label>
                <textarea
                  id="clinical-past-medical"
                  rows={3}
                  value={pastMedicalHistory}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setPastMedicalHistory(e.target.value);
                  }}
                  placeholder={t("clinicalBackground.pastMedicalHistoryPlaceholder")}
                  disabled={!canEdit || updateBackground.isPending}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                />
              </div>
            )}

            {rules.surgicalHistory.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="clinical-surgical">
                  {t("clinicalBackground.surgical_history")}{" "}
                  {rules.surgicalHistory.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <textarea
                  id="clinical-surgical"
                  rows={3}
                  value={surgicalHistory}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setSurgicalHistory(e.target.value);
                  }}
                  placeholder={t("clinicalBackground.surgicalHistoryPlaceholder")}
                  disabled={!canEdit || updateBackground.isPending}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                />
              </div>
            )}

            {rules.familySocialHistory.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="clinical-family-social">
                  {t("clinicalBackground.family_social_history")}{" "}
                  {rules.familySocialHistory.isRequired && (
                    <span className="text-destructive">*</span>
                  )}
                </Label>
                <textarea
                  id="clinical-family-social"
                  rows={3}
                  value={familySocialHistory}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setFamilySocialHistory(e.target.value);
                  }}
                  placeholder={t("clinicalBackground.familySocialHistoryPlaceholder")}
                  disabled={!canEdit || updateBackground.isPending}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                />
              </div>
            )}

            {rules.specialNotes.isVisible && (
              <div className="space-y-1.5">
                <Label htmlFor="clinical-special-notes">
                  {t("clinicalBackground.special_notes")}{" "}
                  {rules.specialNotes.isRequired && <span className="text-destructive">*</span>}
                </Label>
                <textarea
                  id="clinical-special-notes"
                  rows={3}
                  value={specialNotes}
                  onChange={(e) => {
                    setSavedNotice(false);
                    setSpecialNotes(e.target.value);
                  }}
                  placeholder={t("clinicalBackground.specialNotesPlaceholder")}
                  disabled={!canEdit || updateBackground.isPending}
                  className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                />
              </div>
            )}
          </div>

          {/* 多筆他院用藥（正規化 1:N，支援多家他院分列與軟停用留痕） */}
          {rules.currentMedications.isVisible && (
            <div className="space-y-3 rounded-lg border border-border bg-secondary/20 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-1.5">
                    <Pill className="h-4 w-4 text-primary" aria-hidden="true" />
                    <h3 className="text-sm font-semibold">
                      {t("clinicalBackground.externalMedsTitle")}{" "}
                      {rules.currentMedications.isRequired && (
                        <span className="text-destructive">*</span>
                      )}
                    </h3>
                  </div>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {t("clinicalBackground.externalMedsHint")}
                  </p>
                </div>
                {canEdit && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleAddMedication}
                    disabled={updateBackground.isPending}
                  >
                    <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                    {t("clinicalBackground.addExternalMedBtn")}
                  </Button>
                )}
              </div>

              {activeMeds.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  {t("clinicalBackground.medActiveEmpty")}
                </p>
              ) : (
                <div className="space-y-2.5">
                  {activeMeds.map((med, idx) => (
                    <div
                      key={med.localKey}
                      data-testid={`external-med-active-${idx}`}
                      className="rounded-md border border-border bg-card p-3 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <Badge variant="secondary" className="text-[11px]">
                          {t(`clinicalBackground.medSourceType.${med.sourceType}`)}
                        </Badge>
                        {canEdit && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => handleToggleMedActive(med.localKey, false)}
                            disabled={updateBackground.isPending}
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                            {med.id
                              ? t("clinicalBackground.medDeactivateBtn")
                              : t("clinicalBackground.medRemoveUnsavedBtn")}
                          </Button>
                        )}
                      </div>
                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="space-y-1">
                          <Label htmlFor={`med-inst-${med.localKey}`}>
                            {t("clinicalBackground.medSourceInstitution")}
                          </Label>
                          <Input
                            id={`med-inst-${med.localKey}`}
                            value={med.sourceInstitutionName}
                            onChange={(e) =>
                              handleMedChange(med.localKey, "sourceInstitutionName", e.target.value)
                            }
                            placeholder={t("clinicalBackground.medSourceInstitutionPlaceholder")}
                            disabled={!canEdit || updateBackground.isPending}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`med-text-${med.localKey}`}>
                            {t("clinicalBackground.medText")}{" "}
                            <span className="text-destructive">*</span>
                          </Label>
                          <Input
                            id={`med-text-${med.localKey}`}
                            value={med.medicationText}
                            onChange={(e) =>
                              handleMedChange(med.localKey, "medicationText", e.target.value)
                            }
                            placeholder={t("clinicalBackground.medTextPlaceholder")}
                            disabled={!canEdit || updateBackground.isPending}
                          />
                        </div>
                        <div className="space-y-1">
                          <Label htmlFor={`med-dosage-${med.localKey}`}>
                            {t("clinicalBackground.medDosage")}
                          </Label>
                          <Input
                            id={`med-dosage-${med.localKey}`}
                            value={med.dosageNote}
                            onChange={(e) =>
                              handleMedChange(med.localKey, "dosageNote", e.target.value)
                            }
                            placeholder={t("clinicalBackground.medDosagePlaceholder")}
                            disabled={!canEdit || updateBackground.isPending}
                          />
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {inactiveMeds.length > 0 && (
                <div className="space-y-2 border-t border-border pt-3">
                  <p className="text-xs font-medium text-muted-foreground">
                    {t("clinicalBackground.medInactiveSectionTitle", {
                      count: inactiveMeds.length,
                    })}
                  </p>
                  <div className="space-y-1.5">
                    {inactiveMeds.map((med) => (
                      <div
                        key={med.localKey}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed border-border bg-card/60 px-3 py-2 text-xs text-muted-foreground"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="secondary" className="text-[10px]">
                            {tCommon("common.inactive")}
                          </Badge>
                          {med.sourceInstitutionName && (
                            <span className="font-medium">{med.sourceInstitutionName}</span>
                          )}
                          <span className="line-through">{med.medicationText}</span>
                          {med.dosageNote && <span>({med.dosageNote})</span>}
                        </div>
                        {canEdit && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => handleToggleMedActive(med.localKey, true)}
                            disabled={updateBackground.isPending}
                          >
                            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                            {t("clinicalBackground.medReactivateBtn")}
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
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

          {updateBackground.isError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(updateBackground.error, tCommon)}
            </div>
          )}

          {savedNotice && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              {t("clinicalBackground.saveSuccess")}
            </div>
          )}

          {canEdit && (
            <div className="flex justify-end">
              <Button type="submit" disabled={updateBackground.isPending}>
                {updateBackground.isPending
                  ? tCommon("common.saving")
                  : t("clinicalBackground.saveBtn")}
              </Button>
            </div>
          )}
        </form>
      </CardContent>
    </Card>
  );
}
