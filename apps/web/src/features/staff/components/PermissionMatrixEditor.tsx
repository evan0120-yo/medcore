import { RotateCcw, Scale } from "lucide-react";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type {
  ClinicRole,
  Permission,
  PermissionCatalogItemDto,
  PermissionCatalogResponseDto,
  PermissionGroup,
  PermissionOverrideDto,
} from "@/lib/api/generated/types.gen";

const GROUP_ORDER: PermissionGroup[] = [
  "CLINIC_ADMIN",
  "REGISTRATION",
  "ENCOUNTER",
  "ORDER",
  "PHARMACY",
];

export interface PermissionMatrixEditorProps {
  catalog: PermissionCatalogResponseDto;
  selectedRoles: ClinicRole[];
  overrides: PermissionOverrideDto[];
  canEditOverrides: boolean;
  onChange: (nextOverrides: PermissionOverrideDto[]) => void;
}

/** Hybrid RBAC 5 大模組權限微調矩陣（對齊 01_03/D-07、D-08、D-09：預設亮燈、GRANT/DENY、⚖️ 風險確認）。 */
export function PermissionMatrixEditor({
  catalog,
  selectedRoles,
  overrides,
  canEditOverrides,
  onChange,
}: PermissionMatrixEditorProps) {
  const { t } = useTranslation("staff");
  const { t: tCommon } = useTranslation("common");
  const [pendingStatutoryPerm, setPendingStatutoryPerm] = useState<Permission | null>(null);

  const roleDefaultsSet = useMemo(() => {
    const perms = new Set<Permission>();
    for (const role of selectedRoles) {
      const defaults = catalog.roleDefaults[role] ?? [];
      for (const perm of defaults) {
        perms.add(perm);
      }
    }
    return perms;
  }, [catalog.roleDefaults, selectedRoles]);

  const overrideMap = useMemo(() => {
    const map = new Map<Permission, "GRANT" | "DENY">();
    for (const item of overrides) {
      map.set(item.permission, item.effect);
    }
    return map;
  }, [overrides]);

  const groupedItems = useMemo(() => {
    const map = new Map<PermissionGroup, PermissionCatalogItemDto[]>();
    for (const group of GROUP_ORDER) {
      map.set(group, []);
    }
    for (const item of catalog.permissions) {
      const bucket = map.get(item.group) ?? [];
      bucket.push(item);
      map.set(item.group, bucket);
    }
    return map;
  }, [catalog.permissions]);

  const applyPermissionToggle = (perm: Permission, wantEnabled: boolean) => {
    const isDefaultOn = roleDefaultsSet.has(perm);
    const nextMap = new Map(overrideMap);

    if (wantEnabled === isDefaultOn) {
      // 回到角色預設即清除該筆差異覆寫（只存差集，對齊 D-07）
      nextMap.delete(perm);
    } else if (wantEnabled) {
      nextMap.set(perm, "GRANT");
    } else {
      nextMap.set(perm, "DENY");
    }

    const nextList: PermissionOverrideDto[] = Array.from(nextMap.entries()).map(
      ([permission, effect]) => ({ permission, effect }),
    );
    onChange(nextList);
  };

  const handleCheckboxChange = (item: PermissionCatalogItemDto, wantEnabled: boolean) => {
    if (!canEditOverrides) {
      return;
    }
    const isDefaultOn = roleDefaultsSet.has(item.code);
    // 若刻意將 ⚖️ 法定醫事職責額外授予非預設角色，跳出法規風險確認彈窗（對齊 D-09）
    if (wantEnabled && !isDefaultOn && item.isStatutoryClinical) {
      setPendingStatutoryPerm(item.code);
      return;
    }
    applyPermissionToggle(item.code, wantEnabled);
  };

  return (
    <div className="space-y-4 rounded-lg border border-border bg-secondary/20 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold">{t("permissions.sectionTitle")}</h3>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {canEditOverrides ? t("permissions.sectionDesc") : t("permissions.readOnlyHint")}
          </p>
        </div>
        {canEditOverrides && overrides.length > 0 && (
          <Button type="button" variant="outline" size="sm" onClick={() => onChange([])}>
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            {t("permissions.resetOverrides")}
          </Button>
        )}
      </div>

      <div className="space-y-4">
        {GROUP_ORDER.map((group) => {
          const items = groupedItems.get(group) ?? [];
          if (items.length === 0) {
            return null;
          }
          return (
            <div key={group} className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                {t(`permissions.groups.${group}`)}
              </h4>
              <div className="grid gap-2 sm:grid-cols-2">
                {items.map((item) => {
                  const isDefaultOn = roleDefaultsSet.has(item.code);
                  const overrideEffect = overrideMap.get(item.code);
                  const isEffectiveOn =
                    overrideEffect === "GRANT"
                      ? true
                      : overrideEffect === "DENY"
                        ? false
                        : isDefaultOn;

                  return (
                    <label
                      key={item.code}
                      className={`flex items-start gap-2.5 rounded-md border p-2.5 text-xs transition-colors ${
                        overrideEffect === "GRANT"
                          ? "border-emerald-300 bg-emerald-50/70"
                          : overrideEffect === "DENY"
                            ? "border-rose-300 bg-rose-50/70"
                            : isDefaultOn
                              ? "border-primary/30 bg-card"
                              : "border-border bg-card/60"
                      }`}
                    >
                      <input
                        type="checkbox"
                        aria-label={t(`permissions.items.${item.code}`, {
                          defaultValue: item.code,
                        })}
                        checked={isEffectiveOn}
                        disabled={!canEditOverrides}
                        onChange={(e) => handleCheckboxChange(item, e.target.checked)}
                        className="mt-0.5"
                      />
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-medium text-foreground">
                            {t(`permissions.items.${item.code}`, { defaultValue: item.code })}
                          </span>
                        </div>
                        <div className="flex flex-wrap items-center gap-1">
                          <code className="text-[10px] text-muted-foreground">{item.code}</code>
                          <Badge
                            variant={
                              item.implementedIn === "1.1" || item.implementedIn === "1.2"
                                ? "success"
                                : "secondary"
                            }
                            className="px-1.5 py-0 text-[10px]"
                          >
                            {item.implementedIn === "1.1" || item.implementedIn === "1.2"
                              ? t("permissions.stageActive", { stage: item.implementedIn })
                              : t("permissions.stagePlanned", { stage: item.implementedIn })}
                          </Badge>
                          {item.isOwnerRestricted && (
                            <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
                              {t("permissions.badgeOwnerRestricted")}
                            </Badge>
                          )}
                          {item.isStatutoryClinical && (
                            <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
                              {t("permissions.badgeStatutory")}
                            </Badge>
                          )}
                          {overrideEffect === "GRANT" && (
                            <Badge variant="success" className="px-1.5 py-0 text-[10px]">
                              {t("permissions.statusGranted")}
                            </Badge>
                          )}
                          {overrideEffect === "DENY" && (
                            <Badge variant="destructive" className="px-1.5 py-0 text-[10px]">
                              {t("permissions.statusDenied")}
                            </Badge>
                          )}
                          {!overrideEffect && isDefaultOn && (
                            <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
                              {t("permissions.statusDefaultOn")}
                            </Badge>
                          )}
                        </div>
                      </div>
                    </label>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {/* ⚖️ 法定醫事職責額外授權風險確認彈窗（對齊 D-09） */}
      {pendingStatutoryPerm && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="statutory-warning-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
        >
          <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-xl">
            <div className="flex items-center gap-2 text-amber-700">
              <Scale className="h-5 w-5" aria-hidden="true" />
              <h3 id="statutory-warning-title" className="text-base font-semibold">
                {t("permissions.statutoryModalTitle")}
              </h3>
            </div>
            <p className="mt-3 text-sm text-muted-foreground">
              {t("permissions.statutoryModalBody")}
            </p>
            <p className="mt-2 rounded bg-secondary px-2.5 py-1.5 font-mono text-xs">
              {pendingStatutoryPerm} —{" "}
              {t(`permissions.items.${pendingStatutoryPerm}`, {
                defaultValue: pendingStatutoryPerm,
              })}
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setPendingStatutoryPerm(null)}>
                {tCommon("common.cancel")}
              </Button>
              <Button
                type="button"
                variant="destructive"
                onClick={() => {
                  applyPermissionToggle(pendingStatutoryPerm, true);
                  setPendingStatutoryPerm(null);
                }}
              >
                {t("permissions.statutoryModalConfirm")}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
