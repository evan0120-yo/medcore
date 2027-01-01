import { AlertTriangle, History, Plus, RotateCcw, ShieldOff, X } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  usePatientAllergies,
  useUpdatePatientAllergies,
} from "@/features/patients/hooks/use-patients";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  AllergyCategory,
  AllergySeverity,
  AllergyStatus,
  RemovePatientAllergyItemDto,
} from "@/lib/api/generated/types.gen";

const ALLERGY_STATUSES: AllergyStatus[] = ["NOT_ASSESSED", "NKDA", "HAS_ALLERGY"];
const ALLERGY_CATEGORIES: AllergyCategory[] = [
  "MEDICATION",
  "FOOD",
  "ENVIRONMENT",
  "BIOLOGIC",
  "OTHER",
];
const ALLERGY_SEVERITIES: AllergySeverity[] = ["MILD", "MODERATE", "SEVERE", "UNKNOWN"];

interface DraftAllergyItem {
  localKey: string;
  id: string | null;
  substance: string;
  category: AllergyCategory;
  reaction: string;
  severity: AllergySeverity;
  note: string;
  markedForRemoval: boolean;
  removalReason: string;
}

export interface AllergyDrawerProps {
  patientId: string | null;
  open: boolean;
  onClose: () => void;
}

/**
 * 防窺過敏史與重大臨床註記抽屜（對齊 02_01/D-06、TC-023/TC-024/TC-025）。
 * 僅在 open === true 時向後端拉取明細，未打開前絕不洩露過敏藥物或懷孕字樣；解除項目採軟解除 REMOVED 留痕。
 */
