import { History, Lock, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { AllergyAlertBadge } from "@/features/patients/components/AllergyAlertBadge";
import { ClinicalBackgroundPanel } from "@/features/patients/components/ClinicalBackgroundPanel";
import { useRegistrationDetail } from "@/features/registrations/hooks/use-registrations";
import { registrationStatusBadgeVariant } from "@/features/registrations/utils/registration-status";
import { resolveApiErrorMessage } from "@/lib/api/error-message";

export interface RegistrationDetailDrawerProps {
  registrationId: string | null;
  open: boolean;
  onClose: () => void;
  onOpenAllergyDrawer: (patientId: string) => void;
}

/**
 * 單筆掛號詳情抽屜（對齊 02_03 API #5、TC-017、TC-039、TC-040）。
 * - 展示改掛歷史軌跡時間軸（rescheduleLogs）。
 * - 依後端回傳之 canViewClinicalBackground / canEditClinicalBackground 動態決定是否掛載 ClinicalBackgroundPanel（不觸發無權限 403）。
 * - 過敏警示維持零明文，點擊 AllergyAlertBadge 才展開 AllergyDrawer。
 */
export function RegistrationDetailDrawer({
  registrationId,
  open,
  onClose,
  onOpenAllergyDrawer,
}: RegistrationDetailDrawerProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  const effectiveId = open ? (registrationId ?? undefined) : undefined;
  const { data, isLoading, isError, error } = useRegistrationDetail(effectiveId, open);

  if (!open || !registrationId) {
    return null;
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={t("detail.title")}
      data-testid="registration-detail-drawer"
      className="fixed inset-0 z-40 flex justify-end bg-black/40"
    >
      <div className="flex h-full w-full max-w-2xl flex-col bg-card shadow-xl">
        <div className="flex items-center justify-between border-b border-border px-5 py-4">
          <h2 className="text-base font-semibold text-foreground">{t("detail.title")}</h2>
          <Button
            type="button"
            size="sm"
            variant="outline"
            data-testid="registration-detail-close"
            onClick={onClose}
          >
            <X className="h-4 w-4" aria-hidden="true" />
            <span className="sr-only">{tCommon("common.close")}</span>
          </Button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-5 py-4">
          {isLoading ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              {tCommon("common.loading")}
            </p>
          ) : isError || !data ? (
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(error, tCommon)}
            </p>
          ) : (
            <>
              {/* 1. 病患與掛號基本資訊 */}
              <section className="space-y-3 rounded-lg border border-border p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-foreground">
                      {data.item.patientName}
                    </h3>
                    <p className="font-mono text-xs text-muted-foreground">
                      {t("detail.chartNo")}：{data.item.patientChartNo}｜{t("detail.phone")}：
                      {data.item.patientPhone ?? t("detail.none")}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="secondary" className="text-xs">
                      {t(`registrationType.${data.item.registrationType}`)}
                    </Badge>
                    <Badge
                      variant={data.item.visitType === "FIRST_VISIT" ? "secondary" : "default"}
                      className="text-xs"
                    >
                      {t(`visitType.${data.item.visitType}`)}
                    </Badge>
                    <Badge
                      variant={registrationStatusBadgeVariant(data.item.status)}
                      className="text-xs"
                    >
                      {t(`status.${data.item.status}`)}
                    </Badge>
                  </div>
                </div>

                <dl className="grid gap-2 text-xs sm:grid-cols-2">
                  <div>
                    <dt className="text-muted-foreground">{t("detail.sessionInfo")}</dt>
                    <dd className="font-medium text-foreground">
                      {data.item.sessionDate} {data.item.roomNameSnapshot}（
                      {data.item.shiftNameSnapshot} {data.item.startTime}–{data.item.endTime}）
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{t("detail.sequenceNo")}</dt>
                    <dd className="font-mono font-semibold text-foreground">
                      #{data.item.sequenceNo}
                      {data.item.isOverbooked ? `（${t("list.overbookedBadge")}）` : ""}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{t("detail.appointmentTime")}</dt>
                    <dd className="font-mono text-foreground">
                      {data.item.appointmentTime ?? t("detail.none")}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{t("detail.effectivePractitioner")}</dt>
                    <dd className="flex items-center gap-1.5 font-medium text-foreground">
                      <span>{data.item.effectivePractitionerName}</span>
                      {data.item.practitionerLocked && (
                        <span className="inline-flex items-center gap-0.5 rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                          <Lock className="h-2.5 w-2.5" aria-hidden="true" />
                          {t("list.lockedPractitionerBadge")}
                        </span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted-foreground">{t("detail.notes")}</dt>
                    <dd className="text-foreground">{data.item.notes ?? t("detail.none")}</dd>
                  </div>
                  {data.item.cancelReason && (
                    <div>
                      <dt className="text-muted-foreground">{t("detail.cancelReason")}</dt>
                      <dd className="text-destructive">{data.item.cancelReason}</dd>
                    </div>
                  )}
                </dl>

                <div className="border-t border-border pt-3">
                  <p className="mb-1.5 text-xs font-medium text-muted-foreground">
                    {t("detail.allergySection")}
                  </p>
                  <AllergyAlertBadge
                    patientId={data.item.patientId}
                    hasClinicalAlert={data.item.hasClinicalAlert}
                    allergyStatus={data.item.patientAllergyStatus}
                    canViewAllergies={data.canViewAllergies}
                    onOpenDrawer={onOpenAllergyDrawer}
                    size="md"
                  />
                </div>
              </section>

              {/* 2. 跨診次改掛軌跡時間軸（對齊 TC-039、TC-040） */}
              <section
                className="space-y-3 rounded-lg border border-border p-4"
                data-testid="registration-reschedule-history"
              >
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                  <History className="h-4 w-4 text-primary" aria-hidden="true" />
                  {t("detail.rescheduleHistoryTitle", { count: data.rescheduleLogs.length })}
                </h3>
                {data.rescheduleLogs.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    {t("detail.rescheduleHistoryEmpty")}
                  </p>
                ) : (
                  <ol className="space-y-2.5">
                    {data.rescheduleLogs.map((log) => (
                      <li
                        key={log.id}
                        data-testid={`reschedule-log-${log.id}`}
                        className="rounded-md border border-border bg-muted/30 p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-medium text-foreground">
                            {t("detail.rescheduleArrow", {
                              from: log.fromSessionSummarySnapshot,
                              fromSeq: log.fromSequenceNo,
                              to: log.toSessionSummarySnapshot,
                              toSeq: log.toSequenceNo,
                            })}
                          </span>
                          {log.isOverbooked && (
                            <Badge variant="warning" className="text-[10px]">
                              {t("list.overbookedBadge")}
                            </Badge>
                          )}
                        </div>
                        <p className="mt-1 text-muted-foreground">
                          {t(`status.${log.fromStatus}`)} → {t(`status.${log.toStatus}`)}｜
                          {t("detail.rescheduleActor", { actor: log.actorNameSnapshot })}
                        </p>
                        {log.reason && (
                          <p className="mt-0.5 text-foreground">
                            {t("detail.rescheduleReason", { reason: log.reason })}
                          </p>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
              </section>

              {/* 3. 初診健康背景與他院用藥（對齊 TC-017：依診所角色權限動態顯隱並決定是否唯讀） */}
              <section className="space-y-2" data-testid="registration-clinical-background-section">
                <h3 className="text-sm font-semibold text-foreground">
                  {t("detail.clinicalBackgroundSection")}
                </h3>
                {data.canViewClinicalBackground ? (
                  <ClinicalBackgroundPanel
                    patientId={data.item.patientId}
                    canEdit={data.canEditClinicalBackground}
                  />
                ) : (
                  <p
                    data-testid="registration-clinical-background-denied"
                    className="rounded-md border border-border bg-muted/30 px-3 py-2.5 text-xs text-muted-foreground"
                  >
                    {t("detail.clinicalBackgroundNoPermission")}
                  </p>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
