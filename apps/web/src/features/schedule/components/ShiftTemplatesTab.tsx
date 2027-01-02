import { AlertTriangle } from "lucide-react";
import { type FormEvent, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useCreateShiftTemplate,
  useShiftTemplates,
  useUpdateShiftOverlapPriorities,
  useUpdateShiftTemplate,
} from "@/features/schedule/hooks/use-schedule";
import { isValidTimeRange, timeRangesOverlap } from "@/features/schedule/utils/schedule-time";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { ShiftTemplateDto } from "@/lib/api/generated/types.gen";

export function ShiftTemplatesTab() {
  const { t } = useTranslation("schedule");
  const { t: tCommon } = useTranslation("common");

  // 預設僅顯示啟用中項目並附「顯示已停用」切換開關（對齊 02_02/D-03 Block 3）
  const [showInactive, setShowInactive] = useState(false);
  const { data, isLoading, isError, error } = useShiftTemplates(true);
  const createShift = useCreateShiftTemplate();
  const updateShift = useUpdateShiftTemplate();
  const updatePriorities = useUpdateShiftOverlapPriorities();

  const [newName, setNewName] = useState("");
  const [newStart, setNewStart] = useState("12:30");
  const [newEnd, setNewEnd] = useState("14:00");
  const [newPriorityOverride, setNewPriorityOverride] = useState<string>("");
  const [newSortOrder, setNewSortOrder] = useState("40");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editStart, setEditStart] = useState("");
  const [editEnd, setEditEnd] = useState("");
  const [editPriority, setEditPriority] = useState("1");
  const [editPriorityTouched, setEditPriorityTouched] = useState(false);
  const [editSortOrder, setEditSortOrder] = useState("0");

  // 批次調整交錯優先序草稿映射
  const [priorityDrafts, setPriorityDrafts] = useState<Record<string, string>>({});

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const allShifts = useMemo(() => data?.items ?? [], [data?.items]);
  const activeShifts = useMemo(() => allShifts.filter((s) => s.isActive), [allShifts]);
  const visibleShifts = useMemo(
    () => allShifts.filter((s) => showInactive || s.isActive),
    [allShifts, showInactive],
  );

  // 新增表單即時半開區間交錯偵測（僅真交錯才顯示優先序＋右側黃色說明小框框，對齊 02_02/D-03）
  const createOverlaps = useMemo(() => {
    if (!isValidTimeRange(newStart, newEnd)) {
      return [];
    }
    return activeShifts.filter((s) => timeRangesOverlap(newStart, newEnd, s.startTime, s.endTime));
  }, [activeShifts, newStart, newEnd]);

  const suggestedCreatePriority = useMemo(() => {
    if (createOverlaps.length === 0) {
      return 1;
    }
    return Math.max(...createOverlaps.map((s) => s.overlapPriority)) + 1;
  }, [createOverlaps]);

  // 編輯表單即時半開區間交錯偵測
  const editOverlaps = useMemo(() => {
    if (!editingId || !isValidTimeRange(editStart, editEnd)) {
      return [];
    }
    return activeShifts.filter(
      (s) => s.id !== editingId && timeRangesOverlap(editStart, editEnd, s.startTime, s.endTime),
    );
  }, [activeShifts, editingId, editStart, editEnd]);

  const effectiveEditPriority = useMemo(() => {
    if (editPriorityTouched || editOverlaps.length === 0) {
      return editPriority;
    }
    const currentNum = Number(editPriority) || 1;
    const conflicting = editOverlaps.some((s) => s.overlapPriority === currentNum);
    if (!conflicting) {
      return editPriority;
    }
    return String(Math.max(...editOverlaps.map((s) => s.overlapPriority)) + 1);
  }, [editOverlaps, editPriority, editPriorityTouched]);

  const handleCreate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setNotice(null);
    setErrorMessage(null);
    const trimmedName = newName.trim();
    if (!trimmedName) {
      return;
    }
    if (!isValidTimeRange(newStart, newEnd)) {
      setErrorMessage(tCommon("errors.schedule.invalidTimeRange"));
      return;
    }
    const resolvedPriority =
      createOverlaps.length > 0
        ? Number(newPriorityOverride || String(suggestedCreatePriority)) || suggestedCreatePriority
        : undefined;

    createShift.mutate(
      {
        name: trimmedName,
        startTime: newStart,
        endTime: newEnd,
        overlapPriority: resolvedPriority ?? null,
        sortOrder: Number(newSortOrder) || 0,
      },
      {
        onSuccess: (res) => {
          setNewName("");
          setNewPriorityOverride("");
          setNotice(t("shifts.createdNotice", { name: res.item.name }));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const startEdit = (shift: ShiftTemplateDto) => {
    setNotice(null);
    setErrorMessage(null);
    setEditingId(shift.id);
    setEditName(shift.name);
    setEditStart(shift.startTime);
    setEditEnd(shift.endTime);
    setEditPriority(String(shift.overlapPriority));
    setEditPriorityTouched(false);
    setEditSortOrder(String(shift.sortOrder));
  };

  const handleSaveEdit = (shiftId: string) => {
    setNotice(null);
    setErrorMessage(null);
    const trimmedName = editName.trim();
    if (!trimmedName) {
      return;
    }
    if (!isValidTimeRange(editStart, editEnd)) {
      setErrorMessage(tCommon("errors.schedule.invalidTimeRange"));
      return;
    }
    updateShift.mutate(
      {
        shiftTemplateId: shiftId,
        payload: {
          name: trimmedName,
          startTime: editStart,
          endTime: editEnd,
          overlapPriority: Number(effectiveEditPriority) || 1,
          sortOrder: Number(editSortOrder) || 0,
        },
      },
      {
        onSuccess: (res) => {
          setEditingId(null);
          setNotice(t("shifts.updatedNotice", { name: res.item.name }));
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleToggleActive = (shift: ShiftTemplateDto) => {
    setNotice(null);
    setErrorMessage(null);
    updateShift.mutate(
      {
        shiftTemplateId: shift.id,
        payload: { isActive: !shift.isActive },
      },
      {
        onSuccess: (res) => {
          setNotice(
            res.item.isActive
              ? t("shifts.reactivatedNotice", { name: res.item.name })
              : t("shifts.deactivatedNotice", { name: res.item.name }),
          );
        },
        onError: (err) => {
          setErrorMessage(resolveApiErrorMessage(err, tCommon));
        },
      },
    );
  };

  const handleSaveOverlapPriorities = () => {
    if (!data?.overlapGroups.length) {
      return;
    }
    setNotice(null);
    setErrorMessage(null);
    const items = data.overlapGroups.flatMap((group) =>
      group.members.map((member) => ({
        shiftTemplateId: member.id,
        overlapPriority: Number(priorityDrafts[member.id] ?? member.overlapPriority) || 1,
      })),
    );
    updatePriorities.mutate(
      { items },
      {
        onSuccess: () => {
          setPriorityDrafts({});
          setNotice(t("shifts.prioritiesSavedNotice"));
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
          data-testid="shifts-notice"
          className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900"
        >
          {notice}
        </div>
      )}
      {errorMessage && (
        <div
          role="alert"
          data-testid="shifts-error"
          className="rounded-md border border-destructive/40 bg-destructive/10 px-4 py-2.5 text-sm text-destructive"
        >
          {errorMessage}
        </div>
      )}

      {/* 新增自訂班別卡片 */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("shifts.addTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-5 sm:items-end">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="shift-create-name">{t("shifts.name")}</Label>
                <Input
                  id="shift-create-name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder={t("shifts.namePlaceholder")}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="shift-create-start">{t("shifts.startTime")}</Label>
                <Input
                  id="shift-create-start"
                  type="time"
                  value={newStart}
                  onChange={(e) => {
                    setNewStart(e.target.value);
                    setNewPriorityOverride("");
                  }}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="shift-create-end">{t("shifts.endTime")}</Label>
                <Input
                  id="shift-create-end"
                  type="time"
                  value={newEnd}
                  onChange={(e) => {
                    setNewEnd(e.target.value);
                    setNewPriorityOverride("");
                  }}
                  required
                />
              </div>
              <div className="flex items-end gap-2">
                <div className="w-20 space-y-1.5">
                  <Label htmlFor="shift-create-sort">{t("shifts.sortOrder")}</Label>
                  <Input
                    id="shift-create-sort"
                    type="number"
                    min={0}
                    max={9999}
                    value={newSortOrder}
                    onChange={(e) => setNewSortOrder(e.target.value)}
                  />
                </div>
                <Button
                  type="submit"
                  disabled={createShift.isPending}
                  data-testid="shift-create-submit"
                >
                  {t("shifts.addButton")}
                </Button>
              </div>
            </div>

            {/* 僅於偵測到半開區間交錯時才顯示交錯優先序＋右側黃色說明小框框（對齊 02_02/D-03） */}
            {createOverlaps.length > 0 && (
              <div
                className="grid gap-4 rounded-lg border border-amber-200 bg-amber-50/40 p-4 sm:grid-cols-3"
                data-testid="shift-create-overlap-section"
              >
                <div className="space-y-1.5">
                  <Label htmlFor="shift-create-priority">{t("shifts.overlapPriority")}</Label>
                  <Input
                    id="shift-create-priority"
                    type="number"
                    min={1}
                    max={999}
                    value={newPriorityOverride || String(suggestedCreatePriority)}
                    onChange={(e) => setNewPriorityOverride(e.target.value)}
                  />
                  <p className="text-xs text-muted-foreground">{t("shifts.overlapPriorityHint")}</p>
                </div>
                <div
                  data-testid="shift-overlap-priority-callout"
                  className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950 sm:col-span-2"
                >
                  <p className="mb-1 flex items-center gap-1.5 font-semibold text-amber-900">
                    <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    {t("shifts.overlapCalloutTitle")}
                  </p>
                  <p>{t("shifts.overlapCalloutBody")}</p>
                </div>
              </div>
            )}
          </form>
        </CardContent>
      </Card>

      {/* 既有交錯群組一鍵調整優先序卡片（僅 hasOverlaps=true 時出現，對齊 02_02/D-03） */}
      {data?.hasOverlaps && data.overlapGroups.length > 0 && (
        <Card className="border-amber-300" data-testid="shift-overlap-groups-card">
          <CardHeader>
            <CardTitle className="text-base text-amber-950">
              {t("shifts.overlapQuickCardTitle")}
            </CardTitle>
            <CardDescription>{t("shifts.overlapQuickCardSubtitle")}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-3 sm:col-span-2">
              {data.overlapGroups.map((group, groupIdx) => (
                <div
                  key={group.memberIds.join("-")}
                  className="space-y-2 rounded-md border border-border p-3"
                >
                  {group.members.map((member) => (
                    <div
                      key={member.id}
                      className="flex flex-wrap items-center justify-between gap-2"
                    >
                      <span className="text-sm font-medium">
                        {member.name}（{member.startTime}–{member.endTime}）
                      </span>
                      <div className="flex items-center gap-2">
                        <Label
                          htmlFor={`quick-prio-${groupIdx}-${member.id}`}
                          className="text-xs text-muted-foreground"
                        >
                          {t("shifts.overlapPriority")}
                        </Label>
                        <Input
                          id={`quick-prio-${groupIdx}-${member.id}`}
                          data-testid={`quick-priority-${member.name}`}
                          type="number"
                          min={1}
                          max={999}
                          className="w-20"
                          value={priorityDrafts[member.id] ?? String(member.overlapPriority)}
                          onChange={(e) =>
                            setPriorityDrafts((prev) => ({
                              ...prev,
                              [member.id]: e.target.value,
                            }))
                          }
                        />
                      </div>
                    </div>
                  ))}
                </div>
              ))}
              <Button
                type="button"
                size="sm"
                data-testid="save-overlap-priorities-btn"
                disabled={updatePriorities.isPending}
                onClick={handleSaveOverlapPriorities}
              >
                {t("shifts.savePriorities")}
              </Button>
            </div>
            <div
              data-testid="shift-quick-overlap-callout"
              className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950"
            >
              <p className="mb-1 flex items-center gap-1.5 font-semibold text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                {t("shifts.overlapCalloutTitle")}
              </p>
              <p>{t("shifts.overlapCalloutBody")}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* 動態班別清單（僅提供編輯與軟停用／重新啟用，嚴禁硬刪除） */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-base">{t("shifts.title")}</CardTitle>
            <CardDescription>{t("shifts.subtitle")}</CardDescription>
          </div>
          <label className="flex items-center gap-2 text-sm text-muted-foreground">
            <input
              id="shifts-show-inactive"
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="h-4 w-4 rounded border-border"
            />
            {t("shifts.showInactive")}
          </label>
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
          ) : visibleShifts.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("shifts.empty")}</p>
          ) : (
            <div className="divide-y divide-border" data-testid="shifts-list">
              {visibleShifts.map((shift) => {
                const isOverlappingItem =
                  data?.overlapGroups.some((g) => g.memberIds.includes(shift.id)) ?? false;
                return (
                  <div
                    key={shift.id}
                    data-testid={`shift-row-${shift.name}`}
                    className="space-y-3 py-3"
                  >
                    {editingId === shift.id ? (
                      <div className="space-y-3">
                        <div className="grid gap-3 sm:grid-cols-5 sm:items-end">
                          <Input
                            aria-label={t("shifts.name")}
                            data-testid="shift-edit-name"
                            value={editName}
                            onChange={(e) => setEditName(e.target.value)}
                          />
                          <Input
                            aria-label={t("shifts.startTime")}
                            data-testid="shift-edit-start"
                            type="time"
                            value={editStart}
                            onChange={(e) => setEditStart(e.target.value)}
                          />
                          <Input
                            aria-label={t("shifts.endTime")}
                            data-testid="shift-edit-end"
                            type="time"
                            value={editEnd}
                            onChange={(e) => setEditEnd(e.target.value)}
                          />
                          <Input
                            aria-label={t("shifts.sortOrder")}
                            type="number"
                            min={0}
                            max={9999}
                            value={editSortOrder}
                            onChange={(e) => setEditSortOrder(e.target.value)}
                          />
                          <div className="flex gap-2">
                            <Button
                              type="button"
                              size="sm"
                              data-testid="shift-edit-save"
                              disabled={updateShift.isPending}
                              onClick={() => handleSaveEdit(shift.id)}
                            >
                              {tCommon("common.save")}
                            </Button>
                            <Button
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => setEditingId(null)}
                            >
                              {tCommon("common.cancel")}
                            </Button>
                          </div>
                        </div>

                        {editOverlaps.length > 0 && (
                          <div className="grid gap-4 rounded-lg border border-amber-200 bg-amber-50/40 p-3 sm:grid-cols-3">
                            <div className="space-y-1">
                              <Label htmlFor="shift-edit-priority">
                                {t("shifts.overlapPriority")}
                              </Label>
                              <Input
                                id="shift-edit-priority"
                                type="number"
                                min={1}
                                max={999}
                                value={effectiveEditPriority}
                                onChange={(e) => {
                                  setEditPriority(e.target.value);
                                  setEditPriorityTouched(true);
                                }}
                              />
                            </div>
                            <div
                              data-testid="shift-edit-overlap-callout"
                              className="rounded-md border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950 sm:col-span-2"
                            >
                              <p className="mb-1 flex items-center gap-1.5 font-semibold text-amber-900">
                                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                                {t("shifts.overlapCalloutTitle")}
                              </p>
                              <p>{t("shifts.overlapCalloutBody")}</p>
                            </div>
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium">{shift.name}</span>
                          <span className="font-mono text-sm text-muted-foreground">
                            {shift.startTime}–{shift.endTime}
                          </span>
                          <Badge
                            variant={shift.isActive ? "success" : "secondary"}
                            className="text-xs"
                          >
                            {shift.isActive ? tCommon("common.active") : tCommon("common.inactive")}
                          </Badge>
                          {isOverlappingItem && (
                            <Badge variant="warning" className="text-xs">
                              {t("shifts.overlapPriority")}：{shift.overlapPriority}
                            </Badge>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            data-testid={`shift-edit-btn-${shift.name}`}
                            onClick={() => startEdit(shift)}
                          >
                            {tCommon("common.edit")}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            data-testid={`shift-toggle-btn-${shift.name}`}
                            disabled={updateShift.isPending}
                            onClick={() => handleToggleActive(shift)}
                          >
                            {shift.isActive ? t("shifts.deactivate") : t("shifts.reactivate")}
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
