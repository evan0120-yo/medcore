import { AlertTriangle, Check, Plus, UserPlus } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useClinicFieldSettings } from "@/features/clinic/hooks/use-clinic-settings";
import { fetchPatientDetail } from "@/features/patients/api/patients-api";
import { PatientFormDialog } from "@/features/patients/components/PatientFormDialog";
import { PatientQuickSearchBar } from "@/features/patients/components/PatientQuickSearchBar";
import { usePatients } from "@/features/patients/hooks/use-patients";
import {
  parseSessionFullError,
  type SessionFullErrorDetails,
} from "@/features/registrations/api/registrations-api";
import { useCreateRegistration } from "@/features/registrations/hooks/use-registrations";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  PatientDetailResponseDto,
  RegistrationItemDto,
  RegistrationSessionSummaryDto,
  RegistrationType,
} from "@/lib/api/generated/types.gen";

interface SelectedPatientSummary {
  id: string;
  chartNo: string;
  name: string;
  birthDate: string;
  phone: string | null;
}

export interface CreateRegistrationCardProps {
  selectedSession: RegistrationSessionSummaryDto | null;
  canManagePatients: boolean;
  onCreated: (created: RegistrationItemDto) => void;
}

/** 雙軌建立掛號卡片（預約／現場、複用 02_01 五條件快查與初診建檔、支援 409 滿額二次確認加號，對齊 TC-035～038、TC-044）。 */
export function CreateRegistrationCard({
  selectedSession,
  canManagePatients,
  onCreated,
}: CreateRegistrationCardProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [selectedPatient, setSelectedPatient] = useState<SelectedPatientSummary | null>(null);
  const [createPatientOpen, setCreatePatientOpen] = useState(false);

  const [registrationType, setRegistrationType] = useState<RegistrationType>("APPOINTMENT");
  const [appointmentTime, setAppointmentTime] = useState("");
  const [notes, setNotes] = useState("");

  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [overbookPrompt, setOverbookPrompt] = useState<SessionFullErrorDetails | null>(null);

  const createRegistration = useCreateRegistration();
  const { data: fieldSettingsData } = useClinicFieldSettings(canManagePatients);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
    }, 120);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // 切換診次時清掉殘留的滿額提示與錯誤
  useEffect(() => {
    setErrorMessage(null);
    setOverbookPrompt(null);
  }, [selectedSession?.id]);

  const { data: patientsData, isFetching: isSearchingPatients } = usePatients(
    {
      q: debouncedQuery || undefined,
      page: 1,
      pageSize: 8,
    },
    !selectedPatient,
  );

  const canCreateInSession = selectedSession !== null && selectedSession.status === "OPEN";

  const handleSelectExistingPatientById = async (patientId: string) => {
    setCreatePatientOpen(false);
    try {
      const detail = await fetchPatientDetail(patientId);
      setSelectedPatient({
        id: detail.id,
        chartNo: detail.chartNo,
        name: detail.name,
        birthDate: detail.birthDate,
        phone: detail.phone,
      });
      setErrorMessage(null);
      setOverbookPrompt(null);
    } catch (err) {
      setErrorMessage(resolveApiErrorMessage(err, tCommon));
    }
  };

  const handlePatientCreated = (created: PatientDetailResponseDto) => {
    setCreatePatientOpen(false);
    setSelectedPatient({
      id: created.id,
      chartNo: created.chartNo,
      name: created.name,
      birthDate: created.birthDate,
      phone: created.phone,
    });
    setErrorMessage(null);
    setOverbookPrompt(null);
  };

  const submitRegistration = (allowOverbook: boolean) => {
    if (!selectedSession || !selectedPatient || !canCreateInSession) {
      return;
    }
    setErrorMessage(null);
    createRegistration.mutate(
      {
        sessionId: selectedSession.id,
        patientId: selectedPatient.id,
        registrationType,
        appointmentTime:
          registrationType === "APPOINTMENT" && appointmentTime.trim().length > 0
            ? appointmentTime.trim()
            : null,
        notes: notes.trim() || null,
        allowOverbook,
      },
      {
        onSuccess: (created) => {
          setSelectedPatient(null);
          setSearchInput("");
          setDebouncedQuery("");
          setAppointmentTime("");
          setNotes("");
          setOverbookPrompt(null);
          setErrorMessage(null);
          onCreated(created);
        },
        onError: (err) => {
          const fullInfo = parseSessionFullError(err);
          if (fullInfo) {
            setOverbookPrompt(fullInfo);
            return;
          }
          setOverbookPrompt(null);
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    submitRegistration(false);
  };

  return (
    <Card data-testid="create-registration-card">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle className="text-base">{t("create.title")}</CardTitle>
            <CardDescription>{t("create.subtitle")}</CardDescription>
          </div>
          {canManagePatients && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              data-testid="registration-quick-create-patient"
              onClick={() => setCreatePatientOpen(true)}
            >
              <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
              {t("create.newPatientButton")}
            </Button>
          )}
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {!selectedSession ? (
          <p className="text-sm text-muted-foreground">{t("sessions.selectHint")}</p>
        ) : !canCreateInSession ? (
          <div
            role="status"
            data-testid="registration-session-not-open-warning"
            className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900"
          >
            {t("create.sessionNotOpenWarning")}
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="rounded-md border border-border bg-muted/30 px-3 py-2 text-xs">
              <span className="font-medium text-muted-foreground">
                {t("create.selectedSessionLabel")}：
              </span>
              <span className="font-semibold text-foreground">
                {selectedSession.sessionDate} {selectedSession.roomNameSnapshot}（
                {selectedSession.shiftNameSnapshot} {selectedSession.startTime}–
                {selectedSession.endTime}）— {selectedSession.practitionerNameSnapshot}
              </span>
            </div>

            {errorMessage && (
              <div
                role="alert"
                data-testid="registration-create-error"
                className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {errorMessage}
              </div>
            )}

            {/* 病患挑選（複用 PatientQuickSearchBar） */}
            <div className="space-y-2">
              <Label>{t("create.patientSearchLabel")}</Label>
              {selectedPatient ? (
                <div
                  data-testid="registration-selected-patient"
                  className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-primary/40 bg-primary/5 px-3 py-2 text-sm"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="default" className="text-xs">
                      <Check className="mr-1 h-3 w-3" aria-hidden="true" />
                      {t("create.patientSelectedBadge")}
                    </Badge>
                    <span className="font-semibold">{selectedPatient.name}</span>
                    <span className="font-mono text-xs text-muted-foreground">
                      {selectedPatient.chartNo}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {selectedPatient.birthDate}
                      {selectedPatient.phone ? `｜${selectedPatient.phone}` : ""}
                    </span>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setSelectedPatient(null);
                      setErrorMessage(null);
                      setOverbookPrompt(null);
                    }}
                  >
                    {t("create.changePatient")}
                  </Button>
                </div>
              ) : (
                <div className="space-y-2">
                  <PatientQuickSearchBar
                    value={searchInput}
                    onChange={setSearchInput}
                    onClear={() => {
                      setSearchInput("");
                      setDebouncedQuery("");
                    }}
                    isLoading={isSearchingPatients}
                  />
                  <div
                    data-testid="registration-patient-candidates"
                    className="max-h-48 overflow-y-auto rounded-md border border-border divide-y divide-border"
                  >
                    {(patientsData?.items ?? []).length === 0 ? (
                      <p className="px-3 py-2.5 text-xs text-muted-foreground">
                        {t("create.noMatchingPatients")}
                      </p>
                    ) : (
                      (patientsData?.items ?? []).map((p) => (
                        <button
                          key={p.id}
                          type="button"
                          data-testid={`registration-pick-patient-${p.chartNo}`}
                          onClick={() => {
                            setSelectedPatient({
                              id: p.id,
                              chartNo: p.chartNo,
                              name: p.name,
                              birthDate: p.birthDate,
                              phone: p.phone,
                            });
                            setErrorMessage(null);
                            setOverbookPrompt(null);
                          }}
                          className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm transition-colors hover:bg-muted/60"
                        >
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-medium text-foreground">{p.name}</span>
                            <span className="font-mono text-xs text-muted-foreground">
                              {p.chartNo}
                            </span>
                            <span className="text-xs text-muted-foreground">{p.birthDate}</span>
                          </div>
                          <span className="font-mono text-xs text-muted-foreground">
                            {p.phone ?? "—"}
                          </span>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* 雙軌切換與時間／備註 */}
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label>{t("create.typeLabel")}</Label>
                <div className="flex gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant={registrationType === "APPOINTMENT" ? "default" : "outline"}
                    data-testid="registration-type-appointment"
                    onClick={() => {
                      setRegistrationType("APPOINTMENT");
                      setErrorMessage(null);
                    }}
                  >
                    {t("registrationType.APPOINTMENT")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant={registrationType === "WALK_IN" ? "default" : "outline"}
                    data-testid="registration-type-walk-in"
                    onClick={() => {
                      setRegistrationType("WALK_IN");
                      setAppointmentTime("");
                      setErrorMessage(null);
                    }}
                  >
                    {t("registrationType.WALK_IN")}
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="reg-appointment-time">{t("create.appointmentTimeLabel")}</Label>
                {registrationType === "APPOINTMENT" ? (
                  <>
                    <Input
                      id="reg-appointment-time"
                      data-testid="registration-appointment-time"
                      type="time"
                      value={appointmentTime}
                      onChange={(e) => setAppointmentTime(e.target.value)}
                    />
                    <p className="text-[11px] text-muted-foreground">
                      {t("create.appointmentTimeHint", {
                        start: selectedSession.startTime,
                        end: selectedSession.endTime,
                      })}
                    </p>
                  </>
                ) : (
                  <p
                    data-testid="registration-walk-in-time-hint"
                    className="rounded-md border border-dashed border-border px-3 py-2 text-xs text-muted-foreground"
                  >
                    {t("create.walkInNoTimeHint")}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="reg-notes">{t("create.notesLabel")}</Label>
                <Input
                  id="reg-notes"
                  data-testid="registration-notes"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder={t("create.notesPlaceholder")}
                />
              </div>
            </div>

            {/* 額滿二次確認加號卡片（對齊 TC-037） */}
            {overbookPrompt && (
              <div
                role="alert"
                data-testid="registration-overbook-prompt"
                className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
              >
                <p className="flex items-center gap-1.5 font-semibold text-amber-900">
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {t("create.overbookTitle", {
                    active: overbookPrompt.activeCount,
                    max: overbookPrompt.maxQuota,
                  })}
                </p>
                <p className="text-xs">{t("create.overbookBody")}</p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    data-testid="registration-overbook-confirm"
                    disabled={createRegistration.isPending}
                    onClick={() => submitRegistration(true)}
                  >
                    {t("create.overbookConfirmButton")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => setOverbookPrompt(null)}
                  >
                    {tCommon("common.cancel")}
                  </Button>
                </div>
              </div>
            )}

            <div className="flex justify-end">
              <Button
                type="submit"
                data-testid="registration-create-submit"
                disabled={!selectedPatient || createRegistration.isPending}
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                {createRegistration.isPending ? t("create.submitting") : t("create.submitButton")}
              </Button>
            </div>
          </form>
        )}
      </CardContent>

      {canManagePatients && (
        <PatientFormDialog
          open={createPatientOpen}
          fieldSettings={fieldSettingsData?.patientFields ?? []}
          onClose={() => setCreatePatientOpen(false)}
          onCreated={handlePatientCreated}
          onSelectExistingPatient={(patientId) => {
            void handleSelectExistingPatientById(patientId);
          }}
        />
      )}
    </Card>
  );
}
