import { type FormEvent, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PermissionMatrixEditor } from "@/features/staff/components/PermissionMatrixEditor";
import { useCreateStaff, useStaffDetail, useUpdateStaff } from "@/features/staff/hooks/use-staff";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type {
  ClinicFieldSettingsResponseDto,
  ClinicRole,
  CreateStaffResponseDto,
  FieldSettingItemDto,
  PermissionCatalogResponseDto,
  PermissionOverrideDto,
} from "@/lib/api/generated/types.gen";

const ALL_CLINIC_ROLES: ClinicRole[] = [
  "CLINIC_OWNER",
  "ADMIN",
  "DOCTOR",
  "NURSE",
  "PHARMACIST",
  "RECEPTIONIST",
];

export interface StaffFormDialogProps {
  mode: "create" | "edit";
  editingUserId: string | null;
  canManageAll: boolean;
  fieldSettings: ClinicFieldSettingsResponseDto;
  permissionCatalog: PermissionCatalogResponseDto;
  onClose: () => void;
  onCreatedWithPassword: (res: CreateStaffResponseDto) => void;
}

/** 新增／編輯員工表單彈窗（含動態欄位、依角色必填執業執照、選配同步綁卡與 Hybrid RBAC 矩陣）。 */
export function StaffFormDialog({
  mode,
  editingUserId,
  canManageAll,
  fieldSettings,
  permissionCatalog,
  onClose,
  onCreatedWithPassword,
}: StaffFormDialogProps) {
  const { t } = useTranslation("staff");
  const { t: tCommon } = useTranslation("common");

  const { data: detail, isLoading: detailLoading } = useStaffDetail(
    mode === "edit" ? editingUserId : null,
  );
  const createStaff = useCreateStaff();
  const updateStaff = useUpdateStaff();

  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [roles, setRoles] = useState<ClinicRole[]>(["RECEPTIONIST"]);
  const [medicalLicenseNumber, setMedicalLicenseNumber] = useState("");
  const [controlledDrugLicenseNumber, setControlledDrugLicenseNumber] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [employeeCode, setEmployeeCode] = useState("");
  const [phone, setPhone] = useState("");
  const [notes, setNotes] = useState("");
  const [badgeCode, setBadgeCode] = useState("");
  const [overrides, setOverrides] = useState<PermissionOverrideDto[]>([]);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (mode !== "edit" || !detail) {
      return;
    }
    setDisplayName(detail.displayName);
    setEmail(detail.email);
    setRoles(detail.roles);
    setMedicalLicenseNumber(detail.medicalLicenseNumber ?? "");
    setControlledDrugLicenseNumber(detail.controlledDrugLicenseNumber ?? "");
    setJobTitle(detail.jobTitle ?? "");
    setEmployeeCode(detail.employeeCode ?? "");
    setPhone(detail.phone ?? "");
    setNotes(detail.notes ?? "");
    setOverrides(detail.permissionOverrides);
  }, [mode, detail]);

  const staffRuleMap = useMemo(() => {
    const map = new Map<string, FieldSettingItemDto>();
    for (const rule of fieldSettings.staffFields) {
      map.set(rule.fieldKey, rule);
    }
    return map;
  }, [fieldSettings.staffFields]);

  const isFieldVisible = (fieldKey: string) => staffRuleMap.get(fieldKey)?.isVisible ?? true;
  const isFieldRequired = (fieldKey: string) => {
    const rule = staffRuleMap.get(fieldKey);
    if (!rule || !rule.isVisible) {
      return false;
    }
    if (rule.requiredMode === "ALWAYS_OPTIONAL") {
      return false;
    }
    if (rule.requiredMode === "BY_ROLE") {
      const requiredRoleSet = new Set(rule.requiredRoles ?? []);
      return roles.some((role) => requiredRoleSet.has(role));
    }
    return rule.isRequired;
  };

  const toggleRole = (role: ClinicRole, checked: boolean) => {
    setLocalError(null);
    setRoles((prev) => {
      const next = new Set(prev);
      if (checked) {
        next.add(role);
      } else {
        next.delete(role);
      }
      return ALL_CLINIC_ROLES.filter((r) => next.has(r));
    });
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLocalError(null);
    if (roles.length === 0) {
      setLocalError(t("form.selectAtLeastOneRole"));
      return;
    }

    if (mode === "create") {
      createStaff.mutate(
        {
          displayName: displayName.trim(),
          email: email.trim(),
          roles,
          medicalLicenseNumber: medicalLicenseNumber.trim() || null,
          controlledDrugLicenseNumber: controlledDrugLicenseNumber.trim() || null,
          jobTitle: jobTitle.trim() || null,
          employeeCode: employeeCode.trim() || null,
          phone: phone.trim() || null,
          notes: notes.trim() || null,
          badgeCode: badgeCode.trim() || null,
          permissionOverrides: canManageAll ? overrides : [],
        },
        {
          onSuccess: (res) => {
            onClose();
            if (res.temporaryPassword) {
              onCreatedWithPassword(res);
            }
          },
        },
      );
      return;
    }

    if (!editingUserId) {
      return;
    }
    updateStaff.mutate(
      {
        userId: editingUserId,
        payload: {
          displayName: displayName.trim(),
          email: email.trim(),
          roles,
          medicalLicenseNumber: medicalLicenseNumber.trim() || null,
          controlledDrugLicenseNumber: controlledDrugLicenseNumber.trim() || null,
          jobTitle: jobTitle.trim() || null,
          employeeCode: employeeCode.trim() || null,
          phone: phone.trim() || null,
          notes: notes.trim() || null,
          ...(canManageAll ? { permissionOverrides: overrides } : {}),
        },
      },
      {
        onSuccess: () => {
          onClose();
        },
      },
    );
  };

  const isPending = createStaff.isPending || updateStaff.isPending;
  const activeError = createStaff.isError
    ? createStaff.error
    : updateStaff.isError
      ? updateStaff.error
      : null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="staff-form-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl border border-border bg-card p-6 shadow-xl">
        <div className="flex items-center justify-between gap-2">
          <h2 id="staff-form-dialog-title" className="text-lg font-semibold">
            {mode === "create" ? t("form.createTitle") : t("form.editTitle")}
          </h2>
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            {tCommon("common.close")}
          </Button>
        </div>

        {mode === "edit" && detailLoading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {tCommon("common.loading")}
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="mt-4 space-y-5">
            {/* 核心鎖定基本資料 */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="staff-display-name">
                  {t("form.displayName")} <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="staff-display-name"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  disabled={isPending}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="staff-email">
                  {t("form.email")} <span className="text-destructive">*</span>
                </Label>
                <Input
                  id="staff-email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={isPending}
                  required
                />
              </div>
            </div>

            {/* 一人多角色勾選區 */}
            <div className="space-y-2">
              <Label>
                {t("form.rolesLabel")} <span className="text-destructive">*</span>
              </Label>
              <div className="flex flex-wrap gap-2">
                {ALL_CLINIC_ROLES.map((role) => {
                  const disabledOwnerRole = role === "CLINIC_OWNER" && !canManageAll;
                  return (
                    <label
                      key={role}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs ${
                        roles.includes(role)
                          ? "border-primary bg-primary/10 font-medium"
                          : "border-border"
                      } ${disabledOwnerRole ? "opacity-50" : ""}`}
                    >
                      <input
                        type="checkbox"
                        aria-label={tCommon(`roles.${role}`)}
                        checked={roles.includes(role)}
                        disabled={isPending || disabledOwnerRole}
                        onChange={(e) => toggleRole(role, e.target.checked)}
                      />
                      <span>{tCommon(`roles.${role}`)}</span>
                    </label>
                  );
                })}
              </div>
              <p className="text-xs text-muted-foreground">{t("form.rolesHint")}</p>
              {!canManageAll && (
                <p className="text-xs text-muted-foreground">{t("form.ownerRoleLockedHint")}</p>
              )}
            </div>

            {/* 預置擴充欄位（動態顯隱與必填） */}
            <div className="space-y-3 border-t border-border pt-4">
              <h3 className="text-sm font-semibold">{t("form.extendedSectionTitle")}</h3>
              <div className="grid gap-4 sm:grid-cols-2">
                {isFieldVisible("medical_license_number") && (
                  <div className="space-y-1.5">
                    <Label htmlFor="staff-medical-license">
                      {t("form.medical_license_number")}
                      {isFieldRequired("medical_license_number") && (
                        <span className="ml-1 text-destructive">*</span>
                      )}
                    </Label>
                    <Input
                      id="staff-medical-license"
                      value={medicalLicenseNumber}
                      onChange={(e) => setMedicalLicenseNumber(e.target.value)}
                      disabled={isPending}
                      required={isFieldRequired("medical_license_number")}
                    />
                  </div>
                )}

                {isFieldVisible("controlled_drug_license_number") && (
                  <div className="space-y-1.5">
                    <Label htmlFor="staff-controlled-drug-license">
                      {t("form.controlled_drug_license_number")}
                    </Label>
                    <Input
                      id="staff-controlled-drug-license"
                      value={controlledDrugLicenseNumber}
                      onChange={(e) => setControlledDrugLicenseNumber(e.target.value)}
                      disabled={isPending}
                    />
                  </div>
                )}

                {isFieldVisible("job_title") && (
                  <div className="space-y-1.5">
                    <Label htmlFor="staff-job-title">
                      {t("form.job_title")}
                      {isFieldRequired("job_title") && (
                        <span className="ml-1 text-destructive">*</span>
                      )}
                    </Label>
                    <Input
                      id="staff-job-title"
                      value={jobTitle}
                      onChange={(e) => setJobTitle(e.target.value)}
                      disabled={isPending}
                      required={isFieldRequired("job_title")}
                    />
                  </div>
                )}

                {isFieldVisible("employee_code") && (
                  <div className="space-y-1.5">
                    <Label htmlFor="staff-employee-code">
                      {t("form.employee_code")}
                      {isFieldRequired("employee_code") && (
                        <span className="ml-1 text-destructive">*</span>
                      )}
                    </Label>
                    <Input
                      id="staff-employee-code"
                      value={employeeCode}
                      onChange={(e) => setEmployeeCode(e.target.value)}
                      disabled={isPending}
                      required={isFieldRequired("employee_code")}
                    />
                  </div>
                )}

                {isFieldVisible("phone") && (
                  <div className="space-y-1.5">
                    <Label htmlFor="staff-phone">
                      {t("form.phone")}
                      {isFieldRequired("phone") && <span className="ml-1 text-destructive">*</span>}
                    </Label>
                    <Input
                      id="staff-phone"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      disabled={isPending}
                      required={isFieldRequired("phone")}
                    />
                  </div>
                )}

                {isFieldVisible("notes") && (
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label htmlFor="staff-notes">
                      {t("form.notes")}
                      {isFieldRequired("notes") && <span className="ml-1 text-destructive">*</span>}
                    </Label>
                    <Input
                      id="staff-notes"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      disabled={isPending}
                      required={isFieldRequired("notes")}
                    />
                  </div>
                )}
              </div>
            </div>

            {/* 新建時選配現場刷卡同步綁卡 */}
            {mode === "create" && (
              <div className="space-y-2 border-t border-border pt-4">
                <h3 className="text-sm font-semibold">{t("form.optionalBadgeSection")}</h3>
                <div className="space-y-1.5">
                  <Label htmlFor="staff-optional-badge">{t("form.optionalBadgeLabel")}</Label>
                  <Input
                    id="staff-optional-badge"
                    value={badgeCode}
                    onChange={(e) => setBadgeCode(e.target.value)}
                    placeholder={t("form.optionalBadgePlaceholder")}
                    disabled={isPending}
                  />
                </div>
              </div>
            )}

            {/* Hybrid RBAC 24 項權限矩陣 */}
            <PermissionMatrixEditor
              catalog={permissionCatalog}
              selectedRoles={roles}
              overrides={overrides}
              canEditOverrides={canManageAll}
              onChange={setOverrides}
            />

            {(localError || activeError) && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {localError ?? resolveApiErrorMessage(activeError, tCommon)}
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={onClose} disabled={isPending}>
                {tCommon("common.cancel")}
              </Button>
              <Button type="submit" disabled={isPending}>
                {isPending
                  ? t("form.submitting")
                  : mode === "create"
                    ? t("form.submitCreate")
                    : t("form.submitUpdate")}
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
