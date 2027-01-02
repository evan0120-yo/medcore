import { CalendarCheck2, ClockAlert } from "lucide-react";
import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import { AllergyDrawer } from "@/features/patients/components/AllergyDrawer";
import { CancelRegistrationDialog } from "@/features/registrations/components/CancelRegistrationDialog";
import { CreateRegistrationCard } from "@/features/registrations/components/CreateRegistrationCard";
import { PendingRescheduleTab } from "@/features/registrations/components/PendingRescheduleTab";
import { RegistrationDetailDrawer } from "@/features/registrations/components/RegistrationDetailDrawer";
import { RegistrationListTable } from "@/features/registrations/components/RegistrationListTable";
import { RescheduleRegistrationDialog } from "@/features/registrations/components/RescheduleRegistrationDialog";
import {
  useRegistrations,
  useRegistrationSessions,
} from "@/features/registrations/hooks/use-registrations";
import { getTaipeiDateIso } from "@/features/schedule/utils/schedule-time";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  RegistrationDetailResponseDto,
  RegistrationItemDto,
  RegistrationStatus,
  SessionStatus,
} from "@/lib/api/generated/types.gen";

type RegistrationsTabKey = "workbench" | "pending-reschedule";

function sessionStatusBadgeVariant(status: SessionStatus) {
  if (status === "OPEN") {
    return "success" as const;
  }
  if (status === "SUSPENDING" || status === "CLOSED_FOR_NEW") {
    return "warning" as const;
  }
  return "destructive" as const;
}

