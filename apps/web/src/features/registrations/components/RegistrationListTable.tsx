import { ArrowRightLeft, Ban, Eye, Lock } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { AllergyAlertBadge } from "@/features/patients/components/AllergyAlertBadge";
import { registrationStatusBadgeVariant } from "@/features/registrations/utils/registration-status";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { RegistrationItemDto, RegistrationStatus } from "@/lib/api/generated/types.gen";

const MUTABLE_STATUSES: ReadonlySet<RegistrationStatus> = new Set([
  "BOOKED",
  "SUSPENDED_PENDING_RESCHEDULE",
  "CHECKED_IN",
  "SKIPPED",
]);

export interface RegistrationListTableProps {
  items: RegistrationItemDto[];
  isLoading: boolean;
  isError: boolean;
  error: unknown;
  statusFilter: RegistrationStatus | "";
  onStatusFilterChange: (value: RegistrationStatus | "") => void;
  keyword: string;
  onKeywordChange: (value: string) => void;
  canManageRegistration: boolean;
  canViewAllergies: boolean;
  onOpenDetail: (registrationId: string) => void;
  onOpenReschedule: (item: RegistrationItemDto) => void;
  onOpenCancel: (item: RegistrationItemDto) => void;
  onOpenAllergyDrawer: (patientId: string) => void;
}

