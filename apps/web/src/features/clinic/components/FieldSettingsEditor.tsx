import { type FormEvent, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  useClinicFieldSettings,
  useUpdateClinicFieldSettings,
} from "@/features/clinic/hooks/use-clinic-settings";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { ClinicRole, FieldSettingItemDto } from "@/lib/api/generated/types.gen";

const ALL_CLINIC_ROLES: ClinicRole[] = [
  "CLINIC_OWNER",
  "ADMIN",
  "DOCTOR",
  "NURSE",
  "PHARMACIST",
  "RECEPTIONIST",
];

export function FieldSettingsEditor() {
  const { t } = useTranslation("clinic");
  const { t: tCommon } = useTranslation("common");

  const { data, isLoading, isError, error } = useClinicFieldSettings();
  const updateSettings = useUpdateClinicFieldSettings();

  const [clinicFields, setClinicFields] = useState<FieldSettingItemDto[]>([]);
  const [staffFields, setStaffFields] = useState<FieldSettingItemDto[]>([]);
  const [patientFields, setPatientFields] = useState<FieldSettingItemDto[]>([]);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (!data) {
      return;
    }
    setClinicFields(data.clinicFields);
    setStaffFields(data.staffFields);
    setPatientFields(data.patientFields);
  }, [data]);

  const updateItem = (
    scope: "CLINIC" | "STAFF" | "PATIENT",
    fieldKey: string,
    updater: (prev: FieldSettingItemDto) => FieldSettingItemDto,
  ) => {
    setSavedNotice(false);
    const setter =
      scope === "CLINIC" ? setClinicFields : scope === "STAFF" ? setStaffFields : setPatientFields;
    setter((prev) => prev.map((item) => (item.fieldKey === fieldKey ? updater(item) : item)));
  };

  const handleToggleVisible = (
    scope: "CLINIC" | "STAFF" | "PATIENT",
    fieldKey: string,
    checked: boolean,
  ) => {
    updateItem(scope, fieldKey, (prev) => ({
      ...prev,
      isVisible: checked,
      // 隱藏時前端即時同步清除必填與必填角色（對齊 01_03/D-05、02_01/D-08、TC-007）
      isRequired: checked ? prev.isRequired : false,
      requiredRoles: checked ? (prev.requiredRoles ?? []) : [],
    }));
  };

  const handleToggleRequired = (
    scope: "CLINIC" | "STAFF" | "PATIENT",
    fieldKey: string,
    checked: boolean,
  ) => {
    updateItem(scope, fieldKey, (prev) => ({
      ...prev,
      isRequired: prev.isVisible ? checked : false,
    }));
  };

  const handleToggleRequiredRole = (fieldKey: string, role: ClinicRole, checked: boolean) => {
    updateItem("STAFF", fieldKey, (prev) => {
      if (!prev.isVisible) {
        return prev;
      }
      const current = new Set(prev.requiredRoles ?? []);
      if (checked) {
        current.add(role);
      } else {
        current.delete(role);
      }
      return {
        ...prev,
        requiredRoles: ALL_CLINIC_ROLES.filter((r) => current.has(r)),
      };
    });
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSavedNotice(false);
    const allItems = [...clinicFields, ...staffFields, ...patientFields].map((item) => ({
      scope: item.scope,
      fieldKey: item.fieldKey,
      isVisible: item.isVisible,
      isRequired: item.isVisible && item.requiredMode === "BOOLEAN" ? item.isRequired : false,
      requiredRoles:
        item.isVisible && item.requiredMode === "BY_ROLE" ? (item.requiredRoles ?? []) : [],
    }));
    updateSettings.mutate(
      { items: allItems },
      {
        onSuccess: () => {
          setSavedNotice(true);
        },
      },
    );
  };

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-sm text-muted-foreground">
          {tCommon("common.loading")}
        </CardContent>
      </Card>
    );
  }

  if (isError || !data) {
    return (
      <Card>
        <CardContent className="py-6">
          <p role="alert" className="text-sm text-destructive">
            {resolveApiErrorMessage(error, tCommon)}
          </p>
        </CardContent>
      </Card>
    );
  }

  const renderFieldTable = (
    title: string,
    scope: "CLINIC" | "STAFF" | "PATIENT",
    items: FieldSettingItemDto[],
  ) => (
    <section
      aria-label={title}
      data-testid={`field-settings-section-${scope.toLowerCase()}`}
      className="space-y-2"
    >
      <h3 className="text-sm font-semibold">{title}</h3>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-secondary/40 text-xs text-muted-foreground">
              <th className="px-3 py-2 font-medium">{t("fieldSettings.colField")}</th>
              <th className="px-3 py-2 font-medium">{t("fieldSettings.colVisible")}</th>
              <th className="px-3 py-2 font-medium">{t("fieldSettings.colRequired")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((item) => {
              const nameGroup =
                scope === "PATIENT" ? "patientManagedFieldNames" : "managedFieldNames";
              const fieldLabel = t(`fieldSettings.${nameGroup}.${item.fieldKey}`, {
                defaultValue: item.fieldKey,
              });
              return (
                <tr key={`${scope}-${item.fieldKey}`}>
                  <td className="px-3 py-2.5 font-medium">{fieldLabel}</td>
                  <td className="px-3 py-2.5">
                    <label className="inline-flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        data-testid={`field-${scope.toLowerCase()}-${item.fieldKey}-visible`}
                        aria-label={`${fieldLabel} ${t("fieldSettings.colVisible")}`}
                        checked={item.isVisible}
                        onChange={(e) =>
                          handleToggleVisible(scope, item.fieldKey, e.target.checked)
                        }
                        disabled={updateSettings.isPending}
                      />
                      <span>{item.isVisible ? tCommon("common.yes") : tCommon("common.no")}</span>
                    </label>
                  </td>
                  <td className="px-3 py-2.5">
                    {item.requiredMode === "ALWAYS_OPTIONAL" ? (
                      <Badge variant="secondary" className="text-xs">
                        {t("fieldSettings.alwaysOptionalBadge")}
                      </Badge>
                    ) : item.requiredMode === "BY_ROLE" ? (
                      <div className="space-y-1.5">
                        <p className="text-xs text-muted-foreground">
                          {t("fieldSettings.byRoleLabel")}
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {ALL_CLINIC_ROLES.map((role) => {
                            const roleChecked = (item.requiredRoles ?? []).includes(role);
                            return (
                              <label
                                key={role}
                                className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs ${
                                  !item.isVisible ? "opacity-50" : ""
                                }`}
                              >
                                <input
                                  type="checkbox"
                                  aria-label={`${fieldLabel} ${tCommon(`roles.${role}`)}`}
                                  checked={roleChecked}
                                  disabled={!item.isVisible || updateSettings.isPending}
                                  onChange={(e) =>
                                    handleToggleRequiredRole(item.fieldKey, role, e.target.checked)
                                  }
                                />
                                <span>{tCommon(`roles.${role}`)}</span>
                              </label>
                            );
                          })}
                        </div>
                      </div>
                    ) : (
                      <label className="inline-flex items-center gap-2 text-xs">
                        <input
                          type="checkbox"
                          data-testid={`field-${scope.toLowerCase()}-${item.fieldKey}-required`}
                          aria-label={`${fieldLabel} ${t("fieldSettings.colRequired")}`}
                          checked={item.isRequired}
                          disabled={!item.isVisible || updateSettings.isPending}
                          onChange={(e) =>
                            handleToggleRequired(scope, item.fieldKey, e.target.checked)
                          }
                        />
                        <span>
                          {item.isRequired
                            ? tCommon("common.required")
                            : tCommon("common.optional")}
                        </span>
                      </label>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("fieldSettings.title")}</CardTitle>
        <CardDescription>{t("fieldSettings.description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="rounded-lg border border-border bg-secondary/40 p-4 space-y-3">
          <p className="text-xs font-semibold text-foreground">
            {t("fieldSettings.lockedSectionTitle")}
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <p className="mb-1.5 text-xs text-muted-foreground">
                {t("fieldSettings.lockedClinicLabel")}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {data.lockedClinicFields.map((key) => (
                  <Badge key={key} variant="secondary" className="text-xs">
                    {t(`fieldSettings.lockedFieldNames.${key}`, { defaultValue: key })}
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1.5 text-xs text-muted-foreground">
                {t("fieldSettings.lockedStaffLabel")}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {data.lockedStaffFields.map((key) => (
                  <Badge key={key} variant="secondary" className="text-xs">
                    {t(`fieldSettings.lockedFieldNames.${key}`, { defaultValue: key })}
                  </Badge>
                ))}
              </div>
            </div>
            <div data-testid="locked-patient-fields">
              <p className="mb-1.5 text-xs text-muted-foreground">
                {t("fieldSettings.lockedPatientLabel")}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {data.lockedPatientFields.map((key) => (
                  <Badge key={key} variant="secondary" className="text-xs">
                    {t(`fieldSettings.lockedPatientFieldNames.${key}`, { defaultValue: key })}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </div>

        <p className="text-xs text-muted-foreground">{t("fieldSettings.hiddenAutoClearHint")}</p>

        <form onSubmit={handleSubmit} className="space-y-6">
          {renderFieldTable(t("fieldSettings.clinicSectionTitle"), "CLINIC", clinicFields)}
          {renderFieldTable(t("fieldSettings.staffSectionTitle"), "STAFF", staffFields)}
          {renderFieldTable(t("fieldSettings.patientSectionTitle"), "PATIENT", patientFields)}

          {savedNotice && (
            <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
              {t("fieldSettings.saveSuccess")}
            </div>
          )}

          {updateSettings.isError && (
            <div
              role="alert"
              className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              {resolveApiErrorMessage(updateSettings.error, tCommon)}
            </div>
          )}

          <div className="flex justify-end">
            <Button type="submit" disabled={updateSettings.isPending}>
              {updateSettings.isPending ? tCommon("common.saving") : tCommon("common.save")}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
