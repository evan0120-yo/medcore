import { type ChangeEvent, type FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import {
  useChangePassword,
  useCurrentUser,
  useLogoutAll,
  useUpdateLocale,
} from "@/features/auth/hooks/use-auth";
import { resolveApiErrorMessage } from "@/lib/api/error-message";
import type { Locale } from "@/lib/api/generated/types.gen";
import { SUPPORTED_LOCALES } from "@/lib/i18n/i18n";

export function ProfileSettingsPage() {
  const { t } = useTranslation("auth");
  const { t: tCommon } = useTranslation("common");
  const navigate = useNavigate();

  const { data: user } = useCurrentUser();
  const changePassword = useChangePassword();
  const updateLocale = useUpdateLocale();
  const logoutAll = useLogoutAll();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordLocalError, setPasswordLocalError] = useState<string | null>(null);
  const [passwordSuccess, setPasswordSuccess] = useState(false);
  const [localeSaved, setLocaleSaved] = useState(false);

  if (!user) {
    return null;
  }

  const handleLocaleChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const nextLocale = event.target.value as Locale;
    setLocaleSaved(false);
    updateLocale.mutate(
      { locale: nextLocale },
      {
        onSuccess: () => {
          setLocaleSaved(true);
        },
      },
    );
  };

  const handlePasswordSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setPasswordLocalError(null);
    setPasswordSuccess(false);
    if (newPassword !== confirmPassword) {
      setPasswordLocalError(t("forceChangePassword.mismatchError"));
      return;
    }

    changePassword.mutate(
      { currentPassword, newPassword },
      {
        onSuccess: () => {
          setCurrentPassword("");
          setNewPassword("");
          setConfirmPassword("");
          setPasswordSuccess(true);
        },
      },
    );
  };

  const handleLogoutAll = () => {
    const targetLogin = user.accountScope === "PLATFORM" ? "/platform/login" : "/login";
    logoutAll.mutate(undefined, {
      onSuccess: () => {
        void navigate(targetLogin, { replace: true });
      },
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{t("profile.title")}</h1>
        <p className="text-sm text-muted-foreground">{t("profile.subtitle")}</p>
      </div>

      {/* 帳號基本資訊與綁卡末 4 碼狀態 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("profile.accountSection")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div>
            <p className="text-xs text-muted-foreground">{t("profile.displayName")}</p>
            <p className="mt-1 text-sm font-medium">{user.displayName}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">{t("profile.email")}</p>
            <p className="mt-1 text-sm font-medium">{user.email}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">{t("profile.roles")}</p>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {user.accountScope === "PLATFORM" ? (
                <Badge variant="default">{tCommon("roles.PLATFORM_ADMIN")}</Badge>
              ) : (
                user.roles.map((role) => (
                  <Badge key={role} variant="secondary">
                    {tCommon(`roles.${role}`)}
                  </Badge>
                ))
              )}
            </div>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">{t("profile.badgeStatus")}</p>
            <p className="mt-1 text-sm font-medium">
              {user.hasBoundBadge && user.badgeDisplayHint
                ? t("profile.badgeBound", { hint: user.badgeDisplayHint })
                : t("profile.badgeUnbound")}
            </p>
          </div>
        </CardContent>
      </Card>

      {/* 個人基本擴充資料（唯讀對照，對齊 01_03 §本包範圍 #3） */}
      {user.accountScope === "CLINIC" && (
        <Card>
          <CardHeader>
            <CardTitle>{t("profile.extendedSection")}</CardTitle>
            <CardDescription>{t("profile.extendedDesc")}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">{t("profile.jobTitle")}</p>
              <p className="mt-1 text-sm font-medium">{user.jobTitle ?? t("profile.notSet")}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("profile.employeeCode")}</p>
              <p className="mt-1 text-sm font-medium">{user.employeeCode ?? t("profile.notSet")}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("profile.phone")}</p>
              <p className="mt-1 text-sm font-medium">{user.phone ?? t("profile.notSet")}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("profile.medicalLicenseNumber")}</p>
              <p className="mt-1 text-sm font-medium">
                {user.medicalLicenseNumber ?? t("profile.notSet")}
              </p>
            </div>
            <div className="sm:col-span-2">
              <p className="text-xs text-muted-foreground">
                {t("profile.controlledDrugLicenseNumber")}
              </p>
              <p className="mt-1 text-sm font-medium">
                {user.controlledDrugLicenseNumber ?? t("profile.notSet")}
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* 個人介面語系偏好 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("profile.localeSection")}</CardTitle>
          <CardDescription>{t("profile.localeDesc")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="max-w-xs">
            <Select
              aria-label={t("profile.localeSection")}
              value={user.effectiveLocale}
              onChange={handleLocaleChange}
              disabled={updateLocale.isPending}
            >
              {SUPPORTED_LOCALES.map((loc) => (
                <option key={loc} value={loc}>
                  {tCommon(`locale.options.${loc}`)}
                </option>
              ))}
            </Select>
          </div>
          {localeSaved && <p className="text-sm text-emerald-700">{t("profile.localeSaved")}</p>}
          {updateLocale.isError && (
            <p role="alert" className="text-sm text-destructive">
              {resolveApiErrorMessage(updateLocale.error, tCommon)}
            </p>
          )}
        </CardContent>
      </Card>

      {/* 自行修改密碼 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("profile.passwordSection")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handlePasswordSubmit} className="max-w-md space-y-4">
            <div className="space-y-2">
              <Label htmlFor="profile-current-password">{t("profile.currentPassword")}</Label>
              <Input
                id="profile-current-password"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profile-new-password">{t("profile.newPassword")}</Label>
              <Input
                id="profile-new-password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profile-confirm-password">{t("profile.confirmPassword")}</Label>
              <Input
                id="profile-confirm-password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                disabled={changePassword.isPending}
                required
              />
            </div>

            {passwordSuccess && (
              <div className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                {t("profile.passwordChanged")}
              </div>
            )}

            {(passwordLocalError || changePassword.isError) && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
              >
                {passwordLocalError ?? resolveApiErrorMessage(changePassword.error, tCommon)}
              </div>
            )}

            <Button type="submit" disabled={changePassword.isPending}>
              {changePassword.isPending
                ? t("profile.changingPassword")
                : t("profile.changePasswordBtn")}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* 一鍵登出全部裝置 */}
      <Card>
        <CardHeader>
          <CardTitle>{t("profile.sessionsSection")}</CardTitle>
          <CardDescription>{t("profile.sessionsDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Button
            type="button"
            variant="destructive"
            onClick={handleLogoutAll}
            disabled={logoutAll.isPending}
          >
            {logoutAll.isPending ? t("profile.loggingOutAll") : t("profile.logoutAllBtn")}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
