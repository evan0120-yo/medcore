import { ArrowRightLeft, Ban, Eye, Phone } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useRegistrations } from "@/features/registrations/hooks/use-registrations";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { RegistrationItemDto } from "@/lib/api/generated/types.gen";

export interface PendingRescheduleTabProps {
  sessionIdFilter: string | null;
  onClearSessionFilter: () => void;
  canManageRegistration: boolean;
  onOpenDetail: (registrationId: string) => void;
  onOpenReschedule: (item: RegistrationItemDto) => void;
  onOpenCancel: (item: RegistrationItemDto) => void;
}

/** 停診待改約聯絡清單分頁（集中顯示 SUSPENDED_PENDING_RESCHEDULE 病患電話、停診原因與一鍵改約／退掛，對齊 TC-031、TC-040）。 */
export function PendingRescheduleTab({
  sessionIdFilter,
  onClearSessionFilter,
  canManageRegistration,
  onOpenDetail,
  onOpenReschedule,
  onOpenCancel,
}: PendingRescheduleTabProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  const [keywordInput, setKeywordInput] = useState("");
  const [debouncedKeyword, setDebouncedKeyword] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedKeyword(keywordInput.trim());
    }, 120);
    return () => window.clearTimeout(timer);
  }, [keywordInput]);

  const { data, isLoading, isError, error } = useRegistrations({
    status: "SUSPENDED_PENDING_RESCHEDULE",
    sessionId: sessionIdFilter || undefined,
    q: debouncedKeyword || undefined,
  });

  const items = data?.items ?? [];

  return (
    <Card data-testid="pending-reschedule-card">
      <CardHeader className="space-y-3">
        <div>
          <CardTitle className="text-base">{t("pending.title")}</CardTitle>
          <CardDescription>{t("pending.subtitle")}</CardDescription>
        </div>

        {sessionIdFilter && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-950">
            <span>{t("pending.filterSessionBanner")}</span>
            <Button
              type="button"
              size="sm"
              variant="outline"
              data-testid="pending-clear-session-filter"
              onClick={onClearSessionFilter}
            >
              {t("pending.clearSessionFilter")}
            </Button>
          </div>
        )}

        <div className="max-w-md space-y-1">
          <Label htmlFor="pending-keyword">{t("pending.filterKeyword")}</Label>
          <Input
            id="pending-keyword"
            data-testid="pending-reschedule-keyword"
            value={keywordInput}
            onChange={(e) => setKeywordInput(e.target.value)}
            placeholder={t("pending.filterKeywordPlaceholder")}
          />
        </div>
      </CardHeader>

      <CardContent>
        {isLoading ? (
          <p className="py-6 text-center text-sm text-muted-foreground">
            {tCommon("common.loading")}
          </p>
        ) : isError ? (
          <p role="alert" className="text-sm text-destructive">
            {resolveApiErrorMessage(error, tCommon)}
          </p>
        ) : items.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">{t("pending.empty")}</p>
        ) : (
          <div className="overflow-x-auto" data-testid="pending-reschedule-table">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-muted-foreground">
                  <th className="py-2 pr-3 font-medium">{t("pending.tablePatientPhone")}</th>
                  <th className="py-2 pr-3 font-medium">{t("pending.tableOriginalSession")}</th>
                  <th className="py-2 pr-3 font-medium">{t("pending.tableSuspendReason")}</th>
                  <th className="py-2 font-medium">{t("pending.tableActions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.map((item) => (
                  <tr key={item.id} data-testid={`pending-row-${item.id}`}>
                    <td className="py-2.5 pr-3">
                      <p className="font-semibold text-foreground">
                        {item.patientName}{" "}
                        <span className="font-mono text-xs font-normal text-muted-foreground">
                          ({item.patientChartNo})
                        </span>
                      </p>
                      <p className="mt-0.5 flex items-center gap-1 font-mono text-xs font-medium text-primary">
                        <Phone className="h-3 w-3 shrink-0" aria-hidden="true" />
                        {item.patientPhone ?? t("pending.noPhone")}
                      </p>
                    </td>

                    <td className="py-2.5 pr-3 whitespace-nowrap">
                      <p className="font-medium">
                        {item.sessionDate} {item.roomNameSnapshot}（{item.shiftNameSnapshot}）
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {item.effectivePractitionerName}｜#{item.sequenceNo}
                        {item.appointmentTime ? `｜${item.appointmentTime}` : ""}
                      </p>
                    </td>

                    <td className="py-2.5 pr-3">
                      <Badge variant="warning" className="mb-1 text-[11px]">
                        {t("status.SUSPENDED_PENDING_RESCHEDULE")}
                      </Badge>
                      <p className="text-xs text-muted-foreground">
                        {item.sessionSuspendReason ?? t("pending.noSuspendReason")}
                      </p>
                    </td>

                    <td className="py-2.5">
                      <div className="flex flex-wrap gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          data-testid={`pending-detail-btn-${item.id}`}
                          onClick={() => onOpenDetail(item.id)}
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          {t("list.actionDetail")}
                        </Button>
                        {canManageRegistration && (
                          <>
                            <Button
                              type="button"
                              size="sm"
                              data-testid={`pending-reschedule-btn-${item.id}`}
                              onClick={() => onOpenReschedule(item)}
                            >
                              <ArrowRightLeft className="h-3.5 w-3.5" aria-hidden="true" />
                              {t("pending.actionReschedule")}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              data-testid={`pending-cancel-btn-${item.id}`}
                              onClick={() => onOpenCancel(item)}
                            >
                              <Ban className="h-3.5 w-3.5" aria-hidden="true" />
                              {t("pending.actionCancel")}
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