/** 掛號作業與停診待改約雙分頁工作台（/registrations，對齊 02_03、TC-017、TC-030、TC-031、TC-035～042、TC-044）。 */
export function RegistrationsPage() {
  const { t } = useTranslation("registrations");
  const { t: tSchedule } = useTranslation("schedule");
  const { t: tCommon } = useTranslation("common");
  const [searchParams, setSearchParams] = useSearchParams();

  const { data: user } = useCurrentUser();
  const canManageRegistration = Boolean(user?.permissions.includes("REGISTRATION_MANAGE"));
  const canManagePatients = Boolean(user?.permissions.includes("PATIENT_MANAGE"));
  const canViewAllergies = Boolean(
    user?.permissions.includes("ALLERGY_READ") || user?.permissions.includes("ALLERGY_EDIT"),
  );

  const initialTab: RegistrationsTabKey =
    searchParams.get("tab") === "pending-reschedule" ? "pending-reschedule" : "workbench";
  const [activeTab, setActiveTab] = useState<RegistrationsTabKey>(initialTab);
  const [pendingSessionIdFilter, setPendingSessionIdFilter] = useState<string | null>(
    searchParams.get("tab") === "pending-reschedule" ? searchParams.get("sessionId") : null,
  );

  // 監聽 URL Query Params 變更（例如從 /schedule 停診提示一鍵跳轉）
  useEffect(() => {
    const tabParam = searchParams.get("tab");
    if (tabParam === "pending-reschedule") {
      setActiveTab("pending-reschedule");
      setPendingSessionIdFilter(searchParams.get("sessionId"));
    }
  }, [searchParams]);

  // 診次日期查詢區間（預設昨日～未來 7 天，可直接看到昨日完診、今日門診與近期預約診次）
  const defaultYesterday = getTaipeiDateIso(-1);
  const defaultToday = getTaipeiDateIso(0);
  const defaultNext7 = getTaipeiDateIso(7);

  const [draftStartDate, setDraftStartDate] = useState(defaultYesterday);
  const [draftEndDate, setDraftEndDate] = useState(defaultNext7);
  const [sessionFilter, setSessionFilter] = useState({
    startDate: defaultYesterday,
    endDate: defaultNext7,
  });

  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [listStatusFilter, setListStatusFilter] = useState<RegistrationStatus | "">("");
  const [listKeyword, setListKeyword] = useState("");
  const [debouncedListKeyword, setDebouncedListKeyword] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedListKeyword(listKeyword.trim());
    }, 120);
    return () => window.clearTimeout(timer);
  }, [listKeyword]);

  const [notice, setNotice] = useState<string | null>(null);
  const [detailRegistrationId, setDetailRegistrationId] = useState<string | null>(null);
  const [rescheduleTarget, setRescheduleTarget] = useState<RegistrationItemDto | null>(null);
  const [cancelTarget, setCancelTarget] = useState<RegistrationItemDto | null>(null);
  const [activeAllergyPatientId, setActiveAllergyPatientId] = useState<string | null>(null);

  const {
    data: sessionsData,
    isLoading: isLoadingSessions,
    isError: isSessionsError,
    error: sessionsError,
  } = useRegistrationSessions(sessionFilter, activeTab === "workbench");

  const sessions = useMemo(() => sessionsData?.items ?? [], [sessionsData?.items]);

  // 預設自動選取第一個 OPEN 診次（若無 OPEN 則選第一個）
  useEffect(() => {
    if (sessions.length === 0) {
      return;
    }
    const stillExists = selectedSessionId && sessions.some((s) => s.id === selectedSessionId);
    if (!stillExists) {
      const preferred =
        sessions.find((s) => s.status === "OPEN" && s.sessionDate >= defaultToday) ??
        sessions.find((s) => s.status === "OPEN") ??
        sessions[0];
      if (preferred) {
        setSelectedSessionId(preferred.id);
      }
    }
  }, [defaultToday, selectedSessionId, sessions]);

  const selectedSession = useMemo(
    () => sessions.find((s) => s.id === selectedSessionId) ?? null,
    [selectedSessionId, sessions],
  );

  const {
    data: registrationsData,
    isLoading: isLoadingRegistrations,
    isError: isRegistrationsError,
    error: registrationsError,
  } = useRegistrations(
    {
      sessionId: selectedSessionId ?? undefined,
      status: listStatusFilter || undefined,
      q: debouncedListKeyword || undefined,
    },
    activeTab === "workbench" && Boolean(selectedSessionId),
  );

  // 背景計算停診待改約總筆數供頁籤徽章顯示
  const { data: pendingSummaryData } = useRegistrations({
    status: "SUSPENDED_PENDING_RESCHEDULE",
  });
  const totalPendingCount = pendingSummaryData?.items.length ?? 0;

  const handleSwitchTab = (nextTab: RegistrationsTabKey) => {
    setActiveTab(nextTab);
    if (nextTab === "workbench") {
      setSearchParams({}, { replace: true });
    } else {
      setSearchParams(
        pendingSessionIdFilter
          ? { tab: "pending-reschedule", sessionId: pendingSessionIdFilter }
          : { tab: "pending-reschedule" },
        { replace: true },
      );
    }
  };

  const handleSearchSessions = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSessionFilter({ startDate: draftStartDate, endDate: draftEndDate });
  };

  const applyDatePreset = (start: string, end: string) => {
    setDraftStartDate(start);
    setDraftEndDate(end);
    setSessionFilter({ startDate: start, endDate: end });
  };

  const handleRegistrationCreated = (created: RegistrationItemDto) => {
    setNotice(
      t("create.successNotice", {
        name: created.patientName,
        seq: created.sequenceNo,
        visitType: t(`visitType.${created.visitType}`),
        status: t(`status.${created.status}`),
      }),
    );
  };

  const handleRescheduled = (detail: RegistrationDetailResponseDto) => {
    setRescheduleTarget(null);
    const sessionSummary = `${detail.item.sessionDate} ${detail.item.roomNameSnapshot}（${detail.item.shiftNameSnapshot}）`;
    setNotice(
      t("reschedule.successNotice", {
        name: detail.item.patientName,
        session: sessionSummary,
        seq: detail.item.sequenceNo,
      }),
    );
  };

  const handleCancelled = (cancelled: RegistrationItemDto) => {
    setCancelTarget(null);
    setNotice(t("cancel.successNotice", { seq: cancelled.sequenceNo }));
  };

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <CalendarCheck2 className="h-6 w-6 text-primary" aria-hidden="true" />
          <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
      </div>

      {!canManageRegistration && (
        <div
          role="status"
          data-testid="registrations-readonly-banner"
          className="rounded-md border border-border bg-muted/40 px-4 py-2.5 text-sm text-muted-foreground"
        >
          {t("page.readOnlyHint")}
        </div>
      )}

      {notice && (
        <div
          role="status"
          data-testid="registrations-notice"
          className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900"
        >
          {notice}
        </div>
      )}

      {/* 雙分頁切換列 */}
      <div className="flex flex-wrap gap-2 border-b border-border pb-2" role="tablist">
        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === "workbench"}
          variant={activeTab === "workbench" ? "default" : "outline"}
          size="sm"
          data-testid="registrations-tab-workbench"
          onClick={() => handleSwitchTab("workbench")}
        >
          {t("tabs.workbench")}
        </Button>
        <Button
          type="button"
          role="tab"
          aria-selected={activeTab === "pending-reschedule"}
          variant={activeTab === "pending-reschedule" ? "default" : "outline"}
          size="sm"
          data-testid="registrations-tab-pending"
          onClick={() => handleSwitchTab("pending-reschedule")}
        >
          <ClockAlert className="h-3.5 w-3.5" aria-hidden="true" />
          {t("tabs.pendingReschedule")}
          {totalPendingCount > 0 && (
            <Badge variant="warning" className="ml-1 text-[11px]">
              {totalPendingCount}
            </Badge>
          )}
        </Button>
      </div>

      {activeTab === "workbench" ? (
        <div className="space-y-6">
          {/* 門診診次選擇器與即時名額摘要 */}
          <Card data-testid="registration-sessions-panel">
            <CardHeader className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle className="text-base">{t("sessions.panelTitle")}</CardTitle>
                <div className="flex flex-wrap gap-1.5">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => applyDatePreset(defaultToday, defaultToday)}
                  >
                    {t("sessions.presetToday")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => applyDatePreset(defaultToday, defaultNext7)}
                  >
                    {t("sessions.presetNext7Days")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => applyDatePreset(defaultYesterday, defaultNext7)}
                  >
                    {t("sessions.presetYesterdayToNext7")}
                  </Button>
                </div>
              </div>

              <form
                onSubmit={handleSearchSessions}
                className="grid gap-3 sm:grid-cols-3 sm:items-end"
              >
                <div className="space-y-1">
                  <Label htmlFor="reg-sessions-start">{t("sessions.dateStart")}</Label>
                  <Input
                    id="reg-sessions-start"
                    type="date"
                    value={draftStartDate}
                    onChange={(e) => setDraftStartDate(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="reg-sessions-end">{t("sessions.dateEnd")}</Label>
                  <Input
                    id="reg-sessions-end"
                    type="date"
                    value={draftEndDate}
                    onChange={(e) => setDraftEndDate(e.target.value)}
                    required
                  />
                </div>
                <Button type="submit" size="sm" data-testid="reg-sessions-search-btn">
                  {t("sessions.searchButton")}
                </Button>
              </form>
            </CardHeader>

            <CardContent>
              {isLoadingSessions ? (
                <p className="py-4 text-center text-sm text-muted-foreground">
                  {tCommon("common.loading")}
                </p>
              ) : isSessionsError ? (
                <p role="alert" className="text-sm text-destructive">
                  {resolveApiErrorMessage(sessionsError, tCommon)}
                </p>
              ) : sessions.length === 0 ? (
                <p className="py-4 text-center text-sm text-muted-foreground">
                  {t("sessions.empty")}
                </p>
              ) : (
                <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {sessions.map((s) => {
                    const isSelected = s.id === selectedSessionId;
                    const quotaText =
                      s.maxQuota === null
                        ? t("sessions.quotaUnlimited", { active: s.activeCount })
                        : s.isFull
                          ? t("sessions.quotaFull", { active: s.activeCount, max: s.maxQuota })
                          : t("sessions.quotaLimited", {
                              active: s.activeCount,
                              max: s.maxQuota,
                              remaining: s.remainingQuota ?? 0,
                            });

                    return (
                      <button
                        key={s.id}
                        type="button"
                        data-testid={`registration-session-card-${s.id}`}
                        onClick={() => setSelectedSessionId(s.id)}
                        className={`rounded-lg border p-3 text-left transition-colors ${
                          isSelected
                            ? "border-primary bg-primary/5 ring-1 ring-primary"
                            : "border-border bg-card hover:bg-muted/40"
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="font-mono text-xs text-muted-foreground">
                            {s.sessionDate}
                          </span>
                          <Badge
                            variant={sessionStatusBadgeVariant(s.status)}
                            className="text-[11px]"
                          >
                            {tSchedule(`status.${s.status}`)}
                          </Badge>
                        </div>
                        <p className="mt-1 text-sm font-semibold text-foreground">
                          {s.roomNameSnapshot}｜{s.shiftNameSnapshot}{" "}
                          <span className="font-mono text-xs font-normal text-muted-foreground">
                            {s.startTime}–{s.endTime}
                          </span>
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {s.practitionerNameSnapshot}
                        </p>
                        <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
                          <span
                            className={
                              s.isFull
                                ? "font-semibold text-amber-800"
                                : "font-medium text-foreground"
                            }
                          >
                            {quotaText}
                          </span>
                          {s.inConsultationCount > 0 && (
                            <Badge variant="default" className="text-[10px]">
                              {t("sessions.inConsultationBadge", { count: s.inConsultationCount })}
                            </Badge>
                          )}
                          {s.pendingRescheduleCount > 0 && (
                            <Badge variant="warning" className="text-[10px]">
                              {t("sessions.pendingRescheduleBadge", {
                                count: s.pendingRescheduleCount,
                              })}
                            </Badge>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          {/* 雙軌新增掛號表單（僅對具 REGISTRATION_MANAGE 顯示） */}
          {canManageRegistration && (
            <CreateRegistrationCard
              selectedSession={selectedSession}
              canManagePatients={canManagePatients}
              onCreated={handleRegistrationCreated}
            />
          )}

          {/* 選定診次之掛號名單 */}
          {selectedSessionId && (
            <RegistrationListTable
              items={registrationsData?.items ?? []}
              isLoading={isLoadingRegistrations}
              isError={isRegistrationsError}
              error={registrationsError}
              statusFilter={listStatusFilter}
              onStatusFilterChange={setListStatusFilter}
              keyword={listKeyword}
              onKeywordChange={setListKeyword}
              canManageRegistration={canManageRegistration}
              canViewAllergies={canViewAllergies}
              onOpenDetail={(id) => setDetailRegistrationId(id)}
              onOpenReschedule={(item) => setRescheduleTarget(item)}
              onOpenCancel={(item) => setCancelTarget(item)}
              onOpenAllergyDrawer={(patientId) => setActiveAllergyPatientId(patientId)}
            />
          )}
        </div>
      ) : (
        <PendingRescheduleTab
          sessionIdFilter={pendingSessionIdFilter}
          onClearSessionFilter={() => {
            setPendingSessionIdFilter(null);
            setSearchParams({ tab: "pending-reschedule" }, { replace: true });
          }}
          canManageRegistration={canManageRegistration}
          onOpenDetail={(id) => setDetailRegistrationId(id)}
          onOpenReschedule={(item) => setRescheduleTarget(item)}
          onOpenCancel={(item) => setCancelTarget(item)}
        />
      )}

      {/* 彈窗與抽屜 */}
      <RescheduleRegistrationDialog
        registration={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onRescheduled={handleRescheduled}
      />

      <CancelRegistrationDialog
        registration={cancelTarget}
        onClose={() => setCancelTarget(null)}
        onCancelled={handleCancelled}
      />

      <RegistrationDetailDrawer
        registrationId={detailRegistrationId}
        open={detailRegistrationId !== null}
        onClose={() => setDetailRegistrationId(null)}
        onOpenAllergyDrawer={(patientId) => setActiveAllergyPatientId(patientId)}
      />

      <AllergyDrawer
        patientId={activeAllergyPatientId}
        open={activeAllergyPatientId !== null}
        onClose={() => setActiveAllergyPatientId(null)}
      />
    </div>
  );
}
