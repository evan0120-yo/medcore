import { AlertTriangle, ArrowRight, Ban, Edit3, UserCheck } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  type ActiveConsultationSuspendDetails,
  parseActiveConsultationSuspendError,
  type SessionListFilterParams,
} from "@/features/schedule/api/schedule-api";
import {
  useCreateSession,
  useRooms,
  useSchedulablePractitioners,
  useSessions,
  useShiftTemplates,
  useSubstituteSessionPractitioner,
  useSuspendSession,
  useUpdateSession,
} from "@/features/schedule/hooks/use-schedule";
import {
  getTaipeiDateIso,
  isValidTimeRange,
  timeRangesOverlap,
} from "@/features/schedule/utils/schedule-time";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { ClinicSessionDto, SessionStatus } from "@/lib/api/generated/types.gen";

const CUSTOM_SHIFT_VALUE = "__CUSTOM__";

export function SessionsTab() {
  const { t } = useTranslation("schedule");
  const { t: tCommon } = useTranslation("common");

  const defaultToday = getTaipeiDateIso(0);
  const defaultYesterday = getTaipeiDateIso(-1);
  const defaultNext7 = getTaipeiDateIso(7);

  // 查詢篩選條件（預設昨日～未來 7 天，一次看到昨日歷史與近期排班）
  const [draftStartDate, setDraftStartDate] = useState(defaultYesterday);
  const [draftEndDate, setDraftEndDate] = useState(defaultNext7);
  const [draftRoomId, setDraftRoomId] = useState("");
  const [draftPractitionerId, setDraftPractitionerId] = useState("");
  const [draftStatus, setDraftStatus] = useState<SessionStatus | "">("");

  const [appliedFilter, setAppliedFilter] = useState<SessionListFilterParams>({
    startDate: defaultYesterday,
    endDate: defaultNext7,
  });

  // 開設單一診次表單狀態
  const [createDate, setCreateDate] = useState(defaultToday);
  const [createRoomId, setCreateRoomId] = useState("");
  const [createPractitionerId, setCreatePractitionerId] = useState("");
  const [createShiftSource, setCreateShiftSource] = useState("");
  const [customShiftName, setCustomShiftName] = useState("");
  const [customStartTime, setCustomStartTime] = useState("08:30");
  const [customEndTime, setCustomEndTime] = useState("12:00");
  const [createMaxQuota, setCreateMaxQuota] = useState("");
  const [createNotes, setCreateNotes] = useState("");

  // 單一診次操作（編輯名額／整診代診／停診）
  const [editingSession, setEditingSession] = useState<ClinicSessionDto | null>(null);
  const [editQuota, setEditQuota] = useState("");
  const [editNotes, setEditNotes] = useState("");

  const [substitutingSession, setSubstitutingSession] = useState<ClinicSessionDto | null>(null);
  const [substitutePractitionerId, setSubstitutePractitionerId] = useState("");
  const [substituteReason, setSubstituteReason] = useState("");

  const [suspendingSession, setSuspendingSession] = useState<ClinicSessionDto | null>(null);
  const [suspendReason, setSuspendReason] = useState("");
  const [activeConsultationPrompt, setActiveConsultationPrompt] =
    useState<ActiveConsultationSuspendDetails | null>(null);
  const [lastSuspendedLinkSessionId, setLastSuspendedLinkSessionId] = useState<string | null>(null);

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const { data: sessionsData, isLoading, isError, error } = useSessions(appliedFilter);
  const { data: createDateSessionsData } = useSessions(
    { startDate: createDate, endDate: createDate },
    Boolean(createDate),
  );
  // 僅取啟用中診間與班別供開診下拉（TC-034：停用診間自動隱藏）
  const { data: activeRoomsData } = useRooms(false);
  const { data: allRoomsData } = useRooms(true);
  const { data: activeShiftsData } = useShiftTemplates(false);
  const { data: practitionersData } = useSchedulablePractitioners();

  const createSession = useCreateSession();
  const updateSession = useUpdateSession();
  const substituteSession = useSubstituteSessionPractitioner();
  const suspendSession = useSuspendSession();

  const activeRooms = activeRoomsData?.items ?? [];
  const allRooms = allRoomsData?.items ?? [];
  const activeShifts = useMemo(() => activeShiftsData?.items ?? [], [activeShiftsData?.items]);
  const practitioners = practitionersData?.items ?? [];
  const sessions = sessionsData?.items ?? [];

  const selectedShift = useMemo(
    () => activeShifts.find((s) => s.id === createShiftSource) ?? null,
    [activeShifts, createShiftSource],
  );

  const resolvedCreateWindow = useMemo(() => {
    if (createShiftSource === CUSTOM_SHIFT_VALUE) {
      return { start: customStartTime, end: customEndTime };
    }
    if (selectedShift) {
      return { start: selectedShift.startTime, end: selectedShift.endTime };
    }
    return null;
  }, [createShiftSource, customEndTime, customStartTime, selectedShift]);

  // 即時偵測同主診人員同時段跨診間（絕不阻擋、僅於前端顯示溫和提醒，對齊 02_02/D-05）
  const liveMultiRoomOverlaps = useMemo(() => {
    if (!createPractitionerId || !resolvedCreateWindow) {
      return [];
    }
    if (!isValidTimeRange(resolvedCreateWindow.start, resolvedCreateWindow.end)) {
      return [];
    }
    const daySessions = createDateSessionsData?.items ?? [];
    return daySessions.filter(
      (s) =>
        s.status !== "SUSPENDED" &&
        s.practitionerId === createPractitionerId &&
        s.roomId !== createRoomId &&
        timeRangesOverlap(
          resolvedCreateWindow.start,
          resolvedCreateWindow.end,
          s.startTime,
          s.endTime,
        ),
    );
  }, [createDateSessionsData?.items, createPractitionerId, createRoomId, resolvedCreateWindow]);

  const handleApplyFilter = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAppliedFilter({
      startDate: draftStartDate,
      endDate: draftEndDate,
      roomId: draftRoomId || undefined,
      practitionerId: draftPractitionerId || undefined,
      status: draftStatus || undefined,
    });
  };

  const applyDatePreset = (start: string, end: string) => {
    setDraftStartDate(start);
    setDraftEndDate(end);
    setAppliedFilter((prev) => ({
      ...prev,
      startDate: start,
      endDate: end,
    }));
  };

  const handleCreateSession = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(null);
    setErrorMessage(null);
    if (!createRoomId || !createPractitionerId || !createShiftSource) {
      return;
    }

    const parsedQuota = createMaxQuota.trim() ? Number(createMaxQuota.trim()) : null;
    const isCustom = createShiftSource === CUSTOM_SHIFT_VALUE;
    if (isCustom && !isValidTimeRange(customStartTime, customEndTime)) {
      setErrorMessage(tCommon("errors.schedule.invalidTimeRange"));
      return;
    }

    createSession.mutate(
      {
        sessionDate: createDate,
        roomId: createRoomId,
        practitionerId: createPractitionerId,
        shiftTemplateId: isCustom ? null : createShiftSource,
        shiftName: isCustom ? customShiftName.trim() : null,
        startTime: isCustom ? customStartTime : null,
        endTime: isCustom ? customEndTime : null,
        maxQuota: parsedQuota,
        notes: createNotes.trim() || null,
      },
      {
        onSuccess: (res) => {
          setCreateMaxQuota("");
          setCreateNotes("");
          if (res.practitionerOverlapWarnings.length > 0) {
            const rooms = res.practitionerOverlapWarnings
              .map((w) => w.conflictingRoomName)
              .join("、");
            setNotice(t("sessions.multiRoomSavedNotice", { rooms }));
          } else {
            setNotice(t("sessions.createdNotice"));
          }
          // 若新建日期超出目前查詢區間，自動擴展區間讓使用者立即看見新診次
          if (createDate < appliedFilter.startDate || createDate > appliedFilter.endDate) {
            const nextStart =
              createDate < appliedFilter.startDate ? createDate : appliedFilter.startDate;
            const nextEnd = createDate > appliedFilter.endDate ? createDate : appliedFilter.endDate;
            setDraftStartDate(nextStart);
            setDraftEndDate(nextEnd);
            setAppliedFilter((prev) => ({
              ...prev,
              startDate: nextStart,
              endDate: nextEnd,
            }));
          }
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleSaveQuota = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!editingSession) {
      return;
    }
    setNotice(null);
    setErrorMessage(null);
    const parsedQuota = editQuota.trim() ? Number(editQuota.trim()) : null;
    updateSession.mutate(
      {
        sessionId: editingSession.id,
        payload: {
          maxQuota: parsedQuota,
          notes: editNotes.trim() || null,
        },
      },
      {
        onSuccess: () => {
          setEditingSession(null);
          setNotice(t("sessions.updatedNotice"));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleConfirmSubstitute = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!substitutingSession || !substitutePractitionerId) {
      return;
    }
    setNotice(null);
    setErrorMessage(null);
    setLastSuspendedLinkSessionId(null);
    substituteSession.mutate(
      {
        sessionId: substitutingSession.id,
        payload: {
          practitionerId: substitutePractitionerId,
          reason: substituteReason.trim() || null,
        },
      },
      {
        onSuccess: (res) => {
          setSubstitutingSession(null);
          setSubstituteReason("");
          const linkedCount = res.linkedUnconsultedCount ?? 0;
          const baseMessage =
            linkedCount > 0
              ? t("sessions.substitutedLinkedNotice", { count: linkedCount })
              : t("sessions.substitutedNotice");
          if (res.practitionerOverlapWarnings.length > 0) {
            const rooms = res.practitionerOverlapWarnings
              .map((w) => w.conflictingRoomName)
              .join("、");
            const overlapMsg = t("sessions.multiRoomSavedNotice", { rooms });
            setNotice(linkedCount > 0 ? `${baseMessage} ${overlapMsg}` : overlapMsg);
          } else {
            setNotice(baseMessage);
          }
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const executeSuspend = (confirmWithActiveConsultation: boolean) => {
    if (!suspendingSession) {
      return;
    }
    const targetSessionId = suspendingSession.id;
    setNotice(null);
    setErrorMessage(null);
    setLastSuspendedLinkSessionId(null);
    suspendSession.mutate(
      {
        sessionId: targetSessionId,
        payload: {
          reason: suspendReason.trim() || null,
          confirmWithActiveConsultation,
        },
      },
      {
        onSuccess: (res) => {
          setSuspendingSession(null);
          setSuspendReason("");
          setActiveConsultationPrompt(null);
          if (res.item.status === "SUSPENDING") {
            setNotice(
              t("sessions.suspendingNotice", {
                inConsultation: res.inConsultationCount,
                affected: res.affectedRegistrationCount,
              }),
            );
            if (res.affectedRegistrationCount > 0) {
              setLastSuspendedLinkSessionId(targetSessionId);
            }
          } else if (res.affectedRegistrationCount > 0) {
            setNotice(
              t("sessions.suspendedWithAffectedNotice", {
                affected: res.affectedRegistrationCount,
              }),
            );
            setLastSuspendedLinkSessionId(targetSessionId);
          } else {
            setNotice(t("sessions.suspendedNotice"));
          }
        },
        onError: (err) => {
          const activeDetails = parseActiveConsultationSuspendError(err);
          if (activeDetails) {
            setActiveConsultationPrompt(activeDetails);
            return;
          }
          setActiveConsultationPrompt(null);
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleConfirmSuspend = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    executeSuspend(false);
  };

  const statusBadgeVariant = (status: SessionStatus) => {
    if (status === "OPEN") {
      return "success" as const;
    }
    if (status === "CLOSED_FOR_NEW" || status === "SUSPENDING") {
      return "warning" as const;
    }
    return "destructive" as const;
  };

  return (
    <div className="space-y-6">
      {notice && (
        <div
          role="status"
          data-testid="sessions-notice"
          className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900"
        >
          <span>{notice}</span>
          {lastSuspendedLinkSessionId && (
            <Link
              to={`/registrations?tab=pending-reschedule&sessionId=${lastSuspendedLinkSessionId}`}
              data-testid="sessions-go-pending-reschedule"
            >
              <Button type="button" size="sm" variant="outline">
                {t("sessions.goToPendingReschedule")}
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </Link>
          )}
        </div>
      )}
      {errorMessage && (
        <div
          role="alert"
          data-testid="sessions-error"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-2.5 text-sm text-destructive"
        >
          {errorMessage}
        </div>
      )}

      {/* 開設單一門診診次卡片 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("sessions.createTitle")}</CardTitle>
          <CardDescription>{t("sessions.subtitle")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreateSession} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="session-create-date">{t("sessions.sessionDate")}</Label>
                <Input
                  id="session-create-date"
                  type="date"
                  value={createDate}
                  onChange={(e) => setCreateDate(e.target.value)}
                  required
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="session-create-room">{t("sessions.room")}</Label>
                <Select
                  id="session-create-room"
                  value={createRoomId}
                  onChange={(e) => setCreateRoomId(e.target.value)}
                  required
                >
                  <option value="">{t("weekly.selectRoomPlaceholder")}</option>
                  {activeRooms.map((room) => (
                    <option key={room.id} value={room.id}>
                      {room.name}
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="session-create-practitioner">{t("sessions.practitioner")}</Label>
                <Select
                  id="session-create-practitioner"
                  value={createPractitionerId}
                  onChange={(e) => setCreatePractitionerId(e.target.value)}
                  required
                >
                  <option value="">{t("weekly.selectPractitionerPlaceholder")}</option>
                  {practitioners.map((prac) => (
                    <option key={prac.id} value={prac.id}>
                      {prac.displayName}（{tCommon(`roles.${prac.primaryRole}`)}）
                    </option>
                  ))}
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="session-create-shift-source">{t("sessions.shiftSource")}</Label>
                <Select
                  id="session-create-shift-source"
                  value={createShiftSource}
                  onChange={(e) => setCreateShiftSource(e.target.value)}
                  required
                >
                  <option value="">{t("weekly.selectShiftPlaceholder")}</option>
                  {activeShifts.map((shift) => (
                    <option key={shift.id} value={shift.id}>
                      {shift.name}（{shift.startTime}–{shift.endTime}）
                    </option>
                  ))}
                  <option value={CUSTOM_SHIFT_VALUE}>{t("sessions.customShiftOption")}</option>
                </Select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="session-create-quota">{t("sessions.maxQuota")}</Label>
                <Input
                  id="session-create-quota"
                  type="number"
                  min={1}
                  max={9999}
                  value={createMaxQuota}
                  onChange={(e) => setCreateMaxQuota(e.target.value)}
                />
              </div>

              <div className="flex items-end gap-2">
                <div className="flex-1 space-y-1.5">
                  <Label htmlFor="session-create-notes">{t("sessions.notes")}</Label>
                  <Input
                    id="session-create-notes"
                    value={createNotes}
                    onChange={(e) => setCreateNotes(e.target.value)}
                  />
                </div>
                <Button
                  type="submit"
                  disabled={createSession.isPending}
                  data-testid="session-create-submit"
                >
                  {t("sessions.createButton")}
                </Button>
              </div>
            </div>

            {createShiftSource === CUSTOM_SHIFT_VALUE && (
              <div className="grid gap-4 rounded-md border border-border bg-muted/30 p-3 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <Label htmlFor="session-create-custom-name">{t("sessions.shiftName")}</Label>
                  <Input
                    id="session-create-custom-name"
                    value={customShiftName}
                    onChange={(e) => setCustomShiftName(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="session-create-custom-start">{t("sessions.startTime")}</Label>
                  <Input
                    id="session-create-custom-start"
                    type="time"
                    value={customStartTime}
                    onChange={(e) => setCustomStartTime(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="session-create-custom-end">{t("sessions.endTime")}</Label>
                  <Input
                    id="session-create-custom-end"
                    type="time"
                    value={customEndTime}
                    onChange={(e) => setCustomEndTime(e.target.value)}
                    required
                  />
                </div>
              </div>
            )}

            {/* 同主診人員同時段跨診間溫和軟提醒（絕不阻擋提交，對齊 02_02/D-05） */}
            {liveMultiRoomOverlaps.length > 0 && (
              <div
                data-testid="session-multi-room-warning"
                className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
              >
                <p className="mb-1 flex items-center gap-1.5 font-semibold text-amber-900">
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {t("sessions.multiRoomWarningTitle")}
                </p>
                {liveMultiRoomOverlaps.map((other) => (
                  <p key={other.id}>
                    {t("sessions.multiRoomWarningBody", {
                      practitioner: other.practitionerNameSnapshot,
                      date: other.sessionDate,
                      room: other.roomNameSnapshot,
                      shift: other.shiftNameSnapshot,
                      start: other.startTime,
                      end: other.endTime,
                    })}
                  </p>
                ))}
              </div>
            )}
          </form>
        </CardContent>
      </Card>

      {/* 編輯名額／整診代診／停診內嵌操作面板 */}
      {editingSession && (
        <Card className="border-primary/40" data-testid="session-edit-panel">
          <CardHeader>
            <CardTitle className="text-base">
              {t("sessions.editQuotaAction")}：{editingSession.sessionDate}{" "}
              {editingSession.roomNameSnapshot}（{editingSession.shiftNameSnapshot}）
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveQuota} className="grid gap-4 sm:grid-cols-3 sm:items-end">
              <div className="space-y-1.5">
                <Label htmlFor="session-edit-quota">{t("sessions.maxQuota")}</Label>
                <Input
                  id="session-edit-quota"
                  type="number"
                  min={1}
                  max={9999}
                  value={editQuota}
                  onChange={(e) => setEditQuota(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="session-edit-notes">{t("sessions.notes")}</Label>
                <Input
                  id="session-edit-notes"
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <Button type="submit" size="sm" disabled={updateSession.isPending}>
                  {tCommon("common.save")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setEditingSession(null)}
                >
                  {tCommon("common.cancel")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {substitutingSession && (
        <Card className="border-primary/40" data-testid="session-substitute-panel">
          <CardHeader>
            <CardTitle className="text-base">
              {t("sessions.substituteTitle")}：{substitutingSession.sessionDate}{" "}
              {substitutingSession.roomNameSnapshot}（{substitutingSession.shiftNameSnapshot}）
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={handleConfirmSubstitute}
              className="grid gap-4 sm:grid-cols-3 sm:items-end"
            >
              <div className="space-y-1.5">
                <Label htmlFor="session-sub-practitioner">{t("sessions.newPractitioner")}</Label>
                <Select
                  id="session-sub-practitioner"
                  value={substitutePractitionerId}
                  onChange={(e) => setSubstitutePractitionerId(e.target.value)}
                  required
                >
                  <option value="">{t("weekly.selectPractitionerPlaceholder")}</option>
                  {practitioners.map((prac) => (
                    <option key={prac.id} value={prac.id}>
                      {prac.displayName}（{tCommon(`roles.${prac.primaryRole}`)}）
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="session-sub-reason">{t("sessions.substituteReason")}</Label>
                <Input
                  id="session-sub-reason"
                  value={substituteReason}
                  onChange={(e) => setSubstituteReason(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <Button
                  type="submit"
                  size="sm"
                  data-testid="session-sub-confirm"
                  disabled={substituteSession.isPending}
                >
                  {t("sessions.substituteConfirm")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setSubstitutingSession(null)}
                >
                  {tCommon("common.cancel")}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {suspendingSession && (
        <Card className="border-destructive/50" data-testid="session-suspend-panel">
          <CardHeader>
            <CardTitle className="text-base text-destructive">
              {t("sessions.suspendTitle")}：{suspendingSession.sessionDate}{" "}
              {suspendingSession.roomNameSnapshot}（{suspendingSession.shiftNameSnapshot}）
            </CardTitle>
            <CardDescription>{t("sessions.suspendHint")}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form
              onSubmit={handleConfirmSuspend}
              className="grid gap-4 sm:grid-cols-3 sm:items-end"
            >
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="session-suspend-reason">{t("sessions.suspendReason")}</Label>
                <Input
                  id="session-suspend-reason"
                  value={suspendReason}
                  onChange={(e) => setSuspendReason(e.target.value)}
                />
              </div>
              <div className="flex gap-2">
                <Button
                  type="submit"
                  size="sm"
                  variant="destructive"
                  data-testid="session-suspend-confirm"
                  disabled={suspendSession.isPending}
                >
                  {t("sessions.suspendConfirm")}
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setSuspendingSession(null);
                    setActiveConsultationPrompt(null);
                  }}
                >
                  {tCommon("common.cancel")}
                </Button>
              </div>
            </form>

            {activeConsultationPrompt && (
              <div
                role="alert"
                data-testid="session-suspend-active-prompt"
                className="space-y-3 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950"
              >
                <p className="flex items-center gap-1.5 font-semibold text-amber-900">
                  <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  {t("sessions.activeConsultationConfirmTitle", {
                    inConsultation: activeConsultationPrompt.inConsultationCount,
                  })}
                </p>
                <p className="text-xs leading-relaxed">
                  {t("sessions.activeConsultationConfirmBody", {
                    pending: activeConsultationPrompt.pendingRegistrationCount,
                    completed: activeConsultationPrompt.completedCount,
                  })}
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    data-testid="session-suspend-active-confirm"
                    disabled={suspendSession.isPending}
                    onClick={() => executeSuspend(true)}
                  >
                    {t("sessions.activeConsultationConfirmButton")}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => setActiveConsultationPrompt(null)}
                  >
                    {tCommon("common.cancel")}
                  </Button>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* 門診診次篩選與清單卡片 */}
      <Card>
        <CardHeader className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-base">{t("sessions.title")}</CardTitle>
            <div className="flex flex-wrap gap-1.5">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => applyDatePreset(defaultYesterday, defaultYesterday)}
              >
                {t("sessions.presetYesterday")}
              </Button>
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
                onClick={() => applyDatePreset(defaultYesterday, defaultNext7)}
              >
                {t("sessions.presetNext7Days")}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => applyDatePreset(defaultToday, getTaipeiDateIso(14))}
              >
                {t("sessions.presetNext14Days")}
              </Button>
            </div>
          </div>

          <form onSubmit={handleApplyFilter} className="grid gap-3 sm:grid-cols-6 sm:items-end">
            <div className="space-y-1">
              <Label htmlFor="sessions-filter-start">{t("sessions.filterStartDate")}</Label>
              <Input
                id="sessions-filter-start"
                type="date"
                value={draftStartDate}
                onChange={(e) => setDraftStartDate(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="sessions-filter-end">{t("sessions.filterEndDate")}</Label>
              <Input
                id="sessions-filter-end"
                type="date"
                value={draftEndDate}
                onChange={(e) => setDraftEndDate(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="sessions-filter-room">{t("sessions.filterRoom")}</Label>
              <Select
                id="sessions-filter-room"
                value={draftRoomId}
                onChange={(e) => setDraftRoomId(e.target.value)}
              >
                <option value="">{t("sessions.filterAllRooms")}</option>
                {allRooms.map((room) => (
                  <option key={room.id} value={room.id}>
                    {room.name}
                    {!room.isActive ? `（${tCommon("common.inactive")}）` : ""}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="sessions-filter-prac">{t("sessions.filterPractitioner")}</Label>
              <Select
                id="sessions-filter-prac"
                value={draftPractitionerId}
                onChange={(e) => setDraftPractitionerId(e.target.value)}
              >
                <option value="">{t("sessions.filterAllPractitioners")}</option>
                {practitioners.map((prac) => (
                  <option key={prac.id} value={prac.id}>
                    {prac.displayName}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="sessions-filter-status">{t("sessions.filterStatus")}</Label>
              <Select
                id="sessions-filter-status"
                value={draftStatus}
                onChange={(e) => setDraftStatus(e.target.value as SessionStatus | "")}
              >
                <option value="">{t("sessions.filterAllStatuses")}</option>
                <option value="OPEN">{t("status.OPEN")}</option>
                <option value="SUSPENDING">{t("status.SUSPENDING")}</option>
                <option value="CLOSED_FOR_NEW">{t("status.CLOSED_FOR_NEW")}</option>
                <option value="SUSPENDED">{t("status.SUSPENDED")}</option>
              </Select>
            </div>
            <Button type="submit" size="sm" data-testid="sessions-filter-submit">
              {t("sessions.applyFilter")}
            </Button>
          </form>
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
          ) : sessions.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("sessions.empty")}</p>
          ) : (
            <div className="overflow-x-auto" data-testid="sessions-list">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-muted-foreground">
                    <th className="py-2 pr-3 font-medium">{t("sessions.tableDate")}</th>
                    <th className="py-2 pr-3 font-medium">{t("sessions.tableRoom")}</th>
                    <th className="py-2 pr-3 font-medium">{t("sessions.tableShiftTime")}</th>
                    <th className="py-2 pr-3 font-medium">{t("sessions.tablePractitioner")}</th>
                    <th className="py-2 pr-3 font-medium">{t("sessions.tableQuota")}</th>
                    <th className="py-2 pr-3 font-medium">{t("sessions.tableStatus")}</th>
                    <th className="py-2 font-medium">{t("sessions.tableActions")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {sessions.map((item) => (
                    <tr
                      key={item.id}
                      data-testid={`session-row-${item.sessionDate}-${item.roomNameSnapshot}`}
                    >
                      <td className="py-2.5 pr-3 whitespace-nowrap font-mono text-xs">
                        {item.sessionDate}
                      </td>
                      <td className="py-2.5 pr-3 font-medium">{item.roomNameSnapshot}</td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <span>{item.shiftNameSnapshot}</span>{" "}
                        <span className="font-mono text-xs text-muted-foreground">
                          {item.startTime}–{item.endTime}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3">{item.practitionerNameSnapshot}</td>
                      <td className="py-2.5 pr-3 text-xs">
                        {item.maxQuota !== null ? item.maxQuota : t("sessions.unlimited")}
                      </td>
                      <td className="py-2.5 pr-3">
                        <Badge variant={statusBadgeVariant(item.status)} className="text-xs">
                          {t(`status.${item.status}`)}
                        </Badge>
                        {item.suspendReason && (
                          <p className="mt-0.5 text-xs text-muted-foreground">
                            {item.suspendReason}
                          </p>
                        )}
                      </td>
                      <td className="py-2.5">
                        {item.status === "OPEN" ? (
                          <div className="flex flex-wrap gap-1.5">
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setEditingSession(item);
                                setEditQuota(item.maxQuota !== null ? String(item.maxQuota) : "");
                                setEditNotes(item.notes ?? "");
                                setSubstitutingSession(null);
                                setSuspendingSession(null);
                              }}
                            >
                              <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                              {t("sessions.editQuotaAction")}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              data-testid={`session-substitute-btn-${item.id}`}
                              onClick={() => {
                                setSubstitutingSession(item);
                                setSubstitutePractitionerId(item.practitionerId);
                                setSubstituteReason("");
                                setEditingSession(null);
                                setSuspendingSession(null);
                              }}
                            >
                              <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                              {t("sessions.substituteAction")}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              data-testid={`session-suspend-btn-${item.id}`}
                              onClick={() => {
                                setSuspendingSession(item);
                                setSuspendReason("");
                                setActiveConsultationPrompt(null);
                                setEditingSession(null);
                                setSubstitutingSession(null);
                              }}
                            >
                              <Ban className="h-3.5 w-3.5" aria-hidden="true" />
                              {t("sessions.suspendAction")}
                            </Button>
                          </div>
                        ) : (
                          <span className="text-xs text-muted-foreground">—</span>
                        )}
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
