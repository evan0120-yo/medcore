import { CreditCard, KeyRound, Pencil, UserCheck, UserPlus, Users, UserX } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";

import { TemporaryPasswordDialog } from "@/components/security/TemporaryPasswordDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useCurrentUser } from "@/features/auth/hooks/use-auth";
import { useClinicFieldSettings } from "@/features/clinic/hooks/use-clinic-settings";
import type { StaffListFilterParams } from "@/features/staff/api/staff-api";
import { StaffBadgeDialog } from "@/features/staff/components/StaffBadgeDialog";
import { StaffFormDialog } from "@/features/staff/components/StaffFormDialog";
import {
  useDeactivateStaff,
  usePermissionCatalog,
  useReactivateStaff,
  useResetStaffPassword,
  useStaffList,
} from "@/features/staff/hooks/use-staff";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { ClinicRole, StaffListItemDto } from "@/lib/api/generated/types.gen";

const CLINIC_ROLES: ClinicRole[] = [
  "CLINIC_OWNER",
  "ADMIN",
  "DOCTOR",
  "NURSE",
  "PHARMACIST",
  "RECEPTIONIST",
];

interface TempPasswordModalState {
  title: string;
  targetName: string;
  targetEmail: string;
  temporaryPassword: string;
  extraNote?: string | null;
}

