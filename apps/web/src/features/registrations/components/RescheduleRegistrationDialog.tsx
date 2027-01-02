import { AlertTriangle, X } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  parseSessionFullError,
  type SessionFullErrorDetails,
} from "@/features/registrations/api/registrations-api";
import {
  useRegistrationSessions,
  useRescheduleRegistration,
} from "@/features/registrations/hooks/use-registrations";
import { getTaipeiDateIso } from "@/features/schedule/utils/schedule-time";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  RegistrationDetailResponseDto,
  RegistrationItemDto,
} from "@/lib/api/generated/types.gen";

export interface RescheduleRegistrationDialogProps {
  registration: RegistrationItemDto | null;
  onClose: () => void;
  onRescheduled: (detail: RegistrationDetailResponseDto) => void;
}

/** 併發原子跨診次改掛／停診改約彈窗（目標滿額回 409 保持原單完好並提供加號二次確認，對齊 TC-039～041）。 */
export function RescheduleRegistrationDialog({
  registration,
  onClose,
  onRescheduled,
}: RescheduleRegistrationDialogProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  const open = registration !== null;
  const startDate = getTaipeiDateIso(0);
  const endDate = getTaipeiDateIso(30);

  const { data: openSessionsData, isLoading: isLoadingSessions } = useRegistrationSessions(
    { startDate, endDate, status: "OPEN" },
    open,
  );
  const rescheduleMutation = useRescheduleRegistration();

  const [targetSessionId, setTargetSessionId] = useState("");
  const [appointmentTime, setAppointmentTime] = useState("");
  const [reason, setReason] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [overbookPrompt, setOverbookPrompt] = useState<SessionFullErrorDetails | null>(null);

  useEffect(() => {
    if (open) {
      setTargetSessionId("");
      setAppointmentTime("");
      setReason("");
      setErrorMessage(null);
      setOverbookPrompt(null);
      rescheduleMutation.reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, registration?.id]);

  const candidateSessions = useMemo(
    () => (openSessionsData?.items ?? []).filter((s) => s.id !== registration?.sessionId),
    [openSessionsData?.items, registration?.sessionId],
  );

  const selectedTarget = useMemo(
    () => candidateSessions.find((s) => s.id === targetSessionId) ?? null,
    [candidateSessions, targetSessionId],
  );

  if (!registration) {
    return null;
  }

  const executeReschedule = (allowOverbook: boolean) => {
    if (!targetSessionId) {
      return;
    }
    setErrorMessage(null);
    rescheduleMutation.mutate(
      {
        registrationId: registration.id,
        payload: {
          targetSessionId,
          appointmentTime: appointmentTime.trim().length > 0 ? appointmentTime.trim() : null,
          reason: reason.trim() || null,
          allowOverbook,
        },
      },
      {
        onSuccess: (detail) => {
          onRescheduled(detail);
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
    executeReschedule(false);
  };

  const sourceSummary = `${registration.sessionDate} ${registration.roomNameSnapshot}（${registration.shiftNameSnapshot}）${registration.effectivePractitionerName}`;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t("reschedule.title")}
      data-testid="reschedule-dialog"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-lg rounded-lg border border-border bg-card shadow-lg">
        <div className="flex items-start justify-between border-b border-border px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-foreground">{t("reschedule.title")}</h2>
            <p className="mt-0.5 text-xs text-muted-foreground">{t("reschedule.subtitle")}</p>
          </div>
          <Button type="button" size="sm" variant="outline" onClick={onClose}>
            <X className="h-4 w-4" aria-hidden="true" />
            <span className="sr-only">{tCommon("common.close")}</span>
          </Button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-5 py-4">
          <div className="rounded-md border border-border bg-muted/40 px-3 py-2 text-xs">
            <p className="font-semibold text-foreground">
              {registration.patientName}（{registration.patientChartNo}）
            </p>
            <p className="mt-0.5 text-muted-foreground">
              {t("reschedule.sourceSummary", {
                summary: sourceSummary,
                seq: registration.sequenceNo,
                status: t(`status.${registration.status}`),
              })}
            </p>
          </div>

          {errorMessage && (
            <div
              role="alert"
              data-testid="reschedule-error"
              className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {errorMessage}
            </div>
          )}

          <div className="space-y-1.5">
            <Label htmlFor="reschedule-target-session">{t("reschedule.targetSessionLabel")}</Label>
            {isLoadingSessions ? (
              <p className="text-xs text-muted-foreground">{tCommon("common.loading")}</p>
            ) : candidateSessions.length === 0 ? (
              <p className="text-xs text-amber-800">{t("reschedule.noTargetSessions")}</p>
            ) : (
              <Select
                id="reschedule-target-session"
                data-testid="reschedule-target-select"
                value={targetSessionId}
                onChange={(e) => {
                  setTargetSessionId(e.target.value);
                  setOverbookPrompt(null);
                  setErrorMessage(null);
                }}
                required
              >
                <option value="">{t("reschedule.targetSessionPlaceholder")}</option>
                {candidateSessions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.sessionDate} {s.roomNameSnapshot}（{s.shiftNameSnapshot} {s.startTime}–
                    {s.endTime}）{s.practitionerNameSnapshot}｜
                    {s.maxQuota !== null
                      ? `${s.activeCount}/${s.maxQuota}${s.isFull ? " (滿額)" : ""}`
                      : `${s.activeCount}/不限額`}
                  </option>
                ))}
              </Select>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="reschedule-appointment-time">
              {t("reschedule.appointmentTimeLabel")}
            </Label>
            <Input
              id="reschedule-appointment-time"
              data-testid="reschedule-appointment-time"
              type="time"
              value={appointmentTime}
              onChange={(e) => setAppointmentTime(e.target.value)}
            />
            {selectedTarget && (
              <p className="text-[11px] text-muted-foreground">
                {t("reschedule.appointmentTimeHint", {
                  start: selectedTarget.startTime,
                  end: selectedTarget.endTime,
                })}
              </p>
            )}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="reschedule-reason">{t("reschedule.reasonLabel")}</Label>
            <Input
              id="reschedule-reason"
              data-testid="reschedule-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={t("reschedule.reasonPlaceholder")}
            />
          </div>

          {overbookPrompt && (
            <div
              role="alert"
              data-testid="reschedule-overbook-prompt"
              className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
            >
              <p className="flex items-center gap-1.5 font-semibold text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                {t("reschedule.overbookTitle", {
                  active: overbookPrompt.activeCount,
                  max: overbookPrompt.maxQuota,
                })}
              </p>
              <p className="text-xs">{t("reschedule.overbookBody")}</p>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="destructive"
                  data-testid="reschedule-overbook-confirm"
                  disabled={rescheduleMutation.isPending}
                  onClick={() => executeReschedule(true)}
                >
                  {t("reschedule.overbookConfirmButton")}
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

          <div className="flex justify-end gap-2 border-t border-border pt-3">
            <Button type="button" variant="outline" size="sm" onClick={onClose}>
              {tCommon("common.cancel")}
            </Button>
            <Button
              type="submit"
              size="sm"
              data-testid="reschedule-submit"
              disabled={!targetSessionId || rescheduleMutation.isPending}
            >
              {rescheduleMutation.isPending
                ? t("reschedule.submitting")
                : t("reschedule.confirmButton")}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