/** 單一門診診次之掛號名單表格（嚴守零臨床明文、複用 AllergyAlertBadge、展示動態／鎖定主診與初複診徽章）。 */
export function RegistrationListTable({
  items,
  isLoading,
  isError,
  error,
  statusFilter,
  onStatusFilterChange,
  keyword,
  onKeywordChange,
  canManageRegistration,
  canViewAllergies,
  onOpenDetail,
  onOpenReschedule,
  onOpenCancel,
  onOpenAllergyDrawer,
}: RegistrationListTableProps) {
  const { t } = useTranslation("registrations");
  const { t: tCommon } = useTranslation("common");

  return (
    <Card data-testid="registration-list-card">
      <CardHeader className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base">{t("list.title")}</CardTitle>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="space-y-1">
            <Label htmlFor="reg-list-status">{t("list.filterStatus")}</Label>
            <Select
              id="reg-list-status"
              data-testid="registration-list-status-filter"
              value={statusFilter}
              onChange={(e) => onStatusFilterChange(e.target.value as RegistrationStatus | "")}
            >
              <option value="">{t("list.filterAllStatuses")}</option>
              <option value="BOOKED">{t("status.BOOKED")}</option>
              <option value="CHECKED_IN">{t("status.CHECKED_IN")}</option>
              <option value="SUSPENDED_PENDING_RESCHEDULE">
                {t("status.SUSPENDED_PENDING_RESCHEDULE")}
              </option>
              <option value="IN_CONSULTATION">{t("status.IN_CONSULTATION")}</option>
              <option value="COMPLETED">{t("status.COMPLETED")}</option>
              <option value="CANCELLED">{t("status.CANCELLED")}</option>
              <option value="SKIPPED">{t("status.SKIPPED")}</option>
              <option value="NO_SHOW">{t("status.NO_SHOW")}</option>
            </Select>
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="reg-list-keyword">{t("list.filterKeyword")}</Label>
            <Input
              id="reg-list-keyword"
              data-testid="registration-list-keyword"
              value={keyword}
              onChange={(e) => onKeywordChange(e.target.value)}
              placeholder={t("list.filterKeywordPlaceholder")}
            />
          </div>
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
          <p className="py-6 text-center text-sm text-muted-foreground">{t("list.empty")}</p>
        ) : (
          <div className="overflow-x-auto" data-testid="registration-list-table">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border text-xs text-muted-foreground">
                  <th className="py-2 pr-3 font-medium">{t("list.tableSeq")}</th>
                  <th className="py-2 pr-3 font-medium">{t("list.tablePatient")}</th>
                  <th className="py-2 pr-3 font-medium">{t("list.tableTypeVisit")}</th>
                  <th className="py-2 pr-3 font-medium">{t("list.tablePractitioner")}</th>
                  <th className="py-2 pr-3 font-medium">{t("list.tableAllergy")}</th>
                  <th className="py-2 pr-3 font-medium">{t("list.tableStatus")}</th>
                  <th className="py-2 font-medium">{t("list.tableActions")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {items.map((item) => {
                  const isMutable = MUTABLE_STATUSES.has(item.status);
                  return (
                    <tr key={item.id} data-testid={`registration-row-${item.id}`}>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono font-semibold text-foreground">
                            #{item.sequenceNo}
                          </span>
                          {item.isOverbooked && (
                            <Badge
                              variant="warning"
                              data-testid={`registration-overbooked-badge-${item.id}`}
                              className="text-[11px]"
                            >
                              {t("list.overbookedBadge")}
                            </Badge>
                          )}
                        </div>
                        {item.appointmentTime && (
                          <p className="font-mono text-xs text-muted-foreground">
                            {item.appointmentTime}
                          </p>
                        )}
                      </td>

                      <td className="py-2.5 pr-3">
                        <p className="font-medium text-foreground">{item.patientName}</p>
                        <p className="font-mono text-xs text-muted-foreground">
                          {item.patientChartNo}
                          {item.patientPhone ? `｜${item.patientPhone}` : ""}
                        </p>
                      </td>

                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <div className="flex flex-wrap gap-1">
                          <Badge variant="secondary" className="text-[11px]">
                            {t(`registrationType.${item.registrationType}`)}
                          </Badge>
                          <Badge
                            variant={item.visitType === "FIRST_VISIT" ? "secondary" : "default"}
                            data-testid={`registration-visit-type-${item.id}`}
                            className="text-[11px]"
                          >
                            {t(`visitType.${item.visitType}`)}
                          </Badge>
                        </div>
                      </td>

                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          <span>{item.effectivePractitionerName}</span>
                          {item.practitionerLocked && (
                            <span
                              title={t("list.lockedPractitionerBadge")}
                              className="inline-flex items-center gap-0.5 rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground"
                            >
                              <Lock className="h-2.5 w-2.5" aria-hidden="true" />
                              {t("list.lockedPractitionerBadge")}
                            </span>
                          )}
                        </div>
                      </td>

                      <td className="py-2.5 pr-3">
                        <AllergyAlertBadge
                          patientId={item.patientId}
                          hasClinicalAlert={item.hasClinicalAlert}
                          allergyStatus={item.patientAllergyStatus}
                          canViewAllergies={canViewAllergies}
                          onOpenDrawer={onOpenAllergyDrawer}
                        />
                      </td>

                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <Badge
                          variant={registrationStatusBadgeVariant(item.status)}
                          className="text-xs"
                        >
                          {t(`status.${item.status}`)}
                        </Badge>
                      </td>

                      <td className="py-2.5">
                        <div className="flex flex-wrap gap-1.5">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            data-testid={`registration-detail-btn-${item.id}`}
                            onClick={() => onOpenDetail(item.id)}
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            {t("list.actionDetail")}
                          </Button>
                          {canManageRegistration && isMutable && (
                            <>
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                data-testid={`registration-reschedule-btn-${item.id}`}
                                onClick={() => onOpenReschedule(item)}
                              >
                                <ArrowRightLeft className="h-3.5 w-3.5" aria-hidden="true" />
                                {t("list.actionReschedule")}
                              </Button>
                              <Button
                                type="button"
                                size="sm"
                                variant="outline"
                                data-testid={`registration-cancel-btn-${item.id}`}
                                onClick={() => onOpenCancel(item)}
                              >
                                <Ban className="h-3.5 w-3.5" aria-hidden="true" />
                                {t("list.actionCancel")}
                              </Button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