export function AllergyDrawer({ patientId, open, onClose }: AllergyDrawerProps) {
  const { t } = useTranslation("patients");
  const { t: tCommon } = useTranslation("common");

  const effectivePatientId = open ? (patientId ?? undefined) : undefined;
  const { data, isLoading, isError, error } = usePatientAllergies(effectivePatientId, open);
  const updateAllergies = useUpdatePatientAllergies(patientId ?? "");

  const [allergyStatus, setAllergyStatus] = useState<AllergyStatus>("NOT_ASSESSED");
  const [majorClinicalNotes, setMajorClinicalNotes] = useState("");
  const [items, setItems] = useState<DraftAllergyItem[]>([]);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (open) {
      setSavedNotice(false);
      updateAllergies.reset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, patientId]);

  useEffect(() => {
    if (!data || !open) {
      return;
    }
    setAllergyStatus(data.allergyStatus);
    setMajorClinicalNotes(data.majorClinicalNotes ?? "");
    setItems(
      data.activeItems.map((item) => ({
        localKey: item.id,
        id: item.id,
        substance: item.substance,
        category: item.category,
        reaction: item.reaction ?? "",
        severity: item.severity,
        note: item.note ?? "",
        markedForRemoval: false,
        removalReason: "",
      })),
    );
  }, [data, open]);

  if (!open || !patientId) {
    return null;
  }

  const canEdit = data?.canEdit ?? false;

  const handleAddItem = () => {
    setSavedNotice(false);
    setAllergyStatus("HAS_ALLERGY");
    const localKey = `draft-allergy-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setItems((prev) => [
      ...prev,
      {
        localKey,
        id: null,
        substance: "",
        category: "MEDICATION",
        reaction: "",
        severity: "MODERATE",
        note: "",
        markedForRemoval: false,
        removalReason: "",
      },
    ]);
  };

  const handleItemFieldChange = <
    K extends "substance" | "category" | "reaction" | "severity" | "note" | "removalReason",
  >(
    localKey: string,
    field: K,
    value: DraftAllergyItem[K],
  ) => {
    setSavedNotice(false);
    setItems((prev) =>
      prev.map((item) => (item.localKey === localKey ? { ...item, [field]: value } : item)),
    );
  };

  const handleToggleRemoval = (localKey: string, markRemoved: boolean) => {
    setSavedNotice(false);
    setItems((prev) =>
      prev
        .map((item) => {
          if (item.localKey !== localKey) {
            return item;
          }
          // 尚未存過資料庫的暫存列直接移除
          if (markRemoved && item.id === null) {
            return null;
          }
          return {
            ...item,
            markedForRemoval: markRemoved,
            removalReason: markRemoved ? item.removalReason : "",
          };
        })
        .filter((item): item is DraftAllergyItem => item !== null),
    );
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canEdit) {
      return;
    }
    setSavedNotice(false);

    const activeDrafts =
      allergyStatus === "HAS_ALLERGY" ? items.filter((item) => !item.markedForRemoval) : [];

    const removals: RemovePatientAllergyItemDto[] = items
      .filter(
        (item) => item.id !== null && (item.markedForRemoval || allergyStatus !== "HAS_ALLERGY"),
      )
      .map((item) => ({
        itemId: item.id as string,
        reason: item.removalReason.trim() || null,
      }));

    updateAllergies.mutate(
      {
        allergyStatus,
        majorClinicalNotes: majorClinicalNotes.trim() || null,
        items: activeDrafts.map((item) => ({
          id: item.id,
          substance: item.substance.trim(),
          category: item.category,
          reaction: item.reaction.trim() || null,
          severity: item.severity,
          note: item.note.trim() || null,
        })),
        removals,
      },
      {
        onSuccess: () => {
          setSavedNotice(true);
        },
      },
    );
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="allergy-drawer-title"
      data-testid="allergy-drawer"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/50"
    >
      <div className="flex h-full w-full max-w-2xl flex-col bg-card shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-border px-6 py-4">
          <div>
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-amber-600" aria-hidden="true" />
              <h2 id="allergy-drawer-title" className="text-lg font-semibold">
                {t("allergy.drawerTitle")}
              </h2>
              {data && !data.canEdit && (
                <Badge variant="secondary">{tCommon("common.readOnly")}</Badge>
              )}
            </div>
            <p className="mt-0.5 text-xs text-muted-foreground">{t("allergy.drawerSubtitle")}</p>
            {data?.updatedAt && data.updatedByName && (
              <p className="mt-1 text-xs text-muted-foreground">
                {t("allergy.lastUpdated", {
                  name: data.updatedByName,
                  time: new Date(data.updatedAt).toLocaleString(),
                })}
              </p>
            )}
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onClose}
            aria-label={tCommon("common.close")}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6">
          {isLoading ? (
            <p className="py-10 text-center text-sm text-muted-foreground">
              {tCommon("common.loading")}
            </p>
          ) : isError || !data ? (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(error, tCommon)}
            </div>
          ) : (
            <>
              {!canEdit && (
                <div className="rounded-md border border-border bg-secondary/40 px-3 py-2 text-xs text-muted-foreground">
                  {t("allergy.readOnlyNotice")}
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                {/* 過敏史三態單選 */}
                <fieldset className="space-y-2 rounded-lg border border-border p-4">
                  <legend className="px-1 text-sm font-semibold">
                    {t("allergy.statusSectionTitle")}
                  </legend>
                  <div className="space-y-2">
                    {ALLERGY_STATUSES.map((statusOption) => (
                      <label key={statusOption} className="flex items-center gap-2.5 text-sm">
                        <input
                          type="radio"
                          name="allergyStatus"
                          value={statusOption}
                          checked={allergyStatus === statusOption}
                          disabled={!canEdit || updateAllergies.isPending}
                          onChange={() => {
                            setSavedNotice(false);
                            setAllergyStatus(statusOption);
                          }}
                        />
                        <span>{t(`allergy.status.${statusOption}`)}</span>
                      </label>
                    ))}
                  </div>
                  {allergyStatus !== "HAS_ALLERGY" && items.some((i) => i.id !== null) && (
                    <p className="pt-1 text-xs text-amber-800">{t("allergy.nkdaAutoRemoveHint")}</p>
                  )}
                </fieldset>

                {/* 重大臨床註記 */}
                <div className="space-y-1.5">
                  <Label htmlFor="allergy-major-clinical-notes">
                    {t("allergy.majorNotesLabel")}
                  </Label>
                  <textarea
                    id="allergy-major-clinical-notes"
                    rows={2}
                    value={majorClinicalNotes}
                    onChange={(e) => {
                      setSavedNotice(false);
                      setMajorClinicalNotes(e.target.value);
                    }}
                    placeholder={t("allergy.majorNotesPlaceholder")}
                    disabled={!canEdit || updateAllergies.isPending}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                  />
                </div>

                {/* 現行有效過敏原項目 */}
                <div className="space-y-3 rounded-lg border border-border bg-secondary/20 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold">{t("allergy.activeItemsTitle")}</h3>
                    {canEdit && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleAddItem}
                        disabled={updateAllergies.isPending}
                      >
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                        {t("allergy.addItemBtn")}
                      </Button>
                    )}
                  </div>

                  {allergyStatus !== "HAS_ALLERGY" && items.length === 0 ? (
                    <p className="text-xs text-muted-foreground">{t("allergy.emptyActiveItems")}</p>
                  ) : items.length === 0 ? (
                    <p className="text-xs text-muted-foreground">{t("allergy.emptyActiveItems")}</p>
                  ) : (
                    <div className="space-y-3">
                      {items.map((item, idx) => (
                        <div
                          key={item.localKey}
                          data-testid={`allergy-active-item-${idx}`}
                          className={`rounded-md border p-3 space-y-2.5 ${
                            item.markedForRemoval
                              ? "border-amber-300 bg-amber-50/70"
                              : "border-border bg-card"
                          }`}
                        >
                          {item.markedForRemoval ? (
                            <div className="space-y-2">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex items-center gap-2">
                                  <Badge variant="destructive" className="text-[11px]">
                                    {t("allergy.pendingRemovalNotice")}
                                  </Badge>
                                  <span className="text-sm font-medium line-through">
                                    {item.substance}
                                  </span>
                                </div>
                                {canEdit && (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handleToggleRemoval(item.localKey, false)}
                                  >
                                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                                    {t("allergy.undoRemoveBtn")}
                                  </Button>
                                )}
                              </div>
                              <div className="space-y-1">
                                <Label htmlFor={`allergy-remove-reason-${item.localKey}`}>
                                  {t("allergy.removalReasonPromptLabel")}
                                </Label>
                                <Input
                                  id={`allergy-remove-reason-${item.localKey}`}
                                  value={item.removalReason}
                                  onChange={(e) =>
                                    handleItemFieldChange(
                                      item.localKey,
                                      "removalReason",
                                      e.target.value,
                                    )
                                  }
                                  placeholder={t("allergy.removalReasonPlaceholder")}
                                  disabled={!canEdit || updateAllergies.isPending}
                                />
                              </div>
                            </div>
                          ) : (
                            <>
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <span className="text-xs font-medium text-muted-foreground">
                                  #{idx + 1}
                                </span>
                                {canEdit && (
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    data-testid={`allergy-remove-btn-${idx}`}
                                    onClick={() => handleToggleRemoval(item.localKey, true)}
                                    disabled={updateAllergies.isPending}
                                  >
                                    <ShieldOff className="h-3.5 w-3.5" aria-hidden="true" />
                                    {t("allergy.removeItemBtn")}
                                  </Button>
                                )}
                              </div>

                              <div className="grid gap-3 sm:grid-cols-3">
                                <div className="space-y-1">
                                  <Label htmlFor={`allergy-substance-${item.localKey}`}>
                                    {t("allergy.substanceLabel")}{" "}
                                    <span className="text-destructive">*</span>
                                  </Label>
                                  <Input
                                    id={`allergy-substance-${item.localKey}`}
                                    value={item.substance}
                                    onChange={(e) =>
                                      handleItemFieldChange(
                                        item.localKey,
                                        "substance",
                                        e.target.value,
                                      )
                                    }
                                    placeholder={t("allergy.substancePlaceholder")}
                                    disabled={
                                      !canEdit ||
                                      allergyStatus !== "HAS_ALLERGY" ||
                                      updateAllergies.isPending
                                    }
                                  />
                                </div>

                                <div className="space-y-1">
                                  <Label htmlFor={`allergy-category-${item.localKey}`}>
                                    {t("allergy.categoryLabel")}
                                  </Label>
                                  <Select
                                    id={`allergy-category-${item.localKey}`}
                                    value={item.category}
                                    onChange={(e) =>
                                      handleItemFieldChange(
                                        item.localKey,
                                        "category",
                                        e.target.value as AllergyCategory,
                                      )
                                    }
                                    disabled={
                                      !canEdit ||
                                      allergyStatus !== "HAS_ALLERGY" ||
                                      updateAllergies.isPending
                                    }
                                  >
                                    {ALLERGY_CATEGORIES.map((cat) => (
                                      <option key={cat} value={cat}>
                                        {t(`allergy.category.${cat}`)}
                                      </option>
                                    ))}
                                  </Select>
                                </div>

                                <div className="space-y-1">
                                  <Label htmlFor={`allergy-severity-${item.localKey}`}>
                                    {t("allergy.severityLabel")}
                                  </Label>
                                  <Select
                                    id={`allergy-severity-${item.localKey}`}
                                    value={item.severity}
                                    onChange={(e) =>
                                      handleItemFieldChange(
                                        item.localKey,
                                        "severity",
                                        e.target.value as AllergySeverity,
                                      )
                                    }
                                    disabled={
                                      !canEdit ||
                                      allergyStatus !== "HAS_ALLERGY" ||
                                      updateAllergies.isPending
                                    }
                                  >
                                    {ALLERGY_SEVERITIES.map((sev) => (
                                      <option key={sev} value={sev}>
                                        {t(`allergy.severity.${sev}`)}
                                      </option>
                                    ))}
                                  </Select>
                                </div>
                              </div>

                              <div className="grid gap-3 sm:grid-cols-2">
                                <div className="space-y-1">
                                  <Label htmlFor={`allergy-reaction-${item.localKey}`}>
                                    {t("allergy.reactionLabel")}
                                  </Label>
                                  <Input
                                    id={`allergy-reaction-${item.localKey}`}
                                    value={item.reaction}
                                    onChange={(e) =>
                                      handleItemFieldChange(
                                        item.localKey,
                                        "reaction",
                                        e.target.value,
                                      )
                                    }
                                    placeholder={t("allergy.reactionPlaceholder")}
                                    disabled={
                                      !canEdit ||
                                      allergyStatus !== "HAS_ALLERGY" ||
                                      updateAllergies.isPending
                                    }
                                  />
                                </div>
                                <div className="space-y-1">
                                  <Label htmlFor={`allergy-note-${item.localKey}`}>
                                    {t("allergy.noteLabel")}
                                  </Label>
                                  <Input
                                    id={`allergy-note-${item.localKey}`}
                                    value={item.note}
                                    onChange={(e) =>
                                      handleItemFieldChange(item.localKey, "note", e.target.value)
                                    }
                                    placeholder={t("allergy.notePlaceholder")}
                                    disabled={
                                      !canEdit ||
                                      allergyStatus !== "HAS_ALLERGY" ||
                                      updateAllergies.isPending
                                    }
                                  />
                                </div>
                              </div>
                            </>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {updateAllergies.isError && (
                  <div
                    role="alert"
                    className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
                  >
                    {resolveApiErrorMessage(updateAllergies.error, tCommon)}
                  </div>
                )}

                {savedNotice && (
                  <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                    {t("allergy.saveSuccess")}
                  </div>
                )}

                {canEdit && (
                  <div className="flex justify-end gap-2">
                    <Button type="button" variant="outline" onClick={onClose}>
                      {tCommon("common.close")}
                    </Button>
                    <Button type="submit" disabled={updateAllergies.isPending}>
                      {updateAllergies.isPending ? tCommon("common.saving") : t("allergy.saveBtn")}
                    </Button>
                  </div>
                )}
              </form>

              {/* 已軟解除歷史過敏項目（TC-025 留痕佐證） */}
              {data.removedItems.length > 0 && (
                <section
                  data-testid="allergy-removed-history"
                  className="space-y-2 border-t border-border pt-4"
                >
                  <h3 className="text-sm font-semibold text-muted-foreground">
                    {t("allergy.removedHistoryTitle", { count: data.removedItems.length })}
                  </h3>
                  <div className="space-y-2">
                    {data.removedItems.map((removed) => (
                      <div
                        key={removed.id}
                        className="rounded-md border border-dashed border-border bg-secondary/30 p-3 text-xs space-y-1"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="secondary" className="text-[10px]">
                            REMOVED
                          </Badge>
                          <span className="font-semibold line-through text-foreground">
                            {removed.substance}
                          </span>
                          <span className="text-muted-foreground">
                            ({t(`allergy.category.${removed.category}`)} /{" "}
                            {t(`allergy.severity.${removed.severity}`)})
                          </span>
                        </div>
                        {removed.removedByName && removed.removedAt && (
                          <p className="text-muted-foreground">
                            {t("allergy.removedMeta", {
                              name: removed.removedByName,
                              time: new Date(removed.removedAt).toLocaleString(),
                            })}
                          </p>
                        )}
                        {removed.removalReason && (
                          <p className="text-muted-foreground">
                            {t("allergy.removedReason", { reason: removed.removalReason })}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {/* 臨床專屬異動留痕時間軸 */}
              <section
                data-testid="allergy-logs-section"
                className="space-y-2 border-t border-border pt-4"
              >
                <div className="flex items-center gap-1.5 text-sm font-semibold text-muted-foreground">
                  <History className="h-4 w-4" aria-hidden="true" />
                  <h3>{t("allergy.logsSectionTitle", { count: data.logs.length })}</h3>
                </div>
                {data.logs.length === 0 ? (
                  <p className="text-xs text-muted-foreground">{t("allergy.logsEmpty")}</p>
                ) : (
                  <div className="space-y-2">
                    {data.logs.map((log) => (
                      <div
                        key={log.id}
                        className="rounded-md border border-border bg-secondary/20 px-3 py-2 text-xs space-y-1"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <Badge variant="secondary" className="text-[10px]">
                            {t(`allergy.logAction.${log.actionType}`, {
                              defaultValue: log.actionType,
                            })}
                          </Badge>
                          <span className="text-muted-foreground">
                            {log.actorDisplayName} · {new Date(log.createdAt).toLocaleString()}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
