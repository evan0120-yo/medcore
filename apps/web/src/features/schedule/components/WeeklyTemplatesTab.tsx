import { AlertTriangle, CalendarPlus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  useApplyWeeklyTemplates,
  useCreateWeeklyTemplate,
  useDeleteWeeklyTemplate,
  useRooms,
  useSchedulablePractitioners,
  useShiftTemplates,
  useUpdateWeeklyTemplate,
  useWeeklyTemplates,
} from "@/features/schedule/hooks/use-schedule";
import { getNextWeekIsoRange } from "@/features/schedule/utils/schedule-time";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  ApplyWeeklyTemplatesResponseDto,
  WeeklyScheduleTemplateDto,
} from "@/lib/api/generated/types.gen";

const ISO_DAYS = [1, 2, 3, 4, 5, 6, 7] as const;

export function WeeklyTemplatesTab() {
  const { t } = useTranslation("schedule");
  const { t: tCommon } = useTranslation("common");

  const { data: templatesData, isLoading, isError, error } = useWeeklyTemplates();
  const { data: activeRoomsData } = useRooms(false);
  const { data: activeShiftsData } = useShiftTemplates(false);
  const { data: practitionersData } = useSchedulablePractitioners();

  const createWeekly = useCreateWeeklyTemplate();
  const updateWeekly = useUpdateWeeklyTemplate();
  const deleteWeekly = useDeleteWeeklyTemplate();
  const applyWeekly = useApplyWeeklyTemplates();

  const [dayOfWeek, setDayOfWeek] = useState("1");
  const [shiftTemplateId, setShiftTemplateId] = useState("");
  const [roomId, setRoomId] = useState("");
  const [practitionerId, setPractitionerId] = useState("");
  const [defaultMaxQuota, setDefaultMaxQuota] = useState("");
  const [notes, setNotes] = useState("");

  const defaultRange = getNextWeekIsoRange();
  const [applyStartDate, setApplyStartDate] = useState(defaultRange.startDate);
  const [applyEndDate, setApplyEndDate] = useState(defaultRange.endDate);
  const [lastApplyResult, setLastApplyResult] = useState<ApplyWeeklyTemplatesResponseDto | null>(
    null,
  );

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const activeRooms = activeRoomsData?.items ?? [];
  const activeShifts = activeShiftsData?.items ?? [];
  const practitioners = practitionersData?.items ?? [];
  const templates = templatesData?.items ?? [];

  const handleCreate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(null);
    setErrorMessage(null);
    if (!shiftTemplateId || !roomId || !practitionerId) {
      return;
    }
    const parsedQuota = defaultMaxQuota.trim() ? Number(defaultMaxQuota.trim()) : null;
    createWeekly.mutate(
      {
        dayOfWeek: Number(dayOfWeek),
        shiftTemplateId,
        roomId,
        practitionerId,
        defaultMaxQuota: parsedQuota,
        notes: notes.trim() || null,
      },
      {
        onSuccess: (res) => {
          setDefaultMaxQuota("");
          setNotes("");
          if (res.practitionerOverlapWarnings.length > 0) {
            const rooms = res.practitionerOverlapWarnings
              .map((w) => w.conflictingRoomName)
              .join("、");
            setNotice(t("sessions.multiRoomSavedNotice", { rooms }));
          } else {
            setNotice(t("weekly.createdNotice"));
          }
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleToggleActive = (tpl: WeeklyScheduleTemplateDto) => {
    setNotice(null);
    setErrorMessage(null);
    updateWeekly.mutate(
      {
        templateId: tpl.id,
        payload: { isActive: !tpl.isActive },
      },
      {
        onSuccess: () => {
          setNotice(t("weekly.updatedNotice"));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleDelete = (templateId: string) => {
    setNotice(null);
    setErrorMessage(null);
    deleteWeekly.mutate(templateId, {
      onSuccess: () => {
        setNotice(t("weekly.deletedNotice"));
      },
      onError: (err) => {
        setErrorMessage(resolveApiErrorMessage(err, tCommon));
      },
    });
  };

  const handleApply = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(null);
    setErrorMessage(null);
    setLastApplyResult(null);
    applyWeekly.mutate(
      { startDate: applyStartDate, endDate: applyEndDate },
      {
        onSuccess: (res) => {
          setLastApplyResult(res);
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  return (
    <div className="space-y-6">
      {notice && (
        <div
          role="status"
          data-testid="weekly-notice"
          className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900"
        >
          {notice}
        </div>
      )}
      {errorMessage && (
        <div
          role="alert"
          data-testid="weekly-error"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-2.5 text-sm text-destructive"
        >
          {errorMessage}
        </div>
      )}

      {/* 一鍵冪等套用週表卡片 */}
      <Card className="border-primary/30">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <CalendarPlus className="h-4 w-4 text-primary" aria-hidden="true" />
            {t("weekly.applyTitle")}
          </CardTitle>
          <CardDescription>{t("weekly.applySubtitle")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <form onSubmit={handleApply} className="grid gap-4 sm:grid-cols-3 sm:items-end">
            <div className="space-y-1.5">
              <Label htmlFor="weekly-apply-start">{t("weekly.startDate")}</Label>
              <Input
                id="weekly-apply-start"
                type="date"
                value={applyStartDate}
                onChange={(e) => setApplyStartDate(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="weekly-apply-end">{t("weekly.endDate")}</Label>
              <Input
                id="weekly-apply-end"
                type="date"
                value={applyEndDate}
                onChange={(e) => setApplyEndDate(e.target.value)}
                required
              />
            </div>
            <div>
              <Button
                type="submit"
                disabled={applyWeekly.isPending}
                data-testid="weekly-apply-submit"
              >
                {applyWeekly.isPending ? t("weekly.applying") : t("weekly.applyButton")}
              </Button>
            </div>
          </form>

          {lastApplyResult && (
            <div
              role="status"
              data-testid="weekly-apply-summary"
              className="rounded-md border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-950"
            >
              <p className="font-medium">
                {t("weekly.applySummary", {
                  created: lastApplyResult.createdCount,
                  overlap: lastApplyResult.skippedOverlapCount,
                  inactive: lastApplyResult.skippedInactiveCount,
                })}
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 新增每週固定範本規則卡片 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("weekly.addTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-1.5">
              <Label htmlFor="weekly-day">{t("weekly.dayOfWeek")}</Label>
              <Select
                id="weekly-day"
                value={dayOfWeek}
                onChange={(e) => setDayOfWeek(e.target.value)}
              >
                {ISO_DAYS.map((day) => (
                  <option key={day} value={String(day)}>
                    {t(`days.${day}`)}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="weekly-shift">{t("weekly.shift")}</Label>
              <Select
                id="weekly-shift"
                value={shiftTemplateId}
                onChange={(e) => setShiftTemplateId(e.target.value)}
                required
              >
                <option value="">{t("weekly.selectShiftPlaceholder")}</option>
                {activeShifts.map((shift) => (
                  <option key={shift.id} value={shift.id}>
                    {shift.name}（{shift.startTime}–{shift.endTime}）
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="weekly-room">{t("weekly.room")}</Label>
              <Select
                id="weekly-room"
                value={roomId}
                onChange={(e) => setRoomId(e.target.value)}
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
              <Label htmlFor="weekly-practitioner">{t("weekly.practitioner")}</Label>
              <Select
                id="weekly-practitioner"
                value={practitionerId}
                onChange={(e) => setPractitionerId(e.target.value)}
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
              <Label htmlFor="weekly-quota">{t("weekly.defaultMaxQuota")}</Label>
              <Input
                id="weekly-quota"
                type="number"
                min={1}
                max={9999}
                value={defaultMaxQuota}
                onChange={(e) => setDefaultMaxQuota(e.target.value)}
              />
            </div>

            <div className="flex items-end gap-2">
              <div className="flex-1 space-y-1.5">
                <Label htmlFor="weekly-notes">{t("weekly.notes")}</Label>
                <Input id="weekly-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
              </div>
              <Button
                type="submit"
                disabled={createWeekly.isPending}
                data-testid="weekly-create-submit"
              >
                {t("weekly.addButton")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* 每週固定範本清單 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("weekly.title")}</CardTitle>
          <CardDescription>{t("weekly.subtitle")}</CardDescription>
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
          ) : templates.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("weekly.empty")}</p>
          ) : (
            <div className="divide-y divide-border" data-testid="weekly-templates-list">
              {templates.map((tpl) => (
                <div
                  key={tpl.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="secondary">{t(`days.${tpl.dayOfWeek}`)}</Badge>
                      <span className="font-medium">
                        {tpl.shiftName}（{tpl.shiftStartTime}–{tpl.shiftEndTime}）
                      </span>
                      <span className="text-sm text-muted-foreground">｜{tpl.roomName}</span>
                      <span className="text-sm font-medium">｜{tpl.practitionerName}</span>
                      <Badge variant={tpl.isActive ? "success" : "secondary"} className="text-xs">
                        {tpl.isActive ? tCommon("common.active") : tCommon("common.inactive")}
                      </Badge>
                      {tpl.hasInactiveReference && (
                        <Badge variant="warning" className="text-xs">
                          <AlertTriangle className="mr-1 h-3 w-3" aria-hidden="true" />
                          {t("weekly.inactiveRefBadge")}
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {t("sessions.tableQuota")}：
                      {tpl.defaultMaxQuota !== null ? tpl.defaultMaxQuota : t("sessions.unlimited")}
                      {tpl.notes ? `｜${tpl.notes}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={updateWeekly.isPending}
                      onClick={() => handleToggleActive(tpl)}
                    >
                      {tpl.isActive ? t("weekly.pauseButton") : t("weekly.enableButton")}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={deleteWeekly.isPending}
                      onClick={() => handleDelete(tpl.id)}
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {t("weekly.deleteButton")}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