export function StaffManagementPage() {
  const { t } = useTranslation("staff");
  const { t: tCommon } = useTranslation("common");
  const { data: currentUser } = useCurrentUser();

  const [draftKeyword, setDraftKeyword] = useState("");
  const [draftRole, setDraftRole] = useState<ClinicRole | "">("");
  const [draftStatus, setDraftStatus] = useState<"" | "active" | "inactive">("");
  const [draftBadge, setDraftBadge] = useState<"" | "bound" | "unbound">("");

  const [appliedFilters, setAppliedFilters] = useState<StaffListFilterParams>({
    page: 1,
    pageSize: 20,
  });

  const { data: staffData, isLoading, isError, error } = useStaffList(appliedFilters);
  const { data: fieldSettings } = useClinicFieldSettings();
  const { data: permissionCatalog } = usePermissionCatalog();

  const deactivateMutation = useDeactivateStaff();
  const reactivateMutation = useReactivateStaff();
  const resetPasswordMutation = useResetStaffPassword();

  const [formState, setFormState] = useState<{
    mode: "create" | "edit";
    userId: string | null;
  } | null>(null);
  const [badgeTarget, setBadgeTarget] = useState<StaffListItemDto | null>(null);
  const [tempPasswordModal, setTempPasswordModal] = useState<TempPasswordModalState | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  if (!currentUser) {
    return null;
  }

  const canManageAll = currentUser.permissions.includes("STAFF_MANAGE_ALL");

  const handleApplyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAppliedFilters({
      keyword: draftKeyword.trim() || undefined,
      role: draftRole || undefined,
      isActive: draftStatus === "" ? undefined : draftStatus === "active",
      hasBoundBadge: draftBadge === "" ? undefined : draftBadge === "bound",
      page: 1,
      pageSize: 20,
    });
  };

  const handleResetFilters = () => {
    setDraftKeyword("");
    setDraftRole("");
    setDraftStatus("");
    setDraftBadge("");
    setAppliedFilters({ page: 1, pageSize: 20 });
  };

  const handleDeactivate = (item: StaffListItemDto) => {
    setActionError(null);
    if (!window.confirm(t("page.confirmDeactivate", { name: item.displayName }))) {
      return;
    }
    deactivateMutation.mutate(item.id, {
      onError: (err) => setActionError(err),
    });
  };

  const handleReactivate = (item: StaffListItemDto) => {
    setActionError(null);
    if (!window.confirm(t("page.confirmReactivate", { name: item.displayName }))) {
      return;
    }
    reactivateMutation.mutate(item.id, {
      onError: (err) => setActionError(err),
    });
  };

  const handleResetPassword = (item: StaffListItemDto) => {
    setActionError(null);
    if (!window.confirm(t("page.confirmResetPassword", { name: item.displayName }))) {
      return;
    }
    resetPasswordMutation.mutate(item.id, {
      onSuccess: (res) => {
        setTempPasswordModal({
          title: t("page.tempPasswordResetTitle"),
          targetName: item.displayName,
          targetEmail: item.email,
          temporaryPassword: res.temporaryPassword,
          extraNote: t("page.revokedSessionsNote", { count: res.revokedSessionCount }),
        });
      },
      onError: (err) => setActionError(err),
    });
  };

  const totalPages = staffData ? Math.max(1, Math.ceil(staffData.total / staffData.pageSize)) : 1;
  const currentPage = appliedFilters.page ?? 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Users className="h-6 w-6 text-primary" aria-hidden="true" />
            <h1 className="text-2xl font-semibold tracking-tight">{t("page.title")}</h1>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{t("page.subtitle")}</p>
        </div>

        <Button
          type="button"
          onClick={() => setFormState({ mode: "create", userId: null })}
          disabled={!fieldSettings || !permissionCatalog}
        >
          <UserPlus className="h-4 w-4" aria-hidden="true" />
          {t("page.addStaffBtn")}
        </Button>
      </div>

      {/* 搜尋與篩選列 */}
      <Card>
        <CardContent className="pt-6">
          <form onSubmit={handleApplyFilters} className="grid gap-3 sm:grid-cols-5">
            <Input
              aria-label={tCommon("common.search")}
              value={draftKeyword}
              onChange={(e) => setDraftKeyword(e.target.value)}
              placeholder={t("page.searchPlaceholder")}
            />

            <Select
              aria-label={t("page.filterAllRoles")}
              value={draftRole}
              onChange={(e) => setDraftRole(e.target.value as ClinicRole | "")}
            >
              <option value="">{t("page.filterAllRoles")}</option>
              {CLINIC_ROLES.map((role) => (
                <option key={role} value={role}>
                  {tCommon(`roles.${role}`)}
                </option>
              ))}
            </Select>

            <Select
              aria-label={t("page.filterAllStatus")}
              value={draftStatus}
              onChange={(e) => setDraftStatus(e.target.value as "" | "active" | "inactive")}
            >
              <option value="">{t("page.filterAllStatus")}</option>
              <option value="active">{t("page.filterActiveOnly")}</option>
              <option value="inactive">{t("page.filterInactiveOnly")}</option>
            </Select>

            <Select
              aria-label={t("page.filterAllBadges")}
              value={draftBadge}
              onChange={(e) => setDraftBadge(e.target.value as "" | "bound" | "unbound")}
            >
              <option value="">{t("page.filterAllBadges")}</option>
              <option value="bound">{t("page.filterHasBadge")}</option>
              <option value="unbound">{t("page.filterNoBadge")}</option>
            </Select>

            <div className="flex gap-2">
              <Button type="submit" size="sm">
                {tCommon("common.search")}
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={handleResetFilters}>
                {tCommon("common.reset")}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {actionError !== null && (
        <div
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          {resolveApiErrorMessage(actionError, tCommon)}
        </div>
      )}

      {/* 員工名單表格 */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between gap-2">
          <CardTitle className="text-base">
            {staffData
              ? t("page.totalCount", {
                  total: staffData.total,
                  page: staffData.page,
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
          ) : !staffData || staffData.items.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">{t("page.empty")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs text-muted-foreground">
                    <th className="py-2 pr-3 font-medium">{t("page.tableStaff")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableRoles")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableBadge")}</th>
                    <th className="py-2 pr-3 font-medium">{t("page.tableStatus")}</th>
                    <th className="py-2 font-medium">{t("page.tableActions")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {staffData.items.map((item) => {
                    const isSelf = item.id === currentUser.id;
                    return (
                      <tr key={item.id}>
                        <td className="py-3 pr-3">
                          <div className="font-medium text-foreground">{item.displayName}</div>
                          <div className="text-xs text-muted-foreground">{item.email}</div>
                          {(item.jobTitle || item.employeeCode) && (
                            <div className="mt-0.5 text-xs text-muted-foreground">
                              {[item.jobTitle, item.employeeCode].filter(Boolean).join(" · ")}
                            </div>
                          )}
                        </td>
                        <td className="py-3 pr-3">
                          <div className="flex flex-wrap gap-1">
                            {item.roles.map((role) => (
                              <Badge
                                key={role}
                                variant={role === "CLINIC_OWNER" ? "default" : "secondary"}
                                className="text-xs"
                              >
                                {tCommon(`roles.${role}`)}
                              </Badge>
                            ))}
                            {item.overrideCount > 0 && (
                              <Badge variant="secondary" className="text-xs">
                                {t("page.overrideBadge", { count: item.overrideCount })}
                              </Badge>
                            )}
                          </div>
                        </td>
                        <td className="py-3 pr-3 text-xs">
                          {item.hasBoundBadge && item.badgeDisplayHint ? (
                            <span className="font-mono text-emerald-700">
                              {t("page.badgeBound", { hint: item.badgeDisplayHint })}
                            </span>
                          ) : (
                            <span className="text-muted-foreground">{t("page.badgeUnbound")}</span>
                          )}
                        </td>
                        <td className="py-3 pr-3">
                          <div className="flex flex-wrap gap-1">
                            <Badge variant={item.isActive ? "success" : "secondary"}>
                              {item.isActive
                                ? tCommon("common.active")
                                : tCommon("common.inactive")}
                            </Badge>
                            {item.mustChangePassword && (
                              <Badge variant="secondary" className="text-xs">
                                {t("page.mustChangePwdBadge")}
                              </Badge>
                            )}
                            {!item.hasPasswordSet && (
                              <Badge variant="secondary" className="text-xs">
                                {t("page.noPasswordBadge")}
                              </Badge>
                            )}
                          </div>
                        </td>
                        <td className="py-3">
                          {!item.canManage ? (
                            <Badge variant="secondary" className="text-xs">
                              {t("page.ownerProtectedBadge")}
                            </Badge>
                          ) : (
                            <div className="flex flex-wrap gap-1.5">
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setFormState({ mode: "edit", userId: item.id })}
                                disabled={!fieldSettings || !permissionCatalog}
                              >
                                <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                                {t("page.actionEdit")}
                              </Button>

                              {item.isActive && (
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => setBadgeTarget(item)}
                                >
                                  <CreditCard className="h-3.5 w-3.5" aria-hidden="true" />
                                  {t("page.actionBadge")}
                                </Button>
                              )}

                              {item.isActive && !isSelf && (
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => handleResetPassword(item)}
                                  disabled={resetPasswordMutation.isPending}
                                >
                                  <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                                  {t("page.actionResetPassword")}
                                </Button>
                              )}

                              {item.isActive && !isSelf && (
                                <Button
                                  type="button"
                                  variant="destructive"
                                  size="sm"
                                  onClick={() => handleDeactivate(item)}
                                  disabled={deactivateMutation.isPending}
                                >
                                  <UserX className="h-3.5 w-3.5" aria-hidden="true" />
                                  {t("page.actionDeactivate")}
                                </Button>
                              )}

                              {!item.isActive && (
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => handleReactivate(item)}
                                  disabled={reactivateMutation.isPending}
                                >
                                  <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                                  {t("page.actionReactivate")}
                                </Button>
                              )}
                            </div>
                          )}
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

      {/* 新增／編輯員工與 Hybrid RBAC 彈窗 */}
      {formState && fieldSettings && permissionCatalog && (
        <StaffFormDialog
          mode={formState.mode}
          editingUserId={formState.userId}
          canManageAll={canManageAll}
          fieldSettings={fieldSettings}
          permissionCatalog={permissionCatalog}
          onClose={() => setFormState(null)}
          onCreatedWithPassword={(res) => {
            if (res.temporaryPassword) {
              setTempPasswordModal({
                title: t("page.tempPasswordCreatedTitle"),
                targetName: res.staff.displayName,
                targetEmail: res.staff.email,
                temporaryPassword: res.temporaryPassword,
              });
            }
          }}
        />
      )}

      {/* 員工卡綁換／掛失彈窗 */}
      {badgeTarget && (
        <StaffBadgeDialog
          key={badgeTarget.id}
          staff={badgeTarget}
          onClose={() => setBadgeTarget(null)}
        />
      )}

      {/* 共用一次性臨時密碼彈窗 */}
      <TemporaryPasswordDialog
        open={tempPasswordModal !== null}
        title={tempPasswordModal?.title}
        warningText={t("page.tempPasswordWarning")}
        passwordLabel={t("page.tempPasswordLabel")}
        targetName={tempPasswordModal?.targetName ?? ""}
        targetEmail={tempPasswordModal?.targetEmail ?? ""}
        temporaryPassword={tempPasswordModal?.temporaryPassword ?? ""}
        extraNote={tempPasswordModal?.extraNote}
        onClose={() => setTempPasswordModal(null)}
      />
    </div>
  );
}
