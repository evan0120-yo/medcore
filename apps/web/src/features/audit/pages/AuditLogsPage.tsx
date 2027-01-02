import { ShieldCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { type AuditLogsFilterParams } from "@/features/audit/api/audit-api";
import { useAuditLogs } from "@/features/audit/hooks/use-audit-logs";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { AuditEventType } from "@/lib/api/generated/types.gen";

const AUDIT_EVENT_TYPES: AuditEventType[] = [
  "PLATFORM_OWNER_CREATED",
  "PLATFORM_OWNER_RESCUED",
  "LOGIN_SUCCEEDED",
  "LOGIN_FAILED",
  "LOGOUT",
  "LOGOUT_ALL_DEVICES",
  "PASSWORD_CHANGED",
  "LOCALE_UPDATED",
  "CLINIC_PROFILE_UPDATED",
  "CLINIC_FIELD_SETTINGS_UPDATED",
  "CLINIC_POLICY_UPDATED",
  "STAFF_CREATED",
  "STAFF_UPDATED",
  "STAFF_ROLES_UPDATED",
  "STAFF_PERMISSIONS_UPDATED",
  "STAFF_DEACTIVATED",
  "STAFF_REACTIVATED",
  "STAFF_PASSWORD_RESET",
  "STAFF_BADGE_BOUND",
  "STAFF_BADGE_REPLACED",
  "STAFF_BADGE_UNBOUND",
  "PATIENT_CREATED",
  "PATIENT_UPDATED",
  "PATIENT_CLINICAL_BACKGROUND_UPDATED",
  "PATIENT_ALLERGY_UPDATED",
  "SCHEDULE_ROOM_CREATED",
  "SCHEDULE_ROOM_UPDATED",
  "SCHEDULE_SHIFT_TEMPLATE_CREATED",
  "SCHEDULE_SHIFT_TEMPLATE_UPDATED",
  "SCHEDULE_WEEKLY_TEMPLATE_CREATED",
  "SCHEDULE_WEEKLY_TEMPLATE_UPDATED",
  "SCHEDULE_WEEKLY_TEMPLATE_DELETED",
  "SCHEDULE_WEEKLY_TEMPLATE_APPLIED",
  "SCHEDULE_SESSION_CREATED",
  "SCHEDULE_SESSION_UPDATED",
  "SCHEDULE_SESSION_SUBSTITUTED",
  "SCHEDULE_SESSION_SUSPENDED",
  "REGISTRATION_CREATED",
  "REGISTRATION_RESCHEDULED",
  "REGISTRATION_CANCELLED",
];

function toIsoIfPresent(localDateTime: string): string | undefined {
  if (!localDateTime) {
    return undefined;
  }
  const parsed = new Date(localDateTime);
  return Number.isNaN(parsed.getTime()) ? undefined : parsed.toISOString();
}

export function AuditLogsPage() {
  const { t } = useTranslation("audit");
  const { t: tCommon } = useTranslation("common");

  const [draftEventType, setDraftEventType] = useState<AuditEventType | "">("");
  const [draftFrom, setDraftFrom] = useState("");
  const [draftTo, setDraftTo] = useState("");

  const [appliedFilters, setAppliedFilters] = useState<AuditLogsFilterParams>({
    page: 1,
    pageSize: 20,
  });

  const { data, isLoading, isError, error } = useAuditLogs(appliedFilters);

  const handleApply = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAppliedFilters({
      eventType: draftEventType || undefined,
      from: toIsoIfPresent(draftFrom),
      to: toIsoIfPresent(draftTo),
      page: 1,
      pageSize: 20,
    });
  };

  const handleReset = () => {
    setDraftEventType("");
    setDraftFrom("");
    setDraftTo("");
    setAppliedFilters({ page: 1, pageSize: 20 });
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.pageSize)) : 1;
  const currentPage = appliedFilters.page ?? 1;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-6 w-6 text-primary" aria-hidden="true" />
          <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
      </div>

      {/* 篩選列 */}
      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleApply} className="grid gap-4 sm:grid-cols-4 sm:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="audit-filter-event">{t("page.filterEventType")}</Label>
              <Select
                id="audit-filter-event"
                value={draftEventType}
                onChange={(e) => setDraftEventType(e.target.value as AuditEventType | "")}
              >
                <option value="">{t("page.filterAllEvents")}</option>
                {AUDIT_EVENT_TYPES.map((evt) => (
                  <option key={evt} value={evt}>
                    {t(`events.${evt}`)}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="audit-filter-from">{t("page.filterFrom")}</Label>
              <Input
                id="audit-filter-from"
                type="datetime-local"
                value={draftFrom}
                onChange={(e) => setDraftFrom(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="audit-filter-to">{t("page.filterTo")}</Label>
              <Input
                id="audit-filter-to"
                type="datetime-local"
                value={draftTo}
                onChange={(e) => setDraftTo(e.target.value)}
              />
            </div>

            <div className="flex gap-2">
              <Button type="submit" size="sm">
                {t("page.applyFilter")}
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={handleReset}>
                {t("page.resetFilter")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 稽核紀錄清單 */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2">
          <CardTitle className="text-base">
            {data
              ? t("page.totalCount", {
                  total: data.total,
                  page: data.page,
                  totalPages,
                })
              : t("page.title")}
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={currentPage <= 1 || isLoading}
              onClick={() =>
                setAppliedFilters((prev) => ({ ...prev, page: Math.max(1, currentPage - 1) }))
              }
            >
              {t("page.prevPage")}
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={currentPage >= totalPages || isLoading}
              onClick={() => setAppliedFilters((prev) => ({ ...prev, page: currentPage + 1 }))}
            >
              {t("page.nextPage")}
            </Button>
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
          ) : !data || data.items.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("page.empty")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-muted-foreground">
                    <th className="py-2 pr-3 font-medium">{t("page.tableTime")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableEvent")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableActor")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableScope")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableDetails")}</th>
                    <th className="py-2 font-medium">{t("page.tableTraceId")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.items.map((item) => (
                    <tr key={item.id}>
                      <td className="py-2.5 pr-3 whitespace-nowrap text-xs text-muted-foreground">
                        {new Date(item.createdAt).toLocaleString()}
                      </td>
                      <td className="py-2.5 pr-3 font-medium">
                        {t(`events.${item.eventType}`, { defaultValue: item.eventType })}
                      </td>
                      <td className="py-2.5 pr-3 text-xs">{item.actorNameSnapshot ?? "—"}</td>
                      <td className="py-2.5 pr-3">
                        <Badge
                          variant={item.actorScope === "PLATFORM" ? "default" : "secondary"}
                          className="text-xs"
                        >
                          {t(`scopes.${item.actorScope}`)}
                        </Badge>
                      </td>
                      <td className="max-w-xs py-2.5 pr-3 font-mono text-xs text-muted-foreground break-all">
                        {item.beforeData || item.afterData || Object.keys(item.metadata).length > 0
                          ? JSON.stringify({
                              ...(item.beforeData ? { before: item.beforeData } : {}),
                              ...(item.afterData ? { after: item.afterData } : {}),
                              ...(Object.keys(item.metadata).length > 0
                                ? { meta: item.metadata }
                                : {}),
                            })
                          : "—"}
                      </td>
                      <td className="py-2.5 font-mono text-xs text-muted-foreground">
                        {item.traceId}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
